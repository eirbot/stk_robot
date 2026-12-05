#!/usr/bin/env python3
"""Calibration de l'objectif de la caméra zénithale (intrinsèques + distorsion) avec la mire ChArUco A4.

Mire : 7 x 5 cases de 38,4 mm, marqueurs 30,8 mm, DICT_6X6_250 (celle de vision_deporte/tools/cameraCalibration.py).
Vue de 1,5 m, ses marqueurs ne font que ~28 px : détection réglée (perspectiveRemovePixelPerCell, correction
d'erreur) sur l'image agrandie x2 (`detecter_mire`, utilisé aussi par /api/capture du worker).

Images : prises par http://<base>:8082/api/capture (pleine résolution, tournées de 180° comme celles que voit
la détection) dans vision_deporte/datas/calibration_images.

    cd Base/Vision && vision_deporte/.venv/bin/python calibrer_objectif.py            # calcule et affiche
    cd Base/Vision && vision_deporte/.venv/bin/python calibrer_objectif.py --ecrire   # + écrit cameraParams.npz
"""
import argparse
import shutil
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ICI = Path(__file__).resolve().parent
IMAGES = ICI / "vision_deporte" / "datas" / "calibration_images"
PARAMS = ICI / "vision_deporte" / "src" / "vision_deporte" / "tools" / "cameraParams.npz"

MIRE = cv2.aruco.CharucoBoard((7, 5), 38.4, 30.8, cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_6X6_250))
AGRANDISSEMENT = 2
_detecteur = None


def _get_detecteur():
    global _detecteur
    if _detecteur is None:
        p = cv2.aruco.DetectorParameters()
        p.minMarkerPerimeterRate = 0.005
        p.errorCorrectionRate = 1.0
        p.perspectiveRemovePixelPerCell = 8
        p.perspectiveRemoveIgnoredMarginPerCell = 0.2
        _detecteur = cv2.aruco.CharucoDetector(MIRE, cv2.aruco.CharucoParameters(), p)
    return _detecteur


def detecter_mire(image):
    """Coins de la mire (N x 1 x 2, pixels de l'image d'origine) et leurs ids, ou (None, None)."""
    gris = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    f = AGRANDISSEMENT
    grand = cv2.resize(gris, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    coins, ids, _, _ = _get_detecteur().detectBoard(grand)
    if coins is None or len(coins) == 0:
        return None, None
    # centre du pixel : x_orig = (x_grand + 0.5) / f - 0.5
    return (coins + 0.5) / f - 0.5, ids


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ecrire", action="store_true", help="écrit cameraParams.npz (ancien sauvegardé à côté)")
    ap.add_argument("--min-coins", type=int, default=8, help="coins minimum pour garder une image")
    args = ap.parse_args()

    objets, points, taille, noms = [], [], None, []
    coins3d = MIRE.getChessboardCorners()
    for f in sorted(IMAGES.glob("*.png")):
        img = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        if taille is None:
            taille = img.shape[::-1]
        elif img.shape[::-1] != taille:
            print(f"  {f.name} : taille {img.shape[::-1]} != {taille}, ignorée")
            continue
        coins, ids = detecter_mire(img)
        n = 0 if coins is None else len(coins)
        print(f"  {f.name} : {n} coins" + ("" if n >= args.min_coins else " (ignorée)"))
        if n >= args.min_coins:
            objets.append(coins3d[ids.ravel()].astype(np.float32))
            points.append(coins.astype(np.float32))
            noms.append(f.name)

    if len(objets) < 10:
        sys.exit(f"{len(objets)} images exploitables : il en faut au moins 10 (30-40 conseillées).")

    rms, K, dist, rvecs, tvecs = cv2.calibrateCamera(objets, points, taille, None, None)
    print(f"\n{len(objets)} images, RMS {rms:.3f} px")
    erreurs = []
    for o, p, r, t, nom in zip(objets, points, rvecs, tvecs, noms):
        proj, _ = cv2.projectPoints(o, r, t, K, dist)
        erreurs.append((float(np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - p.reshape(-1, 2)) ** 2, axis=1)))), nom))
    for e, nom in sorted(erreurs, reverse=True)[:5]:
        print(f"  pire : {nom} {e:.2f} px")
    print(f"fx {K[0, 0]:.1f}  fy {K[1, 1]:.1f}  cx {K[0, 2]:.1f}  cy {K[1, 2]:.1f}")
    print(f"distorsion {np.round(dist.ravel(), 4).tolist()}")
    if PARAMS.exists():
        old = np.load(PARAMS)
        print(f"ancien : fx {old['cameraMatrix'][0, 0]:.1f}  fy {old['cameraMatrix'][1, 1]:.1f}  "
              f"distorsion {np.round(old['distCoeffs'].ravel(), 4).tolist()}")

    if args.ecrire:
        if PARAMS.exists():
            sauvegarde = PARAMS.with_name(time.strftime("cameraParams_%Y%m%d_%H%M%S.npz"))
            shutil.copy2(PARAMS, sauvegarde)
            print(f"ancien sauvegardé : {sauvegarde.name}")
        np.savez(PARAMS, RMS=rms, cameraMatrix=K, distCoeffs=dist)
        print(f"écrit : {PARAMS} (redémarrer base_stk)")


if __name__ == "__main__":
    main()
