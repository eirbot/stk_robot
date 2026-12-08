"""Vidéos du match (Base/Vision/video_match.py) : cadence fixe et fichiers lisibles."""
import os
import sys
import tempfile
import time
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Base", "Vision"))
import cv2  # noqa: E402
import video_match as vm  # noqa: E402


class TestVideoMatch(unittest.TestCase):
    def test_cadence_fixe(self):
        # 15 i/s : l'image à t0 s'écrit une fois, une image 0,2 s plus tard rattrape 3 images
        self.assertEqual(vm.images_a_ecrire(10.0, 10.0, 0, 15), 1)
        self.assertEqual(vm.images_a_ecrire(10.2, 10.0, 1, 15), 3)
        self.assertEqual(vm.images_a_ecrire(10.21, 10.0, 4, 15), 0)   # en avance : sautée

    def test_nom(self):
        self.assertEqual(vm.nom_valide("match_2026-12-07_22-10-00"), "match_2026-12-07_22-10-00")
        for mauvais in ("", "../x", "a/b", ".cache", "a b"):
            self.assertIsNone(vm.nom_valide(mauvais))

    def test_deux_videos_ecrites(self):
        with tempfile.TemporaryDirectory() as d:
            e = vm.EnregistreurMatch(dossier=d, largeur=320, fps=10, transcoder=False)
            self.assertEqual(e.demarrer("essai")["status"], "ok")
            t0 = time.time()
            for k in range(10):
                img = np.full((360, 640, 3), k * 20, np.uint8)
                e.ajouter(img, img.copy(), t=t0 + k * 0.1)
            res = e.arreter()
            self.assertFalse(e.actif)
            for f in res["fichiers"]:
                cap = cv2.VideoCapture(f)
                self.assertTrue(cap.isOpened(), f)
                self.assertEqual(int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), 320)
                self.assertEqual(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), 10)
                cap.release()
            import json
            with open(os.path.join(d, "essai.json")) as f:
                infos = json.load(f)
            self.assertAlmostEqual(infos["debut"], t0, places=3)
            self.assertFalse(infos["web"])


if __name__ == "__main__":
    unittest.main()
