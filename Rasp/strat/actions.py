"""Actions de haut niveau appelées par les stratégies (et les blocs Blockly) : déplacements avec
symétrie d'équipe, recalage caméra, actions de jeu. Le matériel vient de hardware.py
(None en simulation : chaque action le tolère)."""
import json
import urllib.request
import threading
import math
import os
import time

import hardware
import ihm.shared as shared
from core import calib_tag, depart, frames, temps_match
from core.match_state import ARRET_MOTEURS_S, mouvement_permis

_angle_diff = frames.angle_diff_deg
DEPART_TOLERANCE = (5.0, 0.5)   # mm, degrés : placement au départ (aller_depart)
DEPART_CORRECTIONS = 3


# Durées des GoTo réels (distance, rotation, durée) : modèle de temps appris (core/temps_match.py)
# « 2 » : rotations comptées avec la marche arrière depuis le 2026-12-27, anciennes mesures incompatibles
# (ROBOT_TELEMETRY_DIR : dossier des journaux du simulateur / des tests, pour ne pas mélanger)
DUREES_PATH = os.path.join(os.environ.get("ROBOT_TELEMETRY_DIR") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs"), "durees_goto2.jsonl")
DUREES_MAX = 400
MANUEL_RELANCES_S = 20.0  # GoTo hors match bloqué par un obstacle : abandon après ce délai
ARRET_MARGE_S = 0.15      # recalage fin : images reçues au moins ce délai après la fin d'un GoTo
# Mesures brutes de chaque calibration au coin (pose odométrie, tag vu) : réanalyse hors ligne
CALIB_TAG_DIR = os.path.join(os.path.dirname(DUREES_PATH), "calib_tag")


def _sauver_mesures_tag(coin, tag_id, mesures):
    try:
        os.makedirs(CALIB_TAG_DIR, exist_ok=True)
        nom = os.path.join(CALIB_TAG_DIR, time.strftime("calib_%Y-%m-%d_%H-%M-%S.json"))
        with open(nom, "w") as f:
            json.dump({"coin": list(coin), "tag": tag_id,
                       "mesures": [{"pose": list(p), "o": o, "rayons": r} for p, o, r in mesures]},
                      f, default=lambda v: v.tolist() if hasattr(v, "tolist") else str(v))
    except OSError as e:
        print(f"[TAG] Mesures non enregistrées : {e}")


class RetourFin(Exception):
    """Plus assez de temps : la stratégie s'arrête, le robot rentre (strat/main_strat.py)."""


class RobotActions:
    def __init__(self):
        self.base_pos = None  # première pose set_pos (côté BLEUE), pour GoBase
        self.retour = None    # (x, y, theta) réels, marge_s : retour de fin de match (retour_fin)
        self.en_retour = False
        self.approche_reussie = False
        self.depart_en_attente = False  # vrai au lancement d'un match, jusqu'au premier set_pos (main_strat)
        self._durees = self._charger_durees()
        self.modele_temps = temps_match.ajuster(self._durees)

    @property
    def is_yellow(self):
        return shared.state["team"] == "JAUNE"

    def _check_abort(self, manual=False):
        """Interrompt la stratégie (exception) si le match est arrêté."""
        if not manual and not shared.state["match_running"]:
            raise Exception("Stop")

    def _apply_sym(self, x, y, theta=None):
        """Coordonnées écrites côté BLEUE -> coordonnées réelles de l'équipe courante (core/frames.py)."""
        return frames.mirror_for_team(x, y, theta, team=shared.state["team"])
    
    def set_pos(self, x, y, theta):
        """
        Définit la position du robot (Triche / Recalage).
        Met à jour l'IHM Web ET l'odométrie de l'ESP32.
        """
        # On mémorise la première position comme étant la "Base" pour le retour fin de match
        if self.base_pos is None:
            self.base_pos = (x, y, theta)
            print(f"[ACTION] Base enregistrée : ({x}, {y}, {theta}°)")

        # 1. Calcul de la position réelle (Symétrie équipe)
        real_x, real_y, real_theta = self._apply_sym(x, y, theta)
        
        print(f"[ACTION] SET_POS -> ({real_x}, {real_y}, {real_theta}°)")

        # Départ du match : robot placé par « Aller au départ » et affiné par la caméra -> on garde cette pose
        premier, self.depart_en_attente = self.depart_en_attente, False
        if premier and shared.loc.enabled():
            fus = shared.loc.pose()
            age = time.time() - shared.vision_poses[-1][0] if shared.vision_poses else None
            if depart.garder_pose_fusionnee((real_x, real_y, real_theta), fus, shared.loc.sigma()[0], age):
                print(f"[ACTION] Départ : pose caméra gardée ({fus[0]:.0f}, {fus[1]:.0f}, {fus[2]:.1f}°), "
                      f"écart {math.hypot(fus[0] - real_x, fus[1] - real_y):.0f} mm avec la pose nominale")
                return

        # 2. Envoi à l'ESP32 (Reset Odométrie) + remise à zéro de la fusion caméra
        if hardware.esp:
            hardware.esp.set_pos(real_x, real_y, real_theta)
        else:
            shared.set_known_pose(real_x, real_y, real_theta)
            print("[SIMU] SET_POS virtuel (Pas de com)")


    def goto(self, x, y, theta, manual=False, real=False, retry=True, rattrapage=None, vitesse=1.0, recaler=False):
        """Déplacement en ligne droite (rotation, avance, rotation) : un GoTo de l'ESP.

        recaler : à l'arrivée, attendre une image caméra robot immobile et, si la caméra le voit à plus de
        vision_odom.rattrapage_mm / _deg de la cible, petit GoTo de rattrapage, puis recalage fin au mm
        (_recalage_fin) (case « recaler après » du bloc Blockly ; désactivé par défaut : le robot ne se
        recale que quand la stratégie le demande).
        rattrapage : même chose, pour les appels internes (prioritaire sur recaler s'il est donné).

        retry : relance tant que l'ESP l'annule (obstacle) ; sinon renvoie False au premier refus.
        Hors match (manual), abandon après MANUEL_RELANCES_S de refus (avant : relancé sans fin).
        vitesse : facteur ]0, 1] sur vitesses et accélérations (calibration : lent, sans glissement).
        Pendant un match, vérifie d'abord qu'il reste le temps de rentrer (retour_fin)."""
        if rattrapage is None:
            rattrapage = bool(recaler)
        self._check_abort(manual=manual)
        if not manual:
            self._verifier_temps()

        vision_cfg = shared.cfg.get("vision_odom", {})
        if not manual and vision_cfg.get("auto", False):
            self.recalage_camera(attente_max=vision_cfg.get("attente_auto_s", 0.5))

        if not real:
            real_x, real_y, real_theta = self._apply_sym(x, y, theta)
        else:
            real_x, real_y, real_theta = x, y, theta

        if not hardware.esp:
            print("[SIMU] GOTO virtuel (Pas de com)")
            return True
        shared.evenement("goto", x=round(real_x), y=round(real_y), theta=round(real_theta, 1))
        if not manual:
            self._verifier_temps((real_x, real_y, real_theta))   # ce GoTo, puis le retour
        gene = []   # obstacle vu pendant le trajet : durée pas représentative

        def surveiller():
            if shared.state.get("obstacle_detected"):
                gene.append(True)
                if not manual:
                    self._verifier_temps()   # bloqué : ne pas attendre au-delà de l'heure du retour
        depart, t0 = shared.loc.pose(), time.time()
        success = hardware.esp.goto(real_x, real_y, real_theta, manual=manual, vitesse=vitesse, surveiller=surveiller)
        premier_refus = time.time()
        while not success and retry:
            if manual and shared.state.get("fsm_state") == "STOPPED":
                break
            if manual and time.time() - premier_refus > MANUEL_RELANCES_S:
                print(f"[ACTION] GOTO abandonné : bloqué depuis plus de {MANUEL_RELANCES_S:.0f} s")
                break
            if not manual and not mouvement_permis(shared.state):
                break
            print(f"[ACTION] 🔄 GOTO annulé par l'ESP (Obstacle), recalcul et relance vers ({real_x}, {real_y}, {real_theta}°)")
            self._check_abort(manual=manual)
            time.sleep(0.5)
            if not manual:
                self._verifier_temps()
            gene.clear()
            depart, t0 = shared.loc.pose(), time.time()
            success = hardware.esp.goto(real_x, real_y, real_theta, manual=manual, vitesse=vitesse, surveiller=surveiller)
        if success:
            if vitesse >= 1.0 and not gene:  # le modèle de temps de match apprend les GoTo à pleine vitesse
                self._noter_duree(depart, (real_x, real_y, real_theta), time.time() - t0)
            if rattrapage:
                self._rattrapage(real_x, real_y, real_theta, manual, vitesse)
            if recaler:
                self._recalage_fin(real_x, real_y, real_theta, manual)
        else:
            shared.evenement("goto_annule", x=round(real_x), y=round(real_y))
        return success

    # --- Temps de match ----------------------------------------------------------------------
    def _charger_durees(self):
        try:
            with open(DUREES_PATH, encoding="utf-8") as f:
                return [tuple(json.loads(l)) for l in f.readlines()[-DUREES_MAX:] if l.strip()]
        except (OSError, ValueError):
            return []

    def _noter_duree(self, depart, cible, duree):
        """GoTo réussi : (distance, rotation, durée) pour le modèle de temps (sans les GoTo bloqués)."""
        if depart is None or duree <= 0 or duree > 20:
            return
        d, r = temps_match.rotations_goto(depart, cible)
        if d < 5 and r < 2:
            return
        e = (round(d, 1), round(r, 1), round(duree, 3))
        self._durees.append(e)
        del self._durees[:-DUREES_MAX]
        self.modele_temps = temps_match.ajuster(self._durees)
        try:
            os.makedirs(os.path.dirname(DUREES_PATH), exist_ok=True)
            with open(DUREES_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(e) + "\n")
        except OSError:
            pass

    def temps_restant(self):
        """Secondes avant la fin du match (100 s si pas de match)."""
        return temps_match.temps_restant(shared.state.get("start_time"), time.time())

    def temps_mouvement(self):
        """Secondes avant l'arrêt des moteurs (ARRET_MOTEURS_S avant la fin du match)."""
        return self.temps_restant() - ARRET_MOTEURS_S

    def duree_retour(self, depuis=None):
        """Durée estimée du retour (ligne droite x 1,25 pour les détours), 0 sans retour déclaré.
        depuis : pose (x, y, theta) réelle d'où l'on rentrerait (défaut : pose actuelle)."""
        if self.retour is None:
            return 0.0
        pose = depuis or shared.loc.pose() or (shared.robot_pos["x"], shared.robot_pos["y"], shared.robot_pos["theta"])
        (x, y, theta), _ = self.retour
        d, r = temps_match.rotations_goto(pose, (x, y, theta))
        return temps_match.duree_goto(d * 1.25, r, self.modele_temps)

    def retour_fin(self, x, y, theta, marge_s=3.0):
        """Déclare la pose de fin de match (côté BLEUE) : le robot y rentrera à temps, quoi qu'il arrive."""
        self.retour = (self._apply_sym(x, y, theta), float(marge_s))
        print(f"[ACTION] Retour de fin de match : {self.retour[0]} (marge {marge_s} s)")

    def si_temps(self, secondes):
        """True s'il reste le temps de faire une action de `secondes` s ET de rentrer ensuite."""
        marge = self.retour[1] if self.retour else 0.0
        ok = temps_match.assez_de_temps(self.temps_mouvement(), float(secondes), self.duree_retour(), marge)
        if not ok:
            print(f"[ACTION] Pas le temps ({self.temps_restant():.1f} s restantes) : action de {secondes} s sautée")
            shared.evenement("action_sautee", duree=secondes, restant=round(self.temps_restant(), 1))
        return ok

    def _verifier_temps(self, cible=None):
        """Lève RetourFin s'il faut rentrer maintenant, ou s'il ne resterait plus le temps de rentrer
        après un GoTo vers cible (pose réelle)."""
        if self.retour is None or self.en_retour or not shared.state.get("match_running"):
            return
        reste, marge = self.temps_mouvement(), self.retour[1]
        if temps_match.doit_rentrer(reste, self.duree_retour(), marge):
            raise RetourFin()
        pose = shared.loc.pose()
        if cible is not None and pose is not None:
            aller = temps_match.duree_goto(*temps_match.rotations_goto(pose, cible), self.modele_temps)
            if not temps_match.assez_de_temps(reste, aller, self.duree_retour(cible), marge):
                raise RetourFin()

    def executer_retour(self):
        """Rentre à la pose de retour_fin (GoTo, arrêt LiDAR de l'ESP), sans plus regarder l'heure."""
        if self.retour is None:
            return
        (x, y, theta), _ = self.retour
        self.en_retour = True
        print(f"[ACTION] ⏱ Retour de fin de match vers ({x:.0f}, {y:.0f}) ({self.temps_restant():.1f} s restantes)")
        shared.evenement("retour", x=round(x), y=round(y), restant=round(self.temps_restant(), 1))
        try:
            self.goto(x, y, theta, real=True, rattrapage=True)   # retour à la base : précis
        finally:
            self.en_retour = False

    # --- Caméra embarquée : se placer face à un tag (pierres 2027) ---------------------------
    def aligner_tag(self, ids=(13,), distance_mm=None, essais=3, tolerance_mm=10.0, tolerance_deg=3.0,
                    recul_mm=150.0, manual=False):
        """Se met face au tag le plus proche vu par la caméra embarquée, son point de référence à
        distance_mm de la face (défaut : camera.prise.distance_mm). Mesure à l'arrêt (médiane), petit
        GoTo, puis nouvelle mesure, jusqu'à `essais` fois. Si le décalage latéral est grand, recule
        d'abord (le robot ne se déplace pas de côté) puis revient dans l'axe du tag.
        Renvoie la dernière mesure (PoseTag, repère robot) si aligné, sinon None ; robot.approche_reussie."""
        self.approche_reussie = False
        if distance_mm is None:
            distance_mm = float(shared.cfg.get("camera", {}).get("prise", {}).get("distance_mm", 300.0))
        vision = hardware.vision
        if vision is None:
            print("[VISION] Caméra embarquée absente : alignement impossible")
            return None
        tag = None
        for _ in range(int(essais)):
            self._check_abort(manual=manual)
            tag = vision.mesurer(ids=list(ids), n=5, timeout=1.5)
            if tag is None:
                print(f"[VISION] Tag {list(ids)} non vu")
                shared.evenement("tag_non_vu", ids=list(ids))
                return None
            pose = shared.loc.pose()
            ex, ey, ecap = tag.point_devant(distance_mm)      # cible, repère robot
            ok = (abs(ey) < tolerance_mm and abs(ex) < tolerance_mm and abs(tag.ecart_angle) < tolerance_deg)
            print(f"[VISION] Tag {tag.id} : à {tag.distance:.0f} mm, latéral {tag.y:+.0f} mm, angle {tag.ecart_angle:+.1f}°"
                  f" -> correction ({ex:+.0f}, {ey:+.0f}, {ecap:+.1f}°)")
            shared.evenement("tag", id=tag.id, x=round(tag.x), y=round(tag.y), angle=round(tag.ecart_angle, 1))
            if ok or pose is None:
                break
            tx, ty, tcap = tag.vers_table(*pose)
            fx = tx + distance_mm * math.cos(math.radians(tcap))
            fy = ty + distance_mm * math.sin(math.radians(tcap))
            fcap = frames.normalize_deg(tcap + 180.0)
            if abs(ey) > 3 * tolerance_mm:
                rx = tx + (distance_mm + recul_mm) * math.cos(math.radians(tcap))
                ry = ty + (distance_mm + recul_mm) * math.sin(math.radians(tcap))
                self.goto(rx, ry, fcap, manual=manual, real=True, rattrapage=False)
            self.goto(fx, fy, fcap, manual=manual, real=True, rattrapage=False)
        else:
            tag = vision.mesurer(ids=list(ids), n=5, timeout=1.5)
        if tag is not None:
            ex, ey, _ = tag.point_devant(distance_mm)
            self.approche_reussie = abs(ey) < 2 * tolerance_mm and abs(tag.ecart_angle) < 2 * tolerance_deg
        return tag if self.approche_reussie else None

    def _rattrapage(self, x, y, theta, manual, vitesse=1.0):
        """Fin de GoTo : l'ESP a visé la cible dans SON repère, calculé au départ. Si la caméra
        a corrigé la pose pendant le trajet, le robot n'est pas où on voulait : petit GoTo
        de rattrapage (l'ESP ignore une nouvelle consigne pendant un mouvement)."""
        cfg = shared.cfg.get("vision_odom", {})
        if not shared.loc.enabled():
            return
        tol_mm = cfg.get("rattrapage_mm", 25)
        tol_deg = cfg.get("rattrapage_deg", 3)
        # À l'arrêt, attendre une image caméra prise robot immobile : à pleine vitesse la caméra perd souvent
        # le robot (flou), et la pose à l'arrivée n'est alors que l'odométrie (match du 2026-12-07 : 38 mm)
        t_min = hardware.esp.last_motion_time + cfg.get("latence_s", 0.075)
        fin = time.time() + cfg.get("attente_camera_s", 0.6)
        while time.time() < fin and not any(m[0] >= t_min for m in list(shared.vision_poses)[-3:]):
            time.sleep(0.02)
        for _ in range(int(cfg.get("rattrapages_max", 1))):
            pose = shared.loc.pose()
            if pose is None:
                return
            ecart = math.hypot(x - pose[0], y - pose[1])
            ecart_theta = frames.angle_diff_deg(theta, pose[2])
            if ecart < tol_mm and abs(ecart_theta) < tol_deg:
                return
            self._check_abort(manual=manual)
            print(f"[ACTION] Rattrapage caméra : {ecart:.0f} mm, {ecart_theta:+.1f}° de la cible")
            cx, cy = depart.correction_xy(x, y, pose, tol_mm)
            if not hardware.esp.goto(cx, cy, theta, manual=manual, vitesse=vitesse):
                return

    def _mesure_immobile(self, n, attente_max, apres=0.0):
        """Médiane (x, y) de n images caméra prises robot immobile, None si pas assez à temps.
        apres : n'accepter que les images reçues après cet instant (fin du dernier GoTo + marge) : le dernier
        mouvement vu dans les trames odométriques (10 Hz, seuils 0,5 mm / 0,2°) peut précéder l'arrêt réel."""
        cfg = shared.cfg.get("vision_odom", {})
        fin = time.time() + attente_max
        while True:
            t_min = max(hardware.esp.last_motion_time, apres) + cfg.get("latence_s", 0.075)
            mesures = [m for m in shared.vision_poses if m[0] >= t_min]
            if len(mesures) >= n:
                break
            if time.time() >= fin:
                return None
            time.sleep(0.05)
        mesures = mesures[-n:]
        x = sorted(frames.apply_camera_repere(m[1], m[2], m[3], cfg.get("repere", {}))[0] for m in mesures)
        y = sorted(frames.apply_camera_repere(m[1], m[2], m[3], cfg.get("repere", {}))[1] for m in mesures)
        return x[n // 2], y[n // 2]

    def _recalage_fin(self, x, y, theta, manual):
        """Arrivée au mm près (GoTo « recaler ») : médiane de vision_odom.precision_images images robot
        immobile -> position (le cap reste celui de la fusion, appris en roulant), puis petites manœuvres
        sans grande rotation (core/depart.manoeuvre_fine), jusqu'à precision_mm / precision_deg ou
        precision_essais corrections. Coût : ~1 s de mesure par essai."""
        cfg = shared.cfg.get("vision_odom", {})
        if not shared.loc.enabled():
            return None
        tol_mm = float(cfg.get("precision_mm", 1.0))
        tol_deg = float(cfg.get("precision_deg", 0.3))
        n = int(cfg.get("precision_images", 8))
        essais = int(cfg.get("precision_essais", 3))
        recul = float(cfg.get("precision_recul_mm", 100.0))
        sigma = float(cfg.get("cam_sigma_mm", 2.0)) / math.sqrt(n)
        ecart = None
        apres = time.time() + ARRET_MARGE_S
        for essai in range(essais + 1):
            self._check_abort(manual=manual)
            mes = self._mesure_immobile(n, attente_max=3.0, apres=apres)
            if mes is None:
                print("[ACTION] Recalage fin : pas assez d'images caméra robot immobile")
                return ecart
            shared.loc.recaler_position(mes[0], mes[1], sigma)
            shared.refresh_robot_pos()
            pose = shared.loc.pose()
            ecart = (math.hypot(x - pose[0], y - pose[1]), frames.angle_diff_deg(theta, pose[2]))
            plan = depart.manoeuvre_fine(pose, (x, y, theta), tol_mm, tol_deg, recul_min_mm=recul)
            print(f"[ACTION] Recalage fin {essai}: {ecart[0]:.1f} mm, {ecart[1]:+.2f}° -> {len(plan)} GoTo")
            if not plan or essai == essais:
                break
            for cx, cy, cth in plan:
                if not hardware.esp.goto(cx, cy, cth, manual=manual, vitesse=0.5):
                    return ecart
            apres = time.time() + ARRET_MARGE_S
        shared.evenement("recalage_fin", mm=round(ecart[0], 1), deg=round(ecart[1], 2))
        return ecart

    def set_speed(self, vx, vtheta):
        """Consigne de vitesse pour contrôle joystick."""
        if hardware.esp:
            hardware.esp.set_speed(vx, vtheta)
        else:
            print(f"[SIMU] SET_SPEED ({vx}, {vtheta}) virtuel")

    def stop(self):
        print("[ACTION] STOP")
        if hardware.esp:
            hardware.esp.stop_robot()
        else:
            print("[SIMU] STOP virtuel (Pas de com)")

    def set_lidar_state(self, val):
        """Définit l'état du LiDAR sur l'ESP32 (0: Libre, 1: Stop, 2: Front, 3: Back)"""
        if hardware.esp:
            hardware.esp.set_lidar_state(val)
        else:
            print(f"[SIMU] SET LIDAR STATE {val} virtuel")

    # --- Actions de jeu ----------------------------------------------------------------
    # Actions de 2025 (Kapla, thermomètre) vidées : les noms restent (blocs Blockly,
    # stratégies existantes), le contenu est à redéfinir pour 2027.

    def _a_definir(self, nom):
        self._check_abort()
        print(f"[ACTION] {nom} : action à définir (2027)")

    def approcheKapla(self) -> bool:
        """Approche visuelle d'un élément de jeu. Retourne True si l'alignement a réussi."""
        self._a_definir("approcheKapla")
        return False

    def thermometre(self):
        self._a_definir("thermometre")

    def attendre(self, secondes: float):
        """Attend un nombre de secondes (interruptible par abort)."""
        self._check_abort()
        print(f"[ACTION] Attente de {secondes}s...")
        fin = time.time() + secondes
        while time.time() < fin:
            self._check_abort()
            time.sleep(0.05)

    def recalage_camera(self, attente_max=1.0, manual=False, force=False):
        """
        Recalage franc sur la caméra zénithale, robot immobile (médiane de plusieurs images).
        En plus de la fusion continue (vision_odom.fusion), utile après un choc ou au départ.
        force : la pose caméra devient la pose connue (set_pos), sans garde-fou d'écart
        (pose de départ inconnue, ex. odométrie remise à zéro au redémarrage de l'ESP).
        Retourne True si la pose a été corrigée.
        """
        self._check_abort(manual=manual)
        if not hardware.esp:
            print("[SIMU] Recalage caméra virtuel (Pas de com)")
            return False

        cfg = shared.cfg.get("vision_odom", {})
        latence = cfg.get("latence_s", 0.3)
        nb_mesures = cfg.get("nb_mesures", 5)

        # 1. Uniquement des mesures reçues `latence` après le dernier mouvement :
        #    les images ont alors été prises robot immobile
        fin = time.time() + attente_max
        while True:
            t_min = hardware.esp.last_motion_time + latence
            mesures = [m for m in shared.vision_poses if m[0] >= t_min]
            if len(mesures) >= nb_mesures:
                break
            if time.time() >= fin:
                print(f"[VISION] Recalage annulé : {len(mesures)}/{nb_mesures} mesures caméra robot immobile")
                return False
            self._check_abort(manual=manual)
            time.sleep(0.05)
        mesures = mesures[-nb_mesures:]

        # 2. Médiane, puis on ne garde que les mesures proches : il en faut une majorité
        milieu = len(mesures) // 2
        x_med = sorted(m[1] for m in mesures)[milieu]
        y_med = sorted(m[2] for m in mesures)[milieu]
        dispersion_max = cfg.get("dispersion_max_mm", 30)
        coherentes = [m for m in mesures if math.hypot(m[1] - x_med, m[2] - y_med) <= dispersion_max]
        if len(coherentes) <= len(mesures) // 2:
            print(f"[VISION] Recalage annulé : mesures trop dispersées "
                  f"({len(coherentes)}/{len(mesures)} à moins de {dispersion_max} mm de la médiane)")
            return False
        milieu = len(coherentes) // 2
        x_cam = sorted(m[1] for m in coherentes)[milieu]
        y_cam = sorted(m[2] for m in coherentes)[milieu]
        theta_ref = coherentes[0][3]
        theta_cam = theta_ref + sorted(_angle_diff(m[3], theta_ref) for m in coherentes)[milieu]

        # 3. Repère caméra -> repère odométrie (identité par défaut)
        repere = cfg.get("repere", {})
        x_cam, y_cam, theta_cam = frames.apply_camera_repere(x_cam, y_cam, theta_cam, repere)

        # 4. Application via la fusion (gain forcé, robot immobile) : garde-fou écart_max_mm /
        #    ecart_max_deg ; l'ESP garde son repère, plus de « S » arrondi au degré
        avant = shared.loc.pose()
        if force:
            hardware.esp.set_pos(x_cam, y_cam, theta_cam)
            print(f"[VISION] Recalage forcé : ({x_cam:.0f}, {y_cam:.0f}, {theta_cam:.1f}°)")
            return True
        res = shared.loc.on_camera(time.time(), x_cam, y_cam, theta_cam, gain=cfg.get("gain", 1.0))
        if not res["ok"]:
            print(f"[VISION] Recalage refusé : {res['raison']}")
            return False
        shared.refresh_robot_pos()
        apres = shared.loc.pose()
        print(f"[VISION] Recalage : ({avant[0]:.0f}, {avant[1]:.0f}, {avant[2]:.1f}°) -> "
              f"({apres[0]:.0f}, {apres[1]:.0f}, {apres[2]:.1f}°) "
              f"[écart {res['ecart_mm']:.0f} mm, {res['ecart_deg']:+.1f}°]")
        return True

    _depart_lock = threading.Lock()

    def aller_depart(self, strat_id=None, delai_s=0.0):
        """Un seul « aller au départ » à la fois : deux en parallèle s'annulent l'un l'autre (chaque nouveau G
        annule le GoTo en cours sur l'ESP ; vu le 2026-12-07 : 634 annulations). delai_s : attente avant de
        bouger (bouton du robot : laisser la main s'écarter, sinon le LiDAR la voit et bloque le GoTo)."""
        if not self._depart_lock.acquire(blocking=False):
            shared.send_log("Aller au départ déjà en cours : appui ignoré", "warn")
            return None
        try:
            if delai_s > 0:
                shared.send_log(f"Aller au départ dans {delai_s:.0f} s : écartez-vous du robot", "info")
                time.sleep(delai_s)
            if self._robot_au_coin():
                if self.calibrer_tag_coin() is None:
                    return None
            return self._aller_depart(strat_id)
        finally:
            self._depart_lock.release()

    # --- Calibration du tag au coin (core/calib_tag.py) ------------------------------------------------
    def _vision(self, chemin, timeout=10):
        base = f"http://{shared.cfg.get('server_ip', '192.168.10.2')}:8082"
        return json.loads(urllib.request.urlopen(base + chemin, timeout=timeout).read())

    def _tags_bruts(self, n=15):
        r = self._vision(f"/api/tags_bruts?n={n}")
        return {int(i): (t["o"], t["rayons"]) for i, t in r["tags"].items()}

    def _coin(self):
        cfg = shared.cfg.get("tag_coin", {})
        if cfg.get("arriere_mm") is None or cfg.get("cote_mm") is None:
            return None
        return calib_tag.pose_coin(shared.state["team"], cfg["arriere_mm"], cfg["cote_mm"])

    def _robot_au_coin(self):
        """Un tag de robot de notre équipe est vu au coin de calibration (bouton 4 : calibrer d'abord)."""
        coin = self._coin()
        if coin is None or not hardware.esp:
            return False
        try:
            return calib_tag.choisir_tag(self._tags_bruts(5), shared.state["team"], coin) is not None
        except (OSError, ValueError, KeyError):
            return False

    def calibrer_tag_coin(self):  # noqa: C901
        """Robot calé à la main dans le coin côté caméra de son équipe (dos à x = 0, flanc contre la bordure) :
        trouve le numéro, la hauteur, le décalage et l'angle du tag fourni par l'orga, et les envoie au
        worker vision. Sort du coin en ligne droite (tag_coin.longueur_mm, 3 arrêts), puis tourne sur place
        au bout si tag_coin.rotations (odométrie seule, lente). Renvoie le résultat
        (core/calib_tag.resoudre) ou None."""
        def _log_tag(msg, niveau):
            print(f"[TAG] {msg}")
            shared.send_log(msg, niveau)
        coin = self._coin()
        if coin is None:
            _log_tag("Calibration au coin : régler tag_coin.arriere_mm et tag_coin.cote_mm (config)", "warn")
            return None
        equipe = shared.state["team"]
        cfg = shared.cfg.get("tag_coin", {})
        rotations = bool(cfg.get("rotations"))
        arrets = calib_tag.arrets(coin, float(cfg.get("longueur_mm", 800)), rotations=rotations)
        print(f"[TAG] Calibration au coin ({equipe}) : robot en ({coin[0]:.0f}, {coin[1]:.0f}, 0°)")
        shared.vision_pause = True
        try:
            hardware.esp.set_pos(*coin)
            time.sleep(0.5)
            tags = self._tags_bruts()
            tag_id = calib_tag.choisir_tag(tags, equipe, coin)
            if tag_id is None:
                _log_tag(f"Calibration au coin : aucun tag {equipe} vu au coin", "warn")
                return None
            mesures = [(coin, *tags[tag_id])]
            print(f"[TAG] Tag {tag_id} au coin")
            for cible in arrets:
                if not self.goto(*cible, manual=True, real=True, vitesse=0.3, rattrapage=False, retry=False):
                    _log_tag("Calibration au coin : déplacement interrompu", "warn")
                    return None
                time.sleep(0.8)
                pose = shared.loc.pose()          # odométrie seule (caméra en pause)
                tags = self._tags_bruts()
                if tag_id in tags:
                    mesures.append((pose, *tags[tag_id]))
                    print(f"[TAG] Arrêt ({pose[0]:.0f}, {pose[1]:.0f}, {pose[2]:.1f}°) mesuré")
                else:
                    print(f"[TAG] Arrêt ({pose[0]:.0f}, {pose[1]:.0f}, {pose[2]:.1f}°) : tag {tag_id} pas vu")
            _sauver_mesures_tag(coin, tag_id, mesures)
            # Cap réel lu sur le tag, trajet en arc (l'odométrie ne voit pas le virage), rotations au bout
            res = calib_tag.resoudre_ligne(coin, [(math.hypot(p[0] - coin[0], p[1] - coin[1]),
                                                   _angle_diff(p[2], coin[2]), o, r) for p, o, r in mesures])
            print(f"[TAG] {len(mesures)} arrêts -> {res}")
            erreur = calib_tag.verifier(res)
            if erreur:
                _log_tag(f"Calibration au coin : {erreur}", "warn")
                return None
            dx, dy = res["decalage_mm"]
            self._vision(f"/api/tag_robot?id={tag_id}&hauteur={res['hauteur_mm']}&dx={dx}&dy={dy}"
                         f"&cap={res['cap_offset_deg']}")
            res["id"] = tag_id
            _log_tag(f"Tag {tag_id} : hauteur {res['hauteur_mm']:.0f} mm, décalage ({dx:.0f}, {dy:.0f}) mm, "
                            f"angle {res['cap_offset_deg']:+.1f}° (écart {res['rms_mm']:.1f} mm)", "info")
            return res
        except (OSError, ValueError, KeyError) as e:
            _log_tag(f"Calibration au coin : {e}", "warn")
            return None
        finally:
            shared.vision_pause = False

    def _aller_depart(self, strat_id=None):
        """Bouton « Aller au départ » (hors match) : le robot, posé à la main près de son départ, y va seul.
        Recalage caméra (pose inconnue), GoTo lent vers la pose de départ de la stratégie (premier set_pos,
        symétrie de l'équipe), rattrapage caméra, puis recalage robot immobile. Renvoie l'écart final (mm, °)."""
        nom = strat_id or shared.state.get("strat_id")
        chemin = os.path.join(shared.ROOT_DIR, "strat", "strategies", f"{nom}.py")
        try:
            with open(chemin, encoding="utf-8") as f:
                pose = depart.pose_depart(f.read())
        except OSError:
            pose = None
        if pose is None:
            shared.send_log(f"Aller au départ : pas de set_pos dans la stratégie « {nom} »", "warn")
            return None
        cible = self._apply_sym(*pose)
        print(f"[DEPART] {nom} ({shared.state['team']}) : départ ({cible[0]:.0f}, {cible[1]:.0f}, {cible[2]:.0f}°)")
        if not self.recalage_camera(attente_max=3.0, manual=True, force=True):
            shared.send_log("Aller au départ : robot pas vu par la caméra (immobile, tag visible ?)", "warn")
            return None
        self.goto(*cible, manual=True, real=True, vitesse=0.5, rattrapage=True)
        # Petites corrections : le rattrapage du GoTo ne joue qu'au-delà de vision_odom.rattrapage_mm (25)
        for essai in range(DEPART_CORRECTIONS + 1):
            time.sleep(1.0)
            self.recalage_camera(attente_max=3.0, manual=True)
            p = shared.loc.pose()
            ecart = (math.hypot(p[0] - cible[0], p[1] - cible[1]), _angle_diff(p[2], cible[2]))
            print(f"[DEPART] Écart {ecart[0]:.1f} mm, {ecart[1]:+.2f}° (caméra)")
            if (ecart[0] <= DEPART_TOLERANCE[0] and abs(ecart[1]) <= DEPART_TOLERANCE[1]) or essai == DEPART_CORRECTIONS:
                break
            cx, cy = depart.correction_xy(cible[0], cible[1], p, DEPART_TOLERANCE[0])
            self.goto(cx, cy, cible[2], manual=True, real=True, vitesse=0.3, rattrapage=False)
        msg = f"Au départ : écart {ecart[0]:.0f} mm, {ecart[1]:+.1f}° (caméra)"
        print(f"[DEPART] {msg}")
        shared.send_log(msg, "info" if ecart[0] <= 10 and abs(ecart[1]) <= 1.5 else "warn")
        return ecart

    def prendreKapla(self):
        self._a_definir("prendreKapla")

    def poseKapla(self):
        self._a_definir("poseKapla")

    def pousse_kapla(self):
        self._a_definir("pousse_kapla")

    def GoBase(self):
        print("⚡ RETOUR BASE")
        if self.base_pos:
            bx, by, bt = self.base_pos
            # On revient aux coordonnées de départ avec un angle inversé (180°)
            target_theta = (bt + 0)
            # Normalisation entre -180 et 180 (optionnel mais propre)
            while target_theta > 180: target_theta -= 360
            while target_theta <= -180: target_theta += 360
            
            self.goto(bx + 650, by + 100, target_theta)
            self.goto(bx, by + 100, target_theta)
        else:
            # Fallback historique si set_pos n'a pas été appelé
            self.goto(250, 0, 180)
        time.sleep(1)

    def wait_until_and_return(self, target_second):
        self._check_abort()
        print(f"[ACTION] Attente de la seconde {target_second} pour retour base...")
        while shared.state["match_running"]:
            elapsed = time.time() - shared.state["start_time"]
            if elapsed >= target_second:
                break
            time.sleep(0.5)
        self.GoBase()

    def play_animation(self, anim_name):
        self._check_abort()
        print(f"[ACTION] Playing Animation: {anim_name}")
        shared.send_led_cmd(f"PLAY:{anim_name}")

    def play_sound(self, sound_name):
        self._check_abort()
        print(f"[ACTION] Playing Sound: {sound_name}")
        shared.audio.play(sound_name)


    def cmd_actionneurs(self, command_string=None, act1=None, act2=None, act3=None, act4=None):
        """
        Interface Blockly vers le module Actionneur dédié.
        """
        self._check_abort()
        if hardware.actionneurs:
            if command_string is not None:
                hardware.actionneurs.send_raw(command_string)
            else:
                hardware.actionneurs.send_cmd(act1, act2, act3, act4)
        else:
            print("[SIMU] Pas d'interface Actionneur connectée (Mode sans matériel).")