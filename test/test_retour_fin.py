"""Retour de fin de match (retour_fin, si_temps, executer_retour) dans le robot simulé (tools/robot_sim.py).
Un sous-processus : les faux modules du simulateur ne doivent pas polluer les autres tests."""
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

SCRIPT = r'''
import json, os, sys, time
sys.path.insert(0, os.path.join(ROOT, "tools"))
import robot_sim
robot_sim.FakeESPMotors.speed_mm_s = 0
os.environ["ROBOT_CONFIG"] = robot_sim.prepare_config("127.0.0.1")
os.environ.setdefault("ROBOT_TELEMETRY_DIR", os.path.dirname(os.environ["ROBOT_CONFIG"]))
robot_sim.install_fakes()
sys.path.insert(0, robot_sim.RASP); os.chdir(robot_sim.RASP)
import hardware, ihm.shared as shared, strat.actions as actions
actions.DUREES_PATH = os.path.join(os.environ["ROBOT_TELEMETRY_DIR"], "durees.jsonl")
hardware.start(shared.cfg)
shared.match.ready(tirette_inserted=False); shared.match.apply_config({"team": TEAM}); shared.match.start()
r = actions.RobotActions()
out = {}
r.set_pos(1000, -1200, 90)
out["goto"] = r.goto(1000, 1200, 90)
out["gotos"] = [c[1:] for c in hardware.esp.calls if c[0] == "goto"]
out["pose"] = [shared.robot_pos[k] for k in ("x", "y", "theta")]
r.retour_fin(300, -1200, 0, marge_s=3)
shared.state["start_time"] = time.time() - 95
try:
    r.goto(1500, 500, 0)
    out["retour_fin"] = False
except actions.RetourFin:
    out["retour_fin"] = True
out["si_temps"] = r.si_temps(3)
r.executer_retour()
out["pose_retour"] = [shared.robot_pos[k] for k in ("x", "y", "theta")]
print(json.dumps(out))
'''


def run(team):
    code = f"ROOT = {ROOT!r}\nTEAM = {team!r}\n" + SCRIPT
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    lignes = [l for l in p.stdout.splitlines() if l.startswith("{")]
    if not lignes:
        raise AssertionError(p.stdout[-2000:] + p.stderr[-2000:])
    return json.loads(lignes[-1])


# Vraie boucle de stratégie (strat_loop) et vraies tâches de fond, avec une panne par scénario
SCRIPT_PANNES = r'''
import json, os, sys, threading, time, types
sys.path.insert(0, os.path.join(ROOT, "tools"))
import robot_sim
robot_sim.FakeESPMotors.speed_mm_s = 0
os.environ["ROBOT_CONFIG"] = robot_sim.prepare_config("127.0.0.1")
os.environ["ROBOT_TELEMETRY_DIR"] = os.path.dirname(os.environ["ROBOT_CONFIG"])
robot_sim.install_fakes()
sys.path.insert(0, robot_sim.RASP); os.chdir(robot_sim.RASP)
import hardware, ihm.shared as shared, strat.actions as actions, strat.main_strat as main_strat, main_robot
from ihm import tasks
hardware.start(shared.cfg)
esp = hardware.esp
shared.match.effects = main_robot.RobotEffects()
main_robot.telemetry = types.SimpleNamespace(start=lambda: None, stop=lambda: None)
RETOUR = (300, -1200, 0)
libre = esp.goto

def goto_bloque(x, y, theta, manual=False, vitesse=1.0, surveiller=None):
    """Adversaire immobile devant toute cible autre que le retour : l'ESP reste en pause, puis « A »."""
    if (x, y) == RETOUR[:2]:
        return libre(x, y, theta)
    shared.state["obstacle_detected"] = True
    try:
        for _ in range(25):
            time.sleep(0.02)
            surveiller()
        return False
    finally:
        shared.state["obstacle_detected"] = False

def strat(robot):
    robot.set_pos(1000, -1200, 90)
    robot.retour_fin(*RETOUR, marge_s=3)
    if CAS == "exception":
        raise KeyError("faute dans la stratégie")
    if CAS == "bloque":
        esp.goto = goto_bloque
        shared.state["start_time"] = time.time() - 85.0
        robot.goto(1000, 1200, 90)
    if CAS == "trop_long":
        shared.state["start_time"] = time.time() - 88.0
        robot.goto(1000, 1200, 90)
    if CAS == "chrono":
        shared.state["start_time"] = time.time() - 97.8
        while True:
            robot._check_abort()
            time.sleep(0.02)

main_strat._load_strategy = lambda nom: types.SimpleNamespace(run=strat)
if CAS == "chrono":
    def panne(*a): raise ValueError("check-list en erreur")
    tasks.checklist = panne
    threading.Thread(target=tasks.background_loop, daemon=True).start()
threading.Thread(target=tasks.boucle_chrono, daemon=True).start()
threading.Thread(target=main_strat.strat_loop, args=(actions.RobotActions(),), daemon=True).start()
shared.match.ready(tirette_inserted=False)
shared.match.start()
t0 = time.time()
arrets = lambda: sum(c[0] == "stop_robot" for c in esp.calls)
rentre = lambda: ("goto",) + RETOUR in esp.calls
while time.time() - t0 < 15 and not (shared.match.phase == "FINISHED" if CAS == "chrono" else rentre()):
    time.sleep(0.02)
time.sleep(0.1)
print(json.dumps({"rentre": rentre(), "phase": shared.match.phase, "arrets": arrets(),
                  "temps": round(time.time() - shared.state["start_time"], 1),
                  "gotos": [c[1:] for c in esp.calls if c[0] == "goto"]}))
'''


def run_panne(cas):
    code = f"ROOT = {ROOT!r}\nCAS = {cas!r}\n" + SCRIPT_PANNES
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    lignes = [l for l in p.stdout.splitlines() if l.startswith("{")]
    if not lignes:
        raise AssertionError(p.stdout[-2000:] + p.stderr[-2000:])
    return json.loads(lignes[-1])


class TestPannesEnMatch(unittest.TestCase):
    def test_strategie_en_erreur_le_robot_rentre(self):
        r = run_panne("exception")
        self.assertTrue(r["rentre"], r)

    def test_adversaire_qui_bloque_le_robot_rentre_a_temps(self):
        r = run_panne("bloque")
        self.assertTrue(r["rentre"], r)
        self.assertLess(r["temps"], 95, r)

    def test_goto_trop_long_refuse(self):
        r = run_panne("trop_long")
        self.assertTrue(r["rentre"], r)
        self.assertNotIn([1000, 1200, 90], r["gotos"])

    def test_check_list_en_erreur_le_match_finit(self):
        r = run_panne("chrono")
        self.assertEqual(r["phase"], "FINISHED", r)
        self.assertGreaterEqual(r["arrets"], 2, r)       # moteurs avant la fin, puis fin de match


class TestRetourFin(unittest.TestCase):
    def test_goto_puis_retour_de_fin(self):
        for team in ("BLEUE", "JAUNE"):
            with self.subTest(equipe=team):
                r = run(team)
                sym = 1 if team == "BLEUE" else -1
                self.assertAlmostEqual(r["pose"][0], 1000, delta=1)
                self.assertAlmostEqual(r["pose"][1], 1200 * sym, delta=1)
                self.assertTrue(r["retour_fin"])
                self.assertFalse(r["si_temps"])
                self.assertAlmostEqual(r["pose_retour"][0], 300, delta=1)
                self.assertAlmostEqual(r["pose_retour"][1], -1200 * sym, delta=1)


if __name__ == "__main__":
    unittest.main()
