// Barre des tâches Windows 95 : menu Démarrer (pages), boutons de fenêtres, zone de
// notification (infos système + horloge). Active seulement en thème win95, jamais sur
// l'écran 7" du robot (qui a sa propre barre des boutons physiques).
//
// Fenêtres : si la page a des <section data-task="Nom" data-icon="icone">, chaque section
// devient une fenêtre et la barre passe de l'une à l'autre (une seule affichée, pas de
// défilement de page). Sinon, un seul bouton : la page courante.
(function () {
    'use strict';

    const PAGES = [
        { href: '/', label: 'Accueil', icon: 'home' },
        { href: '/controle', label: 'Contrôle', icon: 'joystick' },
        { href: '/map', label: 'Carte', icon: 'map' },
        { href: '/debug', label: 'Debug', icon: 'bug' },
        { href: '/blockly', label: 'Strat Studio', icon: 'puzzle' },
        { href: '/led_studio', label: 'LED Studio', icon: 'bulb' },
        { href: '/media', label: 'Sons', icon: 'sound' },
        { href: '/replay', label: 'Replay', icon: 'film' },
        { href: '/regles', label: 'Internet Explorer', icon: 'ie' },
        { href: '/demineur', label: 'Démineur', icon: 'mine' },
        { href: '/update', label: 'Windows Update', icon: 'update', top: true },  // en haut du menu Démarrer
    ];

    let bar = null, menu = null, tray = null, clock = null, sysInfoHome = null;
    let clockTimer = null, clavierMenu = null;

    function active() {
        return document.documentElement.getAttribute('data-shell') === 'windows'
            && new URLSearchParams(location.search).get('mode') !== 'robot'
            && !document.body.classList.contains('robot-screen');
    }

    const ico = (nom) => iconeWindows(nom);   // dessin selon l'habillage (theme.js)
    const path = () => location.pathname.replace(/\/$/, '') || '/';

    // Icône de la barre de titre d'une fenêtre, d'après son titre (sinon celle de la page)
    const TITLE_ICONS = [
        [/strat/i, 'puzzle'],
        [/position|carte|simulation/i, 'map'],
        [/ms-dos|console/i, 'dos'],
        [/caméra|vidéo/i, 'camera'],
        [/consommation|logs?\b/i, 'chart'],
        [/réseau|diagnostic|eirbot/i, 'home'],
        [/système|outils|réglages|limites/i, 'gear'],
        [/vitesse|tactile|manette|actionneur|bras/i, 'joystick'],
        [/lecteur|audio|assignation|son/i, 'sound'],
        [/led|bandeau|palette|animation/i, 'bulb'],
        [/séquenceur|replay/i, 'film'],
        [/pin/i, 'power'],
        [/périph|robot|télémétrie|état/i, 'robot'],
    ];

    function titleIcon(text) {
        const hit = TITLE_ICONS.find(([re]) => re.test(text));
        if (hit) return hit[1];
        const page = PAGES.find(p => p.href === path());
        return page ? page.icon : 'home';
    }

    function decorate(root) {
        const page = PAGES.find(p => p.href === path());
        root.querySelectorAll('.card-title, .header .page-title, .header .brand').forEach(el => {
            if (el.querySelector(':scope > .w95-title-ico')) return;
            const name = el.matches('.card-title') ? titleIcon(el.textContent) : (page ? page.icon : 'home');
            el.insertAdjacentHTML('afterbegin', iconeWindows(name, 'w95-ico w95-title-ico'));
        });
    }

    // Icônes au trait du thème (sprite.svg) -> icône Win95 colorée, ou rien (boutons Win95 surtout
    // textuels). Un bouton qui n'a qu'une icône la garde, pour ne pas devenir vide.
    const SWAP = {
        'play': 'play', 'square': 'stop', 'circle-stop': 'stop', 'save': 'save', 'folder-open': 'folder',
        'trash-2': 'trash', 'refresh-cw': 'refresh', 'rotate-ccw': 'refresh', 'zap': 'zap', 'radar': 'radar',
        'crosshair': 'target', 'triangle-alert': 'warning', 'camera': 'camera', 'video': 'camera',
        'map': 'map', 'route': 'map', 'music': 'sound', 'volume-2': 'sound', 'lightbulb': 'bulb',
        'paintbrush': 'palette', 'joystick': 'joystick', 'gamepad-2': 'joystick', 'wrench': 'gear',
        'puzzle': 'puzzle', 'power': 'power', 'house': 'home', 'bot': 'robot',
        'book-open': 'ie', 'calculator': 'calc',
    };

    function swapIcons(root) {
        root.querySelectorAll('svg.icon:not([data-w95])').forEach(svg => {
            svg.setAttribute('data-w95', '');
            if (svg.closest('.tile-icon, .card-title')) return;  // déjà gérés
            const use = svg.querySelector('use');
            const m = use && /#i-([a-z0-9-]+)/.exec(use.getAttribute('href') || '');
            const target = m && SWAP[m[1]];
            if (target) {
                svg.insertAdjacentHTML('afterend', iconeWindows(target, 'w95-ico w95-swap'));
            } else if (svg.parentElement && !svg.parentElement.textContent.trim()) {
                svg.classList.add('w95-keep');
            }
        });
    }

    // Win95 n'écrit pas en capitales : « CONSIGNE DE VITESSE » -> « Consigne de vitesse »
    // (titres, cadres, boutons, onglets ; le texte d'origine est rendu en quittant le thème)
    const ACRONYMS = { led: 'LED', leds: 'LED', esp: 'ESP', lidar: 'LiDAR', ip: 'IP', usb: 'USB', rasp: 'Rasp',
                       zmq: 'ZMQ', fsm: 'FSM', init: 'Init', pc: 'PC', stop: 'STOP', eirbot: 'EIRBOT' };
    const capsOriginal = new Map();  // nœud texte -> texte d'origine
    const CAPS_TARGETS = '.page-title, .card-title, .btn, button, .tab-btn, .w95-task, .field-label, .test-stat-title';

    function sentenceCase(text) {
        let first = true;
        return text.toLowerCase().replace(/[\p{L}]+/gu, (w) => {
            if (ACRONYMS[w]) { first = false; return ACRONYMS[w]; }
            if (first) { first = false; return w.charAt(0).toUpperCase() + w.slice(1); }
            return w;
        });
    }

    function fixCaps(root) {
        const els = root.matches && root.matches(CAPS_TARGETS) ? [root] : [];
        root.querySelectorAll(CAPS_TARGETS).forEach(e => els.push(e));
        els.forEach(el => {
            const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
            for (let n = walker.nextNode(); n; n = walker.nextNode()) {
                const t = n.nodeValue;
                const letters = t.replace(/[^\p{L}]/gu, '');
                if (letters.length < 3 || letters !== letters.toUpperCase()) continue;
                if (!capsOriginal.has(n)) capsOriginal.set(n, t);
                n.nodeValue = sentenceCase(t);
            }
        });
    }

    function restoreCaps() {
        capsOriginal.forEach((t, n) => { if (n.isConnected) n.nodeValue = t; });
        capsOriginal.clear();
    }

    // --- Boîtes de dialogue (MessageBox) ---
    // icône : error | warning | info | question ; boutons : libellés, Entrée = défaut, Échap = annuler.
    // Renvoie une Promise résolue avec l'indice du bouton (ou cancelIndex si fermée).
    const BOX_SOUND = { error: 'erreur', warning: 'attention', info: 'ding', question: 'attention' };
    let boxCount = 0, boxId = 0;

    function appTitle() {
        const page = PAGES.find(p => p.href === path());
        if (path() === '/blockly') return 'Strat Studio';
        return page ? (page.href === '/' ? 'EIRBOT' : page.label) : 'EIRBOT';
    }

    function messageBox(opts) {
        const o = Object.assign({ title: appTitle(), icon: 'info', buttons: ['OK'], defaultIndex: 0 }, opts);
        const cancelIndex = o.cancelIndex !== undefined ? o.cancelIndex : o.buttons.length - 1;
        return new Promise(resolve => {
            const win = document.createElement('div');
            const id = 'w95-msgbox-' + (++boxId);
            win.className = 'w95-msgbox';
            // Pas d'aria-modal : STOP, hors de la boîte, doit rester annoncé et utilisable
            win.setAttribute('role', o.icon === 'error' || o.icon === 'warning' ? 'alertdialog' : 'dialog');
            win.setAttribute('aria-labelledby', id + '-t');
            win.setAttribute('aria-describedby', id + '-p');
            win.innerHTML = `
<div class="w95-msgbox-title"><span id="${id}-t">${escape(o.title)}</span><button type="button" class="w95-msgbox-close" aria-label="Fermer"></button></div>
<div class="w95-msgbox-body">${iconeWindows(o.icon, 'w95-ico w95-msgbox-ico')}<p id="${id}-p"></p></div>
<div class="w95-msgbox-buttons">${o.buttons.map((b, i) => `<button type="button" data-i="${i}"${i === o.defaultIndex ? ' class="is-default"' : ''}>${escape(b)}</button>`).join('')}</div>`;
            win.querySelector('p').textContent = String(o.text);

            // Fond transparent qui bloque les clics (Windows 95 n'assombrit pas l'écran)
            const shield = document.createElement('div');
            shield.className = 'w95-msgbox-shield';
            shield.appendChild(win);
            document.body.appendChild(shield);

            // Fenêtres empilées en cascade
            const off = 18 * (boxCount++ % 6);
            win.style.left = `calc(50% - ${win.offsetWidth / 2}px + ${off}px)`;
            win.style.top = `calc(40% - ${win.offsetHeight / 2}px + ${off}px)`;

            // Tab reste dans la boîte (et STOP), Échap ne ferme que celle du dessus, puis le focus revient
            const rendreFocus = piegerFocus(win, () => close(cancelIndex));
            const close = (i) => {
                boxCount = Math.max(0, boxCount - 1);
                shield.remove();
                rendreFocus();
                resolve(i);
            };
            win.querySelectorAll('.w95-msgbox-buttons button').forEach(b => b.addEventListener('click', () => close(+b.dataset.i)));
            win.querySelector('.w95-msgbox-close').addEventListener('click', () => close(cancelIndex));
            // Clic hors de la boîte : bip, comme sous Windows... sauf sur un bouton STOP, qui marche toujours
            shield.addEventListener('click', (e) => {
                if (e.target !== shield) return;
                const stop = document.elementsFromPoint(e.clientX, e.clientY).map(x => x.closest('[data-stop]'))
                    .find(x => x && x.tagName === 'BUTTON');
                if (stop) stop.click();
                else if (window.w95Sound) window.w95Sound('ding');
            });
            dragByTitle(win);

            win.querySelectorAll('.w95-msgbox-buttons button')[o.defaultIndex].focus();
            if (window.w95Sound) window.w95Sound(BOX_SOUND[o.icon] || 'ding');
        });
    }

    // Déplacer une fenêtre par sa barre de titre
    function dragByTitle(win) {
        const bar = win.querySelector('.w95-msgbox-title');
        bar.addEventListener('pointerdown', (e) => {
            if (e.target.closest('button')) return;
            const r = win.getBoundingClientRect();
            const dx = e.clientX - r.left, dy = e.clientY - r.top;
            bar.setPointerCapture(e.pointerId);
            const move = (ev) => {
                win.style.left = Math.max(0, Math.min(innerWidth - 40, ev.clientX - dx)) + 'px';
                win.style.top = Math.max(0, Math.min(innerHeight - 30, ev.clientY - dy)) + 'px';
            };
            const up = () => { bar.removeEventListener('pointermove', move); bar.removeEventListener('pointerup', up); };
            bar.addEventListener('pointermove', move);
            bar.addEventListener('pointerup', up);
        });
    }

    // Icône d'après le texte, pour les alert() existants
    function guessIcon(text) {
        if (/erreur|échec|impossible|invalide|introuvable|refus/i.test(text)) return 'error';
        if (/sauvegardé|succès|réussi|terminé|redémarré/i.test(text)) return 'info';
        return 'warning';
    }

    const enMatch = () => typeof localState !== 'undefined' && !!localState.match_running;

    const nativeAlert = window.alert.bind(window);
    window.w95MessageBox = (opts) => (active() ? messageBox(opts) : null);
    // toast(…, 'err') de common.js : true = affiché ici
    window.w95Alert = (text, icon) => {
        if (!active()) return false;
        // Pendant un match, rien ne doit se mettre devant l'écran : bulle au lieu d'une boîte
        if (enMatch()) balloon('Erreur', text, null, true);
        else messageBox({ text, icon: icon || guessIcon(text) });
        return true;
    };
    // askConfirm() de common.js
    window.w95Confirm = (text) => (active()
        ? messageBox({ text, icon: 'question', buttons: ['Oui', 'Non'], cancelIndex: 1 }).then(i => i === 0)
        : null);

    // --- Construction ---
    function build() {
        bar = document.createElement('div');
        bar.className = 'w95-taskbar';
        bar.setAttribute('role', 'region');
        bar.setAttribute('aria-label', 'Barre des tâches');
        bar.innerHTML = `
<button type="button" class="w95-start" aria-haspopup="menu" aria-expanded="false">
  <span class="w95-flag si-95" aria-hidden="true"><i></i><i></i><i></i><i></i></span><img class="xp-drapeau si-xp" src="/xp/icone/demarrer" alt=""><b>Démarrer</b>
</button>
<button type="button" class="win-bureau" title="Afficher le bureau" aria-label="Afficher le bureau">${iconeWindows('home', 'w95-ico', 'bureau')}</button>
<div class="w95-tasks"></div>
<div class="w95-tray"><span class="w95-clock"></span></div>`;

        document.body.appendChild(bar);
        tray = bar.querySelector('.w95-tray');
        clock = bar.querySelector('.w95-clock');

        const start = bar.querySelector('.w95-start');
        start.addEventListener('click', (e) => {
            e.stopPropagation();
            toggleMenu(menu.hidden);
        });
        document.addEventListener('click', (e) => {
            if (!menu.hidden && !menu.contains(e.target)) toggleMenu(false);
        });
        bar.querySelector('.win-bureau').addEventListener('click', () => { if (window.Bureau) Bureau.montrerBureau(); else quitter(); });
        construireMenu();
        start.addEventListener('keydown', (e) => {
            if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); toggleMenu(true); }
        });
        document.addEventListener('stk:confort', () => {
            menu.querySelector('[data-action="confort"]').setAttribute('aria-checked', String(confort()));
        });
        buildApp();
        buildTasks();
    }

    // Menu Démarrer : liste (95) ou deux colonnes (XP) ; mêmes entrées, mêmes actions, même clavier
    let menuPour = null;
    function construireMenu() {
        if (menu) menu.remove();
        menuPour = habillage().nom;
        menu = document.createElement('div');
        menu.className = 'w95-menu';
        menu.setAttribute('role', 'menu');
        menu.setAttribute('aria-label', 'Démarrer');
        menu.hidden = true;
        const current = path();
        const lien = (p, sous) => `<a role="menuitem" tabindex="-1" href="${p.href}"${p.href === current ? ' class="is-current" aria-current="page"' : ''}>${iconeWindows(p.icon, 'w95-ico', p.xp)}<span>${p.label}${sous ? `<small>${sous}</small>` : ''}</span></a>`;
        const themes = `<div class="w95-sub" role="none">
    <button type="button" role="menuitem" tabindex="-1" aria-haspopup="menu" aria-expanded="false">${ico('palette')}<span>Thèmes</span><i class="w95-arrow">▸</i></button>
    <div class="w95-submenu" role="menu" aria-label="Thèmes">
      ${Object.entries(window.EIRBOT_THEMES || {}).map(([k, v]) => `<button type="button" role="menuitemradio" tabindex="-1" data-theme="${k}" aria-checked="${k === getTheme()}"${k === getTheme() ? ' class="is-current"' : ''}>${escape(v)}</button>`).join('')}
    </div>
  </div>`;
        const confortItem = `<button type="button" role="menuitemcheckbox" tabindex="-1" data-action="confort" aria-checked="false">${ico(habillage().icones === 'xp' ? 'confort' : 'gear')}<span>Mode confort</span><i class="w95-check" aria-hidden="true">✓</i></button>`;
        const page = (href) => PAGES.find(p => p.href === href);
        const arreter = (texte) => `<button type="button" role="menuitem" tabindex="-1" data-action="shutdown">${ico('power')}<span>${texte}</span></button>`;
        if (habillage().demarrer === 'colonnes') {
            menu.innerHTML = `
<div class="xp-session" aria-hidden="true"><span class="xp-photo">${ico('robot')}</span><b>EIRBOT</b></div>
<div class="xp-colonnes" role="none">
  <div class="xp-gauche" role="none">
    ${lien(page('/regles'), 'Règlement 2027')}
    ${lien(page('/blockly'), 'Créer une stratégie')}
    <hr role="separator">
    ${lien(page('/controle'))}${lien(page('/map'))}${lien({ ...page('/media'), icon: 'lecteur' })}${lien(page('/led_studio'))}${lien(page('/replay'))}${lien(page('/demineur'))}
  </div>
  <div class="xp-droite" role="none">
    ${lien({ href: '/', icon: 'home', label: 'Bureau', xp: 'bureau' })}
    ${lien({ href: '/debug', icon: 'gear', label: 'Panneau de configuration' })}
    ${lien(page('/update'))}
    <hr role="separator">
    ${themes}
    ${confortItem}
  </div>
</div>
<div class="xp-pied" role="none">
  <button type="button" role="menuitem" tabindex="-1" data-action="session">${ico('session')}<span>Fermer la session</span></button>
  ${arreter("Arrêter l'ordinateur")}
</div>`;
        } else {
            menu.innerHTML = `
<div class="w95-menu-banner" aria-hidden="true"><b>EIRBOT</b>95</div>
<div class="w95-menu-items" role="none">
  ${PAGES.filter(p => p.top).map(p => lien(p)).join('')}
  <hr role="separator">
  ${PAGES.filter(p => !p.top).map(p => lien(p)).join('')}
  <hr role="separator">
  ${themes}
  ${confortItem}
  ${arreter('Arrêter Windows…')}
</div>`;
        }
        document.body.appendChild(menu);
        const sub = menu.querySelector('.w95-sub'), subBtn = sub.querySelector('[aria-haspopup]');
        const sousMenu = {
            ouvrir: () => { sub.classList.add('is-open'); subBtn.setAttribute('aria-expanded', 'true'); },
            fermer: () => { sub.classList.remove('is-open'); subBtn.setAttribute('aria-expanded', 'false'); subBtn.focus(); },
        };
        subBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            if (sub.classList.contains('is-open')) sousMenu.fermer(); else sousMenu.ouvrir();   // tactile : pas de survol
        });
        clavierMenu = WinMenus.vertical(menu, { fermer: () => { toggleMenu(false); bar.querySelector('.w95-start').focus(); }, sousMenu });
        const confortBtn = menu.querySelector('[data-action="confort"]');
        confortBtn.setAttribute('aria-checked', String(confort()));
        confortBtn.addEventListener('click', () => { toggleMenu(false); setConfort(!confort()); });
        menu.querySelectorAll('[data-theme]').forEach(b => b.addEventListener('click', () => {
            toggleMenu(false);
            if (window.setTheme) window.setTheme(b.dataset.theme);
        }));
        const session = menu.querySelector('[data-action="session"]');
        if (session) session.addEventListener('click', () => { toggleMenu(false); w95Sound('session'); setTheme('stk'); });
        menu.querySelector('[data-action="shutdown"]').addEventListener('click', () => {
            toggleMenu(false);
            shutdown();
        });
    }

    function toggleMenu(open) {
        if (!menu) return;
        menu.hidden = !open;
        if (!open) menu.querySelectorAll('.w95-sub').forEach(s => s.classList.remove('is-open'));
        bar.querySelector('.w95-start').setAttribute('aria-expanded', open ? 'true' : 'false');
        bar.querySelector('.w95-start').classList.toggle('is-pressed', open);
        if (open && clavierMenu) clavierMenu.premier();
    }

    // « Il est maintenant possible d'éteindre votre ordinateur » -> retour au thème par défaut
    function shutdown() {
        if (window.w95Sound) window.w95Sound('arret');
        const screen = document.createElement('div');
        screen.className = 'w95-shutdown';
        screen.innerHTML = `<p>${habillage().arret}</p>`;
        document.body.appendChild(screen);
        setTimeout(() => {
            screen.remove();
            if (window.setTheme) window.setTheme('stk');
        }, 2500);
    }

    // Un seul bouton dans la barre des tâches : l'application de la page
    function buildTasks() {
        if (window.Bureau) return;   // accueil : un bouton par fenêtre (bureau.js)
        const box = bar.querySelector('.w95-tasks');
        const page = PAGES.find(p => p.href === path());
        const pt = document.querySelector('.page-title .w95-only') || document.querySelector('.page-title');
        const title = (APPS[path()] && APPS[path()].title) || (pt && pt.textContent) || (page && page.label) || document.title;
        box.innerHTML = `<button type="button" class="w95-task is-active" aria-current="page">${ico(page ? page.icon : 'home')}<span>${escape(title.trim())}</span></button>`;
    }

    // --- Applications : barre de menus, barre d'état, cadres de groupe, onglets ---
    const call = (name, ...args) => () => {
        const fn = window[name];
        if (typeof fn === 'function') fn(...args);
    };
    const click = (sel) => () => { const el = document.querySelector(sel); if (el) el.click(); };
    const ABOUT = { label: 'À propos de EIRBOT', run: () => messageBox({
        title: 'À propos de EIRBOT', icon: 'info',
        text: `EIRBOT pour ${habillage().nom}\nEirbot — Coupe de France de robotique\n\nCe logiciel est fourni « tel quel ». Le robot aussi.` }) };
    const CLOSE = { label: 'Fermer', run: () => quitter() };

    // Retour au bureau ; Strat Studio demande avant de perdre des blocs
    async function quitter() {
        const blocs = path() === '/blockly' && typeof workspace !== 'undefined' ? workspace.getAllBlocks(false).length : 0;
        if (blocs && !await messageBox({ text: 'Quitter Strat Studio ?\nLes modifications non enregistrées seront perdues.', icon: 'question',
            buttons: ['Quitter', 'Annuler'], defaultIndex: 1 }).then(i => i === 0)) return;
        location.href = '/';
    }

    // Par page : titre de la fenêtre, menus (items : label + run, ou '-' pour un séparateur),
    // champs de la barre d'état ({ mirror: sélecteur, fmt: 'Texte : %' } recopie un élément de la page)
    // Menus et barres d'état par page : static/js/win95_apps.js (tabSections est déclaré plus bas : appel différé)
    const APPS = window.EirbotWin95Apps({ ABOUT, CLOSE, PAGES, call, click, messageBox, showTab, shutdown,
                                         tabSections: () => tabSections() });

    // « &Fichier » -> F souligné
    const accel = (label) => escape(label).replace(/&amp;(.)/, '<u>$1</u>');

    function buildMenubar(header, menus) {
        const nav = document.createElement('div');
        let barre = null;
        nav.className = 'w95-menubar w95-only';
        menus.forEach(([title, items]) => {
            const item = document.createElement('div');
            item.className = 'w95-mb-item';
            item.innerHTML = `<button type="button">${accel(title)}</button><div class="w95-mb-menu"></div>`;
            const list = item.querySelector('.w95-mb-menu');
            items.forEach(it => {
                if (it === '-') { list.appendChild(document.createElement('hr')); return; }
                const b = document.createElement('button');
                b.type = 'button';
                b.textContent = it.label;
                b.addEventListener('click', () => { barre.fermer(); it.run(); });
                list.appendChild(b);
            });
            nav.appendChild(item);
        });
        header.insertAdjacentElement('afterend', nav);
        barre = WinMenus.barre(nav);
    }

    function buildStatusbar(frame, fields) {
        const sb = document.createElement('div');
        sb.className = 'w95-statusbar w95-only';
        sb.setAttribute('role', 'region');
        sb.setAttribute('aria-label', "Barre d'état");
        const main = document.createElement('span');
        main.className = 'w95-sb-main';
        main.textContent = 'Prêt';
        sb.appendChild(main);
        (fields || []).forEach(f => {
            const span = document.createElement('span');
            const src = document.querySelector(f.mirror);
            if (!src) return;
            const copy = () => {
                let t = (src.innerText || src.textContent || '').trim() || '—';
                if (/\p{L}{3}/u.test(t) && t === t.toUpperCase()) t = sentenceCase(t);
                span.textContent = f.fmt.replace('%', t);
            };
            copy();
            new MutationObserver(copy).observe(src, { childList: true, subtree: true, characterData: true });
            sb.appendChild(span);
        });
        frame.appendChild(sb);
    }

    // Debug : sections data-task -> onglets d'une feuille de propriétés (OK / Annuler / Appliquer)
    const TAB_KEY = 'stk-win95-tab:' + location.pathname;
    const tabSections = () => Array.from(document.querySelectorAll('section[data-task]'));

    function buildTabs() {
        const secs = tabSections();
        if (!secs.length) return;
        const strip = document.createElement('div');
        strip.className = 'w95-tabs w95-only';
        strip.setAttribute('aria-label', 'Sections');
        WinMenus.onglets(strip, (i) => showTab(i));
        strip.innerHTML = secs.map((s, i) => `<button type="button" class="w95-tab" role="tab" id="w95-tab-${i}" aria-controls="w95-panel-${i}" data-i="${i}">${escape(s.dataset.task)}</button>`).join('');
        strip.querySelectorAll('.w95-tab').forEach(b => b.addEventListener('click', () => showTab(+b.dataset.i)));
        secs[0].parentElement.insertBefore(strip, secs[0]);
        secs.forEach((s, i) => {
            s.classList.add('w95-tabpanel');
            s.id = s.id || 'w95-panel-' + i;
            strip.children[i].setAttribute('aria-controls', s.id);
        });

        const buttons = document.createElement('div');
        buttons.className = 'w95-propsheet-buttons w95-only';
        buttons.innerHTML = '<button type="button" data-b="ok">OK</button><button type="button" data-b="cancel">Annuler</button><button type="button" disabled>Appliquer</button>';
        buttons.querySelectorAll('[data-b]').forEach(b => b.addEventListener('click', () => { location.href = '/'; }));
        secs[secs.length - 1].insertAdjacentElement('afterend', buttons);

        let saved = 0;
        try { saved = parseInt(sessionStorage.getItem(TAB_KEY), 10) || 0; } catch (e) { /* stockage bloqué */ }
        showTab(Math.min(saved, secs.length - 1));
    }

    function showTab(i) {
        if (i < 0) return;
        tabSections().forEach((s, k) => {
            s.classList.toggle('w95-tab-hidden', k !== i);
            s.setAttribute('role', 'tabpanel');
            s.setAttribute('aria-labelledby', 'w95-tab-' + k);
        });
        document.querySelectorAll('.w95-tab').forEach((b, k) => {
            b.classList.toggle('is-active', k === i);
            b.setAttribute('aria-selected', k === i ? 'true' : 'false');
            b.tabIndex = k === i ? 0 : -1;
        });
        try { sessionStorage.setItem(TAB_KEY, String(i)); } catch (e) { /* stockage bloqué */ }
        window.dispatchEvent(new Event('resize'));  // graphiques mesurés à l'affichage
    }

    function buildApp() {
        const header = document.querySelector('.header');
        if (!header) return;
        const app = APPS[path()] || {};
        const frame = header.parentElement;
        frame.classList.add('w95-appframe');
        // Titre de la fenêtre propre au thème (l'original reste pour les autres thèmes)
        const pt = header.querySelector('.page-title');
        if (app.title && pt) {
            pt.innerHTML = `<span class="w95-hide">${pt.innerHTML}</span><span class="w95-only">${escape(app.title)}</span>`;
        }
        // Vrais boutons de fenêtre : réduire ou fermer ramène au bureau
        header.insertAdjacentHTML('beforeend', boutonsFenetre(app.title || 'EIRBOT'));
        header.querySelector('[data-b="min"]').addEventListener('click', quitter);
        header.querySelector('[data-b="fermer"]').addEventListener('click', quitter);
        header.querySelector('[data-b="max"]').addEventListener('click', () => {
            if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(() => {});
        });
        if (app.menus && !document.getElementById('w95Menubar')) buildMenubar(header, app.menus);
        if (!frame.querySelector('.w95-statusbar')) buildStatusbar(frame, app.status);
        buildTabs();
    }

    function escape(s) {
        return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    }

    function tick() {
        if (!clock) return;
        const d = new Date();
        clock.textContent = String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
    }

    // --- Bulle de la zone de notification (mises à jour, Tux…) ---
    let balloonEl = null;
    function balloon(title, text, onClick, urgent) {
        if (balloonEl) balloonEl.remove();
        const b = document.createElement('div');
        b.className = 'w95-balloon';
        b.setAttribute('role', urgent ? 'alert' : 'status');
        b.classList.toggle('is-urgent', !!urgent);
        b.innerHTML = `<button type="button" class="w95-balloon-x" aria-label="Fermer">×</button><b>${escape(title)}</b><p>${escape(text)}</p>`;
        b.querySelector('.w95-balloon-x').addEventListener('click', (e) => { e.stopPropagation(); b.remove(); });
        if (onClick) b.addEventListener('click', onClick);
        b.tabIndex = onClick ? 0 : -1;
        b.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target === b && onClick) onClick(); });
        document.body.appendChild(b);
        balloonEl = b;
        setTimeout(() => { if (b.isConnected) b.remove(); }, 15000);
        if (window.w95Sound) window.w95Sound(urgent ? 'erreur' : 'bulle');
    }

    // --- Mises à jour disponibles (winupdate.go) : icône dans la zone de notification ---
    const UPDATE_EVERY = 5 * 60 * 1000;
    let updateTimer = null;

    async function checkUpdates() {
        if (!active() || !tray) return;
        let st;
        try { st = await (await fetch('/api/update/status')).json(); } catch (e) { return; }
        let btn = tray.querySelector('.w95-tray-update');
        if (!st || !st.available || path() === '/update') {
            if (btn) btn.hidden = true;
            return;
        }
        if (!btn) {
            btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'w95-tray-update';
            btn.setAttribute('aria-label', 'Mises à jour disponibles');
            btn.innerHTML = ico('update');
            btn.addEventListener('click', () => { location.href = '/update'; });
            tray.insertBefore(btn, tray.firstChild);
        }
        btn.hidden = false;
        btn.title = `${st.available} mise(s) à jour disponible(s)`;
        // Une bulle par nouvel état du dépôt, pas à chaque page
        const key = `${st.head}:${st.behind}:${st.robot_commit}`;
        let seen = false;
        try { seen = sessionStorage.getItem('stk-w95-update') === key; sessionStorage.setItem('stk-w95-update', key); } catch (e) { /* stockage bloqué */ }
        if (!seen) {
            balloon('Mises à jour disponibles', 'De nouvelles mises à jour sont disponibles pour EIRBOT. Cliquez ici pour les installer.',
                () => { location.href = '/update'; });
        }
    }

    // Pour tux.js et les pages
    window.w95MessageBox = (opts) => messageBox(opts);
    window.w95Shutdown = () => shutdown();
    window.w95Balloon = balloon;

    // --- Activation / désactivation selon le thème ---
    function sync() {
        const sysInfo = document.getElementById('sys-info');
        if (active()) {
            if (!bar) {
                build();
                decorate(document);
                swapIcons(document);
                fixCaps(document.body);
                // Fenêtres et boutons créés plus tard (code PIN, listes, etc.)
                new MutationObserver(muts => muts.forEach(m => m.addedNodes.forEach(n => {
                    if (n.nodeType !== 1) return;
                    if (n.matches('.card-title') || n.querySelector('.card-title')) decorate(n.parentNode || n);
                    if (n.matches('svg.icon') || n.querySelector('svg.icon')) swapIcons(n.parentNode || n);
                    if (active()) fixCaps(n.parentElement || n);
                }))).observe(document.body, { childList: true, subtree: true });
            }
            bar.hidden = false;
            if (menuPour !== habillage().nom) construireMenu();
            if (!capsOriginal.size) fixCaps(document.body);
            document.body.classList.add('w95-has-taskbar', 'w95-app');
            // Les infos système (IP, robot, batterie) vont dans la zone de notification
            window.alert = (text) => {
                const icon = guessIcon(String(text));
                if (icon === 'error') document.dispatchEvent(new CustomEvent('stk:error', { detail: text }));
                if (enMatch()) balloon('EIRBOT', String(text), null, icon === 'error');
                else messageBox({ text, icon });
            };
            if (sysInfo && sysInfo.parentNode !== tray) {
                sysInfoHome = { parent: sysInfo.parentNode, next: sysInfo.nextSibling };
                tray.insertBefore(sysInfo, clock);
            }
            placerStop();
            if (window.Bureau) Bureau.activer(bar.querySelector('.w95-tasks'));
            tick();
            if (!clockTimer) clockTimer = setInterval(tick, 10000);
            if (!updateTimer) {
                checkUpdates();
                updateTimer = setInterval(checkUpdates, UPDATE_EVERY);
            }
        } else {
            if (bar) bar.hidden = true;
            placerStop();
            if (window.Bureau) Bureau.desactiver();
            restoreCaps();
            sectionsSansOnglets();
            if (menu) menu.hidden = true;
            document.body.classList.remove('w95-has-taskbar', 'w95-app');
            window.alert = nativeAlert;
            if (sysInfo && sysInfoHome && sysInfo.parentNode === tray) {
                sysInfoHome.parent.insertBefore(sysInfo, sysInfoHome.next);
            }
            clearInterval(clockTimer);
            clockTimer = null;
            clearInterval(updateTimer);
            updateTimer = null;
            if (balloonEl) balloonEl.remove();
        }
    }

    // STOP (securite.js) : dans la barre des tâches, sinon dans l'en-tête de la page
    function placerStop() {
        const b = window.stopBouton;
        if (!b) return;
        const lieu = active() && bar ? bar : document.querySelector('.header') || document.body;
        if (b.parentNode === lieu) return;
        if (lieu === bar) bar.insertBefore(b, tray); else lieu.appendChild(b);
    }

    // Autres thèmes : les sections de Debug sont toutes visibles, ce ne sont plus des onglets
    function sectionsSansOnglets() {
        tabSections().forEach(s => { s.removeAttribute('role'); s.removeAttribute('aria-labelledby'); });
    }

    function init() {
        document.addEventListener('stk:stop-pret', placerStop);
        sync();
        // Page construite : on l'affiche (windows.css la cache jusque-là, pour qu'elle ne « saute » pas)
        document.documentElement.classList.add('win-pret');
        new MutationObserver(sync).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
