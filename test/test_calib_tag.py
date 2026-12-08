"""Calibration du tag du robot par le coin (Rasp/core/calib_tag.py), sur une caméra synthétique."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Rasp"))
from core import calib_tag as ct  # noqa: E402

CAMERA = np.array([-250.0, 0.0, 1750.0])   # dispositif déporté : bord x = 0, ~1,7 m au-dessus de la table
COTE = 70.0


def rayons_tag(pose, h, decalage, cap_offset, bruit_mm=0.0, rng=None):
    """Rayons caméra -> 4 coins du tag d'un robot à `pose` (tag à h, décalé, tourné de -cap_offset)."""
    x, y, th = pose
    t = math.radians(th)
    cx = x + decalage[0] * math.cos(t) - decalage[1] * math.sin(t)
    cy = y + decalage[0] * math.sin(t) + decalage[1] * math.cos(t)
    a = math.radians(th - cap_offset)          # direction du bord coin 0 -> coin 1
    ux, uy = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    coins = [(-ux + uy), (ux + uy), (ux - uy), (-ux - uy)]
    rayons = []
    for c in coins:
        p = np.array([cx, cy]) + c * COTE / 2
        if rng is not None:
            p = p + rng.normal(0, bruit_mm, 2)
        rayons.append(np.array([p[0], p[1], h]) - CAMERA)
    return CAMERA, rayons


def arrets(coin, rotations=True):
    return [coin] + ct.arrets(coin, rotations=rotations)


class TestCalibTag(unittest.TestCase):
    def test_pose_coin(self):
        self.assertEqual(ct.pose_coin("JAUNE", 160, 150), (160.0, -1350.0, 0.0))
        self.assertEqual(ct.pose_coin("BLEUE", 160, 150), (160.0, 1350.0, 0.0))

    def test_retrouve_hauteur_decalage_angle(self):
        for equipe, h, dec, cap in (("JAUNE", 453.0, (12.0, -7.0), 8.0), ("BLEUE", 533.0, (-20.0, 15.0), -91.0)):
            coin = ct.pose_coin(equipe, 160, 150)
            mesures = [(p, *rayons_tag(p, h, dec, cap)) for p in arrets(coin)]
            res = ct.resoudre(mesures)
            self.assertAlmostEqual(res["hauteur_mm"], h, delta=0.2)
            self.assertAlmostEqual(res["decalage_mm"][0], dec[0], delta=0.3)
            self.assertAlmostEqual(res["decalage_mm"][1], dec[1], delta=0.3)
            self.assertAlmostEqual(res["cap_offset_deg"], cap, delta=0.05)
            self.assertIsNone(ct.verifier(res))

    def test_ligne_seule(self):
        # Robot qui ne peut pas tourner le long de la bordure : arrêts en ligne droite seulement
        coin = ct.pose_coin("JAUNE", 160, 150)
        mesures = [(p, *rayons_tag(p, 470.0, (8.0, -4.0), 12.0)) for p in arrets(coin, rotations=False)]
        res = ct.resoudre(mesures)
        self.assertAlmostEqual(res["hauteur_mm"], 470.0, delta=0.2)
        self.assertAlmostEqual(res["cap_offset_deg"], 12.0, delta=0.05)
        self.assertEqual(len(ct.arrets(coin)), 3)

    def test_ligne_qui_vire(self):
        # Une roue plus grande : le robot vire de 2,5° sur 1 m sans que l'odométrie le voie (essai du 2026-12-08)
        coin = ct.pose_coin("BLEUE", 100, 191.5)
        dist = [0.0, 267.0, 533.0, 800.0]
        vrais = [ct.pose_sur_arc(coin, s, -2.5 * s / 1000.0) for s in dist]
        mesures = [(s, 0.0, *rayons_tag(v, 460.0, (6.0, -3.0), 4.0)) for s, v in zip(dist, vrais)]
        res = ct.resoudre_ligne(coin, mesures)
        self.assertAlmostEqual(res["hauteur_mm"], 460.0, delta=0.5)
        self.assertAlmostEqual(res["decalage_mm"][0], 6.0, delta=0.5)
        self.assertAlmostEqual(res["decalage_mm"][1], -3.0, delta=0.5)
        self.assertAlmostEqual(res["virage_deg_par_m"], -2.5, delta=0.05)
        self.assertIsNone(ct.verifier(res))
        # Le modèle « tout droit » se tromperait de ~14 mm sur le dernier arrêt
        self.assertGreater(abs(vrais[-1][1] - coin[1]), 10.0)

    def test_ligne_qui_vire_puis_rotations(self):
        # Ligne qui vire, puis dos au mur (-90° en BLEUE) et demi-tour sur place au bout
        coin = ct.pose_coin("BLEUE", 100, 191.5)
        dist = [0.0, 267.0, 533.0, 800.0]
        ligne = [ct.pose_sur_arc(coin, s, 2.7 * s / 1000.0) for s in dist]
        fin = ligne[-1]
        vrais = ligne + [(fin[0], fin[1], fin[2] - 90.0), (fin[0], fin[1], 180.0 + fin[2])]
        odo = [(s, 0.0) for s in dist] + [(800.0, -90.0), (800.0, 180.0)]
        mesures = [(s, rot, *rayons_tag(v, 443.0, (10.0, 3.0), 0.5)) for (s, rot), v in zip(odo, vrais)]
        res = ct.resoudre_ligne(coin, mesures)
        self.assertAlmostEqual(res["hauteur_mm"], 443.0, delta=0.3)
        self.assertAlmostEqual(res["decalage_mm"][1], 3.0, delta=0.3)
        self.assertAlmostEqual(res["virage_deg_par_m"], 2.7, delta=0.05)
        self.assertEqual([a[2] for a in ct.arrets(coin, rotations=True)][-2:], [-90.0, 180.0])

    def test_bruit_de_mesure(self):
        # 1 mm de bruit par coin (médiane de 15 images) : hauteur à quelques mm, décalage au mm
        rng = np.random.default_rng(1)
        coin = ct.pose_coin("JAUNE", 160, 150)
        mesures = [(p, *rayons_tag(p, 453.0, (5.0, 0.0), 0.0, 1.0, rng)) for p in arrets(coin)]
        res = ct.resoudre(mesures)
        self.assertAlmostEqual(res["hauteur_mm"], 453.0, delta=5.0)
        self.assertLess(math.hypot(res["decalage_mm"][0] - 5.0, res["decalage_mm"][1]), 2.0)
        self.assertIsNone(ct.verifier(res))

    def test_robot_mal_cale_detecte(self):
        # Robot 30 mm à côté de la pose supposée au coin : le coin ne s'explique plus, rms élevé
        coin = ct.pose_coin("JAUNE", 160, 150)
        vrai = [(coin[0] + 30.0, coin[1], 0.0)] + arrets(coin)[1:]
        mesures = [(p, *rayons_tag(v, 453.0, (0.0, 0.0), 0.0)) for p, v in zip(arrets(coin), vrai)]
        self.assertIsNotNone(ct.verifier(ct.resoudre(mesures)))

    def test_choisir_tag(self):
        coin = ct.pose_coin("JAUNE", 160, 150)
        tags = {7: rayons_tag(coin, 453.0, (0, 0), 0), 3: rayons_tag(coin, 453.0, (0, 0), 0),
                9: rayons_tag((1000.0, 0.0, 0.0), 453.0, (0, 0), 0)}
        self.assertEqual(ct.choisir_tag(tags, "JAUNE", coin), 7)      # 3 : autre équipe, 9 : trop loin
        self.assertIsNone(ct.choisir_tag({9: tags[9]}, "JAUNE", coin))

    def test_trop_peu_de_mesures(self):
        with self.assertRaises(ValueError):
            ct.resoudre([])


if __name__ == "__main__":
    unittest.main()
