#!/usr/bin/env python3
"""Génère Base/Web/static/icons/xp/<nom>.svg : icônes façon Windows XP (dessins maison, 32 x 32) : volumes
arrondis, dégradés, reflet en haut, ombre portée. Mêmes noms que tools/win95_icons.py, plus celles de XP.

    python3 tools/winxp_icons.py
"""
import os
import re

SORTIE = os.path.join(os.path.dirname(__file__), "..", "Base", "Web", "static", "icons", "xp")

# Dégradés : {nom} dans un dessin -> url(#nom). Verticaux, sauf « o » en tête : radial (reflet en haut à gauche)
DEGRADES = {
    "bleu": ("#8ec5ff", "#0f4fc4"), "ciel": ("#d6ecff", "#5a9bea"), "nuit": ("#3b6fd8", "#0a2a86"),
    "vert": ("#9be86f", "#1f8a16"), "rouge": ("#ff9a7d", "#c4190a"), "orange": ("#ffd27a", "#e8780a"),
    "jaune": ("#fff6a8", "#f2b90c"), "acier": ("#ffffff", "#8f9bad"), "gris": ("#e9edf4", "#a3adbd"),
    "sombre": ("#7b8596", "#2b3240"), "blanc": ("#ffffff", "#dfe6f2"), "dossier": ("#fff0a6", "#eeb12e"),
    "bois": ("#f7dcae", "#c98d3d"), "violet": ("#dcb8ff", "#7436c4"),
    "obleu": ("#a9d7ff", "#0d49bd"), "overt": ("#b9f58f", "#15780f"), "orouge": ("#ffb199", "#b71205"),
    "ojaune": ("#fffde0", "#f0b400"), "onoir": ("#a5adbb", "#0c0f16"), "oacier": ("#ffffff", "#7e8a9d"),
}


def drapeau(x, y, e):
    """Drapeau à quatre pans ondulés (rouge, vert, bleu, jaune), e = échelle."""
    pans = [("#f35325", "M0 1.5C2 .3 4 .3 6 1.4L5.2 7C3.4 6 1.4 6-.7 7.1z"), ("#81bc06", "M7 1.8c2 1 4 1 6-.2l-.8 5.6c-2 1.1-4 1.1-6 .2z"),
            ("#05a6f0", "M-.9 8.2c2-1.1 4-1.1 6-.1l-.8 5.6c-2-1-4-1-6 .1z"), ("#ffba08", "M6.1 8.5c2 1 4 1 6-.2l-.8 5.6c-2 1.2-4 1.1-6 .1z")]
    return f'<g transform="translate({x} {y}) scale({e})">' + "".join(f'<path fill="{c}" d="{d}"/>' for c, d in pans) + "</g>"


REFLET = '<ellipse cx="16" cy="9.5" rx="8.5" ry="5" fill="#fff" opacity=".45"/>'


def bouton(d, signe):
    return f'<circle cx="16" cy="16" r="12.5" fill="{{{d}}}" stroke="#0003"/>{REFLET}{signe}'


ICONES = {
    "home": '<path fill="{gris}" stroke="#5d6b80" d="M22 5h7v22h-7z"/><path stroke="#5d6b80" d="M23.5 9h4M23.5 12h4"/><circle cx="25.500" cy="23" r="1.200" fill="#2fb52a"/><rect x="2.500" y="6" width="20" height="16" rx="1.500" fill="{acier}" stroke="#5d6b80"/><rect x="4.500" y="8" width="16" height="11.500" fill="{bleu}"/><path fill="#fff" opacity=".35" d="M4.500 8h16L4.500 17z"/><path fill="{gris}" stroke="#5d6b80" d="M9 22h7l1.500 4h-10z"/>',
    "joystick": '<ellipse cx="16" cy="25" rx="12" ry="5" fill="{sombre}"/><ellipse cx="16" cy="22.500" rx="12" ry="5" fill="{gris}" stroke="#4d586b"/><path stroke="#4d586b" stroke-width="4" d="M16 21l3-10"/><path stroke="#c9d2e0" stroke-width="1.500" d="M15.500 20l3-9"/><circle cx="19.500" cy="8" r="5.500" fill="{orouge}"/><circle cx="8.500" cy="22" r="1.900" fill="{overt}"/>',
    "map": '<path fill="{blanc}" stroke="#6b7a90" d="M3 7l8-3 10 3 8-3v21l-8 3-10-3-8 3z"/><path fill="#9ed67e" d="M4 8l7-3v19l-7 3z"/><path fill="#c7ea9f" d="M11 5l10 3v19l-10-3z"/><path fill="#8cc8f5" d="M21 8l7-3v19l-7 3zM4 17c4-3 6 1 10-1s4-5 7-4v5c-4 0-5 4-9 4s-5-1-8 1z"/><path fill="{rouge}" stroke="#8a1206" stroke-width=".7" d="M20 5a4.500 4.500 0 0 1 4.500 4.500C24.500 13 20 18 20 18s-4.500-5-4.500-8.500A4.500 4.500 0 0 1 20 5z"/><circle cx="20" cy="9.500" r="1.700" fill="#fff"/>',
    "bug": '<path stroke="#222" stroke-width="1.600" fill="none" d="M9 12l-5-3M8 18H3M9 23l-4 4M23 12l5-3M24 18h5M23 23l4 4M13 6l-2-3M19 6l2-3"/><circle cx="16" cy="8.500" r="4.500" fill="{onoir}"/><ellipse cx="16" cy="18.500" rx="8.500" ry="10" fill="{orouge}" stroke="#7c0f05"/><path stroke="#5a0b04" d="M16 9v19.500"/><g fill="#2a0502"><circle cx="12" cy="15" r="1.900"/><circle cx="20" cy="15" r="1.900"/><circle cx="11.500" cy="21.500" r="1.900"/><circle cx="20.500" cy="21.500" r="1.900"/></g>',
    "puzzle": '<path fill="{orange}" stroke="#a65206" d="M4 10h7c-1.500-5 6.500-5 5 0h7v7c5-1.500 5 6.500 0 5v6h-7c1.500-4.500-6.500-4.500-5 0H4v-7c4 1.500 4-6 0-4.500z"/><path fill="#fff" opacity=".45" d="M5 11h17v2H5z"/>',
    "bulb": '<circle cx="16" cy="12.500" r="11.500" fill="#fff3a0" opacity=".55"/><path fill="{ojaune}" stroke="#b78300" d="M16 3.500a8.500 8.500 0 0 1 4.700 15.500c-.9.700-1.200 1.700-1.200 3h-7c0-1.300-.3-2.300-1.200-3A8.500 8.500 0 0 1 16 3.500z"/><path fill="none" stroke="#c77f00" d="M13.500 21v-7l2.500 2 2.500-2v7"/><path fill="{acier}" stroke="#5d6b80" stroke-width=".8" d="M12.500 22.500h7v4.500l-2 2h-3l-2-2z"/>',
    "sound": '<path fill="{acier}" stroke="#4d586b" d="M4 12h5l8-7v22l-8-7H4z"/><path fill="none" stroke="#1c67dc" stroke-width="2.200" stroke-linecap="round" d="M20.500 12c2 2.300 2 5.700 0 8M23.500 8.500c4 4.300 4 10.700 0 15"/>',
    "film": '<path fill="{sombre}" stroke="#1b202b" d="M4 11h24v16H4z"/><path fill="{bleu}" d="M7 14.500h18V23H7z"/><path fill="#fff" d="M14 16l5 2.800-5 2.800z"/><path fill="{blanc}" stroke="#1b202b" d="M3.500 9l23-5 .9 3.800L4.300 13z"/><path fill="#1b202b" d="M8 8l4 3 3-.700-4-3zM16 6.300l4 3 3-.700-4-3z"/>',
    "palette": '<path fill="{bois}" stroke="#85571c" d="M16 5C8 5 3 10 3 16.500S8 28 14 28c3 0 2-2.500 1.500-4s1-3 3.500-3h4c4 0 6-2 6-5.500C29 9.500 24 5 16 5z"/><circle cx="9" cy="14" r="2.300" fill="#e33"/><circle cx="14.500" cy="9.800" r="2.300" fill="#ffd21f"/><circle cx="21" cy="10.800" r="2.300" fill="#2fae2a"/><circle cx="9.500" cy="20.500" r="2.300" fill="#2b6fe0"/>',
    "power": '<rect x="4" y="4" width="24" height="24" rx="5" fill="{rouge}" stroke="#fff" stroke-width="1.500"/><path fill="#fff" opacity=".3" d="M5 9a4 4 0 0 1 4-4h14a4 4 0 0 1 4 4v5H5z"/><path fill="none" stroke="#fff" stroke-width="2.800" stroke-linecap="round" d="M11.500 11.500a7 7 0 1 0 9 0M16 8.500v7"/>',
    "robot": '<path stroke="#5d6b80" stroke-width="1.600" d="M16 8V4"/><circle cx="16" cy="3.700" r="2" fill="{orouge}"/><rect x="2.500" y="13" width="4" height="8" rx="1.500" fill="{gris}" stroke="#5d6b80"/><rect x="25.500" y="13" width="4" height="8" rx="1.500" fill="{gris}" stroke="#5d6b80"/><rect x="5.500" y="7.500" width="21" height="19" rx="5" fill="{acier}" stroke="#5d6b80"/><rect x="8" y="11" width="16" height="7.500" rx="3.700" fill="{nuit}"/><circle cx="12.500" cy="14.700" r="2" fill="#7df3ff"/><circle cx="19.500" cy="14.700" r="2" fill="#7df3ff"/><path fill="none" stroke="#5d6b80" stroke-width="1.500" stroke-linecap="round" d="M12 22.500h8"/>',
    "camera": '<path fill="{gris}" stroke="#4d586b" d="M3 10.500a2 2 0 0 1 2-2h5l2-3h8l2 3h5a2 2 0 0 1 2 2V24a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><circle cx="16" cy="17" r="7" fill="{sombre}"/><circle cx="16" cy="17" r="5" fill="{obleu}"/><ellipse cx="14.500" cy="15" rx="1.900" ry="1.300" fill="#fff" opacity=".85"/><rect x="23" y="11" width="3.500" height="2.200" fill="#ffe36b"/>',
    "chart": '<rect x="4" y="4" width="24" height="24" rx="2" fill="{blanc}" stroke="#6b7a90"/><path stroke="#c5d0e2" d="M6 10h20M6 15h20M6 20h20"/><rect x="7.500" y="15" width="4.500" height="10" fill="{bleu}"/><rect x="13.800" y="9" width="4.500" height="16" fill="{vert}"/><rect x="20" y="12" width="4.500" height="13" fill="{orange}"/>',
    "gear": '<path fill="{acier}" stroke="#56637a" d="M14 3h4l.7 3.600 2.500 1 3-2 2.900 2.900-2 3 1 2.500L29.500 15v4l-3.400.700-1 2.500 2 3-2.900 2.900-3-2-2.500 1L18 30h-4l-.7-2.900-2.500-1-3 2-2.900-2.900 2-3-1-2.500L2.500 19v-4l3.400-1 1-2.500-2-3 2.900-2.900 3 2 2.500-1z"/><circle cx="16" cy="16.700" r="5" fill="{bleu}" stroke="#56637a"/>',
    "dos": '<rect x="2.500" y="5" width="27" height="22" rx="2" fill="#0b0d12" stroke="#8b97aa"/><path fill="{bleu}" d="M3 7a1.500 1.500 0 0 1 1.500-1.500h23A1.500 1.500 0 0 1 29 7v2.500H3z"/><path fill="none" stroke="#e8edf5" stroke-width="1.800" d="M6.500 14l4 3-4 3M13 21h7"/>',
    "error": bouton("orouge", '<path stroke="#fff" stroke-width="3.600" stroke-linecap="round" d="M11.500 11.500l9 9M20.500 11.500l-9 9"/>'),
    "info": '<path fill="{blanc}" stroke="#7f93b2" d="M16 3.500c7.200 0 13 5 13 11.500s-5.800 11.500-13 11.500c-1 0-2-.1-3-.3L7.500 30l.8-5.500C5 22.300 3 19 3 15 3 8.500 8.800 3.500 16 3.500z"/><circle cx="16" cy="9" r="2.100" fill="#1557d0"/><path fill="#1557d0" d="M13 13h4.800v7.500H20V22h-7v-1.500h1.800v-6H13z"/>',
    "question": '<path fill="{blanc}" stroke="#7f93b2" d="M16 3.500c7.200 0 13 5 13 11.500s-5.800 11.500-13 11.500c-1 0-2-.1-3-.3L7.500 30l.8-5.500C5 22.300 3 19 3 15 3 8.500 8.800 3.500 16 3.500z"/><path fill="none" stroke="#1557d0" stroke-width="2.900" d="M12 12c0-5.500 8.500-5 8.500-.7 0 3-4.300 3.200-4.300 6.700"/><circle cx="16.200" cy="21.700" r="1.800" fill="#1557d0"/>',
    "warning": '<path fill="{jaune}" stroke="#a87800" stroke-width="1.200" stroke-linejoin="round" d="M16 3.500L30 27.500H2z"/><path fill="#fff" opacity=".5" d="M16 6l5 9H11z"/><path stroke="#1b1b1b" stroke-width="3" stroke-linecap="round" d="M16 12v7"/><circle cx="16" cy="23.500" r="1.900" fill="#1b1b1b"/>',
    "play": bouton("overt", '<path fill="#fff" d="M12.500 9l10 7-10 7z"/>'),
    "stop": bouton("orouge", '<rect x="11" y="11" width="10" height="10" rx="1" fill="#fff"/>'),
    "save": '<path fill="{bleu}" stroke="#0b3182" d="M4 5.500A1.500 1.500 0 0 1 5.500 4H25l3 3v19.500a1.500 1.500 0 0 1-1.500 1.500h-21A1.500 1.500 0 0 1 4 26.500z"/><path fill="{acier}" d="M9 4.500h13V12H9z"/><path fill="#2a4a9a" d="M17.500 6h2.800v4.500h-2.800z"/><path fill="{blanc}" d="M7.500 16h17v11.500h-17z"/><path stroke="#9db2d8" d="M10 19.500h12M10 22.500h12M10 25.200h12"/>',
    "folder": '<path fill="{orange}" stroke="#a87212" d="M3 8a2 2 0 0 1 2-2h7l3 3h11a2 2 0 0 1 2 2v14H3z"/><path fill="{dossier}" stroke="#a87212" d="M3 26.500L6 13h24l-3 12.500a1.500 1.500 0 0 1-1.500 1z"/><path stroke="#fff" opacity=".7" d="M7 14.200h21"/>',
    "trash": '<path fill="{ciel}" stroke="#5a7ba8" d="M6 9h20l-2.500 19.500h-15z"/><ellipse cx="16" cy="9" rx="10" ry="3" fill="{blanc}" stroke="#5a7ba8"/><path fill="none" stroke="#1f8a16" stroke-width="2" d="M12 21a4.500 4.500 0 0 1 7-4.500M20.500 19a4.500 4.500 0 0 1-7 4"/><path fill="#1f8a16" d="M18 13.500l4 2.500-4 2.500zM14.500 20.500v5l-4-2.300z"/>',
    "refresh": '<path fill="none" stroke="{vert}" stroke-width="4.200" d="M6.500 14.500A10 10 0 0 1 24 10M25.500 17.500A10 10 0 0 1 8 22"/><path fill="{vert}" stroke="#136a0d" stroke-width=".7" d="M27.500 4v10.500H17zM4.500 28V17.500H15z"/>',
    "zap": '<path fill="{jaune}" stroke="#b07a00" stroke-linejoin="round" d="M19 2.500L6.500 18H14l-2.500 11.500L25.500 13H18z"/>',
    "radar": '<circle cx="16" cy="16" r="12.500" fill="{onoir}" stroke="#7e8a9d" stroke-width="1.500"/><g fill="none" stroke="#38d04a"><circle cx="16" cy="16" r="8.500"/><circle cx="16" cy="16" r="4.300"/><path d="M16 4.500v23M4.500 16h23"/></g><path fill="#5dff70" opacity=".5" d="M16 16L18.500 4.800A11.500 11.500 0 0 1 27.200 13z"/><circle cx="21" cy="10.500" r="1.700" fill="#d6ffd9"/>',
    "target": '<circle cx="16" cy="16" r="12.500" fill="{orouge}" stroke="#7c0f05"/><circle cx="16" cy="16" r="8.700" fill="#fff"/><circle cx="16" cy="16" r="5.200" fill="{orouge}"/><circle cx="16" cy="16" r="1.900" fill="#fff"/>',
    "ie": '<path fill="none" stroke="{bleu}" stroke-width="5" d="M24.500 21.500A9.300 9.300 0 1 1 25.300 16.500H9"/><path fill="none" stroke="{orange}" stroke-width="2" stroke-linecap="round" d="M5.500 26.500C1 28 2 21 9 13.500S26 1.500 29 4.500c1.200 1.300.700 3.700-1 6.500"/>',
    "calc": '<rect x="6" y="3" width="20" height="26" rx="2.500" fill="{gris}" stroke="#4d586b"/><rect x="8.500" y="5.500" width="15" height="6" rx="1" fill="#c8f0b8" stroke="#4d586b" stroke-width=".7"/><g fill="{bleu}"><rect x="8.500" y="14" width="4" height="3.200" rx=".7"/><rect x="14" y="14" width="4" height="3.200" rx=".7"/><rect x="8.500" y="18.700" width="4" height="3.200" rx=".7"/><rect x="14" y="18.700" width="4" height="3.200" rx=".7"/><rect x="8.500" y="23.400" width="9.500" height="3.200" rx=".7"/></g><rect x="19.500" y="14" width="4" height="8" rx=".7" fill="{orange}"/><rect x="19.500" y="23.400" width="4" height="3.200" rx=".7" fill="{rouge}"/>',
    "mine": '<path stroke="#161a22" stroke-width="2.600" stroke-linecap="round" d="M16 3v26M3 16h26M7 7l18 18M25 7L7 25"/><circle cx="16" cy="16" r="8.700" fill="{onoir}"/><ellipse cx="13" cy="12.500" rx="2.700" ry="2" fill="#fff" opacity=".85"/>',
    "flag": '<path fill="{rouge}" stroke="#7c0f05" d="M9 4.500c5-2.500 9 2.500 16 0v11c-7 2.500-11-2.500-16 0z"/><path stroke="#4d3a1a" stroke-width="2.400" stroke-linecap="round" d="M8.500 3.500V28"/><path fill="{gris}" stroke="#4d586b" d="M4 26.500h10l1.500 3h-13z"/>',
    "update": '<circle cx="14" cy="14" r="11.500" fill="{obleu}" stroke="#0a2a86"/><path fill="#4db83c" d="M6 8.500c3-3 6-3 7-1s-2 3-1 5 4 1 4 4-3 6-5 5-2-4-4-6-3-5-1-7zM18 4.500c3 1 5.500 3.500 6 6.500-2 1-5 0-6-2s-1.500-3.500 0-4.500z"/><ellipse cx="11" cy="8" rx="6" ry="3.500" fill="#fff" opacity=".3"/>' + drapeau(16.5, 15, 1),
    # Propres à XP
    "demarrer": drapeau(3, 3, 2), "back": bouton("overt", '<path fill="#fff" d="M8.500 16l8-7v4.500h7v5h-7V23z"/>'),
    "forward": bouton("overt", '<path fill="#fff" d="M23.500 16l-8-7v4.500h-7v5h7V23z"/>'),
    "search": '<circle cx="13" cy="13" r="8.500" fill="{ciel}" stroke="#56637a" stroke-width="2.500"/><ellipse cx="11" cy="10" rx="4" ry="2.300" fill="#fff" opacity=".8"/><path stroke="{bois}" stroke-width="4.600" stroke-linecap="round" d="M20.500 20.500l7 7"/>',
    "house": '<path fill="{blanc}" stroke="#7a6a50" d="M7 15v13h18V15l-9-8z"/><path fill="{rouge}" stroke="#7c0f05" stroke-linejoin="round" d="M16 3.500L2.500 16l2 2L16 7.500 27.500 18l2-2z"/><path fill="{bois}" stroke="#7a4e18" d="M13 19h6v9h-6z"/>',
    "star": '<path fill="{jaune}" stroke="#b07a00" stroke-linejoin="round" d="M16 3l4 8.700 9.500 1.100-7 6.500 1.900 9.400L16 24l-8.400 4.700 1.900-9.400-7-6.500 9.500-1.100z"/>',
    "print": '<path fill="{blanc}" stroke="#6b7a90" d="M9 3.500h12l3 3V14H9z"/><path fill="{gris}" stroke="#4d586b" d="M3.500 13h25a1.500 1.500 0 0 1 1.500 1.500V24H2v-9.500A1.500 1.500 0 0 1 3.500 13z"/><path fill="{blanc}" stroke="#6b7a90" d="M7.500 20h17v8.500h-17z"/><path stroke="#8fb0e8" d="M10 23h12M10 25.700h12"/><circle cx="26" cy="16.500" r="1.100" fill="#2fb52a"/>',
    "lecteur": '<circle cx="16" cy="16" r="13" fill="{orange}"/><path fill="{vert}" d="M16 16V3a13 13 0 0 1 13 13z"/><path fill="{nuit}" d="M16 16h13a13 13 0 0 1-13 13z"/><circle cx="16" cy="16" r="9" fill="{acier}" stroke="#5d6b80"/><path fill="#1557d0" d="M13 10.5l9 5.5-9 5.5z"/>',
    "iestop": '<path fill="{blanc}" stroke="#6b7a90" d="M6 3h14l6 6v20H6z"/><path fill="{ciel}" stroke="#6b7a90" d="M20 3v6h6z"/><path stroke="#cf2a10" stroke-width="3" stroke-linecap="round" d="M12 14.5l8 8M20 14.5l-8 8"/>',
    "session": '<rect x="4" y="4" width="24" height="24" rx="5" fill="{orange}" stroke="#fff" stroke-width="1.5"/><circle cx="12" cy="12" r="4" fill="none" stroke="#fff" stroke-width="2.6"/><path stroke="#fff" stroke-width="2.6" stroke-linecap="round" d="M15 15l8 8M19.500 19.500l-2.500 2.500"/>',
    "confort": '<circle cx="16" cy="16" r="12.5" fill="{obleu}" stroke="#0a2a86"/><circle cx="16" cy="8.700" r="2.200" fill="#fff"/><path fill="none" stroke="#fff" stroke-width="2.200" stroke-linecap="round" d="M9 13c4 1.200 10 1.200 14 0M16 14v5M16 19l-3.500 6.500M16 19l3.500 6.500"/>',
    "horloge": '<path fill="{blanc}" stroke="#6b7a90" d="M3 13h17v15H3z"/><path fill="{orange}" stroke="#a65206" d="M3 13h17v4.5H3z"/><path stroke="#8fa3c4" d="M5 21h13M5 24.500h13M8 18v9M12 18v9M16 18v9"/><circle cx="20.500" cy="11.500" r="9" fill="{oacier}" stroke="#4d586b" stroke-width="1.500"/><path stroke="#1c3f94" stroke-width="1.900" stroke-linecap="round" d="M20.500 11.500V6M20.500 11.500l4.500-2.500"/>',
    "moniteur": '<path fill="{gris}" stroke="#4d586b" d="M4 6l22-3 3 21-22 5z"/><path fill="#0d3d18" d="M6.500 8.300l17.800-2.500 2.400 16.500-17.700 3.900z"/><path stroke="#2c7a3d" stroke-width=".7" d="M7 12.500l18-2.600M7.700 17l18-2.900M8.300 21.500l18-3.300M12.500 7.500l2.500 17.500M18.500 6.700l2.500 17"/><path fill="none" stroke="#7dff8a" stroke-width="1.700" d="M8 19l3-1 2-6 3 9 3-11 2 7 4-1"/>',
    "telecommande": '<rect x="13" y="9" width="16" height="12.500" rx="1.500" fill="{acier}" stroke="#5d6b80"/><rect x="15" y="11" width="12" height="8.500" fill="{bleu}"/><path fill="{gris}" stroke="#5d6b80" d="M18.500 21.500h5.500l1.500 4H17z"/><path fill="{oacier}" stroke="#4d586b" d="M2.500 8C6 2 14 3 15.500 9c.8 3.500-1 6-3 7.500z"/><path stroke="#4d586b" stroke-width="1.500" d="M9 12L4.500 6M8.500 15v9M4 26.500h9.500L10 21H7z"/>',
    "raccourci": '<rect x=".7" y="21" width="10.300" height="10.300" fill="#fff" stroke="#5d6b80" stroke-width=".8"/><path fill="none" stroke="#1c1c1c" stroke-width="1.700" d="M3 29.500c0-3 1.500-4.500 4.500-4.500"/><path fill="#1c1c1c" d="M5.500 22.500h4.300v4.300z"/>',
    "comptes": '<circle cx="11" cy="11" r="5" fill="{bois}" stroke="#7a4e18"/><path fill="{bleu}" stroke="#0b3182" d="M2.500 27c0-7 4-10 8.500-10s8.500 3 8.500 10z"/><circle cx="21.500" cy="13" r="4.500" fill="{bois}" stroke="#7a4e18"/><path fill="{vert}" stroke="#136a0d" d="M14 28.500c0-6 3.500-9 7.500-9s8 3 8 9z"/>',
    "bureau": '<rect x="3" y="5" width="26" height="21" rx="2.5" fill="{gris}" stroke="#5d6b80"/><rect x="5.500" y="7.500" width="21" height="16" fill="{bleu}"/><path fill="#5cae3a" d="M5.500 19c7-5 14-2 21-1v5.500h-21z"/>',
    "document": '<path fill="{blanc}" stroke="#6b7a90" d="M6 3h14l6 6v20H6z"/><path fill="{ciel}" stroke="#6b7a90" d="M20 3v6h6z"/><path stroke="#8fb0e8" d="M9.500 13h13M9.500 16.500h13M9.500 20h13M9.500 23.500h9"/>',
}


def svg(dessin):
    dessin = re.sub(r"(\d)\.(\d*?)0+(?=\D)", lambda m: m.group(1) + ("." + m.group(2) if m.group(2) else ""), dessin)
    noms = sorted(set(re.findall(r"\{(\w+)\}", dessin)), key=len)
    defs = ""
    for n in noms:
        c1, c2 = DEGRADES[n]
        arrets = f'<stop stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/>'
        defs += (f'<radialGradient id="{n}" cx=".35" cy=".25" r=".85">{arrets}</radialGradient>' if n[0] == "o" and n != "orange"
                 else f'<linearGradient id="{n}" x2="0" y2="1">{arrets}</linearGradient>')
        dessin = dessin.replace("{" + n + "}", f"url(#{n})")
    ombre = '<filter id="s" x="-20%" y="-20%" width="150%" height="150%"><feDropShadow dx=".8" dy="1.200" stdDeviation=".8" flood-opacity=".35"/></filter>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><defs>{defs}{ombre}</defs><g filter="url(#s)">{dessin}</g></svg>\n'


if __name__ == "__main__":
    os.makedirs(SORTIE, exist_ok=True)
    for nom, dessin in ICONES.items():
        with open(os.path.join(SORTIE, nom + ".svg"), "w", encoding="utf-8") as f:
            f.write(svg(dessin))
    print(f"{len(ICONES)} icônes dans {os.path.relpath(SORTIE)}")
