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
- **Bureau** (`bureau.js`, 95 et XP) : une fenêtre = `[data-fenetre="Titre"][data-icone="nom"]` avec un `id`, son icône =
  `[data-ouvre="id"]`. `.raccourci` : petite flèche. Souris : un clic choisit, un double-clic ouvre. La disposition de départ (`ranger()`) suppose l'ordre match, robot, commandes.
- **Groupes** : dans l'accueil, `.groupe` est transparent (`display: contents`) sauf en XP, où il devient un cadre (Match) ou
  un volet de tâches (Commandes). `--win-match-l` / `--win-match-h` : taille de départ de la fenêtre Match.
- **Windows XP** : assistant « Boulon » le chien au lieu de Clippy.

- **Sons** (`clippy.js`, `w95Sound(nom)`) : un jeu par Windows (`JEUX`), mêmes noms.

## Originaux de Windows XP (icônes, sons, fond d'écran)
Ils appartiennent à Microsoft et ce dépôt est **public** : jamais suivis par git.
- `uv run python tools/xp_originaux.py` les télécharge dans `Base/Web/xp_originaux/` (ignoré, ~2,6 Mo).
- La base n'a pas internet : les copier depuis un PC,
  `rsync -r Base/Web/xp_originaux/ base:Documents/stk_robot/Base/Web/xp_originaux/`.
- `Base/Web/xporiginaux.go` sert l'original s'il est là (`/xp/icone/<nom>`, `/xp/son/<nom>`, `/xp/fond`), sinon le dessin
  de `tools/winxp_icons.py`, la colline dessinée, ou les sons maison.
