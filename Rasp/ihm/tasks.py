# ihm/tasks.py
import time
import psutil
import os
import numpy as np

import hardware
from core import depart as core_depart, frames, preflight
# On assure d'importer robot_pos
from ihm.shared import state, audio, send_led_cmd, robot_pos, send_sys_info
from utils import get_ip, get_battery_voltage, get_cpu_temp, get_battery_current, get_voltage_float
from utils import system_info

_depart_cache = {}  # chemin de la stratégie -> (mtime, pose de départ côté BLEUE)


def _depart(nom):
    """Pose du premier set_pos de la stratégie (côté BLEUE), relue seulement si le fichier change."""
    chemin = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "strat", "strategies", f"{nom}.py")
    try:
        mtime = os.path.getmtime(chemin)
    except OSError:
        return None
    if _depart_cache.get(chemin, (None,))[0] != mtime:
        try:
            with open(chemin, encoding="utf-8") as f:
                pose = core_depart.pose_depart(f.read())
        except (OSError, ValueError):   # illisible ou pas en UTF-8
            pose = None
        _depart_cache[chemin] = (mtime, pose)
    return _depart_cache[chemin][1]


def checklist(shared, volts, now):
    """Entrées de core/preflight.py lues dans l'état du robot, puis évaluation."""
    esp, act = hardware.esp, hardware.actionneurs
    strat = state.get("strat_id")  # ce que strat/main_strat.py lancera
    depart = _depart(strat) if strat else None
    if depart:
        depart = frames.mirror_for_team(*depart, team=state.get("team", "BLEUE"))
    pose_cam, age_cam = None, None
    if shared.vision_poses:
        t, x, y, th = shared.vision_poses[-1]
        age_cam = now - t
        pose_cam = frames.apply_camera_repere(x, y, th, shared.cfg.get("vision_odom", {}).get("repere", {}))
    try:
        temp = float(str(get_cpu_temp()).replace("°C", ""))
    except ValueError:
        temp = None
    cam_cfg = shared.cfg.get("camera", {})
    return preflight.evaluer({
        "esp_moteurs": bool(esp and esp.connected),
        "esp_moteurs_age_s": now - esp.last_rx_time if esp and getattr(esp, "last_rx_time", None) else None,
        "esp_actionneurs": bool(act and act.ser and act.ser.is_open),
        "lidar_mode": state.get("lidar_mode", "MATCH"),
        "lidar_age_s": now - shared.lidar_points_t if shared.lidar_points_t else None,
        "camera_zen_age_s": age_cam, "pose_camera": pose_cam,
        "tension_v": volts if system_info.SENSOR_AVAILABLE else None,  # sans capteur : 12,4 V simulés
        "strategie": strat, "strategie_existe": not strat or str(strat) in shared.strategies_list,
        "depart": depart,
        "equipe": state.get("team"), "tirette": state.get("tirette"), "test_mode": state.get("test_mode"),
        "match_running": state.get("match_running"),
        "camera_embarquee": cam_cfg.get("enabled", True), "camera_embarquee_ok": hardware.camera_running(),
        "temp_cpu": temp,
    })


def boucle_chrono():
    """Chrono du match (arrêt des moteurs, fin à 100 s : core/match_state.py), seul dans son thread : une
    erreur de la batterie ou de la check-list ne doit jamais empêcher le robot de s'arrêter."""
    import ihm.shared as shared
    derniere = 0.0
    while True:
        try:
            shared.match.tick()
        except Exception as e:
            if time.monotonic() - derniere > 1.0:
                derniere = time.monotonic()
                print(f"[CHRONO] Erreur : {e!r}")
        time.sleep(0.05)


def background_loop():
    """Infos système, batterie et check-list, à 1 Hz (pour ne pas saturer ZMQ / WebSocket)."""
    print("[IHM] Background loop démarrée.")
    while True:
        try:
            infos_systeme()
        except Exception as e:
            print(f"[TASKS] Erreur infos système : {e!r}")
        time.sleep(1.0)


def infos_systeme():
    import ihm.shared as shared
    now = time.time()
    devs = {
        'lidar': os.path.exists('/dev/lidar'),
        'esp_motors': os.path.exists('/dev/esp_motors'),
        'esp_arms': os.path.exists('/dev/esp_action'),
        'camera': hardware.camera_running()
    }
    
    volts = get_voltage_float()

    # --- Détection Batterie Faible (seuils dans core/preflight.py) ---
    if 3.0 <= volts < preflight.TENSION_ERR_V:
         last_alert = state.get("last_bat_alert", 0)
         
         # On renvoie la commande toutes les 2 secondes pour être PRIORITAIRE sur les autres anims
         if not state.get("bat_low", False) or (now - last_alert > 2.0):
             if not state.get("bat_low", False):
                 print(f"[TASKS] BATTERIE FAIBLE ({volts}V) ! Alerte prioritaire.")
                 shared.match.set_battery_low(True)
             
             state["last_bat_alert"] = now
             send_led_cmd("ANIM:BLINK:255,0,0,300") # Clignotement rapide rouge
    
    # Hystérésis pour le rétablissement
    elif volts > preflight.TENSION_WARN_V:
         if state.get("bat_low", False):
             print(f"[TASKS] Batterie rétablie ({volts}V).")
             # Fin d'alerte : MatchState remet la couleur d'équipe
             shared.match.set_battery_low(False)

    ip = get_ip()
    send_sys_info({
        'cpu': f"{psutil.cpu_percent()}%", 
        'temp': get_cpu_temp(),
        'volt': get_battery_voltage(), 
        'volt_float': volts,
        'current': get_battery_current(),
        'ip': ip,
        'rasp_ip': ip,
        'devs': devs,
        'checks': checklist(shared, volts, now),
    })
