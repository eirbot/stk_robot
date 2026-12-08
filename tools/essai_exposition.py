#!/usr/bin/env python3
"""Essai d'exposition de la caméra de la base : combien d'images voient le tag du robot en mouvement ?

Pour chaque réglage (auto, puis temps d'exposition fixe), le robot fait un aller-retour à pleine vitesse
et le worker vision compte les images où le tag du robot est détecté (/api/stats). Affiche aussi le taux
à l'arrêt et la luminosité, et enregistre une image par réglage (pour juger le bruit et la lisibilité).
Le flou de bougé vient du temps d'exposition : à 1 m/s, 33 ms (auto, intérieur) = 33 mm, ~3 cases du tag.

Prérequis : base et robot allumés, programme du robot lancé, hors match, robot posé sur la ligne de l'essai
et localisé (caméra), rien sur son chemin. PIN 2023.
usage : tools/essai_exposition.py [--ms 0,8,4,2,1] [--gain N] [--a 1000,-900] [--b 1000,600] [--garder MS]
    --ms     temps d'exposition à essayer, en ms (0 = automatique)
    --gain   gain fixe pendant les essais manuels (défaut : inchangé ; plus de gain = image plus claire, plus bruitée)
    --garder exposition laissée à la fin (défaut : automatique) ; non persistant au redémarrage du worker
Images : ~/.cache/stk/expo/expo_<ms>.jpg
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import essai_metre as em  # noqa: E402  (post, state, ssh vers la base et le robot)

DEV = "/dev/video" + os.environ.get("VISION_CAMERA_ID", "0")
DOSSIER = os.path.expanduser("~/.cache/stk/expo")


def controles():
    """Réglages v4l2 de la caméra : {nom: ligne}."""
    out = em.ssh("base", f"v4l2-ctl -d {DEV} --list-ctrls-menus")
    return {m.group(1): l.strip() for l in out.splitlines() if (m := re.match(r"\s*(\w+)\s+0x", l))}


def regler(ctrls, ms, gain):
    """ms = 0 : exposition automatique ; sinon fixe (unités v4l2 : 100 µs)."""
    noms = {
        "auto": "auto_exposure" if "auto_exposure" in ctrls else "exposure_auto",
        "temps": "exposure_time_absolute" if "exposure_time_absolute" in ctrls else "exposure_absolute",
    }
    reglages = []
    if "exposure_dynamic_framerate" in ctrls:   # sinon l'auto peut baisser la cadence pour exposer plus
        reglages.append("exposure_dynamic_framerate=0")
    if ms == 0:
        reglages.append(f"{noms['auto']}=3")    # 3 : priorité ouverture = automatique
    else:
        reglages += [f"{noms['auto']}=1", f"{noms['temps']}={max(1, round(ms * 10))}"]
        if gain is not None and "gain" in ctrls:
            reglages.append(f"gain={gain}")
    for r in reglages:   # un par un : une caméra refuse parfois tout le lot pour un seul réglage
        err = subprocess.run(["ssh", "base", f"v4l2-ctl -d {DEV} --set-ctrl={r}"],
                             capture_output=True, text=True, timeout=10).stderr.strip()
        if err:
            print(f"   ! {r} : {err}")


def stats(reset=False):
    out = em.ssh("base", f"curl -s -m 2 'localhost:8082/api/stats?reset={int(reset)}'")
    return json.loads(out)


def image(nom):
    """Une image brute du flux du worker (première image JPEG du flux MJPEG)."""
    data = subprocess.run(["ssh", "base", "curl -s -m 1.5 localhost:8082/stream_raw"],
                          capture_output=True, timeout=10).stdout
    a = data.find(b"\xff\xd8")
    b = data.find(b"\xff\xd9", a)
    if a >= 0 and b > a:
        with open(os.path.join(DOSSIER, nom), "wb") as f:
            f.write(data[a:b + 2])


def trajet(x, y, th):
    """GoTo à pleine vitesse ; renvoie les stats comptées pendant le mouvement seul."""
    stats(reset=True)
    em.post("/api/goto", {"x": x, "y": y, "theta": th, "vitesse": 1.0})
    t0, prev, parti = time.time(), None, False
    while time.time() - t0 < 20:
        t = em.state()["telemetry"]
        cur = (round(t["x"]), round(t["y"]))
        if prev is not None and cur != prev:
            parti = True
        elif parti and cur == prev:
            break   # arrêté : on compte jusqu'ici
        prev = cur
        time.sleep(0.1)
    s = stats()
    time.sleep(1.0)
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ms", default="0,8,4,2,1")
    ap.add_argument("--gain", type=int)
    ap.add_argument("--a", default="1000,-900")
    ap.add_argument("--b", default="1000,600")
    ap.add_argument("--garder", type=float, default=0.0)
    args = ap.parse_args()
    a = [float(v) for v in args.a.split(",")]
    b = [float(v) for v in args.b.split(",")]
    th = 90.0 if b[1] >= a[1] else -90.0
    os.makedirs(DOSSIER, exist_ok=True)

    em.post("/api/login", {"pin": "2023"})
    if em.state().get("match_running"):
        sys.exit("Match en cours : essai refusé")
    ctrls = controles()
    if not ctrls:
        sys.exit(f"Pas de réglages v4l2 sur {DEV} (base éteinte ? caméra ?)")
    for n in ("auto_exposure", "exposure_auto", "exposure_time_absolute", "exposure_absolute", "gain",
              "exposure_dynamic_framerate"):
        if n in ctrls:
            print("  ", ctrls[n])

    print("\nPlacement au point A (lent)")
    em.post("/api/goto", {"x": a[0], "y": a[1], "theta": th, "vitesse": 0.5})
    em.attendre_arret()

    resultats = []
    for ms in [float(v) for v in args.ms.split(",")]:
        regler(ctrls, ms, args.gain)
        time.sleep(2.5)   # l'auto (ou le nouveau réglage) se stabilise
        stats(reset=True)
        time.sleep(2.0)
        arret = stats()
        image(f"expo_{'auto' if ms == 0 else f'{ms:g}ms'}.jpg")
        aller = trajet(b[0], b[1], th)
        retour = trajet(a[0], a[1], th)
        mvt = aller["images"] + retour["images"]
        vus = aller["robot_vu"] + retour["robot_vu"]
        resultats.append((ms, arret, vus, mvt))
        nom = "auto" if ms == 0 else f"{ms:g} ms"
        print(f"{nom:>7} : en mouvement {vus:3d}/{mvt:3d} ({100 * vus / max(1, mvt):3.0f} %), "
              f"à l'arrêt {arret['robot_vu']}/{arret['images']}, luminosité {arret['luminosite']}")

    regler(ctrls, args.garder, args.gain)
    print(f"\nExposition laissée : {'auto' if args.garder == 0 else f'{args.garder:g} ms'}. Images : {DOSSIER}")


if __name__ == "__main__":
    main()
