"""Calibration du tag du robot par le coin de la table (module pur, testé sans robot : test/test_calib_tag.py).

Le marqueur ArUco du robot est fourni par l'orga à chaque match (règlement général §G.6) : numéro tiré au
sort (1-5 bleu, 6-10 jaune), posé sur le support de balise (dessus à 453 mm chez nous) ou sur la balise
adverse (plus haut), à la main (décalage et angle variables). Pour les retrouver :

1. le robot est calé dans le coin de la table côté caméra (x = 0, y = ±1500 selon l'équipe) : sa pose est
   connue par les bordures, sans la caméra ;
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
    """Pose (x, y, theta) du robot calé dans le coin côté caméra (x = 0) de son équipe, face à X+ :
    dos contre la bordure x = 0, flanc contre y = -1500 (JAUNE, flanc droit) ou y = +1500 (BLEUE, gauche).
    arriere_mm / cote_mm : centre des roues -> face arrière / face latérale."""
    signe = -1.0 if equipe == "JAUNE" else 1.0
    return float(arriere_mm), signe * (1500.0 - float(cote_mm)), 0.0


def arrets(coin, longueur_mm=800.0, nb=3, rotations=False):
    """Poses des arrêts de la calibration après le coin : nb arrêts sur la ligne x croissant (theta 0), puis,
    si rotations, deux arrêts tournés sur place au bout : dos au mur latéral (-90° côté BLEUE, mur en
    y = +1500 ; +90° côté JAUNE), puis 180°. Le robot (large, trapèze petit côté à l'arrière) peut tourner
    tant que le mur n'est pas devant lui."""
    x0, y0, _ = coin
    ligne = [(x0 + longueur_mm * (k + 1) / nb, y0, 0.0) for k in range(nb)]
    fin = ligne[-1]
    dos_au_mur = -90.0 if y0 > 0 else 90.0
    return ligne + ([(fin[0], fin[1], dos_au_mur), (fin[0], fin[1], 180.0)] if rotations else [])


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


def ajuster_ligne(coin, mesures, h, virage):
    """Arrêts depuis le coin : mesures = [(distance parcourue mm, rotation odométrie depuis le coin en degrés,
    o, rayons)], la première au coin (0, 0). En ligne (rotation odo ~0), le robot vire régulièrement de
    `virage` (degrés par mm) sans que l'odométrie le voie : position sur l'arc. Les rotations sur place au
    bout gardent la position de fin de ligne et ajoutent la rotation odométrie (précise en rotation pure).
    Renvoie (décalage, angle du tag, résidus) et les poses."""
    en_ligne = [abs(_ang(rot)) < 20.0 for _, rot, _, _ in mesures]
    s_fin = max([m[0] for m, l in zip(mesures, en_ligne) if l] or [0.0])
    fin = pose_sur_arc(coin, s_fin, coin[2] + virage * s_fin)
    poses = [pose_sur_arc(coin, s, coin[2] + virage * s) if l else (fin[0], fin[1], fin[2] + rot)
             for (s, rot, _, _), l in zip(mesures, en_ligne)]
    return ajuster([(p, o, r) for p, (_, _, o, r) in zip(poses, mesures)], h), poses


def resoudre_ligne(coin, mesures, h_min=H_MIN_MM, h_max=H_MAX_MM, virage_max_deg_m=8.0):
    """Comme resoudre, pour la ligne depuis le coin (+ rotations au bout) : hauteur ET virage ajustés sur les
    positions du tag (le cap lu sur un tag de 7 cm est trop bruité, ~1° par image, pour donner le virage).
    La hauteur se lit sur la distance parcourue (vue sur un plan trop haut ou trop bas, elle paraît plus
    courte ou plus longue) et, avec les rotations, sur le cercle décrit par le tag en fin de ligne."""
    if len(mesures) < 3:
        raise ValueError("au moins 3 arrêts sont nécessaires")

    def rms(h, v):
        return math.sqrt(np.mean(np.square(ajuster_ligne(coin, mesures, h, v)[0][2])))

    def meilleur_virage(h, centre=0.0, pas=0.5 / 1000, etendue=virage_max_deg_m / 1000):
        vs = np.arange(centre - etendue, centre + etendue + pas / 2, pas)
        return min(vs, key=lambda v: rms(h, v))

    # Grossier (5 mm x 0,5°/m), puis affiné localement
    h, v = min(((h, meilleur_virage(h)) for h in np.arange(h_min, h_max + 0.5, 5.0)), key=lambda hv: rms(*hv))
    for pas_h, pas_v in ((1.0, 0.1 / 1000), (0.1, 0.01 / 1000)):
        h, v = min(((hh, meilleur_virage(hh, v, pas_v, 6 * pas_v)) for hh in np.arange(h - 6 * pas_h, h + 6.5 * pas_h, pas_h)),
                   key=lambda hv: rms(*hv))
    (dec, cap, residus), _ = ajuster_ligne(coin, mesures, h, v)
    return {"hauteur_mm": round(float(h), 1), "decalage_mm": [round(dec[0], 1), round(dec[1], 1)],
            "cap_offset_deg": round(cap, 2), "rms_mm": round(rms(h, v), 2),
            "residus_mm": [round(r, 1) for r in residus], "virage_deg_par_m": round(float(v) * 1000.0, 2)}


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
