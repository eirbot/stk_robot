#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Adaptateur entre la vision déportée (sous-module Base/Vision/vision_deporte,
calcul de pose par solvePnP sur les ArUco 20-23 de la table + tag 2 du robot)
et la base (serveur Go).

Expose la même interface que l'ancien vision_worker C++ :
  - HTTP MJPEG / API REST sur le port 8082 (/stream, /api/status, ...)
  - ZMQ PUSH tcp://localhost:5555 : {"type":"vision_update","data":{x,y,theta,detected,adversaires,pierres}}
  - ZMQ SUB  tcp://localhost:5556 : ordres de la base (calibrate_vision)

Lancement (fait automatiquement par base_stk) :
  uv run --project vision_deporte --with pyzmq python vision_deporte_worker.py
"""

import json
from collections import deque
import math
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np
import zmq
from scipy.spatial.transform import Rotation

# Le code de vision importe ses modules à plat (from computePosition import ...)
VISION_SRC = Path(__file__).resolve().parent / "vision_deporte" / "src" / "vision_deporte"
sys.path.insert(0, str(VISION_SRC))

from computePosition import computePosition  # noqa: E402
from tools.detectArucos import arucoDirectory, detectArucos  # noqa: E402

# ==============================================================================
# --- CONFIGURATION ---
# ==============================================================================
CAMERA_ID = int(os.environ.get("VISION_CAMERA_ID", "0"))
# Fenêtre MuJoCo (viewer d'Antony) sur l'écran local de la base (visible en VNC)
VIEWER_ON = os.environ.get("VISION_VIEWER", "1") not in ("0", "false", "no", "off")
# Tag du robot : fourni par l'orga à chaque match (numéro tiré au sort, hauteur, décalage et angle variables).
# Réglé par la calibration au coin (Rasp/core/calib_tag.py -> /api/tag_robot), gardé dans tag_robot.json.
TAG_ROBOT_FICHIER = Path(__file__).resolve().parent / "tag_robot.json"
TAG_ID_ROBOT = 2
ROBOT_TAG_IDS = tuple(range(1, 11))   # règlement Eurobot : 1-5 équipe bleue, 6-10 jaune
# Tags des robots autres que le nôtre : adversaires. Même taille que notre tag (arucoRobot).
ADVERSAIRE_TAG_IDS = tuple(i for i in ROBOT_TAG_IDS if i != TAG_ID_ROBOT)
arucoDirectory.update({str(i): arucoDirectory["2"] for i in ROBOT_TAG_IDS if str(i) not in arucoDirectory})
# Pierres 2027 : tag 13 sur les 4 grandes faces ; vue de dessus, seule la face du haut compte.
TAG_ID_PIERRE = 13
TAILLE_TAG_PIERRE_MM = float(os.environ.get("VISION_TAG_PIERRE_MM", "50"))   # à mesurer sur une vraie pierre
PIERRE_AXE_TAG_DEG = float(os.environ.get("VISION_PIERRE_AXE_TAG_DEG", "0"))  # axe long de la pierre / axe x du tag
HAUTEUR_PIERRE_MM = 110.0   # pierres posées à plat : la face du haut d'une pile de n pierres est à ~n x 110 mm
_c = TAILLE_TAG_PIERRE_MM / 2
arucoDirectory[str(TAG_ID_PIERRE)] = np.array([[-_c, _c, 0.0], [_c, _c, 0.0], [_c, -_c, 0.0], [-_c, -_c, 0.0]])
TABLE_TAG_IDS = (20, 21, 22, 23)
# Tags de la table : 100 mm (vinyle officiel posé fin 2026 ; les anciens tags imprimés faisaient 96 mm)
TAILLE_TAG_TABLE_MM = float(os.environ.get("VISION_TAG_TABLE_MM", "100"))
_t = TAILLE_TAG_TABLE_MM / 2
for _id in TABLE_TAG_IDS:
    arucoDirectory[str(_id)] = np.array([[-_t, _t, 0.0], [_t, _t, 0.0], [_t, -_t, 0.0], [-_t, -_t, 0.0]])

# Résolution de la calibration (cameraParams.npz) : les intrinsèques sont
# remises à l'échelle si on bascule sur un autre preset.
CALIB_W, CALIB_H = 3840, 2160

CAMERA_PRESETS = {
    "4K": {"width": 3840, "height": 2160, "fps": 30, "label": "4K @ 30fps"},
    "1080P": {"width": 1920, "height": 1080, "fps": 60, "label": "1080p @ 60fps"},
    "2K": {"width": 2560, "height": 1440, "fps": 30, "label": "2K @ 30fps"},
}


# Repères : définition unique dans Rasp/core/frames.py (même dépôt sur la base)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Rasp"))
from core.frames import camera_to_table  # noqa: E402

import pose_table  # noqa: E402  (Base/Vision : pose par les tags de table, sans taille apparente)
HAUTEUR_TAG_ROBOT_MM = pose_table.HAUTEUR_TAG_ROBOT_MM     # tag du robot (cf. regler_tag_robot)
DECALAGE_TAG_ROBOT_MM = pose_table.DECALAGE_TAG_ROBOT_MM
import video_match  # noqa: E402  (vidéos du match, brute et avec l'interface)

# Méthode de la pose envoyée au robot : "table" (pose_table.py, échelle par la géométrie de la table)
# (essai 1 m du 2026-12-05 : +0,3 %) ou "historique" (computePosition : distances déduites de la taille
# apparente des tags, +7 % sur le même essai). Adversaires et pierres suivent la même méthode.
METHODE_POSE = os.environ.get("VISION_METHODE", "table")
CAP_TAG_ROBOT_DEG = float(os.environ.get("VISION_CAP_TAG_ROBOT_DEG", "0"))   # bord 0->1 du tag / avant du robot
_orientations_table = {}


def regler_tag_robot(tag_id=None, hauteur_mm=None, decalage_mm=None, cap_offset_deg=None, sauver=True):
    """Change le tag du robot (numéro, hauteur, décalage x avant / y gauche, angle) ; renvoie le réglage."""
    global TAG_ID_ROBOT, HAUTEUR_TAG_ROBOT_MM, DECALAGE_TAG_ROBOT_MM, CAP_TAG_ROBOT_DEG, ADVERSAIRE_TAG_IDS
    if tag_id is not None:
        if int(tag_id) not in ROBOT_TAG_IDS:
            raise ValueError(f"tag {tag_id} hors 1-10")
        TAG_ID_ROBOT = int(tag_id)
        ADVERSAIRE_TAG_IDS = tuple(i for i in ROBOT_TAG_IDS if i != TAG_ID_ROBOT)
    if hauteur_mm is not None:
        HAUTEUR_TAG_ROBOT_MM = float(hauteur_mm)
    if decalage_mm is not None:
        DECALAGE_TAG_ROBOT_MM = (float(decalage_mm[0]), float(decalage_mm[1]))
    if cap_offset_deg is not None:
        CAP_TAG_ROBOT_DEG = float(cap_offset_deg)
    reglage = {"id": TAG_ID_ROBOT, "hauteur_mm": HAUTEUR_TAG_ROBOT_MM,
               "decalage_mm": list(DECALAGE_TAG_ROBOT_MM), "cap_offset_deg": CAP_TAG_ROBOT_DEG}
    if sauver:
        TAG_ROBOT_FICHIER.write_text(json.dumps(reglage, indent=1))
    return reglage


try:   # dernier réglage (calibration au coin), sinon les valeurs par défaut ci-dessus
    _r = json.loads(TAG_ROBOT_FICHIER.read_text())
    regler_tag_robot(_r["id"], _r["hauteur_mm"], _r["decalage_mm"], _r["cap_offset_deg"], sauver=False)
    print(f"[VISION] Tag du robot : {_r}", flush=True)
except FileNotFoundError:
    pass
except (ValueError, KeyError, TypeError) as e:
    print(f"[VISION] {TAG_ROBOT_FICHIER.name} illisible ({e}) : réglage par défaut", flush=True)

# Coins des tags des robots (1-10) des dernières images, pour la calibration au coin (/api/tags_bruts)
_tags_bruts = deque(maxlen=60)   # (t, cam, K, dist, {id: coins 4 x 2})


def tags_bruts(n=15, attente_s=5.0):
    """Rayons caméra des 4 coins de chaque tag de robot vu, médiane des coins sur n images prises après
    l'appel (robot immobile) : {"images": k, "tags": {id: {"n": vues, "o": [3], "rayons": [[3] x 4]}}}."""
    t0 = time.time()
    while time.time() - t0 < attente_s:
        images = [b for b in list(_tags_bruts) if b[0] > t0]
        if len(images) >= n:
            break
        time.sleep(0.05)
    images = [b for b in list(_tags_bruts) if b[0] > t0][:n]
    out = {}
    if images:
        _, cam, K, dist, _ = images[-1]
        for i in ROBOT_TAG_IDS:
            vues = [b[4][i] for b in images if i in b[4]]
            if len(vues) >= max(3, len(images) // 2):
                coins = np.median(np.array(vues), axis=0)
                o, d = pose_table.rayons(coins, cam, K, dist)
                out[i] = {"n": len(vues), "o": o.tolist(), "rayons": d.tolist()}
    return {"images": len(images), "tags": out}


# Tag des robots adverses : même support réglementaire que le nôtre, donc même hauteur par défaut
HAUTEUR_TAG_ADVERSAIRE_MM = float(os.environ.get("VISION_HAUTEUR_TAG_ADVERSAIRE_MM", str(pose_table.HAUTEUR_TAG_ROBOT_MM)))


def pose_par_table(image, ids, corners, params):
    """(robot (x, y, theta) ou None, infos de contrôle, scène) par pose_table ; scène = (ids, coins affinés,
    caméra, K, dist) pour les adversaires et les pierres, None si la caméra n'est pas située (< 2 tags de table)."""
    ids = [int(i) for i in ids]
    if sum(i in TABLE_TAG_IDS for i in ids) < 2:
        return None, {}, None
    gris = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    coins = pose_table.affiner_coins(gris, np.asarray(corners).reshape(-1, 4, 2))
    K, dist = params["cameraMatrix"], params["distCoeffs"]
    cam = pose_table.pose_camera(ids, coins, K, dist, _orientations_table or None)
    if cam is None:
        return None, {}, None
    if len(cam["orientations"]) == 4:
        _orientations_table.update(cam["orientations"])
    infos = {"camera_mm": [round(v) for v in cam["position_mm"]], "erreur_px": round(cam["erreur_px"], 2)}
    if cam["erreur_px"] > pose_table.ERREUR_MAX_PX:
        return None, infos, None
    scene = (ids, coins, cam, K, dist)
    if TAG_ID_ROBOT not in ids:
        return None, infos, scene
    x, y, theta, cote = pose_table.pose_robot(coins[ids.index(TAG_ID_ROBOT)], cam, K, dist,
                                              hauteur_mm=HAUTEUR_TAG_ROBOT_MM, decalage_mm=DECALAGE_TAG_ROBOT_MM,
                                              cap_offset_deg=CAP_TAG_ROBOT_DEG)
    infos["cote_tag_robot_mm"] = round(cote, 1)   # contrôle : ~70 (un peu moins : bords détectés à l'intérieur)
    return (x, y, theta), infos, scene


def adversaires_par_table(scene):
    """Robots adverses (tags ADVERSAIRE_TAG_IDS) : centre du tag par les rayons sur son plan, repère table/robot."""
    ids, coins, cam, K, dist = scene
    out = []
    for k, i in enumerate(ids):
        if i in ADVERSAIRE_TAG_IDS:
            x, y, cap, _, _ = pose_table.tag_a_plat(coins[k], cam, K, dist, HAUTEUR_TAG_ADVERSAIRE_MM)
            out.append({"id": i, "x": round(x, 1), "y": round(y, 1), "theta": round((cap + 180) % 360 - 180, 1)})
    return out


def pierres_par_table(scene):
    """Piles de pierres (tag 13 sur le dessus) : [{x, y, z, theta, nb}], theta = axe long de la boîte."""
    ids, coins, cam, K, dist = scene
    out = []
    for k, i in enumerate(ids):
        if i != TAG_ID_PIERRE:
            continue
        r = pose_table.pile_de_pierres(coins[k], cam, K, dist, TAILLE_TAG_PIERRE_MM, HAUTEUR_PIERRE_MM)
        if r is None or any(math.hypot(r[0] - p["x"], r[1] - p["y"]) < 80 for p in out):
            continue
        x, y, cap, nb = r
        out.append({"x": round(x, 1), "y": round(y, 1), "z": nb * HAUTEUR_PIERRE_MM,
                    "theta": round((cap + PIERRE_AXE_TAG_DEG + 180) % 360 - 180, 1), "nb": nb})
    return out


def _vers_table(compute_pos, pos_monde, R_monde_tag):
    """Pose monde (computePosition) -> (x, y, z mm, cap degrés, axe z du tag) dans le repère table/robot."""
    R_wt = compute_pos.R_world_table
    pos_table = R_wt.inv().apply(np.asarray(pos_monde) - compute_pos.posTable)
    R_table_tag = R_wt.inv() * R_monde_tag
    ax = R_table_tag.apply([1.0, 0.0, 0.0])
    cap = math.degrees(math.atan2(ax[1], ax[0]))
    x, y, cap = table_to_base(pos_table, cap)
    return x, y, float(pos_table[2]) * 1000.0, cap, R_table_tag.apply([0.0, 0.0, 1.0])


def adversaires_table(compute_pos):
    """Robots adverses (tags ADVERSAIRE_TAG_IDS) dans le repère table/robot (mm), comme notre robot :
    allPoses est en repère monde, ramené sur la table par posTable / R_world_table."""
    out = []
    for i in ADVERSAIRE_TAG_IDS:
        p = getattr(compute_pos, "allPoses", {}).get(str(i))
        if p is None:
            continue
        x, y, _, cap, _ = _vers_table(compute_pos, p[0], Rotation.from_quat(p[1], scalar_first=True))
        out.append({"id": i, "x": round(float(x), 1), "y": round(float(y), 1), "theta": round(float(cap), 1)})
    return out


def pierres_table(compute_pos, detections, ids):
    """Pierres (tag 13 face vers le haut), une par détection : computePosition ne garde qu'une pose
    par numéro de tag, or toutes les pierres portent le 13. detections[k] (solvePnP) va avec ids[k].
    [{x, y, z, theta, nb}] repère table/robot ; theta = axe long de la boîte ; nb = pierres dans la pile
    (hauteur du tag / 110 mm : seule la face du haut de la pile est vue)."""
    cam = getattr(compute_pos, "allPoses", {}).get("cam")
    if cam is None:
        return []
    R_monde_cam = Rotation.from_quat(cam[1], scalar_first=True)
    out = []
    for k, i in enumerate(ids):
        if int(i) != TAG_ID_PIERRE or k >= len(detections):
            continue
        rvec, tvec = np.array(detections[k][1:]).reshape(2, 3)
        R_monde_tag = R_monde_cam * Rotation.from_rotvec(rvec)
        pos_monde = R_monde_cam.apply(tvec / 1000.0) + np.asarray(cam[0])
        x, y, z, cap, normale = _vers_table(compute_pos, pos_monde, R_monde_tag)
        if abs(normale[2]) < 0.8:            # face de côté vue en biais : position peu fiable
            continue
        if any(math.hypot(x - p["x"], y - p["y"]) < 80 for p in out):
            continue
        nb = int(max(1, min(6, round(z / HAUTEUR_PIERRE_MM)))) if z > 0 else 1
        out.append({"x": round(float(x), 1), "y": round(float(y), 1), "z": round(z, 1),
                    "theta": round(float(cap + PIERRE_AXE_TAG_DEG), 1), "nb": nb})
    return out


def hauteur_camera_mm(compute_pos):
    """Hauteur de la caméra au-dessus du plan des tags de table vus (contrôle d'échelle : 1 550 mm mesurés
    le 2026-10-27), None si la caméra ou aucun tag de table n'est placé."""
    poses = compute_pos.allPoses
    tables = [poses[str(i)][0][2] for i in TABLE_TAG_IDS if str(i) in poses]
    if "cam" not in poses or not tables:
        return None
    return round(float(poses["cam"][0][2] - np.mean(tables)) * 1000.0)


def echelle_tags_table(compute_pos):
    """Contrôle d'échelle : distances entre tags de table vus par la caméra / distances connues
    (tools/utils.py posArucoTable), en mm. {"20-21": [mesurée, connue], ...} ; {} si pas assez de tags."""
    from tools.utils import posArucoTable
    poses = getattr(compute_pos, "allPoses", {}) or {}
    vus = [str(i) for i in TABLE_TAG_IDS if str(i) in poses]
    # mean_robust (tools/utils.py) soustrait EN PLACE R_tag @ position_connue aux positions de allPoses :
    # on la rajoute pour retrouver le centre du tag (le reste = estimation de l'origine de la table par ce tag)
    centres = {k: np.asarray(poses[k][0]) + Rotation.from_quat(poses[k][1], scalar_first=True).as_matrix()
               @ np.asarray(posArucoTable[k]) for k in vus}
    out = {}
    for a_i, a in enumerate(vus):
        for b in vus[a_i + 1:]:
            mes = np.linalg.norm(centres[a] - centres[b]) * 1000.0
            ref = np.linalg.norm(np.asarray(posArucoTable[a]) - np.asarray(posArucoTable[b])) * 1000.0
            out[f"{a}-{b}"] = [round(float(mes), 1), round(float(ref), 1)]
    return out


# Calibration de l'objectif (calibrer_objectif.py, mire ChArUco A4) : images pleine résolution, tournées de 180°
# comme celles que voit detectArucos, dans vision_deporte/datas/calibration_images
CALIB_IMAGES_DIR = VISION_SRC.parents[1] / "datas" / "calibration_images"


PAGE_CALIB = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Calibration objectif</title>
<style>body{font-family:sans-serif;margin:0;background:#111;color:#eee;text-align:center}
img{width:100%;max-height:60vh;object-fit:contain;background:#000}
button{font-size:2em;padding:.6em 1.2em;margin:.5em;border-radius:12px;border:0;background:#ff9300;color:#000}
button:disabled{opacity:.5}#res{font-size:1.3em;min-height:1.5em}.ok{color:#6f6}.ko{color:#f66}
#hist{font-family:monospace;font-size:.9em;opacity:.8}</style></head><body>
<img src="/stream_raw" alt="caméra">
<div><button id="b" onclick="cap()">📷 Photo</button></div>
<div id="res">Mire immobile, puis Photo (ou barre d'espace)</div><div id="hist"></div>
<script>
let bons=0;
async function cap(){const b=document.getElementById('b');b.disabled=true;
 const r=document.getElementById('res');r.textContent='...';
 try{const d=await (await fetch('/api/capture')).json();
  if(d.status!=='ok'){r.className='ko';r.textContent=d.error;return;}
  if(d.exploitable)bons++;
  r.className=d.exploitable?'ok':'ko';
  r.textContent=(d.exploitable?'OK ':'Inutilisable ')+d.coins+' coins / 24 \u2014 '+bons+' bonnes photos';
  document.getElementById('hist').innerHTML=d.fichier+' : '+d.coins+'<br>'+document.getElementById('hist').innerHTML;
 }catch(e){r.className='ko';r.textContent='Erreur : '+e}finally{b.disabled=false}}
document.addEventListener('keydown',e=>{if(e.code==='Space'){e.preventDefault();cap()}});
</script></body></html>"""


def capture_calibration(image):
    """Enregistre une image de calibration ; renvoie le nombre de coins de la mire détectés (>= 8 : exploitable)."""
    from calibrer_objectif import detecter_mire
    corners, _ = detecter_mire(image)
    n = 0 if corners is None else len(corners)
    CALIB_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    nom = CALIB_IMAGES_DIR / time.strftime("calib_%Y%m%d_%H%M%S.png")
    cv2.imwrite(str(nom), image)
    total = len(list(CALIB_IMAGES_DIR.glob("*.png")))
    print(f"[CALIB] {nom.name} : {n} coins de mire ({total} images)", flush=True)
    return {"status": "ok", "fichier": nom.name, "coins": n, "exploitable": n >= 8,
            "taille": [image.shape[1], image.shape[0]], "total_images": total}


def table_to_base(pos_m, theta_deg):
    """Pose computePosition (m, degrés) -> repère table/robot (mm, degrés), cf. core/frames.py."""
    return camera_to_table(pos_m[0], pos_m[1], theta_deg)


# ==============================================================================
# --- BUFFER DE STREAMING + SERVEUR HTTP MJPEG (PORT 8082) ---
# ==============================================================================
class StreamFrameBuffer:
    def __init__(self):
        self.lock = threading.Lock()
        self.raw_jpeg = None
        self.annotated_jpeg = None
        self.show_aruco = True
        self.current_preset = "4K"
        self.preset_label = CAMERA_PRESETS["4K"]["label"]
        self.pending_preset = None
        self.status = {}
        self.capture_event = None   # threading.Event : la boucle enregistre l'image suivante
        self.capture_result = None

    @staticmethod
    def _encode(img):
        h, w = img.shape[:2]
        if w > 1920:
            img = cv2.resize(img, (1920, int(h * 1920 / w)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        return buf.tobytes() if ok else None

    def update(self, raw, annotated, status):
        raw_bytes = self._encode(raw)
        annotated_bytes = self._encode(annotated)
        with self.lock:
            self.raw_jpeg = raw_bytes
            self.annotated_jpeg = annotated_bytes
            self.status = status

    def get_frame(self, force_aruco=None):
        with self.lock:
            use_aruco = self.show_aruco if force_aruco is None else force_aruco
            if use_aruco:
                return self.annotated_jpeg or self.raw_jpeg
            return self.raw_jpeg or self.annotated_jpeg

    def toggle_aruco(self, state=None):
        with self.lock:
            self.show_aruco = (not self.show_aruco) if state is None else bool(state)
            return self.show_aruco

    def request_preset(self, preset=None):
        with self.lock:
            if preset and preset.upper() in CAMERA_PRESETS:
                self.pending_preset = preset.upper()
            elif not preset:
                self.pending_preset = "1080P" if self.current_preset == "4K" else "4K"
            return self.pending_preset or self.current_preset

    def pop_pending_preset(self):
        with self.lock:
            p, self.pending_preset = self.pending_preset, None
            return p

    def set_active_preset(self, key, label):
        with self.lock:
            self.current_preset = key
            self.preset_label = label

    def request_capture(self, timeout=5.0):
        """Calibration de l'objectif : la boucle principale enregistre l'image suivante (voir capture_calibration)."""
        ev = threading.Event()
        with self.lock:
            self.capture_event, self.capture_result = ev, None
        if not ev.wait(timeout):
            return {"status": "error", "error": "pas d'image dans le délai"}
        return self.capture_result

    def pop_capture(self):
        with self.lock:
            ev, self.capture_event = self.capture_event, None
            return ev

    def get_status(self):
        with self.lock:
            data = dict(self.status)
            data["show_aruco"] = self.show_aruco
            data["resolution"] = self.current_preset
            data["resolution_label"] = self.preset_label
            return data


frame_buffer = StreamFrameBuffer()
enregistreur = video_match.EnregistreurMatch()
# Compteurs pour les essais de détection (tools/essai_exposition.py) : images, images où le tag du robot
# est vu, luminosité moyenne (0-255). Remis à zéro par /api/stats?reset=1.
stats_detection = {"images": 0, "robot_vu": 0, "lum_somme": 0.0}
# Exposition de la caméra (/api/camera, tools/essai_exposition.py) : demande appliquée par la boucle
# (seule propriétaire de la capture). exposition_ms 0 = automatique. Unités V4L2 : 100 µs.
_camera_demande = {"reglage": None, "fait": threading.Event(), "etat": {}}
# Exposition fixe courte au démarrage : l'auto expose ~17-33 ms et le tag du robot devient flou dès qu'il
# roule (essai du 2026-12-08, tools/essai_exposition.py : auto 38 % d'images avec le tag en mouvement,
# 2 / 3 / 4 ms avec gain 128 (max) : 100 %). 0 = automatique.
EXPOSITION_MS = float(os.environ.get("VISION_EXPOSITION_MS", "3"))
GAIN_CAMERA = float(os.environ.get("VISION_GAIN", "128"))


def lire_camera(cap):
    return {"auto_exposure": cap.get(cv2.CAP_PROP_AUTO_EXPOSURE),
            "exposition_ms": round(cap.get(cv2.CAP_PROP_EXPOSURE) / 10.0, 2),
            "gain": cap.get(cv2.CAP_PROP_GAIN), "luminosite": cap.get(cv2.CAP_PROP_BRIGHTNESS)}


def appliquer_camera(cap, reglage):
    ms = reglage.get("exposition_ms")
    if ms is not None:
        if ms <= 0:
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 3)    # V4L2 : priorité ouverture = auto
        else:
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)    # manuel
            cap.set(cv2.CAP_PROP_EXPOSURE, max(1, round(ms * 10)))
    if reglage.get("gain") is not None:
        cap.set(cv2.CAP_PROP_GAIN, float(reglage["gain"]))


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class VisionHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")

    def _json(self, obj):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self._cors()
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode())

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path in ("/stream", "/stream_aruco", "/stream_raw"):
            force_aruco = None
            if path == "/stream_aruco":
                force_aruco = True
            elif path == "/stream_raw":
                force_aruco = False
            elif "aruco" in query:
                force_aruco = query["aruco"][0].lower() in ("1", "true", "yes", "on")

            self.send_response(200)
            self.send_header("Age", "0")
            self.send_header("Cache-Control", "no-cache, private, no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self._cors()
            self.end_headers()
            try:
                last = None
                while True:
                    jpeg = frame_buffer.get_frame(force_aruco)
                    if jpeg is None or jpeg is last:
                        time.sleep(0.02)
                        continue
                    last = jpeg
                    self.wfile.write(b"--frame\r\n")
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(jpeg)))
                    self.end_headers()
                    self.wfile.write(jpeg)
                    self.wfile.write(b"\r\n")
            except Exception:
                pass  # Client déconnecté

        elif path == "/api/status":
            self._json(frame_buffer.get_status())

        elif path == "/calib":
            body = PAGE_CALIB.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        elif path == "/api/record":
            # Vidéos du match : appelé par base_stk (Base/Web/video.go) au début et à la fin du match
            cmd = query.get("cmd", [""])[0]
            if cmd == "start":
                self._json(enregistreur.demarrer(query.get("nom", [""])[0]))
            elif cmd == "stop":
                self._json(enregistreur.arreter())
            else:
                self._json(enregistreur.etat())

        elif path == "/api/tags_bruts":
            # Calibration du tag au coin (Rasp/core/calib_tag.py) : rayons des coins des tags 1-10, robot immobile
            self._json(tags_bruts(int(query.get("n", ["15"])[0])))

        elif path == "/api/tag_robot":
            # Sans paramètre : réglage actuel ; sinon id, hauteur, dx, dy, cap (calibration au coin)
            try:
                f = {k: float(query[k][0]) for k in ("id", "hauteur", "dx", "dy", "cap") if k in query}
                dec = (f["dx"], f["dy"]) if "dx" in f and "dy" in f else None
                reglage = regler_tag_robot(int(f["id"]) if "id" in f else None, f.get("hauteur"), dec,
                                           f.get("cap"), sauver=bool(f))
                self._json({"status": "ok", **reglage})
            except ValueError as e:
                self._json({"status": "error", "erreur": str(e)})

        elif path == "/api/camera":
            # ?exposition_ms=4 (0 = auto) &gain=N ; sans paramètre : état actuel
            reglage = {k: float(query[k][0]) for k in ("exposition_ms", "gain") if k in query}
            _camera_demande["fait"].clear()
            _camera_demande["reglage"] = reglage
            ok = _camera_demande["fait"].wait(3.0)
            self._json({"status": "ok" if ok else "error", **_camera_demande["etat"]})

        elif path == "/api/stats":
            n = stats_detection["images"]
            res = {"images": n, "robot_vu": stats_detection["robot_vu"],
                   "luminosite": round(stats_detection["lum_somme"] / n, 1) if n else None}
            if query.get("reset", ["0"])[0] == "1":
                stats_detection.update(images=0, robot_vu=0, lum_somme=0.0)
            self._json(res)

        elif path == "/api/capture":
            self._json(frame_buffer.request_capture())

        elif path == "/api/toggle_aruco":
            state = None
            if "state" in query:
                state = query["state"][0].lower() in ("1", "true", "yes", "on")
            self._json({"status": "ok", "show_aruco": frame_buffer.toggle_aruco(state)})

        elif path in ("/api/toggle_resolution", "/api/toggle_mode", "/api/set_resolution"):
            requested = frame_buffer.request_preset(query.get("mode", [None])[0])
            self._json({
                "status": "ok",
                "requested": requested,
                "current": frame_buffer.current_preset,
                "label": frame_buffer.preset_label,
            })

        else:
            self.send_response(404)
            self._cors()
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self._cors()
        self.end_headers()


# ==============================================================================
# --- ZMQ ---
# ==============================================================================
reset_filter = threading.Event()


def listen_orders():
    sub = zmq.Context.instance().socket(zmq.SUB)
    sub.connect("tcp://localhost:5556")
    sub.setsockopt_string(zmq.SUBSCRIBE, "")
    print("[ZMQ SUB] Connecté au port 5556, en attente d'ordres...", flush=True)
    while True:
        try:
            msg = sub.recv_string()
            if "calibrate_vision" in msg:
                # La pose est absolue (tags de table) : pas d'offset à calculer,
                # on réinitialise seulement le filtre passe-bas de la table.
                print("[ZMQ SUB] 🎯 'calibrate_vision' reçu : réinitialisation du filtre table.", flush=True)
                reset_filter.set()
        except Exception as e:
            print(f"[ZMQ SUB] Erreur réception : {e}", flush=True)
            time.sleep(0.1)


# ==============================================================================
# --- CAMÉRA ---
# ==============================================================================
def scaled_camera_params(base_params, w, h):
    sx, sy = w / CALIB_W, h / CALIB_H
    K = np.array(base_params["cameraMatrix"], dtype=np.float64).copy()
    K[0, 0] *= sx
    K[0, 2] *= sx
    K[1, 1] *= sy
    K[1, 2] *= sy
    return {"cameraMatrix": K, "distCoeffs": np.array(base_params["distCoeffs"])}


def apply_preset(cap, key):
    cfg = CAMERA_PRESETS[key]
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg["width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg["height"])
    cap.set(cv2.CAP_PROP_FPS, cfg["fps"])
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"[CAM] Résolution {key} : {w}x{h} @ {cfg['fps']}fps", flush=True)
    return w, h


def open_camera():
    cap = cv2.VideoCapture(CAMERA_ID, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap = cv2.VideoCapture(CAMERA_ID)
    if not cap.isOpened():
        raise RuntimeError(f"Impossible d'ouvrir la caméra {CAMERA_ID}")
    return cap


# ==============================================================================
# --- ANNOTATIONS ---
# ==============================================================================
def annotate(img, corners, ids, robot, fps, preset_key, table_seen):
    scale = max(1.0, img.shape[1] / 1920.0)
    th = max(2, int(2.5 * scale))
    for c, tag_id in zip(corners, ids):
        pts = c.astype(np.int32).reshape((-1, 1, 2))
        known = str(tag_id) in arucoDirectory
        color = (0, 255, 0) if known else (120, 120, 120)
        cv2.polylines(img, [pts], True, color, th)
        cv2.putText(img, f"#{tag_id}", (int(c[0, 0]), int(c[0, 1] - 10 * scale)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9 * scale, color, th)
        if tag_id == TAG_ID_ROBOT and robot is not None:
            centre = c.mean(axis=0)
            label = f"ROBOT X={robot[0]:.0f} Y={robot[1]:.0f} O={robot[2]:.1f}deg"
            cv2.putText(img, label, (int(centre[0] - 150 * scale), int(centre[1] - 60 * scale)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9 * scale, (0, 255, 255), th)

    lines = [
        (f"VISION DEPORTEE - {fps:.1f} FPS [{preset_key} {img.shape[1]}x{img.shape[0]}]", (0, 210, 255)),
        ("TABLE: OK" if table_seen else "TABLE: ATTENTE TAGS 20-23", (0, 255, 128) if table_seen else (0, 165, 255)),
        (f"ROBOT: X={robot[0]:.0f} Y={robot[1]:.0f} O={robot[2]:.1f}deg" if robot else f"ROBOT: NON DETECTE (Tag #{TAG_ID_ROBOT})",
         (0, 255, 128) if robot else (0, 165, 255)),
    ]
    x0, y0 = int(20 * scale), int(20 * scale)
    cv2.rectangle(img, (x0, y0), (x0 + int(760 * scale), y0 + int(165 * scale)), (12, 16, 20), -1)
    for i, (txt, col) in enumerate(lines):
        cv2.putText(img, txt, (x0 + int(20 * scale), y0 + int((45 + 46 * i) * scale)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8 * scale, col, th)
    return img


# ==============================================================================
# --- BOUCLE PRINCIPALE ---
# ==============================================================================
def die_with_parent():
    """S'arrête si le parent (uv, lancé par base_stk) meurt : libère caméra et port 8082."""
    try:
        import ctypes
        import signal
        PR_SET_PDEATHSIG = 1
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(PR_SET_PDEATHSIG, signal.SIGTERM)
    except Exception:
        pass


def ensure_display():
    """base_stk lancé en ssh : viser l'écran :0 de la session graphique."""
    if os.environ.get("DISPLAY"):
        return
    os.environ["DISPLAY"] = ":0"
    if not os.environ.get("XAUTHORITY"):
        candidates = [p for p in Path("/tmp").glob("xauth_*") if p.is_file() and p.stat().st_uid == os.getuid()]
        candidates += [p for p in [Path.home() / ".Xauthority"] if p.exists()]
        if candidates:
            os.environ["XAUTHORITY"] = str(max(candidates, key=lambda p: p.stat().st_mtime))


def ecran_branche():
    """Un écran est-il branché (DRM) ? Sans écran, GLFW avorte le processus (assertion C dans
    glfwGetVideoMode, impossible à rattraper en Python) : base capot fermé / écran éteint."""
    statuts = list(Path("/sys/class/drm").glob("card*-*/status"))
    if not statuts:
        return True  # pas de DRM lisible (VM, autre OS) : on tente
    return any(p.read_text().strip() == "connected" for p in statuts)


# Tapis de jeu de l'année (celui de la carte 3D) à la place de celui du modèle de vision_deporte (2026)
TAPIS_DE_JEU = Path(__file__).resolve().parents[1] / "Web" / "static" / "img" / "table_2027.jpg"
TEXTURE_TAPIS = "table_vinyle_tex"


def remplacer_tapis(cp, image_path=TAPIS_DE_JEU, nom=TEXTURE_TAPIS):
    """Remplace en mémoire la texture du tapis du viewer MuJoCo (sous-module intact). MuJoCo garde l'image
    telle quelle (lignes de haut en bas, RGB) : même taille exigée (3000 x 2000)."""
    import mujoco
    m = cp.model
    i = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_TEXTURE, nom)
    img = cv2.imread(str(image_path))
    if i < 0 or img is None:
        print(f"[MUJOCO] Tapis non remplacé (texture {nom} ou image {image_path} introuvable)", flush=True)
        return False
    w, h, c, a = int(m.tex_width[i]), int(m.tex_height[i]), int(m.tex_nchannel[i]), int(m.tex_adr[i])
    if img.shape[:2] != (h, w) or c not in (3, 4):
        print(f"[MUJOCO] Tapis non remplacé : image {img.shape[1]}x{img.shape[0]}, texture {w}x{h}", flush=True)
        return False
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    tex = m.tex_data[a:a + w * h * c].reshape(h, w, c)
    tex[..., :3] = rgb
    if c == 4:
        tex[..., 3] = 255
    viewer = getattr(cp, "viewer", None)
    if viewer is not None:
        viewer.update_texture(i)
    print(f"[MUJOCO] Tapis de jeu : {image_path.name}", flush=True)
    return True


def make_compute_position():
    if VIEWER_ON and not ecran_branche():
        print("[MUJOCO] Aucun écran branché : poursuite sans affichage.", flush=True)
    elif VIEWER_ON:
        ensure_display()
        try:
            cp = computePosition(mujocoOn=True)
            print(f"[MUJOCO] Viewer ouvert sur {os.environ.get('DISPLAY')}", flush=True)
            try:
                remplacer_tapis(cp)
            except Exception as e:  # noqa: BLE001  (affichage seul : la vision continue)
                print(f"[MUJOCO] Tapis non remplacé : {e}", flush=True)
            return cp
        except Exception as e:
            print(f"[MUJOCO] Viewer indisponible ({e}), poursuite sans affichage.", flush=True)
    return computePosition(mujocoOn=False)


def main():
    die_with_parent()
    base_params = dict(np.load(VISION_SRC / "tools" / "cameraParams.npz"))

    threading.Thread(target=listen_orders, daemon=True).start()
    server = ThreadedHTTPServer(("0.0.0.0", 8082), VisionHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("[STREAM] Serveur vidéo démarré sur http://0.0.0.0:8082/stream", flush=True)

    push = zmq.Context.instance().socket(zmq.PUSH)
    push.setsockopt(zmq.SNDHWM, 2)
    push.connect("tcp://localhost:5555")

    cap = open_camera()
    preset_key = "4K"
    w, h = apply_preset(cap, preset_key)
    frame_buffer.set_active_preset(preset_key, CAMERA_PRESETS[preset_key]["label"])
    appliquer_camera(cap, {"exposition_ms": EXPOSITION_MS, "gain": GAIN_CAMERA if EXPOSITION_MS > 0 else None})
    print(f"[CAM] Exposition {EXPOSITION_MS:g} ms (0 = auto), gain {GAIN_CAMERA:g} : {lire_camera(cap)}", flush=True)

    detector = detectArucos(scaled_camera_params(base_params, w, h))
    compute_pos = make_compute_position()
    fps = 0.0
    print("[MAIN] Pipeline vision déportée prêt.", flush=True)

    while True:
        t0 = time.time()

        pending = frame_buffer.pop_pending_preset()
        if pending:
            preset_key = pending
            w, h = apply_preset(cap, preset_key)
            frame_buffer.set_active_preset(preset_key, CAMERA_PRESETS[preset_key]["label"])
            detector.cameraParams = scaled_camera_params(base_params, w, h)
            appliquer_camera(cap, {"exposition_ms": EXPOSITION_MS, "gain": GAIN_CAMERA if EXPOSITION_MS > 0 else None})

        if _camera_demande["reglage"] is not None:
            appliquer_camera(cap, _camera_demande["reglage"])
            _camera_demande["reglage"] = None
            _camera_demande["etat"] = lire_camera(cap)
            _camera_demande["fait"].set()

        if reset_filter.is_set():
            reset_filter.clear()
            compute_pos.posTable = np.array([0.0, 0.0, 0.0])
            compute_pos.R_world_table = Rotation.identity()

        ok, frame = cap.read()
        if not ok:
            print("[CAM] Échec de lecture de la frame.", flush=True)
            time.sleep(0.1)
            continue

        detector.changeImage(frame)  # Applique la rotation 180° de la caméra
        ev = frame_buffer.pop_capture()
        if ev is not None:
            try:
                frame_buffer.capture_result = capture_calibration(detector.image)
            except Exception as e:  # noqa: BLE001
                frame_buffer.capture_result = {"status": "error", "error": str(e)}
            ev.set()
        detector.detect()
        raw_ids = [] if detector.detected_ids is None else [int(i) for i in np.ravel(detector.detected_ids)]
        stats_detection["images"] += 1
        stats_detection["robot_vu"] += TAG_ID_ROBOT in raw_ids
        stats_detection["lum_somme"] += float(frame[::16, ::16].mean())
        corners = detector.detected_corners if raw_ids else []

        # detect() ne calcule la pose que des tags connus : on aligne les ids
        # sur detectedArucos, sinon computePosition rejette la frame dès qu'un
        # tag étranger (éléments de jeu...) est visible.
        known_ids = np.array([i for i in raw_ids if str(i) in arucoDirectory], dtype=int)
        table_seen = any(i in TABLE_TAG_IDS for i in known_ids)

        robot = None
        if len(known_ids):
            result = compute_pos.detectToRobotPosition(detector.detectedArucos, known_ids)
            if isinstance(result, tuple):
                robot = table_to_base(result[0], float(result[1]))
        robot_historique = robot
        try:
            robot_table, infos_table, scene_table = pose_par_table(detector.image, raw_ids, corners,
                                                                   detector.cameraParams)
        except Exception as e:  # noqa: BLE001
            robot_table, infos_table, scene_table = None, {"erreur": str(e)}, None
        if scene_table is not None:
            s_ids, s_coins, s_cam, s_K, s_dist = scene_table
            _tags_bruts.append((time.time(), s_cam, s_K, s_dist,
                                {i: np.asarray(s_coins[k]).reshape(4, 2) for k, i in enumerate(s_ids)
                                 if i in ROBOT_TAG_IDS}))
        if METHODE_POSE == "table":
            robot = robot_table

        # Affichage seul : pas de mj_step (contrairement à main.py), sinon la physique
        # fait bouger le robot simulé (freejoint), dont computePosition lit la pose.
        # update_mujoco fait déjà mj_forward. Fermer la fenêtre n'arrête pas la vision.
        if compute_pos.mujocoOn and compute_pos.viewer.is_running():
            compute_pos.viewer.sync()

        if robot is not None:
            if METHODE_POSE == "table":
                adversaires, pierres = adversaires_par_table(scene_table), pierres_par_table(scene_table)
            else:
                adversaires = adversaires_table(compute_pos)
                pierres = pierres_table(compute_pos, detector.detectedArucos, known_ids)
            msg = {"type": "vision_update",
                   "data": {"x": robot[0], "y": robot[1], "theta": robot[2], "detected": True,
                            "adversaires": adversaires, "pierres": pierres}}
            try:
                push.send_json(msg, flags=zmq.NOBLOCK)
            except zmq.Again:
                pass

        dt = time.time() - t0
        if dt > 0:
            fps = 0.9 * fps + 0.1 * (1.0 / dt) if fps else 1.0 / dt

        raw = detector.image
        annotated = annotate(raw.copy(), corners, raw_ids, robot, fps, preset_key, table_seen)
        if enregistreur.actif:
            if TAG_ID_ROBOT in raw_ids:
                centre = np.asarray(corners[raw_ids.index(TAG_ID_ROBOT)]).reshape(4, 2).mean(axis=0)
                enregistreur.trajectoire.append((int(centre[0]), int(centre[1])))
            enregistreur.dessiner_trajectoire(annotated)
            enregistreur.ajouter(raw, annotated)
        frame_buffer.update(raw, annotated, {
            "connected": True,
            "simulated": False,
            "homography_ready": table_seen,
            "robot_detected": robot is not None,
            "robot_tag_id": TAG_ID_ROBOT,
            "robot_x": round(robot[0], 1) if robot else 0.0,
            "robot_y": round(robot[1], 1) if robot else 0.0,
            "robot_theta_deg": round(robot[2], 1) if robot else 0.0,
            "offset_x": 0.0,
            "offset_y": 0.0,
            "fps": round(fps, 1),
            "width": w,
            "height": h,
            "detected_ids": raw_ids,
            "hauteur_camera_mm": hauteur_camera_mm(compute_pos) if robot_historique else None,
            "distances_tags_table_mm": echelle_tags_table(compute_pos) if robot_historique else {},
            "methode": METHODE_POSE,
            "historique": [round(v, 1) for v in robot_historique] if robot_historique else None,
            "table": [round(v, 1) for v in robot_table] if robot_table else None,
            "table_infos": infos_table,
            "video": enregistreur.etat(),
        })


if __name__ == "__main__":
    main()
