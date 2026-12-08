"""Pose de départ d'une stratégie et choix de la pose au lancement du match (Rasp/core/depart.py)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Rasp"))
from core import depart  # noqa: E402

STRAT = '''from strat.actions import RobotActions
METADATA={"name":"Pousse_1M"}
def run(robot: RobotActions):
    print("Start")
    robot.set_pos(1000, 1300, -90)
    robot.goto(1000, -250, -90)
    robot.set_pos(1500, 0, 90.5)
'''


class TestPoseDepart(unittest.TestCase):
    def test_premier_set_pos(self):
        self.assertEqual(depart.pose_depart(STRAT), (1000.0, 1300.0, -90.0))

    def test_signes_et_decimales(self):
        self.assertEqual(depart.pose_depart("def run(r):\n    r.set_pos(-1.5, +2, 0.25)\n"), (-1.5, 2.0, 0.25))

    def test_absente_ou_non_numerique(self):
        self.assertIsNone(depart.pose_depart("def run(r):\n    r.goto(1, 2, 3)\n"))
        self.assertIsNone(depart.pose_depart("def run(r):\n    r.set_pos(X, 2, 3)\n"))
        self.assertIsNone(depart.pose_depart("def run(r):\n    r.set_pos(1, 2\n"))


class TestGarderPoseFusionnee(unittest.TestCase):
    NOM = (1000.0, 1300.0, -90.0)

    def test_robot_place_et_vu(self):
        self.assertTrue(depart.garder_pose_fusionnee(self.NOM, (1004.0, 1297.0, -89.2), 3.0, 0.1))

    def test_angle_autour_de_180(self):
        self.assertTrue(depart.garder_pose_fusionnee((0, 0, 179.0), (0, 0, -179.0), 3.0, 0.1))

    def test_pose_nominale_sinon(self):
        self.assertFalse(depart.garder_pose_fusionnee(self.NOM, (1200.0, 1300.0, -90.0), 3.0, 0.1))  # ailleurs
        self.assertFalse(depart.garder_pose_fusionnee(self.NOM, (1000.0, 1300.0, -60.0), 3.0, 0.1))  # cap
        self.assertFalse(depart.garder_pose_fusionnee(self.NOM, (1004.0, 1297.0, -90.0), 30.0, 0.1))  # incertaine
        self.assertFalse(depart.garder_pose_fusionnee(self.NOM, (1004.0, 1297.0, -90.0), 3.0, 5.0))  # pas vu
        self.assertFalse(depart.garder_pose_fusionnee(self.NOM, (1004.0, 1297.0, -90.0), 3.0, None))
        self.assertFalse(depart.garder_pose_fusionnee(self.NOM, None, 3.0, 0.1))



class TestCorrection(unittest.TestCase):
    def test_rotation_sur_place_si_position_bonne(self):
        self.assertEqual(depart.correction_xy(1000, 1300, (1001.5, 1299.0, -93.0), 5.0), (1001.5, 1299.0))

    def test_goto_complet_sinon(self):
        self.assertEqual(depart.correction_xy(1000, 1300, (1030.0, 1300.0, -90.0), 25.0), (1000, 1300))


if __name__ == "__main__":
    unittest.main()
