"""Calibration du tag du robot par le coin de la table (module pur, testé sans robot : test/test_calib_tag.py).

Le marqueur ArUco du robot est fourni par l'orga à chaque match (règlement général §G.6) : numéro tiré au
sort (1-5 bleu, 6-10 jaune), posé sur le support de balise (dessus à 453 mm chez nous) ou sur la balise
adverse (plus haut), à la main (décalage et angle variables). Pour les retrouver :

1. le robot est calé dans le coin de la table côté caméra (x = 0, y = ±1500 selon l'équipe), dos à la
   bordure y = ±1500, flanc contre x = 0, face vers le centre de la table : sa pose est connue par les
   bordures, sans la caméra ;
2. il sort du coin en ligne droite le long de la bordure (arrêts tous les ~35 cm, odométrie seule, lente),
   puis, si sa forme le permet (tag_coin.rotations : il peut tourner sur place le flanc à `cote_mm` de la
   bordure), s'arrête aussi face à 90°, 180°, -90° au bout de la ligne ;
3. à chaque arrêt, la base donne les rayons caméra des 4 coins du tag (Base/Vision, /api/tags_bruts) ;
4. on cherche la hauteur h du tag pour laquelle tous les arrêts s'expliquent par UN décalage fixe du tag
   dans le repère du robot : vu en biais, un mauvais h déplace le tag ramené sur le plan Z = h
   proportionnellement (parallaxe), différemment selon l'arrêt.
   Simulation (test_calib_tag, 1 mm de bruit par coin, odo 1 mm/m) : erreur de pose sur toute la table
   ~3 mm (95 % < 8 mm) en ligne seule, < 1,5 mm avec les rotations.

Résultat : numéro, hauteur, décalage (x avant, y gauche) et angle du tag, envoyés au worker vision
(/api/tag_robot), qui s'en sert pour la pose du robot (pose_table.pose_robot).
"""
import math

import numpy as np

H_MIN_MM, H_MAX_MM = 380.0, 650.0     # support à 430 ± 5 + marqueur 20 ; + balise adverse jusqu'à 80
IDS_EQUIPE = {"BLEUE": range(1, 6), "JAUNE": range(6, 11)}


def pose_coin(equipe, arriere_mm, cote_mm):
    """Pose (x, y, theta) du robot calé dans le coin côté caméra (x = 0) de son équipe : dos contre la
    bordure y = +1500 (BLEUE, face à -90°) ou y = -1500 (JAUNE, face à +90°), flanc contre x = 0.
    arriere_mm / cote_mm : centre des roues -> face arrière / face latérale (extérieur des roues)."""
    signe = -1.0 if equipe == "JAUNE" else 1.0
    return float(cote_mm), signe * (1500.0 - float(arriere_mm)), -signe * 90.0


def arrets(coin, longueur_mm=800.0, nb=3, rotations=False):
    """Poses des arrêts de la calibration après le coin : nb arrêts en ligne droite devant le robot (le long de
    la bordure x = 0), puis trois quarts de tour au bout si rotations."""
    x0, y0, th0 = coin
    c, s = math.cos(math.radians(th0)), math.sin(math.radians(th0))
    ligne = [(round(x0 + c * longueur_mm * (k + 1) / nb, 3), round(y0 + s * longueur_mm * (k + 1) / nb, 3), th0)
             for k in range(nb)]
    fin = ligne[-1]
    return ligne + ([(fin[0], fin[1], _ang(th0 + a)) for a in (90.0, 180.0, -90.0)] if rotations else [])


def point_sur_plan(o, d, h):
    """Intersection du rayon o + s.d avec le plan Z = h."""
    o, d = np.asarray(o, float), np.asarray(d, float)
    return o + d * ((h - o[2]) / d[2])


def tag_sur_plan(o, rayons, h):
    """Tag ramené sur le plan Z = h : centre (x, y) et cap (degrés, bord coin 0 -> coin 1), comme
    pose_table.tag_a_plat."""
    q = np.array([point_sur_plan(o, d, h) for d in rayons])
    centre = q.mean(axis=0)
    ax = (q[1] - q[0]) + (q[2] - q[3])
    return float(centre[0]), float(centre[1]), math.degrees(math.atan2(ax[1], ax[0]))


def _ang(a):
    return (a + 180.0) % 360.0 - 180.0


def _moyenne_angles(angles):
    r = np.radians(angles)
    return math.degrees(math.atan2(np.sin(r).mean(), np.cos(r).mean()))


def ajuster(mesures, h):
    """Pour une hauteur h : décalage moyen du tag dans le repère robot, angle du tag, résidus (mm).
    mesures : [(pose_robot (x, y, theta°), o, rayons des 4 coins)]."""
    locaux, caps = [], []
    for (x, y, th), o, rayons in mesures:
        cx, cy, cap = tag_sur_plan(o, rayons, h)
        t = math.radians(th)
        ex, ey = cx - x, cy - y
        locaux.append((ex * math.cos(t) + ey * math.sin(t), -ex * math.sin(t) + ey * math.cos(t)))
        caps.append(_ang(th - cap))
    dec = np.mean(locaux, axis=0)
    residus = [float(np.hypot(*(np.array(l) - dec))) for l in locaux]
    return (float(dec[0]), float(dec[1])), _moyenne_angles(caps), residus


def resoudre(mesures, h_min=H_MIN_MM, h_max=H_MAX_MM):
    """Hauteur, décalage, angle du tag qui expliquent le mieux les arrêts (balayage 1 mm puis 0,05 mm).
    Renvoie {hauteur_mm, decalage_mm, cap_offset_deg, rms_mm, residus_mm} ; cap_offset_deg suit la
    convention de pose_table.pose_robot (theta = cap du tag + cap_offset)."""
    if len(mesures) < 3:
        raise ValueError("au moins 3 arrêts sont nécessaires")

    def rms(h):
        return math.sqrt(np.mean(np.square(ajuster(mesures, h)[2])))

    meilleur = min(np.arange(h_min, h_max + 0.5, 1.0), key=rms)
    meilleur = min(np.arange(meilleur - 1.0, meilleur + 1.0, 0.05), key=rms)
    dec, cap, residus = ajuster(mesures, meilleur)
    return {"hauteur_mm": round(float(meilleur), 1), "decalage_mm": [round(dec[0], 1), round(dec[1], 1)],
            "cap_offset_deg": round(cap, 2), "rms_mm": round(rms(meilleur), 2),
            "residus_mm": [round(r, 1) for r in residus]}


def pose_sur_arc(coin, s_mm, theta_deg):
    """Pose après s_mm parcourus depuis le coin en tournant régulièrement jusqu'au cap theta_deg (arc de
    cercle : une roue un peu plus grande que l'autre fait virer le robot sans que l'odométrie le voie)."""
    x0, y0, th0 = coin
    d = math.radians(theta_deg - th0)
    corde = s_mm * (math.sin(d / 2) / (d / 2) if abs(d) > 1e-9 else 1.0)
    a = math.radians(th0) + d / 2
    return x0 + corde * math.cos(a), y0 + corde * math.sin(a), theta_deg


def ajuster_ligne(coin, mesures, h):
    """Ligne droite depuis le coin, caps lus sur le tag (le premier arrêt, au coin, est à coin[2]).
    mesures : [(distance parcourue odométrie mm, o, rayons)], la première au coin (distance 0)."""
    caps = [tag_sur_plan(o, r, h)[2] for _, o, r in mesures]
    poses = [pose_sur_arc(coin, s, coin[2] + _ang(c - caps[0])) for (s, _, _), c in zip(mesures, caps)]
    return ajuster([(p, o, r) for p, (_, o, r) in zip(poses, mesures)], h), poses


def resoudre_ligne(coin, mesures, h_min=H_MIN_MM, h_max=H_MAX_MM):
    """Comme resoudre, pour la ligne droite seule : le cap réel de chaque arrêt vient de la caméra (pas de
    l'odométrie, qui ne voit pas le virage), la position de l'arc parcouru. La hauteur se lit sur la
    distance parcourue : vue sur un plan trop haut ou trop bas, elle paraît plus courte ou plus longue."""
    if len(mesures) < 3:
        raise ValueError("au moins 3 arrêts sont nécessaires")

    def rms(h):
        return math.sqrt(np.mean(np.square(ajuster_ligne(coin, mesures, h)[0][2])))

    meilleur = min(np.arange(h_min, h_max + 0.5, 1.0), key=rms)
    meilleur = min(np.arange(meilleur - 1.0, meilleur + 1.0, 0.05), key=rms)
    (dec, cap, residus), poses = ajuster_ligne(coin, mesures, meilleur)
    virage = poses[-1][2] - coin[2]
    return {"hauteur_mm": round(float(meilleur), 1), "decalage_mm": [round(dec[0], 1), round(dec[1], 1)],
            "cap_offset_deg": round(cap, 2), "rms_mm": round(rms(meilleur), 2),
            "residus_mm": [round(r, 1) for r in residus], "virage_deg": round(virage, 2),
            "virage_deg_par_m": round(virage / (mesures[-1][0] / 1000.0), 2) if mesures[-1][0] else 0.0}


def choisir_tag(tags, equipe, pose, h_mm=453.0, rayon_max_mm=300.0):
    """Numéro du tag du robot : le tag de la plage de l'équipe le plus proche de la pose connue du robot
    (ramené à h_mm), à moins de rayon_max_mm. tags : {id: (o, rayons)}. None si aucun."""
    candidats = []
    for i, (o, rayons) in tags.items():
        if int(i) in IDS_EQUIPE[equipe]:
            cx, cy, _ = tag_sur_plan(o, rayons, h_mm)
            candidats.append((math.hypot(cx - pose[0], cy - pose[1]), int(i)))
    candidats = [c for c in candidats if c[0] <= rayon_max_mm]
    return min(candidats)[1] if candidats else None


def verifier(res, rms_max_mm=4.0, decalage_max_mm=100.0):
    """Message d'erreur si le résultat n'est pas crédible, sinon None."""
    if res["rms_mm"] > rms_max_mm:
        return f"mesures incohérentes (écart {res['rms_mm']:.1f} mm) : robot bougé, mal calé ou tag mal vu ?"
    if not H_MIN_MM + 2 < res["hauteur_mm"] < H_MAX_MM - 2:
        return f"hauteur hors plage ({res['hauteur_mm']:.0f} mm)"
    if math.hypot(*res["decalage_mm"]) > decalage_max_mm:
        return f"tag à {math.hypot(*res['decalage_mm']):.0f} mm du centre : coin ou dimensions du robot faux ?"
    return None
