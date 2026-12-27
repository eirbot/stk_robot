# Thèmes de l'interface et Windows XP

- `static/js/theme.js` : liste des thèmes. `data-theme` = l'habillage ; `data-shell="windows"` = la famille
  (barre des tâches, menus, fenêtres), commune à Windows 95 et XP.
- **Comportement** : `win95.js` (fenêtres, barre des tâches, boîtes de dialogue), `menus.js` (menus et onglets au
  clavier), `win95_apps.js` (menus de chaque page), `securite.js` (STOP, données figées, annonces, confort).
  Aucun de ces fichiers ne teste le nom du thème : ne pas y écrire `win95` ou `winxp`.
- **Aspect** : `windows.css` (commun, règles `[data-shell="windows"]`, plus le bloc de variables de Windows 95) ;
  `windows_xp.css` redéfinit les variables `--win-*` et quelques formes.

  Il porte `[data-shell]` en plus dans chaque sélecteur pour passer avant les feuilles des pages.
- `HABILLAGES` (theme.js) : ce que les scripts ont besoin de savoir d'un Windows (nom, icônes, forme du menu
  Démarrer, rendu des blocs, assistant, écran d'arrêt). `.si-95` / `.si-xp` : élément propre à l'un ou à l'autre.
- **Icônes** : `<svg class="w95-ico" data-ico="nom">`, rempli par `habillerIcones()`. Pixels de 95 :
  `tools/win95_icons.py` ; XP : `tools/winxp_icons.py` -> `static/icons/xp/`. Une nouvelle icône va dans les deux.
- **Windows XP** : l'accueil est un bureau (fenêtres et icônes sur le fond d'écran, en-tête et menus masqués),
  assistant « Boulon » le chien au lieu de Clippy.

## Fond d'écran
La photo d'origine appartient à Microsoft et ce dépôt est **public** : elle n'est pas suivie par git.
La copier sur chaque machine qui sert l'interface (PC, base) dans `Base/Web/static/img/xp/bliss.jpg`.
Sans elle, `colline.svg` (dessin maison) s'affiche à la place.
