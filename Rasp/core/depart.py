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


def manoeuvre_fine(pose, cible, tol_mm, tol_deg, recul_min_mm=100.0, pente_max=0.05):
    """GoTo (x, y, theta) qui amènent le robot de `pose` à `cible` (écart de quelques mm) sans grande
    rotation : chaque rotation sur place glisse (~2 mm et ~0,5° par quart de tour, 2026-12-14).
      - position bonne, cap faux : rotation sur place ;
      - écart surtout le long de l'axe du robot : avance ou recul pur sur cet axe (l'écart latéral, sous
        tol_mm, est ignoré : viser la cible ferait tourner de atan(lat / long), jusqu'à 90°) ;
      - écart latéral : recul de D sur l'axe, puis GoTo vers la cible, abordée avec une pente <= pente_max
        (D = |lat| / pente_max, au moins recul_min_mm) : rotations de quelques degrés seulement.
    Liste vide si la pose est déjà dans les tolérances."""
    th = math.radians(pose[2])
    ux, uy = math.cos(th), math.sin(th)
    dx, dy = cible[0] - pose[0], cible[1] - pose[1]
    long_, lat = dx * ux + dy * uy, -dx * uy + dy * ux
    dcap = (cible[2] - pose[2] + 180.0) % 360.0 - 180.0
    if math.hypot(dx, dy) < tol_mm:
        return [] if abs(dcap) < tol_deg else [(pose[0], pose[1], cible[2])]
    if abs(lat) < tol_mm:
        return [(pose[0] + long_ * ux, pose[1] + long_ * uy, cible[2])]
    d = max(recul_min_mm, abs(lat) / pente_max)
    # Recul en partant du point de l'axe le plus proche de la cible : la dernière ligne fait exactement d
    return [(pose[0] + (long_ - d) * ux, pose[1] + (long_ - d) * uy, pose[2]), tuple(cible)]
