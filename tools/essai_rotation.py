#!/usr/bin/env python3
"""Rotation sur place par quarts de tour : angle odométrie contre caméra (entraxe) et dérive du centre.
La caméra (pose_table de la base) sert de référence. Hors match, PIN 2023.
usage : tools/essai_rotation.py x y n_quarts vitesse [sens +1|-1]
    ex. tools/essai_rotation.py 1000 0 20 0.3"""
import math
import statistics as st
import sys
import time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import essai_metre as em  # noqa: E402  (connexion, caméra, odométrie)


def unwrap(prev, a):
    return prev + ((a - prev + 180.0) % 360.0 - 180.0)


def main():
    a = sys.argv[1:]
    x, y, n, v = float(a[0]), float(a[1]), int(a[2]), float(a[3])
    sens = int(a[4]) if len(a) > 4 else 1
    em.post("/api/login", {"pin": "2023"})
    cap = 0.0
    em.goto(x, y, cap, v)
    c, _ = em.camera(); o = em.odo()
    cams, odos = [c], [o]
    cu, ou = [c[2]], [o[2]]
    for k in range(n):
        cap = (cap + sens * 90.0 + 180.0) % 360.0 - 180.0
        em.goto(x, y, cap, v)
        c, _ = em.camera(); o = em.odo()
        cams.append(c); odos.append(o)
        cu.append(unwrap(cu[-1], c[2])); ou.append(unwrap(ou[-1], o[2]))
        print(f"  {k + 1:2d} caméra ({c[0]:7.1f}, {c[1]:7.1f}) {cu[-1]:8.2f}°   odo {ou[-1]:8.2f}°", flush=True)
    rc, ro = cu[-1] - cu[0], ou[-1] - ou[0]
    xs, ys = [c[0] for c in cams], [c[1] for c in cams]
    print(f"vitesse {v}, {n} quarts de tour")
    print(f"rotation caméra {rc:+.2f}°  odo {ro:+.2f}°  odo/caméra {100 * (ro / rc - 1):+.2f} %"
          f"  (entraxe firmware x {ro / rc:.4f})")
    print(f"centre caméra : étendue x {max(xs) - min(xs):.1f} mm, y {max(ys) - min(ys):.1f} mm ; "
          f"départ -> fin {math.hypot(xs[-1] - xs[0], ys[-1] - ys[0]):.1f} mm ; "
          f"écart-type {st.pstdev(xs):.1f} / {st.pstdev(ys):.1f} mm")


main()
