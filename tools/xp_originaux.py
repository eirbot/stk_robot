#!/usr/bin/env python3
"""Télécharge les icônes, sons et fond d'écran d'origine de Windows XP pour le thème XP de l'interface.

Ils appartiennent à Microsoft et ce dépôt est public : ils vont dans Base/Web/xp_originaux/, ignoré par git.
Sans eux, l'interface utilise les dessins et les sons maison (tools/winxp_icons.py, clippy.js).

    uv run python tools/xp_originaux.py          (uv : OpenCV réduit les icônes de 1024 à 128 px)

Base sans internet : lancer sur un PC, puis  rsync -r Base/Web/xp_originaux/ base:Documents/stk_robot/Base/Web/xp_originaux/
"""
import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Base", "Web", "xp_originaux")
ICONES_URL = "https://raw.githubusercontent.com/softwarehistorysociety/XPIcons/HEAD/XP/"
SONS_URL = "https://raw.githubusercontent.com/bartekl1/windows-ui-assets/HEAD/Sounds/Windows XP/"
FOND_URL = "https://archive.org/download/bliss-600dpi/bliss-600dpi.png"
TAILLE = 128

# nom dans l'interface (data-ico) -> fichier d'origine. Absents (robot, cible, drapeau...) : dessin maison
ICONES = {
    "home": "MyComputer", "joystick": "GameController", "map": "TourXP", "bug": "SystemProperties",
    "puzzle": "WMPPlugin", "bulb": "Tipoftheday", "sound": "Volume", "lecteur": "WindowsMediaPlayer10",
    "film": "WindowsMovieMaker", "palette": "Appearance", "power": "Power", "camera": "DigitalCamera",
    "chart": "Performance", "gear": "ControlPanel", "dos": "CommandPrompt", "error": "Critical",
    "info": "Information", "question": "Question", "warning": "Alert", "play": "Play", "stop": "Stop",
    "save": "Save", "folder": "FolderOpened", "trash": "RecycleBin(empty)", "refresh": "IERefresh",
    "iestop": "IEStop", "zap": "PowerOptions", "radar": "WirelessNetworkConnection", "ie": "InternetExplorer6",
    "calc": "Calculator", "mine": "Minesweeper", "update": "WindowsUpdate", "back": "Back", "forward": "Forward",
    "search": "Search", "house": "IEHome", "star": "Favorites", "print": "Printer", "document": "GenericDocument",
    "session": "Logout", "bureau": "Desktop",
    "horloge": "DateandTime", "moniteur": "TaskManager", "telecommande": "RemoteDesktop", "raccourci": "Shortcutoverlay", "comptes": "UserAccounts", "confort": "Accessibility",
}
# nom dans l'interface (sons de clippy.js) -> fichier d'origine
SONS = {
    "ding": "Windows XP Ding", "erreur": "Windows XP Critical Stop", "attention": "Windows XP Exclamation",
    "bulle": "Windows XP Balloon", "notif": "Windows XP Notify", "demarrage": "Windows XP Startup",
    "arret": "Windows XP Shutdown", "session": "Windows XP Logoff Sound", "tada": "tada",
}


def lire(url):
    with urllib.request.urlopen(urllib.parse.quote(url, safe=":/"), timeout=60) as r:
        return r.read()


def reduire(png, largeur):
    """PNG réduit (OpenCV, transparence gardée) ; tel quel si OpenCV manque."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return png
    im = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED).astype(np.float32)
    if im.shape[2] == 4:                         # alpha prémultiplié : pas de liseré sombre au bord
        im[..., :3] *= im[..., 3:] / 255.0
    im = cv2.resize(im, (largeur, round(im.shape[0] * largeur / im.shape[1])), interpolation=cv2.INTER_AREA)
    if im.shape[2] == 4:
        im[..., :3] /= np.maximum(im[..., 3:], 1e-3) / 255.0
        return cv2.imencode(".png", np.clip(im, 0, 255).astype(np.uint8))[1].tobytes()
    return cv2.imencode(".jpg", im.astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 86])[1].tobytes()


def recuperer(tache):
    chemin, url, signature, traitement = tache
    if os.path.exists(chemin):
        return "déjà là"
    try:
        contenu = lire(url)
        if not contenu.startswith(signature):
            raise ValueError("ce n'est pas le type de fichier attendu")
        contenu = traitement(contenu)
    except Exception as e:
        print(f"  {os.path.basename(chemin)} : {e}")
        return "échec"
    with open(chemin + ".part", "wb") as f:
        f.write(contenu)
    os.replace(chemin + ".part", chemin)
    return "téléchargé"


def main():
    for d in ("icones", "sons"):
        os.makedirs(os.path.join(DOSSIER, d), exist_ok=True)
    png = b"\x89PNG\r\n\x1a\n"
    taches = [(os.path.join(DOSSIER, "icones", n + ".png"), ICONES_URL + f + ".png", png, lambda c: reduire(c, TAILLE))
              for n, f in ICONES.items()]
    taches += [(os.path.join(DOSSIER, "sons", n + ".wav"), SONS_URL + f + ".wav", b"RIFF", lambda c: c) for n, f in SONS.items()]
    taches.append((os.path.join(DOSSIER, "fond.jpg"), FOND_URL, png, lambda c: reduire(c, 2560)))
    with ThreadPoolExecutor(8) as t:
        bilan = list(t.map(recuperer, taches))
    print(", ".join(f"{bilan.count(e)} {e}(s)" for e in ("téléchargé", "déjà là", "échec") if e in bilan))


if __name__ == "__main__":
    main()
