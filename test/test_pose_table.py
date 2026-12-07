"""Pose du robot par les tags de table (Base/Vision/pose_table.py) sur des images synthétiques."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Base", "Vision"))
import cv2  # noqa: E402
import pose_table as pt  # noqa: E402

K = np.array([[1585.0, 0, 1940.0], [0, 1592.0, 1023.0], [0, 0, 1]])
DIST = np.array([[-0.014, -0.037, 0.0, 0.0, 0.009]])


def camera(position=(-20.0, 200.0, 1540.0), cible=(1000.0, 0.0, 0.0)):
    """rvec, tvec d'une caméra placée en `position` qui regarde `cible` (repère table, mm)."""
    o, c = np.array(position), np.array(cible)
    z = (c - o) / np.linalg.norm(c - o)
    x = np.cross(z, [0.0, 0.0, 1.0]); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.vstack([x, y, z])          # table -> caméra
    rvec, _ = cv2.Rodrigues(R)
    return rvec, -R @ o


def projeter(pts, rvec, tvec):
    p, _ = cv2.projectPoints(np.asarray(pts, float), rvec, tvec, K, DIST)
    return p.reshape(-1, 2)


def scene(robot=(800.0, 300.0, 30.0), orientations=None, bruit=0.0, seed=0):
    rvec, tvec = camera()
    rng = np.random.default_rng(seed)
    orientations = orientations or {20: 1, 21: 1, 22: 1, 23: 1}
    ids, coins = [], []
    for i, c in pt.TAGS_TABLE.items():
        ids.append(i)
        coins.append(projeter(pt._coins_tag(c, orientations[i]), rvec, tvec) + rng.normal(0, bruit, (4, 2)))
    x, y, th = robot
    t = math.radians(th)
    dx, dy = pt.DECALAGE_TAG_ROBOT_MM
    centre = (x + dx * math.cos(t) - dy * math.sin(t), y + dx * math.sin(t) + dy * math.cos(t))
    h = 35.0
    base = np.array([[-h, h], [h, h], [h, -h], [-h, -h]])
    R = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
    tag = np.column_stack([base @ R.T + centre, np.full(4, pt.HAUTEUR_TAG_ROBOT_MM)])
    ids.append(2)
    coins.append(projeter(tag, rvec, tvec) + rng.normal(0, bruit, (4, 2)))
    return ids, np.array(coins)


class TestPoseTable(unittest.TestCase):
    def test_camera_et_robot_exacts(self):
        ids, coins = scene()
        cam = pt.pose_camera(ids, coins, K, DIST)
        self.assertIsNotNone(cam)
        np.testing.assert_allclose(cam["position_mm"], [-20, 200, 1540], atol=1.0)
        self.assertEqual(cam["orientations"], {20: 1, 21: 1, 22: 1, 23: 1})
        x, y, th, cote = pt.pose_robot(coins[ids.index(2)], cam, K, DIST)
        self.assertAlmostEqual(x, 800, delta=0.5)
        self.assertAlmostEqual(y, 300, delta=0.5)
        self.assertAlmostEqual(th, 30, delta=0.1)
        self.assertAlmostEqual(cote, 70, delta=0.2)

    def test_deplacement_de_1_m_sans_erreur_d_echelle(self):
        poses = []
        for y in (-500.0, 500.0):
            ids, coins = scene(robot=(1000.0, y, 90.0), bruit=0.3, seed=int(y) + 1000)
            cam = pt.pose_camera(ids, coins, K, DIST)
            poses.append(pt.pose_robot(coins[ids.index(2)], cam, K, DIST))
        self.assertAlmostEqual(poses[1][1] - poses[0][1], 1000.0, delta=3.0)

    def test_orientations_des_tags_deduites(self):
        ori = {20: 0, 21: 3, 22: 2, 23: 1}
        ids, coins = scene(orientations=ori)
        cam = pt.pose_camera(ids, coins, K, DIST)
        self.assertEqual(cam["orientations"], ori)

    def test_deux_tags_avec_orientations_connues(self):
        ids, coins = scene()
        garde = [k for k, i in enumerate(ids) if i in (20, 23, 2)]
        cam = pt.pose_camera([ids[k] for k in garde], coins[garde], K, DIST, {20: 1, 23: 1})
        self.assertIsNotNone(cam)
        np.testing.assert_allclose(cam["position_mm"], [-20, 200, 1540], atol=5.0)

    def test_pile_de_pierres(self):
        """Hauteur de la pile déduite de la taille du tag (50 mm), position exacte par les rayons sur ce plan."""
        ids, coins = scene()
        cam = pt.pose_camera(ids, coins, K, DIST)
        for nb, (x, y, cap) in ((1, (1500.0, -1000.0, 20.0)), (3, (700.0, 1100.0, -60.0)), (6, (1000.0, 0.0, 90.0))):
            t = math.radians(cap)
            R = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
            base = np.array([[-25.0, 25.0], [25.0, 25.0], [25.0, -25.0], [-25.0, -25.0]])
            tag = np.column_stack([base @ R.T + (x, y), np.full(4, nb * 110.0)])
            px = projeter(tag, *camera()) + np.random.default_rng(nb).normal(0, 0.3, (4, 2))
            with self.subTest(nb=nb):
                r = pt.pile_de_pierres(px, cam, K, DIST, 50.0)
                self.assertEqual(r[3], nb)
                self.assertAlmostEqual(r[0], x, delta=3)
                self.assertAlmostEqual(r[1], y, delta=3)
                self.assertAlmostEqual(r[2], cap, delta=1)

    def test_pierre_vue_de_cote_ignoree(self):
        ids, coins = scene()
        cam = pt.pose_camera(ids, coins, K, DIST)
        tag = np.array([[1200.0, -25.0, 80.0], [1200.0, 25.0, 80.0], [1200.0, 25.0, 30.0], [1200.0, -25.0, 30.0]])
        self.assertIsNone(pt.pile_de_pierres(projeter(tag, *camera()), cam, K, DIST, 50.0))

    def test_pas_assez_de_tags(self):
        ids, coins = scene()
        self.assertIsNone(pt.pose_camera([20, 2], coins[[0, 4]], K, DIST))


if __name__ == "__main__":
    unittest.main()
