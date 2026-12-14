#!/usr/bin/env python3
"""Série de GoTo « recaler » (arrivée au mm) : écart final mesuré à la caméra (médiane de 15 images) et lignes
« Recalage fin » du robot. Hors match, PIN 2023.
usage : tools/essai_precision.py vitesse x,y,theta [x,y,theta ...]
    ex. tools/essai_precision.py 1.0 1000,300,-90 1000,1300,-90"""
import math
import subprocess
import sys
import time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import essai_metre as em
em.post("/api/login", {"pin": "2023"})
for p in sys.argv[2:]:
    x, y, th = map(float, p.split(","))
    t0 = time.time()
    tail = subprocess.Popen(["ssh", "robot", "timeout 60 tail -n0 -f ~/launcher_debug.log | grep -a --line-buffered 'Recalage fin'"],
                            stdout=subprocess.PIPE, text=True)
    time.sleep(0.5)
    em.post("/api/goto", {"x": x, "y": y, "theta": th, "vitesse": float(sys.argv[1]), "recaler": True})
    lignes = []
    for l in tail.stdout:
        lignes.append(l.strip().split("] ", 1)[1])
        if "-> 0 GoTo" in l or "fin 3:" in l:
            break
    tail.kill(); dur = time.time() - t0
    time.sleep(1.0)
    c, n = em.camera()
    dth = (c[2] - th + 180) % 360 - 180
    print(f"-> ({x:.0f},{y:.0f},{th:.0f}) {dur:4.1f} s | caméra : écart {math.hypot(c[0]-x, c[1]-y):4.1f} mm ({c[0]-x:+.1f}, {c[1]-y:+.1f}), cap {dth:+.2f}° | " + " ; ".join(lignes), flush=True)
