"""Fusion odométrie ESP + caméra zénithale (pur Python, testé sans robot).

Principe
  L'ESP garde SON odométrie (repère « odo »), on n'y touche plus pendant le match : le
  firmware ignore un GoTo pendant un mouvement et « S » arrondit theta au degré.
  La Rasp tient une transformation rigide C (repère odo -> repère table) :
      pose_table = C(pose_odo)
  que chaque mesure caméra corrige un peu (filtre de Kalman étendu sur la pose table, covariance
  3 x 3 avec termes croisés). Les GoTo sont convertis dans le repère odo avant envoi (to_odom).

Cap appris en roulant
  Le cap lu sur le tag est bruité (~1,6° par image, 2026-12-14) ; la position l'est peu (~2 mm).
  En roulant, une erreur de cap dévie la trajectoire : la covariance position/cap (jacobienne du
  déplacement) laisse les écarts de position vus par la caméra corriger le cap. Sur 30 cm de ligne,
  ~0,4°, bien mieux que le cap du tag.

Latence
  Une image caméra décrit le robot `latence_s` avant sa réception. On la compare à
  l'odométrie de CET instant (historique interpolé), puis la correction de C s'applique
  aussi à la pose courante : C est une transformation de tout le repère odo.

Incertitudes (écarts-types, config vision_odom)
  - odométrie : `odo_sigma_mm_par_m` (position) et `odo_sigma_deg_par_m` /
    `odo_sigma_deg_par_tour` (cap) ; la variance grandit avec la distance parcourue.
  - caméra : `cam_sigma_mm`, `cam_sigma_deg`, plus l'erreur due à la gigue de latence
    (`latence_sigma_s` x vitesse au moment de l'image).
  Une mesure trop loin de l'estimation (`porte_sigma` écarts-types, ou au-delà de
  `ecart_max_mm` / `ecart_max_deg`) est rejetée : mauvaise détection. Chaque rejet hors de la porte
  multiplie la variance par `inflation_rejet` : une image isolée reste rejetée, mais si la caméra
  insiste (glissement réel des roues, robot poussé), la porte s'ouvre en quelques images. Sans ça, à
  l'arrêt la variance ne grandit plus et la caméra est rejetée pour toujours (vu le 2026-12-05 :
  46 mm / 6,6° après 1 m avec cam_sigma 2 mm).
"""

import bisect
import math
import threading
from collections import deque

from core.frames import angle_diff_deg, apply_rigid, normalize_deg

DEFAULTS = {
    "fusion": True,
    "latence_s": 0.3,
    "latence_sigma_s": 0.05,
    "cam_sigma_mm": 15.0,
    "cam_sigma_deg": 2.0,
    "odo_sigma_mm_par_m": 20.0,
    "odo_sigma_deg_par_m": 1.0,
    "odo_sigma_deg_par_tour": 3.0,
    "odo_ratio_lateral": 0.2,  # bruit odo en travers de la marche / le long (le cap porte la dérive latérale)
    "porte_sigma": 4.0,
    "inflation_rejet": 1.3,   # variance x ce facteur à chaque image hors de la porte (reprise après glissement)
    "ecart_max_mm": 300.0,
    "ecart_max_deg": 30.0,
    "sigma_init_mm": 10.0,
    "sigma_init_deg": 1.0,
}

HISTORY_S = 2.0          # historique d'odométrie gardé pour la compensation de latence
# Images caméra datées à la réception : après un trou du réseau (Wi-Fi bloqué 2 s, 2026-12-07), les images en
# attente arrivent en rafale, toutes en retard. Écartées : la première après un trou et celles de la rafale.
RAFALE_S = 0.015
TROU_S = 0.5


def image_en_retard(dt_s):
    """dt_s : temps depuis la réception de l'image caméra précédente."""
    return dt_s < RAFALE_S or dt_s > TROU_S
P_MAX_MM2 = 500.0 ** 2   # plafonds de variance : au-delà, l'estimation ne veut plus rien dire
P_MAX_DEG2 = 45.0 ** 2


def _mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _transpose(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def _inv3(m):
    (a, b, c), (d, e, f), (g, h, i) = m
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-18:
        raise ZeroDivisionError("matrice singulière")
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


def _diag(a, b, c):
    return [[a, 0.0, 0.0], [0.0, b, 0.0], [0.0, 0.0, c]]


def _compose(c, x, y, theta):
    """Applique C = (dx, dy, dtheta) à une pose : rotation de dtheta autour de l'origine puis translation."""
    return apply_rigid(x, y, theta, c[0], c[1], c[2])


def _inverse(c, x, y, theta):
    """Applique C^-1 : pose table -> pose odo."""
    r = math.radians(-c[2])
    tx, ty = x - c[0], y - c[1]
    return (tx * math.cos(r) - ty * math.sin(r),
            tx * math.sin(r) + ty * math.cos(r),
            normalize_deg(theta - c[2]))


def _from_pair(odo, table):
    """C telle que C(odo) = table."""
    dtheta = angle_diff_deg(table[2], odo[2])
    r = math.radians(dtheta)
    rx = odo[0] * math.cos(r) - odo[1] * math.sin(r)
    ry = odo[0] * math.sin(r) + odo[1] * math.cos(r)
    return (table[0] - rx, table[1] - ry, dtheta)


class Localisation:
    """Pose du robot dans le repère table. Thread-safe (odométrie, caméra et stratégie
    l'appellent depuis des threads différents)."""

    def __init__(self, get_cfg=None):
        self._get_cfg = get_cfg or (lambda: {})
        self._lock = threading.Lock()
        self._c = (0.0, 0.0, 0.0)
        self._hist = deque()          # (t, x_odo, y_odo, theta_odo)
        self._odo = None              # dernière pose odo
        self._p = _diag(0.0, 0.0, 0.0)   # covariance (x mm, y mm, theta deg) de la pose table courante
        self.stats = {"acceptees": 0, "rejetees": 0, "derniere": None}
        self._reset_variance()

    # --- Config ---
    def cfg(self):
        out = dict(DEFAULTS)
        try:
            out.update(self._get_cfg() or {})
        except Exception:
            pass
        return out

    def enabled(self):
        return bool(self.cfg()["fusion"])

    def _reset_variance(self):
        cfg = self.cfg()
        self._p = _diag(cfg["sigma_init_mm"] ** 2, cfg["sigma_init_mm"] ** 2, cfg["sigma_init_deg"] ** 2)

    def _plafonner(self):
        """Variances bornées (au-delà l'estimation ne veut plus rien dire) : toute la matrice est réduite
        d'un même facteur par bloc pour rester une covariance valide."""
        f = min(1.0, P_MAX_MM2 / max(self._p[0][0], self._p[1][1], 1e-12), P_MAX_DEG2 / max(self._p[2][2], 1e-12))
        if f < 1.0:
            self._p = [[v * f for v in ligne] for ligne in self._p]

    def _gonfler(self, f):
        self._p = [[v * f for v in ligne] for ligne in self._p]
        self._plafonner()

    # --- Odométrie ---
    def reset(self, table_pose, odo_pose=None, t=None):
        """Pose connue (set_pos, début de match). `odo_pose` = ce que l'ESP a réellement
        reçu (« S » arrondit à l'entier) : C rattrape l'arrondi."""
        odo_pose = tuple(odo_pose if odo_pose is not None else table_pose)
        with self._lock:
            self._c = _from_pair(odo_pose, tuple(table_pose))
            self._hist.clear()
            self._odo = odo_pose
            if t is not None:
                self._hist.append((t,) + odo_pose)
            self._reset_variance()

    def on_odom(self, t, x, y, theta):
        """Nouvelle trame odométrie « T ». Renvoie la pose table (x, y, theta)."""
        cfg = self.cfg()
        with self._lock:
            if self._odo is not None:
                dist_m = math.hypot(x - self._odo[0], y - self._odo[1]) / 1000.0
                tours = abs(angle_diff_deg(theta, self._odo[2])) / 360.0
                # Jacobienne du déplacement : une erreur de cap de 1° décale la nouvelle position de
                # (déplacement table) x 1° tourné de 90° -> termes croisés position/cap
                a = _compose(self._c, *self._odo)
                b = _compose(self._c, x, y, theta)
                k = math.radians(1.0)
                f = [[1.0, 0.0, -(b[1] - a[1]) * k], [0.0, 1.0, (b[0] - a[0]) * k], [0.0, 0.0, 1.0]]
                # Bruit de position surtout le long de la marche (diamètre, glissement) ; en travers, une
                # base différentielle ne dérive que par son cap, déjà modélisé (odo_ratio_lateral)
                q_long = cfg["odo_sigma_mm_par_m"] ** 2 * dist_m
                q_trav = q_long * float(cfg["odo_ratio_lateral"]) ** 2
                q_th = cfg["odo_sigma_deg_par_m"] ** 2 * dist_m + cfg["odo_sigma_deg_par_tour"] ** 2 * tours
                c, s_ = math.cos(math.radians(b[2])), math.sin(math.radians(b[2]))
                q = [[q_long * c * c + q_trav * s_ * s_, (q_long - q_trav) * c * s_, 0.0],
                     [(q_long - q_trav) * c * s_, q_long * s_ * s_ + q_trav * c * c, 0.0],
                     [0.0, 0.0, q_th]]
                p = _mat_mul(_mat_mul(f, self._p), _transpose(f))
                self._p = [[p[i][j] + q[i][j] for j in range(3)] for i in range(3)]
                self._plafonner()
            self._odo = (x, y, theta)
            self._hist.append((t, x, y, theta))
            while self._hist and self._hist[0][0] < t - HISTORY_S:
                self._hist.popleft()
            return _compose(self._c, x, y, theta)

    def _odo_at(self, t):
        """Pose odo interpolée à l'instant t, et vitesses (mm/s, deg/s). None si hors historique."""
        h = self._hist
        if not h:
            return None
        if t >= h[-1][0]:
            a = b = h[-1]
            if len(h) >= 2:
                a = h[-2]
        elif t < h[0][0]:
            return None
        else:
            i = bisect.bisect_right([e[0] for e in h], t)
            a, b = h[i - 1], h[i]
        dt = b[0] - a[0]
        f = 0.0 if dt <= 0 or t >= b[0] else (t - a[0]) / dt
        dth = angle_diff_deg(b[3], a[3])
        pose = (a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2]), normalize_deg(a[3] + f * dth))
        if t >= h[-1][0]:
            pose = h[-1][1:]
        v = math.hypot(b[1] - a[1], b[2] - a[2]) / dt if dt > 0 else 0.0
        w = abs(dth) / dt if dt > 0 else 0.0
        return pose, v, w

    # --- Caméra ---
    def on_camera(self, t_recv, x, y, theta, gain=None):
        """Mesure caméra (repère table, déjà passée par vision_odom.repere).
        `gain` force le gain (recalage manuel, robot immobile) au lieu du gain de Kalman.
        Renvoie un dict : ok, raison, ecart_mm, ecart_deg."""
        cfg = self.cfg()
        with self._lock:
            # Gain forcé = robot immobile : la dernière odométrie vaut celle de l'image
            t_img = t_recv - cfg["latence_s"] if gain is None else math.inf
            got = self._odo_at(t_img)
            if got is None:
                return self._result(False, "pas d'odométrie à l'instant de l'image")
            odo, v, w = got
            est = _compose(self._c, *odo)
            ex, ey = x - est[0], y - est[1]
            eth = angle_diff_deg(theta, est[2])
            ecart = math.hypot(ex, ey)

            if ecart > cfg["ecart_max_mm"] or abs(eth) > cfg["ecart_max_deg"]:
                return self._result(False, "écart trop grand", ecart, eth)

            r_xy = cfg["cam_sigma_mm"] ** 2 + (v * cfg["latence_sigma_s"]) ** 2
            r_th = cfg["cam_sigma_deg"] ** 2 + (w * cfg["latence_sigma_s"]) ** 2
            cur = _compose(self._c, *self._odo)
            if gain is not None:
                # Recalage forcé (robot immobile) : la pose suit la caméra, l'incertitude devient la sienne
                g = max(0.0, min(1.0, gain))
                new = (cur[0] + g * ex, cur[1] + g * ey, normalize_deg(cur[2] + g * eth))
                self._c = _from_pair(self._odo, new)
                if g >= 1.0:
                    self._p = _diag(r_xy, r_xy, r_th)
                return self._result(True, "ok", ecart, eth, None)

            # L'image décrit la pose d'il y a `latence_s` : une erreur de cap de la pose COURANTE déplace cette
            # pose passée en la faisant tourner autour de la position courante -> h
            k = math.radians(1.0)
            h = [[1.0, 0.0, -(est[1] - cur[1]) * k], [0.0, 1.0, (est[0] - cur[0]) * k], [0.0, 0.0, 1.0]]
            ph = _mat_mul(self._p, _transpose(h))
            s_mat = _mat_mul(h, ph)
            # Gigue de latence : l'image est décalée le long de la marche (axe du robot), pas en travers ;
            # isotrope, elle noyait l'écart latéral qui renseigne le cap (5 mm à 500 mm/s)
            r_cam = cfg["cam_sigma_mm"] ** 2
            r_lat = (v * cfg["latence_sigma_s"]) ** 2
            u = (math.cos(math.radians(est[2])), math.sin(math.radians(est[2])))
            r = [[r_cam + r_lat * u[0] * u[0], r_lat * u[0] * u[1], 0.0],
                 [r_lat * u[0] * u[1], r_cam + r_lat * u[1] * u[1], 0.0],
                 [0.0, 0.0, r_th]]
            s_mat = [[s_mat[i][j] + r[i][j] for j in range(3)] for i in range(3)]
            try:
                s_inv = _inv3(s_mat)
            except ZeroDivisionError:
                return self._result(False, "covariance singulière", ecart, eth)
            nu = (ex, ey, eth)
            # Innovation normalisée (Mahalanobis, 3 composantes) : ~3 en moyenne si les sigmas sont justes
            nis = sum(nu[i] * s_inv[i][j] * nu[j] for i in range(3) for j in range(3))
            if nis > cfg["porte_sigma"] ** 2:
                self._gonfler(max(1.0, float(cfg["inflation_rejet"])))
                return self._result(False, "hors de la porte statistique", ecart, eth)
            gain_k = _mat_mul(ph, s_inv)
            dx = [sum(gain_k[i][j] * nu[j] for j in range(3)) for i in range(3)]
            new = (cur[0] + dx[0], cur[1] + dx[1], normalize_deg(cur[2] + dx[2]))
            self._c = _from_pair(self._odo, new)
            ikh = _mat_mul(gain_k, h)
            ikh = [[(1.0 if i == j else 0.0) - ikh[i][j] for j in range(3)] for i in range(3)]
            p = _mat_mul(ikh, self._p)
            self._p = [[(p[i][j] + p[j][i]) / 2.0 for j in range(3)] for i in range(3)]
            return self._result(True, "ok", ecart, eth, nis)

    def _result(self, ok, raison, ecart=None, eth=None, nis=None):
        self.stats["acceptees" if ok else "rejetees"] += 1
        res = {"ok": ok, "raison": raison, "ecart_mm": ecart, "ecart_deg": eth, "nis": nis}
        self.stats["derniere"] = res
        return res

    def recaler_position(self, x, y, sigma_mm):
        """Robot immobile, position mesurée (médiane de plusieurs images) : la position devient (x, y),
        le cap est GARDÉ (appris en roulant, plus précis que le cap du tag). Renvoie l'écart (mm)."""
        with self._lock:
            if self._odo is None:
                return None
            cur = _compose(self._c, *self._odo)
            self._c = _from_pair(self._odo, (x, y, cur[2]))
            p_th = self._p[2][2]
            self._p = _diag(sigma_mm ** 2, sigma_mm ** 2, p_th)
            return math.hypot(x - cur[0], y - cur[1])

    # --- Conversions ---
    def to_odom(self, x, y, theta):
        """Consigne en repère table -> repère odo de l'ESP."""
        with self._lock:
            return _inverse(self._c, x, y, theta)

    def to_table(self, x, y, theta):
        with self._lock:
            return _compose(self._c, x, y, theta)

    def pose(self):
        """Pose table courante, ou None avant la première trame odométrie."""
        with self._lock:
            return _compose(self._c, *self._odo) if self._odo else None

    def sigma(self):
        """Écarts-types courants (mm, degrés)."""
        with self._lock:
            return math.sqrt(max(self._p[0][0], self._p[1][1])), math.sqrt(self._p[2][2])

    def correction(self):
        """C = (dx, dy, dtheta) : écart cumulé entre l'odométrie ESP et la table."""
        with self._lock:
            return self._c
