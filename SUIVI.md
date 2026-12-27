# Suivi du projet — à lire en début de session, à mettre à jour en fin de tâche

Dernière mise à jour : 2026-12-27. Compétition dans plus de 200 jours (pas avant ~mai 2027) :
les refontes sont acceptées.

## État du dépôt

- **2026-12-27** : branche `interface-accessible` (depuis `base_deporte` 289feb2, indépendante de `fiabilite-match`) :
  interface web. **Ni fusionnée, ni déployée, ni essayée avec le vrai robot.** À déployer sur la base avec
  `./Base/build.sh` (Go modifié). Robot en travaux mécaniques.

- **2026-12-14 (soir)** : `base_deporte` 8c712ca poussé ; base à jour (bundle) ; robot : Rasp déployé (26f26de),
  ESP moteurs flashé avec `end_tolerance_mm` 5. Tout éteint.

- **2026-12-14** : robot **flashé et déployé** (ESP moteurs : commande `C`, `tablePose`, suivi de ligne avant/arrière ;
  Rasp : commande `C`, mesures brutes de la calibration au coin dans `logs/calib_tag/`). Pas encore essayé en GoTo.
  Config du robot : `tag_coin.cote_mm` 192,5 (mesuré), `arriere_mm` 103. Ne jamais éditer `config.json` du robot par `sed` (fichier
  vidé une fois, restauré par `/api/config_edit` qui réécrit toute la config en mémoire) : passer par l'IHM/`config_edit`.

- **2026-12-13** : `main` = `base_deporte` (661d6b5), poussés. Branches triées : 12 fusionnées ou contenues
  dans une autre supprimées, `queue_acc` archivée en tag `archive/queue_acc` (restaurer :
  `git push origin archive/queue_acc^{commit}:refs/heads/queue_acc`), de même aruco, feature-actionneur,
  control_moteur, localhost, LiDAR (tags `archive/<nom>`). Restent : fix-hardware-primitives,
  fix-async-actionneurs-qp, ros-planning (Convolutio, mai 2026 et après). **Pas déployé** : commande `C` + suivi de ligne
  (ESP et Rasp) à flasher/déployer : `tools/deploy.sh esp motors` puis `tools/deploy.sh robot`.

- **2026-12-07** : tout est commité, poussé (`base_deporte`) **et déployé** (base et robot à 0bc0eb9).
  **Base** : dépôt à jour par `git bundle` (pas de GitHub sur la base : `git bundle create f.bundle <commit base>..base_deporte`,
  scp, `git pull ~/f.bundle base_deporte`), Go recompilé ; calibration de l'objectif (`cameraParams.npz` du
  sous-module, sur la base seulement) ; `~/.config/uv/uv.toml` `offline = true` ; `based` dans le groupe `video`.
  **À faire une fois** : `ssh -t base 'sudo ~/Documents/stk_robot/Base/install_service.sh'` (installe
  `stk_heure` + règle sudoers pour la remise à l'heure automatique ; sans ça elle échoue, cf. journal `[HEURE]`).
  **Robot** : code Rasp déployé (deploy.sh ; les fichiers supprimés du dépôt ont été retirés à la main :
  deploy.sh ne supprime rien), **ESP moteurs flashé (8f966dc)**, réglages vision_odom de la calibration lente
  dans son config.json (seulement là). Pages utiles :
  http://stk.eirbot:8082/calib (photos de calibration), `/api/status` (8082 : poses `table` / `historique`).
  PC : `/etc/hosts` contient stk/base/robot.eirbot (systemd-resolved bloquait le domaine `.eirbot`).

- **Orange Pi Zero 2W (essai d'un ami, 2026-11-07)** : `root@10.133.78.237` (sur son wifi), code Rasp mis à jour
  dans `/root/Rasp` (rsync comme deploy.sh, config.json gardée ; ancienne version en `/root/Rasp.old`), `/dev/lidar`
  -> ttyUSB0. LiDAR C1 OK avec le driver actuel : 10 tours/s, aucun octet perdu, paquets LDR2 lus par
  `core/obstacles.py`. Pas encore d'ESP : `main_robot.py` complet pas essayé. Attention : deux lecteurs de
  `/dev/lidar` en même temps (vieux driver resté lancé) = tours coupés en deux et vides.
- **Dépôt séparé `~/Documents/Eirbot/robot_autonome` (2026-11-07)**, pour l'autre équipe (Orange Pi) :
  copie de `Rasp/` + `ESP/` + tests, sans base ni web ni écran (plus de ZMQ, webview, MJPEG, caméra
  zénithale, calibration, plan de la base ; `ihm/` -> `shared.py` + `taches.py`, localisation = odométrie
  seule, check-list écrite dans la console, `tools/robot_sim.py --strat X` lance un match simulé).
  Partie dynamique retirée aussi : plus de stratégie dynamique (decision, jouer), ni d'aller()
  (planificateur, suivi de trajectoire, suivi des adversaires), ni de temps de match appris / retour_fin :
  seulement goto() en ligne droite + arrêt LiDAR de l'ESP. `Rasp/LiDAR/voir_lidar.py` : vue terminal des
  points LiDAR (ssh, lance le driver, état d'évitement). 133 tests Python + 63 firmware OK.
  **Déployé sur l'Orange Pi le 2026-11-07** dans `/root/Rasp`. La carte SD a été reflashée (Armbian neuf,
  `Rasp.old` / `Rasp.stk` perdus) : redéployé à 18 h, règle udev `/dev/lidar` et `g++` réinstallés,
  `voir_lidar.py` OK (10 tours/s). Un objet fixe à ~118 mm vers 7° (structure du robot ?) met
  l'évitement en STOP permanent : à vérifier.
  `Rasp/flash_esp.sh` (PlatformIO dans ~/.pio-venv, compile / flashe moteurs ou actionneurs) + deploy.sh copie
  `ESP/` dans `Rasp/ESP` : déployé, python3-venv installé, mais l'Orange Pi a disparu du réseau pendant le
  premier build (LiDAR remplacé par l'ESP32 à ce moment) : build jamais vérifié sur la carte.
  Suite (soir du 2026-11-07) : système corrompu (dbus, cat), reflash, puis corruption silencieuse sans coupure
  (254 fichiers pip abîmés, fichiers de /root/Rasp remplacés par des données aléatoires, alors que la relecture
  immédiate, la RAM et le CPU sont OK) : **carte SD « MSSD0 » (manfid 0xc9) défectueuse ou contrefaite**,
  à remplacer. Build PlatformIO sur la carte jamais abouti.
  **2026-11-10 : nouvelle carte SD 64 Go (« SN64G »)**, Armbian neuf préparé depuis le PC (wifi, root, clé
  `id_ed25519`, udev `/dev/lidar`, code dans `/root/Rasp`), Orange Pi = `root@10.253.75.237`. `g++`,
  `python3-venv`, `f3` installés. Test f3 : 56 Go écrits, 34 premiers Go relus intacts (fin du journal
  perdue), aucune corruption ensuite (dpkg --verify, rsync -c de Rasp/). LiDAR et ESP32 pas encore branchés,
  build PlatformIO toujours pas essayé. L'ESP32 a une puce CP2102 10c4:ea60 (série 0001),
  comme le LiDAR : règles udev à distinguer (port USB physique ou numéro de série). LiDAR : `lidar.montage.sens = -1` correct (l'inversion
  gauche/droite venait d'une vieille config sans `montage`, défaut sens +1). Toujours rien de commité. `git init` fait, **rien de commité**, pas encore déployé sur l'Orange Pi
  (qui a toujours le code stk_robot dans `/root/Rasp`).
- **2026-10-27 : tout déployé sur le robot** (commit 499e237 : base, code Rasp, ESP moteurs NOUVEAU firmware flashé,
  config.json du robot fusionnée avec celle du dépôt ; ancienne sauvegardée en `config.json.bak_20261027` sur le robot).
  ESP actionneurs non reflashé (code inchangé, seulement déplacé). Robot = 192.168.10.89 (`rasp3a`, `ssh robot`). Commité et poussé le 2026-10-27 : seuils batterie, bouton
  « Odométrie = caméra », recalage forcé, `--exclude=/logs/` du déploiement (deploy.sh, winupdate.go), config NoIR,
  `essai_aller`. Base mise à jour et recompilée. Le déploiement copiait `Rasp/logs/` du PC sur le robot : durées de
  GoTo apprises écrasées le 2026-10-27 (fichier supprimé, réapprentissage).
- Branche `base_deporte` poussée le 2026-10-25 (d498846) : échelle caméra (02b83a8), firmware moteurs réécrit
  (6bb0374), rangement (`ESP/`, d498846) : déployés et essayés le 2026-10-27 (voir ci-dessus).
- Tests : `tools/run_tests.sh` (tout passe le 2026-10-25 : 177 Python, JS, Go, firmware natif). `--rapide` saute test_strategies.
- Commit `4fbf9d8` (« le tux ») poussé et **déployé sur la base** le 2026-10-19 : service `base_stk` installé
  et actif. Anciennes modifs locales de la base : `git stash` + `~/sauvegarde_base_20261019.tgz` ; stratégie
  `carre.py/.xml` (faite sur la base) non suivie, à commiter si on la garde.
- Robot pas encore mis à jour : son code n'envoie pas sa version, donc Windows Update ne le propose pas ;
  première fois par Debug > Outils > Mettre à jour la Rasp (ou `tools/deploy.sh robot`).
- Réseau (2026-10-19) : la base sort sur internet via le PC (NAT `-o wlp192s0` dans `/etc/ufw/before.rules` ;
  `ufw reload` ne recharge pas la table nat : règle ajoutée à la main avec iptables). dnsmasq de la base
  plantait au démarrage (adresse pas encore là) : `bind-dynamic` au lieu de `bind-interfaces`.
- Env uv à la racine (`pyproject.toml` : numpy, OpenCV headless, pyzmq) : `tools/run_tests.sh` lance les tests
  Python avec `uv run python` si uv est là (le python3 de ce PC n'a pas numpy). 129 tests Python OK le 2026-10-25.
- Caméra embarquée refaite (2026-10-25) : commit b3afb38 poussé sur `base_deporte`, **non essayée sur le robot**.
- Préparation des essais (2026-10-25, voir « Essais robot prévus ») : check-list, calibration auto, LiDAR hors table,
  aller() + planificateur, temps de match, boîte noire / Replay, stratégie dynamique. Commité et poussé sur
  `base_deporte`, rien d'essayé sur le robot ; un changement Go (types.go, media.go) : `./Base/build.sh` sur la base.

## Fait (récent, du plus ancien au plus récent)

### Interface web (Base/Web)
- Thèmes : STK jour (palette `#ff9300` / `#000000` / `#c2c2c8`, police Luckiest Guy), STK nuit,
  Sombre, Windows 95. Variables dans `static/css/common.css`, choix par appareil via `static/js/theme.js`
  (ou `?theme=xxx`).
- Toutes les pages migrées sur le thème ; Debug réorganisée ; icônes Lucide (sprite
  `static/icons/sprite.svg`, `icon('nom')` en JS) à la place des emojis.
- Menus déroulants thémés dans tous les navigateurs (composant de `theme.js`, le `<select>` natif
  reste la source de vérité).
- Windows 95 : boutons réduire/agrandir/fermer (décoratifs) sur les barres de titre et l'en-tête ;
  accueil = explorateur de fichiers (C:\EIRBOT, dossiers) ; page Sons = lecteur multimédia façon
  Windows Media Player (écran + visualiseur, barre de position, lecture/pause/arrêt, préc./suiv.).
  Clippy (`static/js/clippy.js`, toutes les pages, Win95 seulement, pas sur l'écran robot) : blagues,
  piques par page et sur les toasts d'erreur, sons synthétisés en Web Audio ; « Ferme-la » = muet pour l'onglet.
  Barre des tâches (`static/js/win95.js`, toutes les pages sauf écran robot) : menu Démarrer (pages,
  sous-menu Thèmes, « Arrêter Windows… » = retour au thème STK), infos système + horloge dans la zone
  de notification. Pages à fenêtres : `<section data-task="Nom" data-icon="icone">` -> une fenêtre
  à la fois, sans défilement de page (Debug : Robot / Caméras / Conso & logs / Système).
  Ascenseurs façon Win95. Icônes pixel art 16x16 colorées (dessins maison, palette Win95) :
  `static/icons/win95.svg`, généré par `tools/win95_icons.py` (une grille de lettres par icône).
  Icône aussi dans chaque barre de titre (en-tête + fenêtres, choisie d'après le titre : `TITLE_ICONS`
  dans win95.js). Icônes des boutons : icône Win95 colorée ou supprimée (table `SWAP` dans win95.js ;
  un bouton qui n'a qu'une icône la garde). Le générateur produit aussi `static/css/win95-icons.css`
  (classes `.w95i .w95i-NOM`, icônes en image de fond).
- Strat Studio : l'éditeur Blockly suit le thème (fond, grille, boîte à outils, volet des blocs,
  ascenseurs, police) via les variables `--bk-*` de `blockly.css` ; avant, boîte à outils bleu ardoise
  en dur quel que soit le thème. En Win95 : rendu de blocs « win95 » (geras à coins carrés, encoches
  et tenons rectangulaires, dans blockly.js ; l'éditeur est recréé avec ses blocs quand on entre ou
  sort de Win95), boîte à outils en arborescence avec icônes, menus déroulants / clic droit / infobulles Win95.
  Blocs recolorés dans la palette Win95 (`w95Colour`), reflet blanc / ombre noire. Page en appli Win95 :
  barre de menus fonctionnelle (Fichier, Édition, Affichage, Exécuter, ?), barre d'outils plate,
  fenêtres Éditeur / Simulation / Invite MS-DOS dans une zone grise, barre d'état (message, blocs,
  équipe), nom de la strat dans le titre. Pas de corbeille Blockly en Win95 (glisser sur la boîte à outils).
- Boîtes de dialogue Win95 (win95.js `messageBox`) : erreurs de `toast(…, 'err')` et tous les `alert()`
  (icône erreur / avertissement / information devinée d'après le texte), confirmations via
  `askConfirm()` (common.js, Promise<bool> : Oui / Non en Win95, `confirm()` du navigateur sinon).
  Fenêtre déplaçable, Entrée / Échap, son « chord ». Les erreurs émettent l'événement `stk:error` (Clippy).
- Chaque page est une application Win95 (win95.js `APPS`, par page) : titre à gauche avec icône,
  barre de menus fonctionnelle, contenu qui défile dans la fenêtre, barre d'état (champs recopiés de
  la page), cartes en cadres de groupe, pas de capitales (`fixCaps`, sigles gardés). Debug = feuille
  de propriétés « Propriétés de EIRBOT » à onglets (sections `data-task`) avec OK / Annuler / Appliquer.
- Police Win95 partout : W95FA (Alina Sava, SIL OFL 1.1, `static/fonts/w95fa.woff2` + `W95FA-OFL.txt`),
  sauf journaux / consoles en Courier New.
  `playPrev()` / `playNext()` (appelées par la page Sons) n'existaient pas : ajoutées.
- Affichage téléphone ; mode test (pas d'arrêt à 100 s) ; notifications (`toast()`) ; pastille
  « Robot hors ligne » ; versions du code dans Debug.

### Calibration odométrie + caméra sur le vrai robot (2026-10-19)
- Rotation : 10 tours demandés (cmd_vel 90°/s, 40 s) -> 10 tours + 60° réels. Entraxe firmware
  `ecartRoues` 345 -> 339,3 mm (ancien `src/common.h`, aujourd'hui `config::WHEEL_BASE_MM` ; commit e9bab55, ESP moteurs flashé depuis la base).
  Après : odométrie et caméra d'accord à 5° près sur 10 tours (avant : 55°).
- Caméra : bruit à l'arrêt 11,8 mm / 0,13° ; tag du robot bien centré (4 mm de l'axe de rotation).
  Réglages appliqués sur le robot : `vision_odom.latence_s` 0,333, `cam_sigma_mm` 11,8, `cam_sigma_deg` 0,2.
- **Défaut trouvé dans la vision** (`Base/Vision/vision_deporte/.../computePosition.py`, dépôt d'antonythiery) :
  le repère monde est lié au robot, la pose de la table y bouge quand le robot bouge, et elle est filtrée
  (`passe_bas_expo`, 0,3) -> ~0,2 s de retard -> ~290 mm d'erreur pendant une rotation à 90°/s (exact à
  l'arrêt). Explique la latence apparente 0,33 s, les 94 % de rejets de la fusion et les +19,6 % d'« erreur
  d'odométrie » de regler_fusion (diamètre des roues : NE PAS corriger sur cette base).
  Contournement **sur la base uniquement** (non poussé, sous-module modifié localement) : coefficient 1.0.
  À faire : remonter à Antony ; solution propre = filtrer la table dans le repère caméra (fixe) et
  utiliser la rotation filtrée ligne 113 (rotation brute aujourd'hui).
- Vérifié avec le coefficient 1.0 : bruit à l'arrêt σ 9,8 / 3,9 mm, 0,32° ; 10 tours -> odométrie 3609°,
  caméra 3608° ; position caméra pendant la rotation à ~8 mm de la position à l'arrêt (avant : 290 mm).
  Robot posé en (880, 10, 0), caméra (870, 38) : ~28 mm en y à confirmer ailleurs (vision_odom.repere).
- Reste : `carre` puis `tools/regler_fusion.py` (latence, rejets), test 1 m au mètre (diamètre des roues).

### Windows Update : robot proposé à tort / pas redémarré (2026-10-19)
- Le robot était déclaré en retard dès que le commit changeait (même pour des fichiers de la base) ; le
  déploiement ne redémarrait que si des fichiers avaient été copiés -> robot jamais redémarré, version
  annoncée inchangée, mise à jour reproposée en boucle. Le nouveau launcher.py avait été copié (20:33)
  sans redémarrage du launcher.
- Corrigé : robot en retard seulement si `git diff <commit du robot> HEAD -- Rasp ':!Rasp/config.json'`
  n'est pas vide ; installation « Code du robot » = redémarrage forcé (`deployRaspCode(..., forceRestart)`).
  Debug > Mettre à jour la Rasp garde l'ancien comportement (redémarre si des fichiers ont changé).

### PIN et menus de stratégie (2026-10-19)
- PIN actif sur la base (`Base/pin.txt`, droits 600) ; vérifié : POST sans session -> 401, GET libre.
- Menus de stratégie (Debug, accueil) qui « clignotaient » : la page remettait la valeur du robot toutes les
  ~1,6 s même pendant la demande de PIN / avant la confirmation du robot. common.js : `sendConfigEdit` +
  `syncSelect` (le choix est gardé 10 s ou jusqu'à confirmation, abandonné si la commande est refusée).
- Vrai clignotement STATIQUE <-> DYNAMIQUE (et caméra / LiDAR) dans Debug : la config n'arrive que dans ~1
  message d'état sur 15 ; debug.js prenait `{}` sinon. Corrigé : dernière config reçue (`window.localConfig`).

### Relance du robot après une mise à jour (2026-10-19)
- Avant : redémarrer `robot_launcher` tuait `main_robot.py`, qu'il fallait relancer au bouton 3.
- Le déploiement (`robotRestartCmd` dans winupdate.go, utilisé par Windows Update et Debug ; même commande
  dans deploy.sh) pose `~/Documents/robot_stk/.relance_apres_maj` si le programme tournait ; au démarrage,
  `Rasp/launcher.py` (`autostart_after_update`) supprime le témoin et relance le programme.
- Windows Update : avertissement (Continuer / Annuler) « le robot va redémarrer », attente du retour du
  robot avec la nouvelle version (90 s max), puis fenêtre « installée avec succès » (aussi après un
  redémarrage de la base, via sessionStorage).

### Thème de l'écran du robot (2026-10-19)
- L'écran 7" (`?mode=robot`) suit le dernier thème choisi sur un autre appareil : `setTheme()` (theme.js)
  envoie le choix à la base (`POST /api/ui_theme`, sans PIN), qui le garde dans `Base/ui_theme.txt` et le
  diffuse par WebSocket (`ui_theme`). Les autres appareils gardent leur propre thème. Go : `uitheme.go` + test.

### Démineur (2026-10-19)
- Page `/demineur` (`demineur.html/js/css`) : niveaux Débutant / Intermédiaire / Expert, premier clic jamais
  sur une mine (ni à côté), drapeau au clic droit / appui long / « mode drapeau » (tactile), clic sur un
  chiffre = découvrir autour, F2, meilleurs temps dans le navigateur. Menus Partie en Win95, tuile sur
  l'accueil, icônes Win95 `mine` et `flag`. Une défaite émet `stk:error` (Clippy, Tux).
- Idées suivantes : Solitaire (moyen), Pinball (gros : moteur physique).

### Windows Update et Tux (2026-10-19)
- `Base/Web/winupdate.go` : git fetch au démarrage puis toutes les 15 min (hors match), comparaison dépôt de la
  base / branche distante / binaire qui tourne (`buildVersion`) / code du robot (`RobotVersion`). Routes
  `GET /api/update/status`, `GET /api/update/check` (fetch, sans PIN), `POST /api/update/install`
  (`targets` : depot | base | robot, PIN), `GET /api/update/job?since=N` (journal). Installation : git pull,
  puis rsync robot (code partagé avec `/api/update_rasp` : `deployRaspCode`) et/ou `Base/build.sh` puis
  `sudo -n systemctl restart base_stk` (la page attend le retour de la base). Refus pendant un match,
  même verrou que le flash ESP. Tests : `winupdate_test.go` (vrai dépôt git temporaire).
- Page `/update` (`update.html/js/css`) : site Windows Update de 1998 en Win95, cartes en STK. Tuile sur
  l'accueil (nombre de mises à jour), entrée en haut du menu Démarrer, icône + bulle dans la zone de
  notification quand il y a des mises à jour (win95.js `checkUpdates`, `balloon`).
- `git pull --ff-only --no-rebase` partout (winupdate.go, deploy.sh) : avec `pull.rebase=true`, un pull
  échoue dès qu'un fichier est modifié.
- Tux (`static/js/tux.js`, Win95) : « Avez-vous essayé Linux ? » une fois par session (2 min 30 à 5 min 30,
  ou après une erreur) ; Oui -> proposition d'arrêter Windows ; Clippy réagit (`stk:tux`).
  `window.tuxShow()` dans la console pour le voir tout de suite.

### Règlement 2027 / Internet Explorer (2026-10-19)
- Nouvelles règles dans `docu/` (non suivies par git) : `Eurobot2027_Rules_FR.pdf` (thème Camelot) et
  règles générales 1.4 (`Eurobot_General_Rules_SR_FR.pdf`).
- Page `/regles` (`templates/regles.html`, `static/js/regles.js`, `static/css/regles.css`) : règlement 2027
  résumé, règles générales, barème, plan, calculateur de score, liens vers les PDF (route `/docu/<x>.pdf`).
  Navigation par ancre (`#jeu/points`). En Win95 : Internet Explorer (barres d'outils / adresse / liens,
  logo animé, volet Favoris, menus dans `APPS`, page « Impossible d'afficher la page »), contenu en Times.
- Images extraites du PDF dans `static/img/regles/` (~480 Ko). Icônes Win95 `ie` et `calc`, Lucide
  `book-open`, `calculator`, `arrow-right` ajoutées. Tuile sur l'accueil (« Internet Explorer » en Win95).

### Diagnostic réseau (2026-10-18)
- Nouveau test du lien base ↔ robot : allers-retours ZMQ ping / pong (`Base/Web/robotping.go`,
  `/api/robot_ping?n=30` -> moyenne, p95, max, gigue, pertes ; réponse immédiate dans zmq_client.py).
- Page : 4 mesures (base ↔ robot, navigateur ↔ base, débits), délai maximum sur chaque requête,
  seuils adaptés au robot (pics et pertes plutôt que débit). Tests réseau refusés pendant un match (409).
- Tests : Go (`robotping_test.go`) et e2e (ping avec le robot simulé, refus en match).

### Architecture (les 6 points d'amélioration)
1. **Robot = source de vérité** de l'état du match et de la config : `Rasp/core/match_state.py`
   (seul écrivain de l'état), `Rasp/core/config_store.py` (config validée, écriture atomique).
   La base applique l'instantané `robot_state` publié par le robot (`Base/Web/robotstate.go`) et
   transmet les commandes ; refus 503 si robot hors ligne.
2. **Repère unique** : `Rasp/core/frames.py` + `Base/Web/static/js/frames.js` (mêmes formules).
3. **Watchdog ESP moteurs** : battement de cœur Rasp toutes les 100 ms, arrêt moteurs après 300 ms
   de silence, trame `W` (src/ComWithRasp.*, esp_motors.py).
4. **Déploiement** : `tools/deploy.sh` (base | robot | esp | status | all, `--dry-run`), fichier
   VERSION sur le robot, `/api/version`, service `Base/systemd/base_stk.service`, rotation des logs.
5. **Tests et simulation** : `tools/robot_sim.py` (vrai code robot + faux matériel),
   `tools/check_strategy.py`, test de bout en bout base Go + robot simulé, test de toutes les stratégies.
6. **Code PIN** (`Base/Web/auth.go`) : `Base/pin.txt` ou `STK_PIN` ; STOP, lecture, écran du robot
   et base toujours libres.

### Localisation : fusion odométrie + caméra (2026-10-18)
- `Rasp/core/localisation.py` : l'ESP garde son odométrie, la Rasp tient la transformation
  odo -> table corrigée par chaque image caméra (Kalman sur la pose, latence compensée par un
  historique d'odométrie, rejet des mesures aberrantes). `robot_pos` = pose fusionnée.
- `esp_motors.goto` convertit la cible dans le repère de l'ESP ; `set_pos` remet la fusion à zéro
  (et rattrape l'arrondi entier de « S ») ; `recalage_camera` passe par la fusion (plus de « S »).
- Fin de `goto` : petit GoTo de rattrapage si la caméra a corrigé la pose pendant le trajet
  (le firmware ignore un G pendant un mouvement). Réglages dans `vision_odom` (config.json),
  `fusion: false` pour revenir à l'odométrie seule.
- Réglage automatique : le robot enregistre odométrie brute + caméra (`Rasp/utils/loc_recorder.py`,
  `Rasp/logs/localisation/`) ; `tools/regler_fusion.py` en déduit latence, bruit caméra, dérive et
  erreur d'échelle des roues, et rejoue l'enregistrement pour comparer (validé sur données synthétiques).
- Simulateur et tests : `test/test_localisation.py`, `test/test_regler_fusion.py` ; `test_esp_motors.py` (ex-`test_esp_heartbeat.py`) n'était pas lancé par
  `run_tests.sh` (écrit pour pytest) : corrigé.

### Réécriture du firmware moteurs (en cours, commencée le 2026-10-24)
- Nouveau firmware dans `ESP/src/motors/` ; l'env `Motor` le compile (C++17), ancien code supprimé
  (commit 6bb0374). **Ne pas flasher l'ESP moteurs avant d'avoir adapté `esp_motors.py`** : le
  protocole a changé (`G id x y theta`, `D id` / `A id`, `E`), l'ancien code Rasp ne marcherait plus.
- Décisions : Arduino + fonctions ESP-IDF/FreeRTOS (UART IDF, files) ; une seule tâche commande les moteurs ;
  chaque segment part de l'odométrie ; arrêt aussi en rotation si `L 1` ; profil trapèze FastAccelStepper ;
  tests PC (env `native`, Unity, 61 tests).
- Fichiers : config.h, kinematics, pose.h + odometry, goto_planner, protocol (+ LineReader, RaspWatchdog),
  wheel_driver.h + steppers, motion (machine d'états pure) + motion_task (FreeRTOS), link (UART, T à 10 Hz,
  watchdog), main.cpp. `esp_motors.py` adapté (GoTo numérotés, flottants, trames E, `ESPError` si l'ESP
  est absent, GoTo abandonné après 30 s sans réponse ; `test/test_esp_motors.py`, 11 tests).
  À flasher ENSEMBLE : firmware moteurs + code Rasp. Reste : checklist sur le robot (vérifier :
  rotation +90° vers +Y, broches 16/4 = roue droite, lignes de boot de l'ESP ignorées par la Rasp).
- Drivers MKS SERVO42D en boucle fermée CR_CLOSE (CR_vFOC : à-coups). Micro-pas 16 gardé (`config::MICROSTEPS`,
  doit correspondre au menu MStep des drivers) ; 256 refusé à la compilation (fréquence de pas trop haute).
- Un nouveau `G` pendant un GoTo le remplace (`A ancien_id` puis départ vers la nouvelle cible).
- Pas d'ESP32 sous la main pour l'instant : tout est vérifié par compilation + tests PC, essais réels plus tard.
- Tests firmware : `pio test -d ESP -e native` (dossier `ESP/test/`, lancés aussi par `tools/run_tests.sh`).
  Chaque nouveau fichier pur s'ajoute au `build_src_filter` de l'env native.

### Rangement du dépôt (2026-10-25)
- Firmware dans `ESP/` : `ESP/platformio.ini`, `ESP/src/motors`, `ESP/src/actuators`, `ESP/test`, `.clangd` /
  `.clang-tidy`. Suivis : flash depuis la base (`espProjectDir()` dans settings.go, compile dans `ESP/`),
  `tools/deploy.sh`, `tools/run_tests.sh`, Windows Update (`ESP/` = touche l'ESP). La base doit être
  recompilée (`./Base/build.sh` sur la base) pour flasher depuis `ESP/`.
  VSCode : l'extension PlatformIO ne voit le projet que si `ESP/` est ouvert comme dossier de travail.
- Supprimés : `build/` (sorties CMake commitées par erreur, désormais ignorées), `GEMINI.md`,
  `platformio-core.README.md`, `conv.py`, `include/`, `lib/`, `Base/Vision/vision_worker.py`.
- Actions 2025 vidées (noms gardés pour Blockly / stratégies / IHM, contenu « à définir (2027) ») :
  `approcheKapla`, `thermometre`, `prendreKapla`, `poseKapla`, `pousse_kapla` (actions.py) et `pose_*`
  (esp_actionneur.py). `Rasp/Vision/cam.py` (vision Kapla) n'est plus importé : à supprimer ou refaire.

### Refactor LiDAR (2026-10-25)
- `lidar_udp.cpp` envoie, à chaque tour, le minimum de chaque secteur de 5° (paquet « LDR2 », 300 octets) au
  lieu du seul point le plus proche ; code des balises supprimé (pas de localisation LiDAR).
- Décision dans `Rasp/core/obstacles.py` (pur, `test/test_obstacles.py`, 15 tests) : cônes avant / arrière,
  côtés ignorés (sauf < 130 mm -> STOP), avant + arrière -> STOP ; le délai de 1 s avant CLEAR s'applique
  maintenant aussi à l'ESP (avant : seulement à l'affichage). `lidar_thread.py` ne garde que UDP + driver.
- À vérifier sur le robot : le binaire est recompilé par main_robot.py (.cpp plus récent) ; seuils à régler.

### Matériel démarré une seule fois (2026-10-25)
- `Rasp/hardware.py` : `start(cfg)` ouvre les ESP et la caméra (appelé par main_robot.py, robot_sim, check_strategy,
  test d'intégration) ; ailleurs on lit `hardware.esp` / `hardware.actionneurs` / `hardware.camera`. Importer
  `strat.actions` ou `ihm.shared` n'ouvre plus rien. Un seul `RobotActions` (LiDAR + stratégie : `strat_loop(robot)`).
- Supprimés : `LedStrip` (utils/leds_manager.py, inutilisé), `EndOfMatchException`, `_check_time`, `toggle_lidar`,
  `is_returning`, constantes mortes. `test_integration.py` (écrit/effacé par le test) n'est plus suivi par git.
- Son coupé dans les tests et le simulateur (`audio.enabled` false ; `tools/robot_sim.py --son` pour l'entendre).

### zmq_client : table de commandes (2026-10-25)
- `_handle_msg` : table « type -> méthode » (`_on_config`, `_on_action`, `_on_actuator`...) au lieu de 180 lignes de elif.
- Commandes manuelles (cmd_vel, goto, set_robot_pos, cmd_actuator) refusées pendant un match (règlement : robot
  autonome ; un joystick égaré annulait les GoTo de la stratégie), signalé dans les journaux (au plus toutes les 2 s).
  Test : `test_6_commandes_manuelles_refusees_pendant_match`.

### Base Go découpée (2026-10-25)
- `routes.go` (881 -> 383 lignes) : pages, commandes robot, WebSocket. Sortis : `vision.go` (worker vision +
  routes /api/vision, /api/stream_usb), `flash.go` (/api/update_rasp, /api/flash_esp, flashMutex),
  `strategies.go` (liste / lecture / sauvegarde Blockly) ; `fileExists` dans settings.go.
- `zmq.go` : état allégé construit par `lightStateLocked()` (était recopié 3 fois). `gofmt` propre partout.
- Tests e2e : quand `setUpClass` échouait (ex. numpy absent côté robot simulé), la base de test restait lancée
  et occupait les ports 18080 / 15555 / 15556 (tests suivants sautés). Corrigé (`addClassCleanup`).

### Carte 3D et Strat Studio aux vraies dimensions (2026-10-25)
- Carte 3D (map.js) : table et robot = modèles MuJoCo de vision_deporte (servis par la base sous `/models/`,
  `mujocoModelsDir()` dans vision.go), lus par `static/js/mujoco_model.js` (XML + STL binaires, sans
  dépendance). Tapis de jeu texturé, bordures, pieds ; robot détaillé (31 Mo, pas chargé sur l'écran du robot).
  Boîtes de secours aux vraies dimensions si les modèles manquent. Vérifié par capture Chromium headless.
  `/models` servi SANS compression : avec, Fiber écrivait un `.fiber.gz` par fichier dans le sous-module.
- Encombrement réel du robot (modèle MuJoCo, `tools/encombrement_robot.py`) : avant 245,5 mm, arrière 102 mm
  (l'axe des roues n'est pas au centre), demi-largeur 188,2 mm, hauteur 450 mm. Dans `frames.py` / `frames.js`
  (`ROBOT_*`, `robot_corners`), testé des deux côtés. Strat Studio : robot dessiné à l'échelle (avant 320 x 370
  centré + image du robot 2025) ; tunnel de trajectoire à la vraie largeur.
- Image du robot vu de dessus dans le Strat Studio (`static/img/robot_dessus.png`) rendue depuis le modèle MuJoCo :
  `uv run --with websockets python tools/rendu_robot_dessus.py` (base lancée ; page `static/tools/rendu_robot.html`).
  À relancer quand le modèle du robot change.
- À vérifier sur le robot : X du modèle MuJoCo = avant du robot (sens de marche quand theta augmente le X).
- 11 routes appelées par le JS manquaient dans la base Go (restes de l'ancienne IHM Flask : menus Blockly vides,
  Sons, LED Studio, luminosité, Replay cassés). Recréées dans `Base/Web/media.go` : sons (liste, envoi + scp vers
  le robot, lecture, arrêt, volume), LED (`led_control`, `play_animation`, `set_brightness`, animations lues /
  enregistrées puis envoyées au robot), journaux de match (lus sur le robot par ssh). Robot : commandes ZMQ
  `led_cmd` (liste blanche) et `led_animations` ; le journal de télémétrie démarre / s'arrête avec le match
  (`Rasp/logs/telemetry/blackbox_*.csv`, jamais démarré avant). Tests Go + `test_7_commandes_led`.

### Découpage du JS (2026-10-25)
- Pas de framework ni de modules ES (122 `onclick=` dans les templates appellent des fonctions globales) : les gros
  fichiers sont coupés par sujet en fichiers classiques, chargés dans l'ordre par leur template.
  `debug.js` -> `static/js/debug/` (7), `blockly.js` -> `blockly/` (8, en defer après Blockly), `controle.js` ->
  `controle/` (8), `map.js` -> `map/` (6), menus Win95 -> `win95_apps.js`. Plus aucun fichier > 600 lignes.
- Vérification : chaque ligne de code retrouvée une fois ; captures Chromium headless identiques au pixel avant /
  après ; script qui vérifie que toutes les fonctions des attributs on* existent ; scénarios (Strat Studio :
  chargement + aperçu + simulation, Python généré identique ; carte : vue de dessus).
- Jauges de vitesse des roues (Pilotage) : entraxe 339,3 et convention du nouveau firmware (étaient inversées).
- `static/js/socket.io.js` (6000 lignes, chargé nulle part) supprimé ; la copie de `vendor/` reste (non vérifiée).
- Outil de vérification utilisé (non commité, à refaire si besoin) : Chromium headless piloté par CDP
  (`uv run --with websockets`), base locale sur des ports libres (`STK_HTTP_PORT=28080`...).

### Caméra embarquée : ArUco réutilisable + optimisé Pi 4 (2026-10-25)
- `Rasp/Vision/cam.py` (2025, inutilisé, valeurs en pixels codées en dur) supprimé, remplacé par :
  - `core/vision_geom.py` (pur, `test/test_vision_geom.py`) : modèle caméra (intrinsèques + distorsion OpenCV +
    montage sur le robot), pose d'un tag dans le repère robot (X avant, Y gauche, Z haut). Pas de PnP libre :
    orientation imposée (`vertical` = 2027, normale horizontale ; `horizontal` = 2025), LM sur la reprojection
    des 4 coins, z connu / inconnu / liste de hauteurs, rotation du tag dans son plan essayée. Le trapèze
    donne bien l'angle : bruit 0,5 px sur les coins -> < 3° et < 5 mm à 50 cm sur une image (médiane ensuite).
    ~0,3 ms par tag sur PC : pas besoin de C++ (la détection est déjà du C++ dans OpenCV).
  - `Vision/aruco.py` : `DetecteurAruco` (recherche sur image réduite, coins affinés en pleine résolution,
    fenêtres de suivi, 2 seuillages, 2 threads OpenCV ; « ArUco 3 » désactivé : coins faux de 5-7 px) et
    `VisionAruco` = `hardware.vision` (thread à la demande ; `mesurer(ids, n)` = médiane, `derniere()`,
    `PoseTag.distance / .y / .ecart_angle / .point_devant(d) / .vers_table(pose)`). Test sur images
    synthétiques `test/test_vision_aruco.py` (OpenCV, coins à 0,25-0,5 px).
  - `utils/sensors/camera_libcamera.py` : flux YUV420 (gris = plan Y, sans conversion), flux d'affichage séparé
    converti seulement si regardé, rotation 180° par le capteur, `queue=False`. Webcam PC si `camera.webcam`.
  - `Vision/mjpeg_streamer.py` : une image encodée par image caméra (avant : la même 2 fois), `?aruco=1` dessine
    les tags (active la détection), `/snapshot` = gris pleine résolution.
  - `tools/calibrer_camera_robot.py` : capture des photos de damier via `/snapshot` + calibrateCamera
    -> `camera.intrinseques` (validé sur images synthétiques).
- Image rosée : l'ancien code demandait « BGR888 » (= octets R,G,B dans picamera2) puis inversait : l'ordre
  final était a priori correct. Avec YUV420 la question disparaît ; si c'est encore rosé, ce n'est pas une
  inversion mais un module NoIR / mauvais réglage -> `camera.tuning` (ex. `imx219_noir.json`).

### Préparation des essais : évitement, check-list, calibration, temps, replay, stratégie dynamique (2026-10-25)
- **LiDAR hors table** (`core/obstacles.py`) : avec une pose fiable (`shared.pose_fiable` : set_pos fait ou
  caméra acceptée, incertitude < 150 mm), les secteurs dont le point tombe hors table (moins `lidar.marge_table_mm`)
  sont ignorés : plus d'arrêt pour les gens au bord. `lidar.montage` (x, y, angle, sens) sert aussi à la décision
  avant/arrière (défaut = comportement d'avant ; l'ancien `lidar.angle_offset_deg: -90`, lu nulle part, a été
  retiré). Points restants publiés (`shared.lidar_points`, repère table) : carte, planificateur, boîte noire.
- **Commandes manuelles pendant un match** : déjà refusées par `zmq_client.MANUAL_COMMANDS` (la ligne « À faire »
  était périmée) ; `calibration` ajoutée.
- **Check-list avant match** (`core/preflight.py`, 1 Hz dans `sys_info.checks`, `static/js/checklist.js`) : ESP
  moteurs (trames), actionneurs, LiDAR (mode, tours), caméra zénithale, batterie, stratégie, **position de départ**
  (caméra vs premier `set_pos` de la stratégie, symétrie comprise), tirette, mode test, caméra embarquée, temp.
  Accueil / écran 7" : résumé + problèmes ; Debug > Robot : tout.
- **Calibration automatique** (`strat/calibration.py`, carte dans Debug > Robot) : recalage, 2 carrés, rotations,
  lignes droites, puis analyse sur le robot (`core/reglage_fusion.py`, extrait de `tools/regler_fusion.py` qui
  l'importe) ; résultat dans Debug avec « Appliquer » (vision_odom.*) et facteurs diamètre / entraxe firmware.
- **aller(x, y, θ)** (`strat/actions.py`, bloc « Aller (évitement) ») : `core/planif.py` = grille 30 mm, obstacles
  gonflés du demi-encombrement (215 mm), surcoût autour (heat map), adversaires de la caméra zénithale + position
  prédite, points LiDAR, `planif.obstacles` (fixes, à remplir pour 2027), A* + lissage. Un GoTo par segment,
  replanifié à chaque point de passage et quand l'ESP s'arrête. Chemin + carte de coûts envoyés à la carte 3D
  (`map/plan.js`). ~6 ms par plan sur PC. Adversaires : `vision_deporte_worker.py` publie les tags 1-10 (sauf 2)
  dans `vision_update.adversaires` (base : `VisionPose.Adversaires`), seulement quand notre robot est vu.
- **Temps de match** (`core/temps_match.py`) : durée d'un GoTo = t0 + d/v + rotation/w, appris sur les vrais GoTo
  (`logs/durees_goto.jsonl`). `retour_fin(x, y, θ, marge)` : avant chaque déplacement, s'il ne reste plus que le
  temps de rentrer, `RetourFin` interrompt la stratégie et `main_strat` fait rentrer le robot (aussi quand la
  stratégie finit plus tôt). `si_temps(s)` : bloc « S'il reste le temps de faire N s ».
- **Caméra embarquée** : `aligner_tag(ids, distance_mm)` (bloc « S'aligner sur le tag »), mesure à l'arrêt, recule
  si le décalage latéral est grand, `approche_reussie` ; bouton « Tags » sur le flux embarqué de Debug.
- **Boîte noire** (`utils/telemetry_logger.py`) : `match_*.jsonl` (trames 10 Hz : pose, caméra, adversaires, LiDAR,
  évitement, incertitude ; événements goto / plan / retour / tag / objectif). Page Replay réécrite : bon repère
  (l'ancienne dessinait X sur 3000 mm), robot à ses vraies dimensions, fantôme caméra, adversaires, LiDAR, chemin,
  liste d'événements cliquable ; lit encore les anciens `blackbox_*.csv`.
- **Stratégie dynamique** (`core/decision.py`, `robot.jouer(objectifs)`, exemple `strategies/demo_dynamique.py`) :
  objectifs écrits à la main (pose, points, durée, proba, prérequis, action), ordre décidé en match : points espérés
  par seconde sur une suite de 2 objectifs (actualisée), temps restant et retour compris, proba baissée près de
  l'adversaire et après un échec.
- `strat/__init__.py` ne réexporte plus rien (importer `strat.calibration` chargeait tout le robot).

### Navigation : planificateur sur la base + suivi de trajectoire (2026-10-25, soir)
- **Base** : `Base/Planif/planif_worker.py` (lancé / relancé par `base_stk` : `Base/Web/planif.go`, prise PUB dédiée
  5557, `STK_NO_PLANIF=1` pour ne pas le lancer). Il reçoit caméra zénithale (adversaires + **pierres**), télémétrie,
  points LiDAR, demandes `nav_demande` / `nav_fin` du robot ; renvoie `plan` à 10 Hz (relayé au robot et à la
  carte 3D) et `carte_planif` à 2 Hz (carte de coûts, trajectoires prédites, pierres). Logique :
  `core/navigation.py` (même code que le secours du robot).
- **Prédiction** (`core/suivi_adversaire.py`) : Kalman vitesse constante par tag adverse, vitesse amortie au-delà
  d'1 s, incertitude croissante (plafonnée à 500 mm).
- **Planification** (`core/planif.planifier_temps`) : A* dont le coût est une durée (distance, surcoûts, rotations) ;
  à l'heure de passage prévue, zone interdite autour de la position PRÉDITE de l'adversaire (rayon + 0,5 x
  incertitude plafonnée à 100 mm) + surcoût autour : le robot passe derrière un adversaire qui traverse. Lissage
  vérifié à l'heure réelle du chemin lissé. Pierres = rectangles orientés 320 x 110. Hystérésis : un chemin se CRÉE
  avec 50 mm de tampon et se GARDE sans tampon tant qu'il est valable et qu'un autre ne fait pas gagner 15 %.
  Base : ~15 ms par plan.
- **Vision** : pierres = tag 13 face vers le haut, pose calculée par détection (computePosition n'en garde qu'une par
  numéro) ; `VISION_TAG_PIERRE_MM` (50 par défaut, **à mesurer**), `VISION_PIERRE_AXE_TAG_DEG`.
- **Robot** (`strat/actions.py : aller`) : plan de la base s'il a moins de 0,4 s, sinon planificateur embarqué ;
  `planif.execution = "suivi"` : suivi continu (`core/suivi.py`, pure pursuit régulé, consignes `V` à 20 Hz, pose
  extrapolée entre deux trames T, ralentit en virage / près d'un point LiDAR devant / près de l'adversaire), puis
  GoTo final précis ; `"goto"` : un GoTo par segment (ancien comportement). L'évitement LiDAR de l'ESP (L) reste
  actif en mode vitesse (vérifié dans `motion.cpp`).
- Simulateur : le faux ESP exécute les consignes `V` (rampe, arrêt sans consigne en 500 ms) ; `check_strategy`
  force `execution = "goto"` (déplacements instantanés).
- Essai de bout en bout fait sur PC (binaire base + worker + messages caméra / robot simulés) : 29 plans en 3 s
  reçus sur le canal du robot, contournant adversaire et pierre.

### Vidéo de simulation, piles de pierres (2026-10-25, nuit)
- `tools/video_simu.py` (`uv run tools/video_simu.py -o simu.mp4`) : vidéo de dessus avec le vrai planificateur et le
  vrai suivi (monde simulé : robot, adversaire en allers-retours, caméra, LiDAR, piles de pierres). Le décor est
  vérifié avec le planificateur (pas de couloir trop étroit).
- Corrigé grâce à elle : points LiDAR déjà expliqués (adversaire suivi, pierre connue) ignorés comme obstacles
  fixes (`Navigateur.points_inexpliques`) ; robot bloqué devant un obstacle -> il tourne vers le chemin au lieu de
  rester figé (`suivi.py`) ; adversaire gardé à sa dernière position prédite au-delà de l'horizon (sinon un chemin
  lointain passait à travers un robot arrêté).
- **LiDAR dans la balise (~430 mm)** : il ne voit que les balises des autres robots (et les gens), jamais les
  pierres (caméra seule). Mesures de centre à centre -> seuils recalés : `lidar.seuil_mm` 550 (avant / arrière ;
  avant : 350, contact avant l'arrêt), `lidar.proche_mm` 420 (tout autour ; avant : 130) ; un point LiDAR = un robot
  de 200 mm de rayon pour le planificateur ; le suivi s'arrête à 500 mm d'une balise (couloir 2 x 400 mm).
  **À vérifier en premier demain** (évitement), à copier dans le config.json du robot.
- Pierres empilées : `nb` = hauteur du tag / 110 mm (vision -> base -> carte 3D : pile de nb boîtes + nombre,
  dessinée depuis `vision_update`, même sans planificateur). **Vérifier le signe de z** sur la vraie caméra.

### Intégration sur le robot (2026-10-27)
- Firmware moteurs : T à 10 Hz, S, E, watchdog W OK. Mouvement réel : avance dans le sens de theta, +90° tourne
  vers +theta (caméra d'accord à ~10 mm) -> brochage 16/4 = roue droite et sens des roues **validés**.
- Check-list : ESP x2, LiDAR, caméra zénithale OK ; batterie / tirette / départ en avertissement comme attendu.
- Fusion : sans `set_pos`, la caméra est rejetée (odo de démarrage (200, -1200), 2 m d'écart) ; après `set_pos`
  proche, elle suit la caméra. Points LiDAR publiés en repère table seulement après `set_pos` (pose fiable).
- Match à blanc `demo_dynamique` (moteurs sans puissance) : 4 objectifs, plans de la base, retour de fin,
  boîte noire lue par la base (Replay). Chaque nouvel objectif démarre sur le plan embarqué puis bascule sur
  celui de la base (plan de la base pas encore arrivé) : normal mais visible dans les journaux.
- `aller()` réel (stratégie `essai_aller`, depuis la pose actuelle) : `goto` OK (écart final 10-20 mm, 6° au
  retour, rattrapages caméra de 59-79 mm en route -> odométrie pas calibrée) ; `suivi` à 300 mm/s OK (un arrêt
  LiDAR « tout près » puis reprise). Robot : `planif.v_max_mm_s` et `v_nominale_mm_s` 300 (dépôt : 700).
- Caméra embarquée : 10 images/s avec ArUco, image rosée = module **NoIR** -> `camera.tuning: imx219_noir.json`
  (couleurs correctes).
- Watchdog ESP : 2 déclenchements au démarrage du programme (init caméra / écran), aucun ensuite ni en match.
- Pendant une rotation sur place, le point suivi (odo et caméra) s'est déplacé de ~40 mm : à revoir (patinage ?
  tag décentré ? centre de rotation).
- Batterie : **pleine vers 18,8 V** -> seuils baissés : alerte < 17 V, avertissement / rétablissement > 17,5 V
  (`core/preflight.py`, utilisés aussi par `ihm/tasks.py`).
- Calibration auto : le recalage de départ refusait l'écart (odo remise à (200, -1200) au redémarrage) ->
  `recalage_camera(force=True)` (médiane caméra = pose connue). Essai ensuite bloqué : un GoTo annulé par l'ESP
  (obstacle LiDAR) est relancé **sans fin** hors match (78 fois) ; calibration arrêtée. **Le robot glisse
  beaucoup** sur cette table : résultats de calibration / facteurs firmware à prendre avec prudence.
- Caméra zénithale perdue quand l'écran de la base est éteint / capot fermé : la fenêtre MuJoCo faisait avorter le
  worker vision (assertion GLFW, aucun écran). `vision_deporte_worker.py` : viewer ouvert seulement si un écran
  DRM est « connected » (`ecran_branche`) ; pour revoir la fenêtre, brancher l'écran puis redémarrer base_stk.
- Luminosité des LED enregistrée : `leds.luminosite` (config du robot, 0..1 ; curseur Debug 100 % = 0,5), relue
  par `led_service.py` au démarrage ; avant, toujours 0,1 (20 %) au redémarrage. Anciennes clés `leds.*` (ws281x) retirées.
- Alias ssh du robot : `ssh robot` (192.168.10.89).
- **LiDAR compte en sens horaire** : `lidar.montage.sens: -1` (objet en (1000, 900) retrouvé à ~80 mm, sa face avant).
- Essai 1 m au mètre (odométrie seule) : **1 000 mm réels pour 1 000 d'odométrie** -> diamètre des roues juste ;
  la caméra zénithale annonçait ~1 053 mm : **échelle de la vision ~5 % trop grande** (à corriger côté vision,
  `tools/calibrer_camera.py`). Ne PAS appliquer le facteur diamètre ×1,057 proposé par la calibration auto.
  Le robot dévie vers la gauche (~9 cm et 4,5° sur 1 m) : dérive de cap ~15°/m mesurée par la calibration.
- Calibration auto (tiers du milieu, 400 mm) : réglages vision_odom appliqués sur le robot (latence 0,068 s,
  cam_sigma 29 mm / 1,05°, odo_sigma...), `dispersion_max_mm` 60. Firmware : `G id x y theta [facteur]` (vitesse
  et accélération × facteur), calibration à 30 % ; modèle de temps de match : seuls les GoTo pleine vitesse.
  Deuxième calibration (lente) faussée : le robot a roulé sur un câble. **Troisième (lente, propre, 22:16)** :
  latence 0,064 s, bruit caméra 14,4 mm / 0,37°, rotations odo +0,9 % (entraxe 339,3 -> ~342,5 possible, la
  rotation caméra ne dépend pas de l'échelle), distances caméra +3,9 % (échelle de la vision), dérive de cap
  13°/m. Réglages vision_odom de cette calibration appliqués sur le robot (seulement là, pas dans le dépôt).
  Dérive de cap : 4,5° sur 1 m = ~2,7 % d'écart entre roues gauche / droite -> vérifier les roues (diamètre,
  bandages, parallélisme) ; sinon diamètre par roue dans le firmware.
- **Mécanique (diagnostic de l'équipe)** : roues de même diamètre ; moyeux et supports moteur qui plient légèrement ->
  glissement énorme (35° de rotation pendant une ligne droite de 1 m). Pièces à refaire en alu. **Plus d'essai de
  calibration avant** : aucune mesure odo / caméra n'est exploitable avec ce glissement.
- **Échelle de la vision corrigée** : tags de table de 96 mm (vision_deporte les déclare à 100) ->
  `TAILLE_TAG_TABLE_MM` dans `vision_deporte_worker.py` (env `VISION_TAG_TABLE_MM`), explique les +4 %.
  Caméra à 1 550 mm au-dessus de la table (mesuré) ; la vision en calcule ~1 507 (`hauteur_camera_mm` dans
  `/api/status` du port 8082) : écart -2,8 % = focale de la calibration caméra et/ou point de référence (centre
  optique sous le haut du boîtier) ; n'affecte pas les distances sur la table. Taille du tag robot (70 mm) non vérifiée.
- Script d'essai : un GoTo interrompu par le LiDAR a été pris pour une arrivée -> le robot est sorti du tiers du
  milieu. Toujours vérifier l'arrivée (position) avant l'étape suivante.
- GoTo hors match bloqué par un obstacle : abandonné après 20 s (`MANUEL_RELANCES_S`, avant : sans fin).
- Watchdog ESP déclenché si un match démarre pendant l'ouverture de l'écran local (Python bloqué > 300 ms).
- Debug > Robot : bouton **« Odométrie = caméra »** (commande zmq `recalage_camera`, refusée en match).

### Vinyle de la table posé (2026-12-05)
- Tags de table officiels de **100 mm** : `TAILLE_TAG_TABLE_MM` remis à 100 (commit f222fd1), copié sur la base
  par scp (la base n'a pas accès à GitHub : `git pull` y échoue). Robot sur patins : calibration à refaire.
- Vision de la base plantée au démarrage : `uv run --with pyzmq` voulait joindre pypi (base sans internet) ->
  `offline = true` dans `~/.config/uv/uv.toml` de la base. Puis caméra non ouvrable : `based` n'est pas dans le
  groupe `video` (l'accès venait de la session graphique, absente) -> `sudo usermod -aG video based` à faire.
- Horloge de la base fausse (27 oct. au lieu du 5 déc.) : à remettre à l'heure (pas de NTP sans internet).
- PC : `stk.eirbot` ne se résolvait pas. NetworkManager `LAN-Maison` : `ipv4.dns-search ~eirbot` ajouté ;
  l'interface varlink de systemd-resolved était bloquée -> `/etc/hosts` du PC (stk/base/robot.eirbot).
- **Essai 1 m (patins, vinyle)** : odométrie ESP 997,7 mm pour **989 mm réels** (+0,9 %, sous le seuil de 1 %) ;
  caméra 1 037 mm (**+4,9 %**) ; cap : odo +1,2°, caméra -0,8° (à recouper). GoTo d'approche : 50 mm trop loin.
  Cause probable côté vision : `computePosition` ne tire l'échelle QUE du tag robot (70 mm déclarés,
  `detectArucos.py`, posé à 450,4 mm) ; les tags de table ne fixent que l'origine et l'orientation, leur taille
  (96/100) ne change presque rien aux distances (l'explication « 96 mm » du 2026-10-27 était fausse).
  Tag robot mesuré : 70 mm, à 453 mm (OK) -> ce n'est pas lui. Diagnostic ajouté : `distances_tags_table_mm` dans
  `/api/status` (8082) : distances entre tags de table vues par la caméra = +1,5 à +6 % des positions de
  `tools/utils.py` (20-22 : 849 pour 800, 21-23 : 812). Attention : `mean_robust` modifie en place les positions de
  `allPoses` (origine estimée par chaque tag, qui divergent de ~90 mm). Reste à mesurer l'écart réel des tags sur
  le vinyle : 20-21 = 1 798, 20-22 = 800 (conforme).
- **Calibration de l'objectif refaite** (mire ChArUco A4 tenue près de la caméra, page http://stk.eirbot:8082/calib,
  `Base/Vision/calibrer_objectif.py`, 23 images, RMS 0,74 px) : presque identique à l'ancienne (fx +0,7 %, cy
  corrigé pour l'image tournée de 180°). Fichier `cameraParams.npz` du sous-module, **sur la base seulement**
  (anciens sauvegardés à côté + `~/cameraParams_avant_20261205.npz`). L'objectif n'expliquait pas les 5 %.
- **Cause réelle** : distances déduites de la taille apparente des tags (bords détectés ~1,2 px à l'intérieur :
  tags de table vus à 97,5 mm). **Nouvelle pose du robot** `Base/Vision/pose_table.py` (+ `test/test_pose_table.py`) :
  caméra par les 16 coins des tags de table (solvePnP, coins sous-pixel), tag robot projeté sur le plan Z = 453 mm.
  Caméra calculée à 1 542 mm (mesurée ~1 540). Bruit à l'arrêt 0,1 mm (ancienne : 3-7 mm). Essai 1 m (odo réf.) :
  **nouvelle +0,3 %, ancienne +7,2 %**. En service : `VISION_METHODE=table` (défaut ; `historique` pour revenir),
  `/api/status` donne les deux (`table`, `historique`, `table_infos`). Côté du tag robot vu 63-68 mm (70 réels :
  biais des bords + flou au bord de l'image ?) : sans effet sur la position, à comprendre.
  Positions des tags de table dans `pose_table.TAGS_TABLE` : 20 (600,-900), 21 (600,900), 22 (1400,-900), 23 (1400,900).
  Adversaires et pierres : encore par computePosition (échelle +5-7 %) -> à porter sur pose_table.
  Cap : sur l'essai, caméra -2,6 à -3,5° de rotation, odo -0,1° : à recouper.
- **Calibration lente de la fusion avec la nouvelle vision** (carré 400 mm autour de (983, 155), 157 s, 2 543 images) :
  latence 0,075 s, bruit caméra **0,23 mm / 0,10°**, rotations odo +0,43 %, distances caméra/odo +1,25 %
  (contredit l'essai 1 m : -0,6 % ; réglet : odo +0,9 %) -> **facteurs firmware NON appliqués** (diamètre x1,0125,
  entraxe x1,0168). Réglages vision_odom appliqués sur le robot (seulement là) : latence 0,075, cam_sigma 2 mm /
  0,2°, odo_sigma 12,5 mm/m, 0,87°/m, 1,53°/tour, latence_sigma 0,01. Rejeu : 0,9 % de rejets.
  Résultat de la calibration : seulement sur la page Debug (pas dans launcher_debug.log) ; recalcul hors ligne :
  `reglage_fusion.analyser` + `calibration.resume` sur `logs/localisation/loc_*.csv` après le dernier `s`.
- **Mètre en X au réglet** ((496, -4) -> (1505, 1), pleine vitesse) : réel **1 010 mm**, caméra (pose_table)
  **1 009,3 (-0,07 %)**, odo 1 004,1 (-0,6 %), ancienne vision 1 060,6 (+5 %). Odo : -0,6 % en X, +0,9 % au premier
  mètre en Y -> variation d'un essai à l'autre (glissement aux accélérations), moyenne ~0 : **diamètre des roues
  gardé**. Cap : caméra -1,8°, odo -0,4° sur le mètre (même écart qu'en Y) : à comprendre.
- **Mètre en Y au réglet** ((998, -624) -> (1040, 356)) : réel **982 mm**, caméra **980,9 (-0,1 %)**, odo 1 000,2
  (+1,9 %). La caméra voit le robot tourner de -6,6° et dériver de 42 mm vers X+, l'odo rien (cap constant) :
  glissement d'une roue en pleine vitesse ? -> **la caméra (pose_table) est validée au réglet en X et en Y**.
- **Fusion bloquée après ce glissement** : avec cam_sigma 2 mm la caméra était rejetée pour toujours (la variance
  ne grandit qu'en roulant). Corrigé (7e4863c, déployé sur le robot) : variance x `inflation_rejet` (1,3) à chaque
  image hors de la porte ; test `test_reprise_apres_glissement`.
- **Glissement selon la vitesse** (`tools/essai_metre.py`, mètre en Y (1000,-600) -> (1000,400), caméra = référence ;
  `vitesse` du GoTo manuel = facteur vitesse ET accélération de l'ESP) :
  | vitesse | odo / caméra | rotation non vue par l'odo |
  | 1,0 | +2,0 % | 7,1° |
  | 0,5 | -1,0 % | 3,2° |
  | 0,3 | -1,4 % | 2,1° |
  Pleine vitesse : les roues patinent (odo trop longue, robot qui tourne à droite). Lent : reste un biais
  systématique, odo -1,2 % (= diamètre x1,012, comme la calibration lente) et ~2°/m vers la droite (roue gauche
  ~1,2 % plus « grande » que la droite, ou un patin qui frotte d'un côté).
- **Firmware moteurs flashé (8f966dc)** : `DRIVE_ACCEL_MM_S2` 750 -> 450, début de rampe progressif
  (`setLinearAcceleration`, `LINEAR_ACCEL_MM` 20), les deux roues réglées puis lancées coup sur coup (l'équipe voyait
  les moteurs démarrer en décalé). Même mètre : **1,0 : -0,77 % / 3,2° et -0,73 % / 3,3°** (avant : +2,0 % / 7,1°) ;
  0,3 : -1,42 % / 1,5°. Reste ~1,5°/m et -1,4 % à basse vitesse (biais mécanique / diamètres) et ~2° de plus en
  pleine vitesse (glissement résiduel). `deploy.sh esp` relance maintenant le programme après le flash.
- **Rotation sur place** (`tools/essai_rotation.py`, quarts de tour en (1000, 0)) : 5 tours à 0,3 : odo/caméra
  **+0,19 %** ; 2 tours à 1,0 : +0,27 % -> **entraxe juste** (339,3, x1,002 au plus), pas de glissement en rotation.
  Centre stable : le tag décrit un cercle de ~3 mm (tag à ~3 mm de l'axe), aucune dérive. La rotation ne voit
  presque pas une différence de diamètre gauche/droite (1 % -> ~1 mm de décalage du centre).
  -> Les ~1,5°/m vers la droite en ligne droite lente viennent d'un écart de diamètre gauche/droite (~0,9 %) ou d'un
  patin qui freine d'un côté ; le -1,4 % de distance, du diamètre moyen.
- **Roue gauche qui freine** (robot poussé à la main, moteurs coupés : la roue gauche s'arrête plus vite et le
  robot pivote à gauche). N'explique pas directement la dérive à droite en roulant (les pas à pas imposent la
  rotation), mais signe d'une roue gauche pas saine (roulement, moyeu qui frotte, roue voilée / axe de travers,
  cf. moyeux qui plient en octobre) -> diamètre effectif différent possible. **Décision : mécanique d'abord, pas de
  diamètre par roue dans le firmware tant que la roue n'est pas réparée.**
  Explication de l'équipe : **le robot est plus lourd à gauche** (pas fini, poids pas équilibré) -> plus de charge
  et de frottement sur le patin gauche. La répartition du frottement entre patins change donc encore : **les
  réglages fins d'odométrie (diamètre par roue, dérive de cap) sont à refaire quand le robot sera fini et équilibré.** Solution robuste : échelle tirée des positions connues des
  tags de table (homographie du plan), indépendante des tailles.

### A* et stratégie dynamique retirés (2026-12-07, à la demande de l'équipe)
- Supprimés : `core/planif.py` (A*), `navigation.py`, `suivi.py` (suivi de trajectoire), `suivi_adversaire.py`
  (Kalman), `decision.py` ; `aller()`, `jouer()` et le plan dans `strat/actions.py` ; stratégies `demo_dynamique`,
  `essai_aller` ; `Base/Planif/`, `Base/Web/planif.go` (prise ZMQ 5557, messages plan / carte_planif) ; section
  `planif` de config.json ; bloc Blockly « Aller (évitement) » ; chemins et carte de coûts sur la carte 3D
  (`map/plan.js` -> `map/vision.js` : adversaires et pierres vus par la caméra seulement) ; mode de stratégie
  STATIQUE / DYNAMIQUE (`strat_mode`) : la stratégie est le fichier choisi (`static_strat`) ; `tools/video_simu.py`
  et Pillow. Tests correspondants supprimés ; `test_deplacement_dynamique` -> `test_retour_fin` (goto + retour).
- Gardés : `goto()` + arrêt LiDAR de l'ESP, modèle de temps de match (`temps_match.py` : `retour_fin`,
  `si_temps`, durées apprises ; `executer_retour` fait maintenant un `goto`), suivi des adversaires vus par la
  caméra (`shared.adversaires`, boîte noire / Replay). Replay sait encore afficher les `plan` des anciennes boîtes noires.
- 165 tests Python, JS, Go, firmware OK. Section « Navigation » ci-dessus : historique, ce code n'existe plus.
- Déployé le 2026-12-07 (base et robot).

### Premier match à la main (2026-12-07, 22:16, `Pousse_1M` JAUNE)
- Tirette OK après retrait du BAU soft ; stratégie entière en 30 s, retour de fin lancé à 69,8 s restantes ;
  vidéos OK (1 547 images chacune, 0 perdue, 91 + 98 Mo).
- Départ : pose nominale utilisée (pas « pose caméra gardée ») : le programme venait d'être relancé, la fusion
  n'avait pas de pose (200, -1200 par défaut) ; le robot avait été placé avant par « Aller au départ », la caméra
  le voyait à (1000, -1301, 90,2°) = pose nominale, donc sans effet. Idée : initialiser la fusion par la caméra
  dès que le robot est vu immobile hors match.
- **Caméra perdue à pleine vitesse** (flou) : trous de 1,5 à 2,5 s pendant les grands GoTo (0,7-1,4 m) ; retour :
  arrivé à (1049, -1297) au lieu de (1000, -1300), odo seule (38 mm d'erreur, glissement). Caméra revenue 3 s après
  l'arrêt, puis **refusée 4 s par la fusion** (odo_sigma 2,6 mm/m mesuré à vitesse 0,3 : trop optimiste à pleine
  vitesse). Corrigé : `odo_sigma_mm_par_m` 15 (config du robot) ; le rattrapage de fin de GoTo attend une image
  caméra prise à l'arrêt (`vision_odom.attente_camera_s`, 0,6 s). À revoir : exposition de la caméra (flou),
  bruit d'odométrie fonction de la vitesse dans la fusion.

### Pose réelle envoyée à l'ESP (2026-12-08) — base du suivi de ligne
- Nouvelle commande `C dx dy dtheta` (protocol.h) : correction odo -> table de la fusion, envoyée par la Rasp
  (`esp_motors.envoyer_correction`) à chaque trame T si elle a changé, et au moins 1 fois/s ; remise à zéro
  par `S` (la Rasp renvoie aussitôt la sienne). L'odométrie ESP n'est pas touchée (T et G restent en repère odo).
- ESP : `MotionController::tablePose()` = pose réelle à chaque cycle (`applyTransform`, pose.h). Tests natifs
  (67 OK) + test Rasp `test_correction_envoyee_a_l_esp`.
- Suivi de ligne (pure pursuit en vitesse, sur tablePose) : **codé par l'utilisateur** ; Claude relit et propose.
  2026-12-10 : interface écrite (`ESP/src/motors/line_follower.h`), `line_follower.cpp` à implémenter par
  l'utilisateur, fonction par fonction ; ensuite tests natifs, puis branchement dans `MotionController`.
  2026-12-10 : `line_follower.cpp` écrit par l'utilisateur et relu (toutes les fonctions justes). Simulation
  (pose parfaite, dérive 3°/m, 1,55 m) : 3-5 mm d'écart à l'arrivée (122 mm avec le GoTo), départ de travers
  (100 mm, +20°) rattrapé en 4 s. Rampe appliquée en dernier dans speed() (sinon cos(alpha) cumulé bridait
  la vitesse). Tests `ESP/test/test_line_follower/` (18, dont robot simulé avec dérive 3°/m ; vérifiés en
  réintroduisant les 7 erreurs du TD : toutes détectées), ajouté à l'env native. Pas commité.
  2026-12-13 : branché (TD) : GoTo entier en repère table (cible G reconvertie avec C, planner sur
  tablePose), Drive en marche avant suivi en vitesse (follower_ + run), rotations et marche arrière en
  move(). Tests test_motion adaptés (arrivée à 3,5 mm près, 2 move au lieu de 3) + test de rattrapage
  d'une correction en route ; commité (a5dc2d5). Facteur de vitesse de G appliqué au suivi
  (v_max 1000 mm/s x facteur, accel/decel 450 x facteur) + test ; 88 OK. Reste : flash + essai robot.
  Marche arrière (TD) : `start(a, b, true)`, robot virtuel retourné de 180° (v changé de signe, omega
  inchangé) ; tous les Drive passent par le suivi, move() ne sert plus qu'aux rotations. 92 tests OK.
- **Pas encore déployé** (robot éteint) : `tools/deploy.sh esp motors` PUIS `tools/deploy.sh robot` (une Rasp
  à jour avec l'ancien firmware ferait répondre « E commande inconnue » à chaque C).

### Match complet du 2026-12-08 soir (Pousse_1M, BLEUE) — réussi
- Calibration au coin (rms 1,8 mm), départ à 4 mm / +0,9° (corrections de cap qui ne divergent plus), tirette,
  6 GoTo, retour à 64 s restantes, arrivée à (1001, 1300, 90,2°), vidéo enregistrée et convertie.
- Le robot vire à pleine vitesse : 1er GoTo de 1,55 m arrivé 122 mm à côté (~3°/m), rattrapage de 5 s.
  Idée : découper les longs GoTo (~500 mm) pour que la caméra recorrige en route.
- Un rattrapage de 25-30 mm coûte ~4 s (deux grandes rotations).
- Cap caméra en mouvement : jusqu'à 6-7° d'écart (21-25 s), accepté par la fusion -> BNO.

### Départ à -94° au lieu de -90° (2026-12-08)
- « Aller au départ » : corrections de cap qui divergeaient (+0,7 -> -1,7 -> +4,1 -> -3,1°). Cause : un GoTo de
  correction vers un point à 1-2 mm fait tourner l'ESP jusqu'à 90° pour lui faire face, avancer 1 mm, retourner
  (`goto_planner.cpp`, MIN_DRIVE_MM = 1) : grandes rotations qui glissent. Correctif : position déjà bonne
  (< 5 mm au départ, < rattrapage_mm en fin de GoTo) -> rotation sur place seulement (`depart.correction_xy`).
- Calibration au coin du soir : 1er essai raté (rms 200 mm, salle très sombre ?), 2e OK (446 mm, rms 2,8).

### Replay : vidéo, tapis, robot (2026-12-08)
- Page Replay : vidéo du match à côté de la carte (avec interface / brute, champ « décalage »), calée sur
  le départ (vidéo lancée ~0,4 s après), trouvée par l'heure (±120 s) ; tapis 2027 et robot vu de dessus ;
  **robot tourné de 90° corrigé** (rotation de la toile). Vidéos réencodées en H.264 par ffmpeg après le
  match (mp4v illisible par les navigateurs, et 10 fois plus léger) ; `<nom>.json` = heure de la 1re image ;
  `Base/Web/videos.go` (`/api/videos`). Les 3 vidéos existantes converties.
- **Horloges fausses** constatées : base 19 h en retard, robot 14 min derrière la base (onglet ouvert avant
  le redémarrage de la base : l'heure n'était envoyée qu'une fois par onglet). Remises à l'heure ; le
  navigateur envoie maintenant l'heure à chaque page (theme.js v8).
- Liste des événements : prend toute la hauteur libre (graphes réduits, hauteur fixe) ; clic gauche sur la carte
  ou la vidéo = plein écran,
  re-clic (ou Échap) = retour en petit. Thème win95 : un .card-title devient le titre du cadre (remonté sur
  la bordure) : « Événements » a un titre local. Validé par l'utilisateur (robot dans le bon sens, synchro OK).

### Recalage caméra en fin de GoTo : au choix dans le bloc (2026-12-08)
- Match d'essai : rattrapages caméra non voulus (102, 26, 41 mm). Le bloc Blockly « Aller à » a une case
  « recaler » (décochée par défaut) -> `robot.goto(x, y, th, recaler=True)`. Sans la case : plus de
  rattrapage en fin de GoTo (la fusion caméra continue en fond). Gardé : retour de fin de match, aller au
  départ, calibration. Les stratégies existantes (sans la case) ne se recalent plus : recocher où il faut.
- Correction de l'écart de diamètre des roues : plus tard (supports moteur à refaire en métal).

### Calibration du tag au coin (2026-12-08) — **marche sur le robot** (4e essai)
- Robot calé à la main dans le coin côté caméra (x = 0, y = -1500 JAUNE / +1500 BLEUE), **dos à la bordure
  y = ±1500, flanc (roue) contre x = 0**, face vers le centre (BLEUE -90°, JAUNE +90°) ; bouton 4 (ou « Aller au départ ») : si un tag de l'équipe est vu au coin, `calibrer_tag_coin`
  (`Rasp/strat/actions.py`) puis aller au départ. Ligne droite le long de la bordure (3 arrêts sur
  `tag_coin.longueur_mm` = 1000), + rotations 90/180/-90 au bout si `tag_coin.rotations` ; caméra ignorée par
  la fusion pendant ce temps (`shared.vision_pause`).
- Calcul pur `Rasp/core/calib_tag.py` (test_calib_tag) : numéro (plage de l'équipe), hauteur, décalage, angle ;
  envoyés au worker (`/api/tag_robot`, gardés dans `Base/Vision/tag_robot.json`, non versionné). Rayons des
  coins des tags 1-10 : `/api/tags_bruts`. Simulation : erreur de pose ~3 mm (ligne) / < 1,5 mm (rotations).
- Réglé sur le robot (2026-12-08) : `tag_coin.arriere_mm` 100, `tag_coin.cote_mm` 191,5 (roues à l'extérieur,
  383 mm entre faces extérieures, mesuré),
  `rotations` false (le robot ne peut pas tourner le long de la bordure). Pas encore essayé.
- Le tag d'essai est le n° 2 (plage BLEUE) : essayer en équipe BLEUE (coin y = +1500).
- Essais du 2026-12-08 : 1) arrêté par l'évitement (objet vers x = 1 500) ; 2) robot mal posé (dos à
  y = +1500 au lieu de x = 0 ; on garde dos à x = 0 : la ligne le long de x = 0 traverse la zone des
  pierres) -> pose fausse, base déportée vue comme obstacle, calcul rejeté (rms 381 mm). Trajet en arc (cap
  lu sur le tag : le robot vire ~1-2,5°/m sans que l'odo le voie, roues de diamètres un peu différents -> à
  corriger dans l'ESP), ligne de 800 mm.
  3) 2026-12-08, ligne seule : hauteur 442,6 mm, décalage (10, 3), angle +0,5°, virage 2,7°/m (vers le mur
  en BLEUE : frottement), rms 4,05 mm -> rejeté de peu (seuil 4). Ensuite : le robot (large, trapèze petit
  côté à l'arrière) peut tourner tant que le mur n'est pas devant lui -> `rotations` true : dos au mur puis
  180° au bout de la ligne ; hauteur et virage ajustés sur les positions du tag (le cap d'un tag de 7 cm est
  trop bruité, ~1°). Simulation : ~1,4 mm (95 % < 3,3 mm). Le virage mesuré (°/m) servira à corriger le
  rapport des diamètres de roues dans l'ESP.
  4) **Réussi** (petit jeu entre roue et bordure) : tag 2, hauteur 446,2 mm (453 mesurés à la main), décalage
  (6,9, 2,8) mm, angle -0,4°, écart 1,7 mm sur 6 arrêts, virage 1,34°/m ; envoyé au worker
  (`tag_robot.json`), puis aller au départ : 0 mm, +0,2°. À faire : corriger le rapport des diamètres de
  roues dans l'ESP (1,34°/m ≈ 0,8 % d'écart entre les roues) ; essayer en JAUNE avec un tag 6-10.
- Essais du 2026-12-08 : 1) arrêté par l'évitement ; 2) robot posé dos à y = +1500 alors que le code le
  supposait dos à x = 0 -> pose fausse, base déportée vue comme obstacle, calcul rejeté (rms 381 mm). Code
  aligné sur ce placement ; trajet en arc (cap lu sur le tag : le robot vire ~1-2,5°/m sans que l'odo le
  voie, roues de diamètres un peu différents -> à corriger dans l'ESP). Simulation : ~3,4 mm (95 % < 7 mm).

### Règlement : tag du robot (lu le 2026-12-08, règlement général SR, §F.6 et §G.6)
- Marqueur **fourni par l'orga** : ArUco 4x4 de 7 cm (marge blanche 1 cm, plaque 10 cm, 2 cm d'épaisseur), posé
  sur le support de balise (dessus à 430 ± 5 mm, dans un cercle de 20 cm autour du centre du robot) **ou sur
  la balise adverse si elle est posée** (jusqu'à 80 mm de plus). Taille imposée : impossible de l'agrandir.
- **Numéro tiré au sort à chaque match** : 1-5 (bleu), 6-10 (jaune). À FAIRE : le worker a `TAG_ID_ROBOT = 2` en
  dur -> choisir le tag selon l'équipe (ou réglable dans l'IHM) ; hauteur du tag réglable (453 ou ~533 mm).
- Tags perso autorisés : 51-70 (bleu), 71-90 (jaune), > 90 ou autre dictionnaire (5x5, 6x6...) : on peut
  ajouter nos propres tags, plus grands, sur le robot (ids > 90 : indépendants de l'équipe). 0-50 interdits.
- Jusqu'à 3 balises fixes par équipe (100x100x1000 mm, autour de la table) : localisation LiDAR sur
  réflecteurs possible. Dispositif déporté : 1,6 m max au-dessus de la plateforme, 450 x 320 mm, < 5 kg.

### Caméra : tag du robot perdu en mouvement (2026-12-08)
- Analyse de la vidéo du 2e match : tag vu 15/15 à l'arrêt au centre, 0-8/15 pendant les grands GoTo (flou de
  bougé : expo auto ~33 ms à ~1 m/s = ~3 cases du tag de 6 cases), et seulement ~1/2 à l'arrêt à la base, au
  bord de l'image (tag vu très en biais, reflets).
- **Essai d'exposition fait (2026-12-08)**, `tools/essai_exposition.py` (aller-retour 1,5 m pleine vitesse) :
  auto (17-33 ms) : tag vu 38 % en mouvement (et surexposé à l'arrêt) ; **2, 3, 4 ms avec gain 128 (max) :
  100 %** en mouvement et à l'arrêt. 1,5 ms : tags de table perdus (trop sombre). Caméra : Innomaker
  U30CAM-4K-S1 (v4l2-ctl absent de la base : réglage par OpenCV dans le worker, `/api/camera`).
  **Worker : 3 ms / gain 128 au démarrage** (`VISION_EXPOSITION_MS`, `VISION_GAIN`). Caméra en (-26, 197,
  1543) mm. Reste en option : ArUco3 / SUBPIX, éclairage LED (marge en salle sombre).

### Deuxième match à la main (2026-12-07, 22:26) : propre
- Bouton 4 -> départ à 1 mm / 0,1° ; « pose caméra gardée » au lancement ; fins de GoTo à 4-12 mm (25 mm sur
  (1500, -750), à la tolérance) ; retour à (1001, -1304, -89,3°) : 4 mm (contre 49 mm au 1er match, grâce au
  rattrapage qui attend l'image à l'arrêt : 51 mm corrigés). Vidéos enregistrées.

### Bouton 4 « Aller au départ » qui tournait en rond (2026-12-07)
- Appui sur le bouton : le LiDAR voit la main (obstacle type 1) et bloque le GoTo ; nouvel appui -> deuxième
  `aller_depart` en parallèle, chaque G annulait l'autre (634 annulations, cap final -122°). Corrigé : un seul
  à la fois (verrou, appui suivant ignoré), et 2 s d'attente après l'appui du bouton (`delai_s`).
- (Le bouton 4 physique répond donc bien : « aucun signal » plus haut était dépassé.)

### Vidéos du match (2026-12-07)
- Case « Vidéo du match (brute + interface) » dans Debug (config `video_match`) : `Base/Web/video.go` demande au
  worker vision (`/api/record`) d'enregistrer du début du match à 3 s après la fin ; `Base/Vision/video_match.py`
  écrit `Base/Vision/videos/match_<date>_brut.mp4` et `_ui.mp4` (tags, robot, trajectoire du tag en magenta),
  1920 x 1080 à 15 i/s (cadence fixe), thread d'écriture. Essai 6 s : 90 images, 0 perdue, vision à 18,7 i/s
  (inchangée) ; ~14 Mo/s pour les deux, soit ~170 Mo par match (851 Go libres sur la base). Case cochée.
  Pas encore vu sur un vrai match. À faire plus tard : carte de chaleur sur la vidéo « ui », lecture depuis
  l'IHM (Replay).

### Bouton « Aller au départ » (2026-12-07)
- Accueil (à côté de GO MATCH, caché en match) et Debug (sous la stratégie) : robot posé à la main à ~50 cm de
  son départ -> recalage caméra forcé, GoTo à 0,5 vers la pose de départ (premier `set_pos` de la stratégie
  choisie, lu par `core/depart.pose_depart`, symétrie de l'équipe), puis jusqu'à 3 petites corrections
  (tolérance 5 mm / 0,5°) avec recalage caméra robot immobile. Essai `Pousse_1M` JAUNE depuis (700, -900, 30°) :
  **1,2 mm / 0,3°** (caméra seule : (1000,2 ; -1300,8 ; 89,9°)). Sans les corrections : 20 mm.
- Au lancement du match, le premier `set_pos` garde la pose fusionnée si caméra récente (< 1 s), fusion sûre
  (sigma <= 10 mm) et robot à moins de 100 mm / 10° de la pose nominale (`core/depart.garder_pose_fusionnee`) ;
  sinon pose nominale comme avant. **Pas encore vu sur un vrai match** (journal : « Départ : pose caméra gardée »).
- **Tag ArUco du robot remis droit** (il était de travers) : avant, le robot roulait ~2,3-2,5° à côté du cap
  donné par la caméra (fusion recalée sur un tag tourné) ; après, -1,25° (1 m en Y) et -0,33° (1 m en X), moyenne
  ~0,8° : résidu possible du tag, à confirmer avant de régler `VISION_CAP_TAG_ROBOT_DEG`. Distances justes
  (+0,01 / +0,11 %). Reste l'écart de rotation odo / caméra en ligne droite (~2,2°/m, l'odo tourne à droite) :
  indépendant du tag, à reprendre quand le robot sera équilibré.
- **BAU « soft » retiré** (`buttons_thread.py`) : broche 18 non branchée et toujours haute -> le robot se croyait
  en arrêt d'urgence et la tirette n'armait rien. Le BAU coupe la puissance, la Rasp ne le lit plus
  (`MatchState.emergency_stop` / `bau_pressed` gardés, inutilisés).
- **Bouton 4 physique : aucun signal** (GPIO23 / broche 16 toujours haute, aucune broche ne bouge à l'appui ;
  le bouton 1 marche) : câblage à vérifier. La pastille 4 de l'écran et le bouton de l'accueil marchent.
- **Bouton 4 du robot** (ex-INIT seul) : aller au départ seulement (plus l'init des actionneurs), ignoré en match ; idem sur l'écran (pastille 4 « DÉPART »).

### Tapis de jeu 2027 (2026-12-07)
- `docu/playmat.zip` (table.svg, table_FINALE_1.0.pdf, game_elements.svg, accessoires) -> `Base/Web/static/img/table_2027.jpg`
  (3000 x 2000, depuis le PDF) : fond de la simulation Blockly et texture de la carte 3D (remplace celle du modèle
  MuJoCo de vision_deporte via `EirbotMujoco.load(..., {textures})`, sous-module intact). Même disposition que 2026 :
  tags de table aux mêmes places, rien à changer pour la vision. Déployé sur la base (fichiers statiques, pas de
  recompilation). Page Règles : déjà en 2027. Fenêtre MuJoCo de la base : texture remplacée en mémoire au
  lancement (`remplacer_tapis`, vérifié hors ligne) ; pas vue en vrai : aucun écran branché sur la base ce soir.

### Horloges et vision adversaires / pierres (2026-12-07)
- **Horloges** : ni la base (RTC en 2023 au démarrage) ni le robot n'ont internet. Chaque page de l'IHM
  (`theme.js`) envoie l'heure du navigateur (`POST /api/heure`, `Base/Web/heure.go`) ; écart > 30 s : la base se
  met à l'heure (`sudo stk_heure`, installé par `install_service.sh`) puis l'envoie au robot (message `heure`), qui
  se met à l'heure hors match seulement (chrono en `time.time()`). L'écran du robot n'est pas une source.
- **Adversaires et pierres par `pose_table`** (plus par la taille apparente des tags, +5-7 %) : adversaires =
  centre du tag par les rayons sur le plan de leur tag (`VISION_HAUTEUR_TAG_ADVERSAIRE_MM`, 453 par défaut :
  à vérifier dans le règlement) ; pierres = nombre de la pile (plan à nb x 110 mm où le tag a sa vraie taille,
  `VISION_TAG_PIERRE_MM` 50 à mesurer), position par les rayons sur ce plan, faces de côté rejetées. Testé sur
  images synthétiques ; pas encore avec un vrai tag adverse ou une vraie pierre.
- Roues : l'équipe confirme qu'elles sont symétriques ; la dérive vient du poids (robot plus lourd à gauche).
- **Odométrie réglée (firmware, ESP moteurs flashé)** : diamètre 72 -> 72,9 mm (l'odo comptait -1,15 à -1,34 %),
  entraxe 339,3 -> 343,7 (le rapport diamètre / entraxe était juste : rotation +0,04 %). Après : 1 m en X -0,02 %,
  en Y -0,16 %, 3 tours -0,03 %, centre de rotation stable à ~8 mm. Reste une dérive de cap de 0,7 à 1,8°/m vers la
  gauche (poids), à reprendre quand le robot sera équilibré. Un premier essai en Y a donné +21° de cap : non
  reproduit ensuite (cause inconnue, patinage ?).
- **Calibration lente (19:50) d'abord incohérente** (distances +4,2 %, odo_sigma 150 mm/m) : le Wi-Fi du robot se
  coupait **2 s toutes les 32 s** (balayage des 64 canaux par `wpa_supplicant`, `bgscan simple:30:-70:86400` : le pilote
  `rtl8852cu` ne remonte pas le signal, -22 dBm en réalité). Les images caméra en attente arrivaient en rafale, datées
  à la réception -> comparées à la mauvaise odométrie. La base, elle, envoyait régulièrement (vérifié depuis le PC).
  Corrigé : `bgscan` coupé (à chaud, et script `Rasp/systemd/90-stk-wifi-sans-bgscan` pour NetworkManager, installé
  par `init.sh`, installé sur le robot, vérifié après redémarrage) ; images en retard (< 15 ms après la précédente
  ou > 0,5 s de trou) écartées de la fusion (`zmq_client`), de l'analyse et du rejeu (`localisation.image_en_retard`,
  testé). Analyse refaite : distances -0,26 %, rotations +0,23 % (cohérent avec les essais 1 m, firmware inchangé),
  latence 0,076 s, bruit caméra 0,22 mm / 0,08°. **Appliqué sur le robot** (config.json, seulement là) :
  latence 0,076, odo_sigma 2,6 mm/m (au lieu de 12,5), 0,67°/m, 0,82°/tour.
- Watchdog de l'ESP (« liaison Rasp perdue > 300 ms ») : testé, un saut d'horloge (+1 h, +41 jours) ne le
  déclenche pas. Il se déclenche à chaque démarrage du programme (ESP sans nouvelles pendant le redémarrage) :
  normal. Heure : la base la renvoie au robot toutes les 30 s (le message unique au retour en ligne se perdait
  après un redémarrage du robot : 3 min d'écart) ; vérifié : robot à l'heure 15 s après le lancement.
- Après un redémarrage de la Rasp, le programme attend le bouton 3 (launcher) : la base voit le robot hors ligne.

### Interface accessible et sûre (2026-12-27, branche `interface-accessible`)
- **STOP** sur toutes les pages (barre des tâches en Windows, en-tête sinon), répété jusqu'à la confirmation du robot
  (3 s), jamais refusé par la base ; GO et STOP à des places différentes, GO refusé tant que RESET n'est pas fait.
- **Pilotage** : après STOP, perte de focus ou manette débranchée, vitesse à zéro et retour au neutre obligatoire ;
  Espace = STOP même si un curseur a le focus.
- **Données figées** (> 2 s) : valeurs grisées, « (Ne répond pas) » ; WebSocket mort détecté et rouvert.
- **Windows 95** : menus, onglets et boîtes de dialogue au clavier ; erreurs en bulle pendant un match ; contrastes, focus,
  cibles de 24 px (44 au doigt) ; téléphone et zoom 200 % ; Clippy et Tux absents pendant un match ; mode Confort
  (menu Démarrer). Corrigé : cap faux dans Debug, tirette, compteur de tags, page Contrôle qui perdait son style.
- **Cache** : `Base/Web/assets.go` ajoute l'empreinte du contenu, plus de `?v=` à la main.
- **Thèmes** : comportement et aspect séparés (`docu/THEMES.md`).
- **Windows XP** (branche `theme-xp`, au-dessus de `interface-accessible`) : thème complet, dans les menus. 45 icônes
  dessinées (`tools/winxp_icons.py`), sons propres à XP, bureau avec fond d'écran, menu Démarrer à deux colonnes, IE 6, lecteur, Windows
  Update, démineur, chien « Boulon ». Icônes, sons et fond d'origine : hors git
  (`tools/xp_originaux.py`), à copier sur la base (`docu/THEMES.md`).
- **Bureau** (`static/js/bureau.js`, 95 et XP) : l'accueil est un vrai bureau ; Match, État du robot et Commandes sont des
  fenêtres (déplacer, redimensionner, réduire, agrandir, fermer ; place gardée par navigateur), rouvertes par leur icône
  ou au départ d'un match. Clic droit : ranger. Réduire / fermer marchent aussi sur les autres pages (retour au bureau).
- Tests : `test/interface.test.mjs` (81, Chromium), `assets_test.go`, `stop_test.go`.

## Essais robot prévus (dans l'ordre)
1. Check-list : accueil et Debug ; débrancher un ESP / la tirette / la caméra zénithale -> l'item passe au rouge.
2. LiDAR : quelqu'un le long de la bordure pendant un GoTo -> pas d'arrêt ; objet devant -> arrêt puis reprise.
3. Caméra embarquée : tag 13 imprimé sur une boîte, bouton Tags, `aligner_tag` (mesurer au réglet).
4. Match complet avec une stratégie Blockly et chrono court (mode test off) : `retour_fin` à temps, puis Replay.

### Supports moteur métal : calibration au coin (2026-12-14)
- Bouton 4 : marche, mais un appui doit durer > 0,15 s (3 lectures à 50 ms) ; lancement à distance possible
  (`POST /api/robot/hardware {"action":"aller_depart"}`, PIN).
- Calibration au coin refusée deux fois (écart 5,8-5,9 mm), passée la 3e (3,7 mm) : tag 2, hauteur 453 mm (mesurée
  453), décalage (-3, -3), cap -1,8°. Réanalyse hors ligne (`logs/calib_tag/calib_2026-12-08_22-18-07.json`) :
  avec un départ décalé de +6 mm en x l'écart tombe à 1,4 mm -> le robot ne touche pas la bordure par son dos
  (pièce qui dépasse ?) ou l'axe des roues n'est pas à 100 mm du dos.
- `tag_coin.arriere_mm` passé à 103 : calibration acceptée (écart 3,6 mm) -> **tag 2, hauteur 450, décalage (-4, -1),
  cap -1,5°** (en service). Plus gros résidu après la rotation de -90° (6,6 mm) ; la réanalyse avec départ libre ne
  gagne plus qu'1 mm, sans décalage net : reste ~3 mm de bruit/glissement en rotation (contre 1,8 mm avant les supports).

### Essais du suivi de ligne sur le robot (2026-12-14)
GoTo manuels depuis (1000, 1300, -90°), écart mesuré à la caméra zénithale :
| Essai | Durée | Écart latéral max en route | Arrivée (caméra) |
|---|---|---|---|
| 1 m avant x0,5 | non mesurée | 7 mm | 4 mm |
| 1 m arrière x0,5 | ~3,7 s | 8 mm | 8 mm |
| 1 m avant x1 | ~2,9 s | 9 mm | 5 mm |
| 1 m arrière x1 | ~2,2 s | 7 mm | 11 mm |
| 1,55 m avant x1 (trajet du match) | ~2,9 s | 9 mm | 10 mm |
| 1,55 m arrière x1 | ~3,0 s | 13 mm | 8 mm |
Durées : fin détectée à 1,2 s d'immobilité, retranchée. Avant le suivi de ligne : 122 mm d'écart sur le trajet du match, rattrapages de ~4 s. Marche arrière sans demi-tour.

### Calibration odométrie supports métal (2026-12-14, flashée)
- `essai_metre` 1,5 m aller-retour : odo -0,79 / -0,92 % -> `WHEEL_DIAMETER_MM` 72,9 -> 73,52.
- `essai_rotation` 2 x 720° : odo +1,08 / +1,02 % -> `WHEEL_BASE_MM` 343,7 -> 350,3.
- Vérifié après flash : distance +0,01 / -0,05 %, rotation 0,00 %. Centre de rotation : dérive 15 mm sur 8 quarts
  de tour (glissement ou centre décalé), à creuser pour la précision au mm.
- Bruit caméra (robot immobile) : écart-type 2,2 / 1,6 mm et 1,6° par image ; médiane de 15 images ~0,5 mm.

### Précision au mm : fusion, suivi, recalage fin (2026-12-14, déployé et flashé)
- Diagnostic (série de 6 GoTo, médiane de 15 images à l'arrivée) : la pose estimée colle à la caméra (< 1 mm), mais
  l'arrivée était à 2-7 mm trop court et jusqu'à 14 mm de côté. Le cap de l'odométrie dérive de ~0,45° par GoTo
  (rotations sur place) ; l'écart latéral grandit en milieu de ligne (pleine vitesse) et le suivi le rattrapait trop lentement.
- **Fusion** (`core/localisation.py`) : Kalman étendu 3x3 (termes croisés position/cap) : le cap est appris en roulant
  par les écarts de position (0,8° -> 0,12° en 60 cm en simulation) ; gigue de latence le long de la marche seulement ;
  bruit odométrique surtout longitudinal (`odo_ratio_lateral` 0,2). Test `test_cap_appris_en_roulant`.
  Config robot : `cam_sigma_deg` 1,6 (bruit mesuré), `odo_sigma_deg_par_m` 0,2, `odo_sigma_mm_par_m` 5,
  `latence_s` 0,04 (rejeu du journal : sauts longitudinaux à l'arrêt ±0,5 mm contre ±2 à 0,076).
- **Suivi de ligne** : `ld_min` 80, `ld_gain` 0,15 s, `ki` 3e-8 (simulation : dérive ±5°/m, retard fusion 0,15-0,3 s) :
  écart latéral à l'arrivée 6,3 mm max (13,7 avant), moyenne 3,6 (7,0).
- **Recalage fin** (`RobotActions._recalage_fin`, GoTo `recaler=True`, aussi `/api/goto` avec `"recaler": true`) :
  médiane de 8 images robot immobile -> position seule (cap de la fusion gardé, `Localisation.recaler_position`),
  puis `core/depart.manoeuvre_fine` (avance/recul sur l'axe, ou recul puis retour en pente <= 5 % : pas de grande
  rotation). Config `vision_odom.precision_mm` 1, `precision_deg` 0,3, `precision_images` 8, `precision_essais` 3,
  `precision_recul_mm` 100. Essai : 0,8 à 3,6 mm à l'arrivée, mais ne converge pas et coûte 6-19 s :
  les corrections de 1-4 mm s'arrêtent à `end_tolerance_mm` (3) -> TD « fin du suivi à 0,5 mm ».

### Précision au mm : essais après la fin de suivi à 1 mm et les patins remontés (2026-12-14)
- TD : `end_tolerance_mm` 1 (cohérent avec `MIN_DRIVE_MM`), test `test_petite_correction_au_mm` ; flashé.
- Recalage fin : n'accepte que les images reçues 0,15 s après la fin du GoTo (avant, des images d'avant l'arrêt réel
  donnaient 5,6 mm au lieu de 1,8).
- Patins avant remontés : odométrie inchangée (distance +0,05 / -0,01 %, rotation -0,04 %), dérive du centre en
  rotation 5 / 0,6 mm sur 8 quarts de tour (15 mm avant).
- Série de 7 GoTo « recaler » (`tools/essai_precision.py`) : arrivée **0,2 à 1,9 mm (moyenne 1,2)**, cap ±0,5°,
  mais 11 à 20 s par GoTo : les corrections de 1-3 mm ratent de 1-3 mm (fin de ligne 1 mm avant B, rotations
  du recul-retour), la boucle stagne autour de 1,5 mm.

## À faire

- [ ] **Changer le PIN de la base** (`Base/pin.txt`) : l'ancien était écrit ici, et le dépôt est public.
- [ ] Interface : essayer avec le vrai robot (STOP confirmé, manette débranchée, téléphone verrouillé), puis un lecteur d'écran.
- [ ] Carte 3D à alléger (29 Mo, rendu continu).

- [ ] Internet de la base via le PC : la base (et son dnsmasq, `dhcp-option=3`) attend la passerelle 192.168.10.18,
      le PC est en .17 -> réserver .18 au PC (`dhcp-host=9c:bf:0d:00:41:0e,192.168.10.18,pc` dans
      `/etc/dnsmasq.conf` de la base, sudo) + NAT nft sur le PC vers le wifi ; sans ça la mise à jour Windows échoue
      au `git pull` (passer par bundle + `tools/deploy.sh`). Vérifier aussi que GitHub en SSH passe (eduroam).
- [ ] `end_tolerance_mm` à 5 (essai) : le recalage fin ne peut plus corriger sous 5 mm ; revenir à 1 pour la précision.
- [ ] Recalage fin : trop lent (11-20 s) et stagne vers 1,5 mm ; pistes : fin de ligne à 0,5 mm + `MIN_DRIVE_MM` 0,5,
      corriger d'abord le latéral puis l'axial, ou `precision_mm` 2 / `precision_essais` 1 pour le match.
- [ ] Calibration au coin : refaire après la correction diamètre/entraxe (résidus ~3 mm avant).
### Sur le matériel (priorité, rien de tout ça n'a été essayé)
- [x] Déployer le robot + flasher l'ESP moteurs (2026-10-27).
- [ ] Calibration auto (sur une surface qui accroche) (Debug > Robot), essai LiDAR gauche/droite (point 3 des
      essais), évitement réel (arrêt LiDAR), `aligner_tag`, match complet avec tirette.
- [ ] Rotation sur place : déplacement de ~40 mm du point suivi (voir Intégration 2026-10-27), sans doute le glissement.
- [ ] Base : lancer une fois `sudo Base/install_service.sh` (remise à l'heure automatique), puis ouvrir une page
      de l'IHM depuis un PC : journal base `[HEURE] Base remise à l'heure`, `date` sur le robot juste.
- [ ] Après les pièces en alu (patins posés 2026-12-05) : refaire l'essai 1 m (odo vs caméra, échelle corrigée) puis la calibration lente.
- [ ] Vision : poser un tag adverse (1-10) et une pierre (tag 13, piles de 1 à 3) : position sur la carte 3D
      contre mètre ; vérifier le cap caméra (écart de ~3° avec l'odo sur 1 m).
- [ ] Démarrage décalé des moteurs : vérifier à l'œil avec le nouveau firmware ; si toujours visible, il vient des
      drivers SERVO42D (réglages différents entre gauche et droite ?), pas de l'ESP.
- [ ] **Robot fini et équilibré** (plus lourd à gauche aujourd'hui) : refaire tout le réglage d'odométrie
      (`tools/essai_metre.py` en X et Y à 0,3 et 1,0, `tools/essai_rotation.py`, calibration lente) avant de corriger
      le firmware. D'ici là, la fusion s'appuie sur la caméra (juste à 0,1 %).
- [ ] **Quand le robot sera équilibré** (roues symétriques, confirmé le 2026-12-07) :
      `tools/essai_metre.py 1000 -600 90 1000 400 90 0.3 --recaler` (et à 1,0). Si la dérive (~1,5°/m à
      droite) et le -1,4 % restent : diamètre par roue dans le firmware (gauche ~x1,018, droite ~x1,009, à
      recalculer). Ensuite seulement, éventuellement accélération 450 -> ~300 si le glissement en pleine vitesse
      (~2° de plus qu'à 0,3) gêne.
- [ ] Dérive de cap ~13°/m (robot qui tire à gauche) : roues à vérifier, ou diamètre par roue dans le firmware.
- [ ] Glissement des roues : la calibration auto mesure odo vs caméra, un glissement fausse diamètre / entraxe ;
      refaire sur une surface qui accroche, accélérations plus douces (`ACCEL` firmware) si ça glisse en match.
- [ ] ESP moteurs flashé le 2026-10-19 (entraxe) ; reste à vérifier : pas de faux déclenchement du
      watchdog en match (`watchdog_count` dans esp_motors), arrêt si on débranche l'USB, pas de reprise
      au rebranchement. Si faux déclenchements : passer `RASP_TIMEOUT_MS` à 400-500.
- [ ] Définir le PIN dans `Base/pin.txt` sur la base.
- [ ] Vérifier un match complet : tirette, fin à 100 s, réarmement par la tirette après un match,
      équipe/LEDs, mode test, écran 7" du robot.
- [ ] Recharger / vérifier la batterie (alerte < 17 V, avertissement et rétablissement > 17,5 V depuis le 2026-10-27 ; seuils dans `core/preflight.py`).
- [ ] Caméra : calibrer (`tools/calibrer_camera_robot.py`), mesurer `camera.montage` (position, tangage) et la
      **taille réelle du tag 13** des pierres (50 mm mis par défaut, le règlement ne la donne pas).

### Code
- [ ] **Top départ des PAMI** (plus tard ; PAMI faits par quelqu'un d'autre, en Wi-Fi) : tirette gardée sur le robot
      (règlement général 1.2 : elle pourrait aussi être sur la base, mais tout le départ dépendrait alors du Wi-Fi).
      Au départ du match (`MatchState._start`), le robot diffuse aux PAMI « départ » avec le temps écoulé depuis le
      départ (pas l'heure : un message en retard reste juste), répété les premières secondes. Chaque PAMI compte
      lui-même et ne quitte l'écurie qu'après 85 s (règles 2027 E.4.b : sinon retiré de la table).
### Revue de code firmware -> Rasp -> base (2026-10-24, rien de corrigé)
- [ ] **Firmware GoTo** (`GoToPosition.cpp`) : part de sa pose « supposée », pas de l'odométrie (cap = cap
      demandé, jamais relu ; pose non mise à jour après un joystick `V` ; `UpdateFinalPoseAfterStop` faux après
      `H`). Angles tronqués à l'entier (`(int)abs(pangle)`) -> jusqu'à ~2° d'erreur de cap par GoTo, qui
      s'accumule sans que la fusion le voie. Corriger : `mot.GetPosition()` au début de `Go()`, arrondir.
- [ ] Firmware : `WaitUntilDone` peut répondre « D » trop tôt (file vide + moteurs pas encore lancés au
      début du dernier segment). `TransferQueueBuffer` / `RestoreQueueBuffer` : code mort.
- [ ] LiDAR : `clear_delay` ne retarde que l'affichage, l'ESP repart tout de suite (`lidar_thread.py`) ;
      seul le point le plus proche par tour est envoyé (un mur latéral masque un robot devant) ; secteurs
      latéraux classés « arrière ».
- [ ] ESP moteurs absent : `esp` existe avec `ser=None`, les GoTo attendent jusqu'à la fin du match.
- [ ] Un « A » en retard après un `H` peut terminer le GoTo suivant (les commandes manuelles pendant un match,
      elles, sont bien refusées : `zmq_client.MANUAL_COMMANDS`).
- [ ] `approcheKapla` sans caméra : symétrie appliquée à une pose réelle puis `goto(0, 0, 0)` (bord de table).
- [ ] Fermer la fenêtre webview de l'écran robot arrête tout le programme (`main_robot.py`, `sys.exit`).
- [ ] Vision : pas de `CAP_PROP_BUFFERSIZE=1` (images en retard) ni d'âge de l'image envoyé.
- [ ] Ménage : `EndOfMatchException` / `GoBase` auto jamais déclenchés, code 2025 (Kapla, thermomètre),
      actionneurs sans accusé de réception.

- [ ] Régler la fusion sur le vrai robot : Debug > Robot > Calibration automatique (ou, à la main, rouler 2-3 min
      puis `tools/regler_fusion.py logs/localisation/loc_*.csv --appliquer <config.json du robot>`).
      Corriger diamètre / entraxe dans le firmware si l'erreur dépasse 1 %. Vérifier que les rattrapages de fin
      de goto ne font pas de demi-tours inutiles.
- [ ] Afficher l'état de la fusion (écart-type, mesures acceptées/rejetées) dans Debug ou sur la carte.
- [ ] IP en dur restantes côté Python : `Rasp/main_robot.py` et `Rasp/ihm/__init__.py`
      (`server_ip` par défaut), `Rasp/utils/system_info.py` (cible de ping).
- [ ] Menu contextuel de la page Sons : peut dépasser l'écran sur téléphone.
- [ ] **Carte 2027** : redessiner la table dans map.js (carrières, remparts, douves, écuries, salles du
      trône) d'après `static/img/regles/plan.jpg` (plan : x 0..2000, y 0..3000, jaune en bas).
- [ ] Règles 2027 à prendre en compte côté robot : évitement des **PAMI** (le LiDAR voit-il un objet de
      150 mm ?), **support de balise obligatoire** (sommet à 430 mm), phase d'attaque à 85 s (chrono).
- [ ] Windows Update sur la vraie base : tester l'installation robot et base (redémarrage du service via
      sudoers de `install_service.sh`), vérifier que `git fetch` marche avec les accès GitHub de la base.
- [ ] Calculateur : nombres maxi de murs / tours / douves devinés d'après le plan (4 tours, 3 douves) : à vérifier.
- [ ] Pas d'icônes pause / flèches haut-bas dans le sprite (ajouter des symboles Lucide si besoin).
- [ ] `Rasp/stop.sh` arrête encore un ancien `robot.service` ; `Rasp/exec.sh` écrit dans `/var/log/ihm.log`.

## Points d'attention

- Le serveur de la base réécrivait `Rasp/config.json` : c'est corrigé, mais si un `config.json`
  modifié apparaît dans `git status` après un test local, le remettre (`git checkout -- Rasp/config.json`).
- Tests locaux à côté d'une base lancée : ports configurables (`STK_HTTP_PORT`, `STK_ZMQ_ROBOT_PORT`,
  `STK_ZMQ_BASE_PORT`), `STK_NO_VISION=1` pour ne pas ouvrir la webcam.
- Depuis `localhost`, la base fait confiance (pas de PIN demandé) : tester le PIN via l'IP réseau du PC.
