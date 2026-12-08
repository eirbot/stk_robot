"""Vidéos du match par la caméra zénithale : une brute, une avec l'interface (tags, robot, trajectoire).

Démarrée et arrêtée par base_stk (Base/Web/video.go) au début et à la fin du match si la case « Vidéo du
match » de Debug est cochée (config du robot : video_match), via GET /api/record?cmd=start|stop du worker.
Écriture dans un thread : file bornée, images perdues plutôt que ralentir la vision ; cadence fixe (images
répétées ou sautées selon l'heure de capture) pour que la vidéo se lise en temps réel.
Fichiers : Base/Vision/videos/<nom>_brut.mp4 et <nom>_ui.mp4 (non versionnés), et <nom>.json (heure de la
première image, pour caler la vidéo sur la boîte noire du robot dans la page Replay : Base/Web/videos.go).
OpenCV n'écrit que du MPEG-4 part 2 (mp4v), illisible par les navigateurs : à la fin, ffmpeg réencode en
H.264 (en tâche de fond, priorité basse : la vision continue).
"""
import json
import os
import subprocess
import queue
import re
import threading
import time
from collections import deque

import cv2
import numpy as np

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "videos")
LARGEUR = int(os.environ.get("VISION_VIDEO_LARGEUR", "1920"))   # 4K x 2 flux : trop lourd à encoder
FPS = float(os.environ.get("VISION_VIDEO_FPS", "15"))
DUREE_MAX_S = 300.0   # garde-fou si l'arrêt n'arrive jamais (base coupée en plein match)


def nom_valide(nom):
    """Nom de fichier sûr (lettres, chiffres, - _ .), sinon None."""
    return nom if nom and re.fullmatch(r"[\w.-]{1,80}", nom) and not nom.startswith(".") else None


def images_a_ecrire(t, t0, deja_ecrites, fps=FPS):
    """Nombre de fois qu'il faut écrire l'image capturée à t (0 = sautée) pour garder la cadence fixe."""
    return max(0, int((t - t0) * fps + 1e-6) + 1 - deja_ecrites)


class EnregistreurMatch:
    def __init__(self, dossier=DOSSIER, largeur=LARGEUR, fps=FPS, transcoder=True):
        self.dossier, self.largeur, self.fps, self.transcoder = dossier, largeur, fps, transcoder
        self._file = queue.Queue(maxsize=30)
        self._lock = threading.Lock()
        self._actif = False
        self._thread = None
        self.trajectoire = deque(maxlen=5000)   # centres du tag robot (pixels), dessinés sur la vidéo « ui »
        self.infos = {}

    @property
    def actif(self):
        return self._actif

    def demarrer(self, nom):
        nom = nom_valide(nom)
        if nom is None:
            return {"status": "error", "erreur": "nom invalide"}
        with self._lock:
            if self._actif:
                return {"status": "ok", "deja": True, **self.infos}
            os.makedirs(self.dossier, exist_ok=True)
            self.trajectoire.clear()
            self.infos = {"nom": nom, "debut": time.time(), "images": 0, "perdues": 0,
                          "fichiers": [os.path.join(self.dossier, f"{nom}_{k}.mp4") for k in ("brut", "ui")]}
            self._actif = True
            self._file = queue.Queue(maxsize=30)
            self._thread = threading.Thread(target=self._ecrire, args=(self._file, dict(self.infos)),
                                            daemon=True, name="video_match")
            self._thread.start()
        print(f"[VIDEO] Enregistrement du match : {nom}", flush=True)
        return {"status": "ok", **self.infos}

    def arreter(self):
        with self._lock:
            if not self._actif:
                return {"status": "ok", "actif": False}
            self._actif = False
            self._file.put(None)   # fin (bloquant : la fin ne doit pas être perdue)
            thread = self._thread
        thread.join(timeout=20)
        print(f"[VIDEO] Fin : {self.infos.get('images')} images, {self.infos.get('perdues')} perdues", flush=True)
        return {"status": "ok", **self.infos}

    def ajouter(self, brut, ui, t=None):
        """Image de la caméra (brute) et image annotée ; à appeler à chaque image, ne bloque jamais."""
        if not self._actif:
            return
        if time.time() - self.infos["debut"] > DUREE_MAX_S:
            threading.Thread(target=self.arreter, daemon=True).start()
            return
        try:
            self._file.put_nowait((t or time.time(), brut, ui))
        except queue.Full:
            self.infos["perdues"] += 1

    def dessiner_trajectoire(self, img, couleur=(255, 0, 255)):
        if len(self.trajectoire) >= 2:
            pts = np.array(self.trajectoire, np.int32).reshape(-1, 1, 2)
            cv2.polylines(img, [pts], False, couleur, max(2, img.shape[1] // 800), cv2.LINE_AA)

    def etat(self):
        return {"actif": self._actif, **{k: v for k, v in self.infos.items() if k != "debut"}}

    def _ecrire(self, file, infos):
        ecrivains, t0, ecrites = None, None, 0
        while True:
            item = file.get()
            if item is None:
                break
            t, brut, ui = item
            if ecrivains is None:
                h = int(round(brut.shape[0] * self.largeur / brut.shape[1] / 2) * 2)
                taille = (self.largeur, h)
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                ecrivains = [cv2.VideoWriter(f, fourcc, self.fps, taille) for f in infos["fichiers"]]
                t0 = t
            n = images_a_ecrire(t, t0, ecrites, self.fps)
            if n == 0:
                continue
            images = [cv2.resize(im, taille, interpolation=cv2.INTER_AREA) for im in (brut, ui)]
            for _ in range(n):
                for e, im in zip(ecrivains, images):
                    e.write(im)
            ecrites += n
            self.infos["images"] = ecrites
        for e in ecrivains or []:
            e.release()
        if ecrivains:
            ecrire_infos(infos["fichiers"][0], {"debut": t0, "fps": self.fps, "images": ecrites, "web": False})
            if self.transcoder:
                threading.Thread(target=transcoder_web, args=(infos["fichiers"],), daemon=True).start()


def fichier_infos(video):
    """<dossier>/<nom>.json pour <dossier>/<nom>_brut.mp4 ou _ui.mp4."""
    base = video.rsplit("_", 1)[0]
    return base + ".json"


def ecrire_infos(video, infos):
    chemin = fichier_infos(video)
    try:
        with open(chemin) as f:
            infos = {**json.load(f), **infos}
    except (OSError, ValueError):
        pass
    with open(chemin + ".tmp", "w") as f:
        json.dump(infos, f)
    os.replace(chemin + ".tmp", chemin)


def transcoder_web(fichiers):
    """Réencode en H.264 (lisible par les navigateurs), en place ; marque "web" dans <nom>.json."""
    ok = True
    for f in fichiers:
        tmp = f[:-4] + ".web.mp4"
        r = subprocess.run(["nice", "-n", "15", "ffmpeg", "-y", "-v", "error", "-i", f, "-c:v", "libx264",
                            "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                            tmp], capture_output=True, text=True)
        if r.returncode == 0:
            os.replace(tmp, f)
        else:
            ok = False
            print(f"[VIDEO] Réencodage H.264 impossible ({f}) : {r.stderr.strip()[-200:]}", flush=True)
    ecrire_infos(fichiers[0], {"web": ok})
    print(f"[VIDEO] Vidéos lisibles dans le navigateur : {ok}", flush=True)
