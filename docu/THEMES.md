# Thèmes de l'interface et Windows XP

- `static/js/theme.js` : liste des thèmes. `data-theme` = l'habillage ; `data-shell="windows"` = la famille
  (barre des tâches, menus, fenêtres), commune à Windows 95 et XP.
- **Comportement** : `win95.js` (fenêtres, barre des tâches, boîtes de dialogue), `menus.js` (menus et onglets au
  clavier), `win95_apps.js` (menus de chaque page), `securite.js` (STOP, données figées, annonces, confort).
  Aucun de ces fichiers ne teste le nom du thème : ne pas y écrire `win95` ou `winxp`.
- **Aspect** : `windows.css` (commun, règles `[data-shell="windows"]`, plus le bloc de variables de Windows 95) ;
  `windows_xp.css` redéfinit les variables `--win-*` et quelques formes.

## Windows XP : état
Ébauche visible avec `?theme=winxp` seulement (`ESSAIS` dans `theme.js`), jamais mémorisée.
Pour le finir :
1. le déplacer de `ESSAIS` à `THEMES`, et l'ajouter à `uiThemes` dans `uitheme.go` ;
2. menu Démarrer à deux colonnes, boutons de fenêtre XP, ascenseurs, barres d'outils ;
3. icônes (celles de 95 servent en attendant), textes « Windows 95 » des boîtes « À propos » et de Clippy ;
4. passer `test/interface.test.mjs` avec `winxp` dans la liste des thèmes.

## Fond d'écran
La photo d'origine appartient à Microsoft et ce dépôt est **public** : elle n'est pas suivie par git.
La copier sur chaque machine qui sert l'interface (PC, base) dans `Base/Web/static/img/xp/bliss.jpg`.
Sans elle, `colline.svg` (dessin maison) s'affiche à la place.
