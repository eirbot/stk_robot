"""Pose du robot par les tags de table (caméra zénithale de la base), sans passer par la taille apparente des tags.

vision_deporte (computePosition) déduit la distance de chaque tag de sa taille dans l'image : 1-2 px d'erreur sur
les bords d'un tag de 75-100 px = 2-5 % d'erreur d'échelle (essai 1 m du 2026-12-05 : +4,9 %). Ici :
1. pose de la caméra dans le repère table par les 16 coins des 4 tags de table (positions connues, 2 m d'écart) ;
2. centre et coins du tag robot -> rayons -> intersection avec le plan horizontal du tag (HAUTEUR_TAG_ROBOT_MM).
L'échelle vient de la géométrie de la table ; la taille des tags n'intervient pas.

Repère : celui du robot (X 0..2000, Y -1500..1500, Z vers le haut, mm), cf. core/frames.py.
Fonctions pures (testées dans test/test_pose_table.py).
"""
import math

import cv2
import numpy as np

# Centres des tags de table, repère robot (mm) : mesurés au mètre le 2026-12-05 (20-21 : 1 798, 20-22 : 800)
TAGS_TABLE = {20: (600.0, -900.0), 21: (600.0, 900.0), 22: (1400.0, -900.0), 23: (1400.0, 900.0)}
COTE_TAG_TABLE_MM = 100.0
HAUTEUR_TAG_ROBOT_MM = 453.0          # mesurée le 2026-12-05 (dessus du tag au-dessus du vinyle)
DECALAGE_TAG_ROBOT_MM = (2.0, 0.0)    # tag dans le repère du robot (x avant, y gauche), cf. computePosition
ERREUR_MAX_PX = 4.0                   # reprojection des coins de table au-delà : pose rejetée

_CRIT_SUBPIX = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.01)


def affiner_coins(gris, coins):
    """Coins ArUco (N x 4 x 2) affinés au sous-pixel (detectMarkers ne le fait pas par défaut)."""
    out = []
    for q in coins:
        q = np.asarray(q, np.float32).reshape(4, 2).copy()
        cote = float(np.min(np.linalg.norm(q - np.roll(q, 1, axis=0), axis=1)))
        w = int(max(2, min(6, cote / 8)))
        out.append(cv2.cornerSubPix(gris, q, (w, w), (-1, -1), _CRIT_SUBPIX))
    return np.array(out)


def _coins_tag(centre, rot_quarts, cote=COTE_TAG_TABLE_MM):
    """Coins 3D (ordre ArUco) d'un tag posé à plat, tourné de rot_quarts x 90° autour de Z."""
    h = cote / 2.0
    base = np.array([[-h, h], [h, h], [h, -h], [-h, -h]])
    a = rot_quarts * math.pi / 2.0
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    xy = base @ R.T + np.asarray(centre)
    return np.column_stack([xy, np.zeros(4)])


def pose_camera(ids, coins, K, dist, orientations=None):
    """Pose caméra par les tags de table vus (au moins 2) : dict(rvec, tvec, erreur_px, orientations, hauteur_mm)
    ou None. orientations : {id: quarts de tour} connus (sinon déduits : le meilleur des 4 par tag)."""
    vus = [(int(i), np.asarray(c, np.float64).reshape(4, 2)) for i, c in zip(ids, coins) if int(i) in TAGS_TABLE]
    if len(vus) < 2:
        return None
    # 1. pose approchée par les centres (>= 4 points nécessaires pour IPPE ; sinon coins avec orientation 0)
    centres_obj = np.array([[*TAGS_TABLE[i], 0.0] for i, _ in vus])
    centres_img = np.array([c.mean(axis=0) for _, c in vus])
    orientations = dict(orientations or {})
    if len(vus) >= 4 and len(orientations) < len(vus):
        ok, r, t = cv2.solvePnP(centres_obj, centres_img, K, dist, flags=cv2.SOLVEPNP_IPPE)
        if not ok:
            return None
        for i, c in vus:
            if i not in orientations:
                errs = []
                for k in range(4):
                    p, _ = cv2.projectPoints(_coins_tag(TAGS_TABLE[i], k), r, t, K, dist)
                    errs.append(float(np.abs(p.reshape(4, 2) - c).max()))
                orientations[i] = int(np.argmin(errs))
    if any(i not in orientations for i, _ in vus):
        return None
    # 2. pose fine par tous les coins
    obj = np.vstack([_coins_tag(TAGS_TABLE[i], orientations[i]) for i, _ in vus])
    img = np.vstack([c for _, c in vus])
    ok, r, t = cv2.solvePnP(obj, img, K, dist, flags=cv2.SOLVEPNP_IPPE)
    if not ok:
        return None
    r, t = cv2.solvePnPRefineLM(obj, img, K, dist, r, t)
    p, _ = cv2.projectPoints(obj, r, t, K, dist)
    err = float(np.sqrt(np.mean(np.sum((p.reshape(-1, 2) - img) ** 2, axis=1))))
    R, _ = cv2.Rodrigues(r)
    centre_cam = (-R.T @ t).ravel()
    if centre_cam[2] <= 0:          # solution miroir (caméra sous la table)
        return None
    return {"rvec": r, "tvec": t, "erreur_px": err, "orientations": orientations,
            "hauteur_mm": float(centre_cam[2]), "position_mm": centre_cam.tolist()}


def rayons(points_img, cam, K, dist):
    """Points image (N x 2) -> rayons caméra dans le repère table : origine (3,) et directions (N x 3)."""
    pts = cv2.undistortPoints(np.asarray(points_img, np.float64).reshape(-1, 1, 2), K, dist).reshape(-1, 2)
    R, _ = cv2.Rodrigues(cam["rvec"])
    o = (-R.T @ cam["tvec"]).ravel()
    return o, (R.T @ np.column_stack([pts, np.ones(len(pts))]).T).T


def rayons_sur_plan(points_img, cam, K, dist, z_mm):
    """Points image (N x 2) -> points 3D (N x 3, repère table) sur le plan horizontal Z = z_mm."""
    o, d = rayons(points_img, cam, K, dist)
    s = (z_mm - o[2]) / d[:, 2]
    return o + d * s[:, None]


def tag_a_plat(coins_tag, cam, K, dist, hauteur_mm):
    """Tag posé à plat à hauteur_mm : centre (x, y), cap degrés (bord coin 0 -> coin 1), côté moyen (mm) et
    régularité (plus petit côté / plus grand : ~1 pour un tag bien à plat, moins s'il est de biais)."""
    q = rayons_sur_plan(np.asarray(coins_tag).reshape(4, 2), cam, K, dist, hauteur_mm)
    centre = q.mean(axis=0)
    ax = (q[1] - q[0]) + (q[2] - q[3])          # bord haut + bord bas : direction x du tag
    cap = math.degrees(math.atan2(ax[1], ax[0]))
    cotes = np.linalg.norm(q - np.roll(q, 1, axis=0), axis=1)
    return float(centre[0]), float(centre[1]), cap, float(np.mean(cotes)), float(cotes.min() / cotes.max())


def pose_robot(coins_tag_robot, cam, K, dist, hauteur_mm=HAUTEUR_TAG_ROBOT_MM, decalage_mm=DECALAGE_TAG_ROBOT_MM,
               cap_offset_deg=0.0):
    """Pose (x, y, theta degrés) du robot dans le repère table depuis les 4 coins image de son tag.
    cap_offset_deg : angle entre le premier bord du tag (coin 0 -> coin 1) et l'avant du robot."""
    cx, cy, cap, cote, _ = tag_a_plat(coins_tag_robot, cam, K, dist, hauteur_mm)
    theta = cap + cap_offset_deg
    th = math.radians(theta)
    dx, dy = decalage_mm
    x = cx - (dx * math.cos(th) - dy * math.sin(th))
    y = cy - (dx * math.sin(th) + dy * math.cos(th))
    theta = (theta + 180.0) % 360.0 - 180.0
    return x, y, theta, cote


def pile_de_pierres(coins_tag, cam, K, dist, cote_tag_mm, hauteur_pierre_mm=110.0, nb_max=6, regularite_min=0.9):
    """Tag sur le dessus d'une pile de pierres : (x, y, cap degrés, nb) ou None (tag vu de biais : face de côté).
    La hauteur de la pile n'est pas connue : on garde le nombre de pierres nb (dessus à nb x 110 mm) pour
    lequel le tag, ramené sur ce plan, a sa vraie taille ; la position vient alors des rayons sur ce plan.
    Une face de côté, ramenée sur un plan horizontal, donne un rectangle (côtés dans un rapport <= 0,82
    au bord de la table, synthèse de test_pose_table) : rejetée sous regularite_min."""
    meilleur = None
    for nb in range(1, nb_max + 1):
        x, y, cap, cote, reg = tag_a_plat(coins_tag, cam, K, dist, nb * hauteur_pierre_mm)
        ecart = abs(cote / cote_tag_mm - 1.0)
        if meilleur is None or ecart < meilleur[0]:
            meilleur = (ecart, x, y, cap, nb, reg)
    _, x, y, cap, nb, reg = meilleur
    if reg < regularite_min:
        return None
    return x, y, (cap + 180.0) % 360.0 - 180.0, nb
