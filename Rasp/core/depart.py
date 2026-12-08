"""Pose de départ d'une stratégie et placement du robot avant le match (bouton « Aller au départ »).

Le robot, posé à la main à peu près (~50 cm) de son départ, y va seul : recalage caméra, GoTo, puis il attend
immobile, ce qui laisse la fusion caméra affiner sa pose. Au lancement du match, le premier set_pos de la
stratégie ne doit pas écraser cette pose précise par la pose nominale (garder_pose_fusionnee).
Fonctions pures, testées dans test/test_depart.py.
"""
import ast
import math


def _nombre(n):
    """Constante numérique d'un AST (avec un signe éventuel), sinon None."""
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        v = _nombre(n.operand)
        return None if v is None else (-v if isinstance(n.op, ast.USub) else v)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        return float(n.value)
    return None


def pose_depart(source):
    """Pose de départ (x, y, theta), côté BLEUE, d'une stratégie : arguments du premier robot.set_pos(...)
    de run(), dans l'ordre d'exécution du fichier. None si absente ou non numérique."""
    try:
        arbre = ast.parse(source)
    except SyntaxError:
        return None
    for noeud in ast.walk(arbre):
        if (isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute)
                and noeud.func.attr == "set_pos" and len(noeud.args) >= 3):
            vals = [_nombre(a) for a in noeud.args[:3]]
            return tuple(vals) if None not in vals else None
    return None


def garder_pose_fusionnee(nominale, fusionnee, sigma_mm, age_camera_s,
                          ecart_max_mm=100.0, ecart_max_deg=10.0, sigma_max_mm=10.0, age_max_s=1.0):
    """Au départ du match : garder la pose fusionnée (caméra) plutôt que la pose nominale de la stratégie ?
    Oui si la caméra voit le robot (image récente), que la fusion est sûre d'elle et que le robot est bien
    au départ prévu (sinon : posé ailleurs à la main, ou caméra qui se trompe -> pose nominale)."""
    if fusionnee is None or age_camera_s is None or age_camera_s > age_max_s or sigma_mm > sigma_max_mm:
        return False
    ecart = math.hypot(fusionnee[0] - nominale[0], fusionnee[1] - nominale[1])
    dth = abs((fusionnee[2] - nominale[2] + 180.0) % 360.0 - 180.0)
    return ecart <= ecart_max_mm and dth <= ecart_max_deg



def correction_xy(x, y, pose, tol_mm):
    """Point visé par un GoTo de correction. Position déjà bonne (écart < tol_mm) : la pose actuelle, pour
    une rotation sur place seulement. Sinon l'ESP tournerait jusqu'à 90° pour faire face à un point à 1-2 mm,
    avancerait d'1 mm, puis tournerait encore : ces grandes rotations glissent de quelques degrés (départ
    du 2026-12-08 : corrections de cap +0,7 -> -1,7 -> +4,1 -> -3,1°)."""
    if math.hypot(x - pose[0], y - pose[1]) < tol_mm:
        return pose[0], pose[1]
    return x, y
