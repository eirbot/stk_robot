"""Pannes du LiDAR (Rasp/LiDAR/lidar_thread.py) : le robot doit s'arrêter, jamais garder « voie libre ».
Vrai thread et vrai socket UDP ; seuls ihm.shared et le driver sont simulés."""
import importlib.util
import os
import socket
import struct
import subprocess
import sys
import time
import types
import unittest
from unittest import mock

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "Rasp"))
from core import obstacles  # noqa: E402


def paquet(avant=0.0):
    """Tour LiDAR (72 secteurs) avec un obstacle à `avant` mm devant (0 = rien)."""
    secteurs = [0.0] * 72
    secteurs[0] = secteurs[71] = avant
    return struct.pack("<4sff72f", b"LDR2", 0.0, avant, *secteurs)


class Robot:
    def __init__(self):
        self.etats = []   # (instant, état)

    def set_lidar_state(self, v):
        self.etats.append((time.monotonic(), v))


def charger():
    shared = types.ModuleType("ihm.shared")
    shared.cfg = {"lidar": {}}
    shared.state = {"lidar_mode": "MATCH"}
    shared.lidar_process = None
    shared.lidar_bin = None
    shared.lidar_points, shared.lidar_points_t = [], None
    shared.zmq_client_instance = None
    shared.pose_fiable = lambda: None
    shared.die_with_parent = None
    ihm = types.ModuleType("ihm")
    ihm.shared = shared
    with mock.patch.dict(sys.modules, {"ihm": ihm, "ihm.shared": shared}):
        spec = importlib.util.spec_from_file_location("lidar_thread_test", os.path.join(ROOT, "Rasp", "LiDAR", "lidar_thread.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod, shared


class TestPannesLidar(unittest.TestCase):
    def setUp(self):
        self.mod, self.shared = charger()
        self.robot = Robot()
        vrai = socket.socket

        class Sock(vrai):              # port libre au lieu de 8080 (base ou autre test déjà lancés)
            def bind(self, adresse):
                super().bind(("127.0.0.1", 0))
        with mock.patch.object(self.mod.socket, "socket", Sock):
            self.th = self.mod.LidarCollisionThread(self.robot)
        self.adresse = self.th.sock.getsockname()
        self.tx = vrai(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(self.tx.close)
        self.addCleanup(self.fin)

    def fin(self):
        self.th.running = False
        if self.th.is_alive():
            self.th.join(2)
        self.th.sock.close()
        p = self.shared.lidar_process
        if p is not None and p.poll() is None:
            p.kill()
            p.wait()

    def tours(self, duree, avant=0.0):
        fin = time.monotonic() + duree
        while time.monotonic() < fin:
            self.tx.sendto(paquet(avant), self.adresse)
            time.sleep(0.1)

    def attendre(self, cond, delai):
        fin = time.monotonic() + delai
        while time.monotonic() < fin and not cond():
            time.sleep(0.01)
        return cond()

    def test_voie_libre_puis_obstacle(self):
        self.th.start()
        self.tours(0.5)
        self.assertEqual(self.robot.etats[-1][1], obstacles.CLEAR)
        self.tours(0.2, avant=500.0)
        self.assertEqual(self.robot.etats[-1][1], obstacles.FRONT)

    def test_lidar_muet_arret_rapide(self):
        self.th.start()
        self.tours(0.5)
        t0 = time.monotonic()
        self.assertTrue(self.attendre(lambda: self.robot.etats[-1][1] == obstacles.STOP, 1.0))
        self.assertLess(self.robot.etats[-1][0] - t0, 0.5)     # 1,9 s avant

    def test_erreur_de_traitement_arrete_le_robot(self):
        self.shared.pose_fiable = lambda: (1000.0, 0.0, 0.0)
        self.shared.cfg["lidar"]["marge_table_mm"] = "abc"      # réglage accepté par la config
        self.th.start()
        self.tours(0.4)
        self.assertEqual(self.robot.etats[-1][1], obstacles.STOP)

    def test_driver_mort_relance(self):
        self.mod.RELANCE_S = 0.2
        lances = []

        def popen(cmd, **_):
            lances.append(cmd)
            return subprocess.Popen(["false"] if len(lances) < 3 else ["sleep", "30"])
        self.shared.lidar_bin = "lidar_udp"
        faux = types.SimpleNamespace(Popen=popen, TimeoutExpired=subprocess.TimeoutExpired)
        with mock.patch.object(self.mod, "subprocess", faux):
            self.th.start()
            self.assertTrue(self.attendre(lambda: len(lances) == 3, 4.0), lances)
            self.assertEqual(self.robot.etats[-1][1], obstacles.STOP)
            self.tours(1.6)
        self.assertEqual(len(lances), 3)                         # vivant : plus relancé
        self.assertEqual(self.robot.etats[-1][1], obstacles.CLEAR)

    def test_driver_muet_relance(self):
        self.mod.MUET_RELANCE_S = 0.8
        lances = []

        def popen(cmd, **_):
            lances.append(cmd)
            return subprocess.Popen(["sleep", "30"])
        self.shared.lidar_bin = "lidar_udp"
        faux = types.SimpleNamespace(Popen=popen, TimeoutExpired=subprocess.TimeoutExpired)
        with mock.patch.object(self.mod, "subprocess", faux):
            self.th.start()
            self.assertTrue(self.attendre(lambda: len(lances) >= 2, 4.0))
            self.th.running = False
            self.th.join(2)


if __name__ == "__main__":
    unittest.main()
