// Bureau Windows de l'accueil (95 et XP) : de vraies fenêtres (déplacer, redimensionner, réduire, agrandir,
// fermer, passer devant), leurs boutons dans la barre des tâches, leurs icônes sur le bureau, clic droit.
// Une fenêtre = un élément [data-fenetre="Titre"][data-icone="nom"] ; une icône = [data-ouvre="id"].
// Appelé par win95.js (activer / desactiver) ; l'aspect est dans windows.css. Dans les autres thèmes, rien
// de tout cela ne se voit : tout passe par des attributs et des variables que seule windows.css lit.
window.Bureau = (function () {
    'use strict';

    const CLE = 'stk-bureau';
    const grand = window.matchMedia('(min-width: 901px) and (min-height: 501px)');   // sinon : fenêtres empilées
    const home = document.querySelector('main.home');
    if (!home) return null;

    let fens = [], zone = null, actif = false, z = 10, menu = null, memo = {};
    try { memo = JSON.parse(localStorage.getItem(CLE)) || {}; } catch (e) { /* stockage bloqué */ }

    const etat = (f) => f.dataset.etat || 'ouverte';           // ouverte | reduite | fermee
    const visible = (f) => etat(f) === 'ouverte';
    const borne = (v, min, max) => Math.max(min, Math.min(Math.max(min, max), v));

    function sauver() {
        fens.forEach(f => { memo[f.id] = { ...memo[f.id], etat: etat(f), max: f.hasAttribute('data-max') }; });
        try { localStorage.setItem(CLE, JSON.stringify(memo)); } catch (e) { /* stockage bloqué */ }
    }

    // --- Place et taille ---
    function poser(f, x, y, l, h) {
        const W = home.clientWidth, H = home.clientHeight;
        l = borne(l, 260, W);
        x = borne(x, 0, W - Math.min(l, 120));
        y = borne(y, 0, H - 40);                     // la barre de titre reste toujours attrapable
        f.style.setProperty('--x', x + 'px');
        f.style.setProperty('--y', y + 'px');
        f.style.setProperty('--l', l + 'px');
        f.style.setProperty('--h', h ? h + 'px' : 'auto');
        return { x, y, l, h };
    }

    // Disposition de départ : icônes à gauche, match au centre, état et commandes à droite
    function ranger() {
        const W = home.clientWidth, H = home.clientHeight, marge = 18;
        // Bord droit des icônes elles-mêmes : la grille en colonnes annonce une largeur fausse
        const icones = Math.max(...Array.from(home.querySelectorAll('.nav-grid .tile'), t => t.offsetLeft + t.offsetParent.offsetLeft + t.offsetWidth));
        const droite = borne(W * 0.3, 300, 420), x0 = icones + marge;
        const [match, robot, commandes] = fens;
        poser(robot, W - droite - marge, marge, droite, 0);
        poser(commandes, W - droite - marge, marge * 2 + robot.offsetHeight, droite, 0);
        // Boîte de propriétés compacte (XP) ou grande fenêtre (95) : --win-match-l / -h dans les feuilles de style
        const cs = getComputedStyle(document.documentElement), taille = (n) => parseInt(cs.getPropertyValue(n), 10) || 0;
        const h = taille('--win-match-h');
        poser(match, x0, marge, Math.min(W - droite - marge * 2 - x0, taille('--win-match-l')), h && Math.min(H - marge * 2, h));
    }

    function placer() {
        if (!actif || !grand.matches) return;
        ranger();
        fens.forEach(f => { const m = memo[f.id]; if (m && m.l) poser(f, m.x, m.y, m.l, m.h); });
    }

    // --- États ---
    function devant(f) {
        f.style.setProperty('--z', ++z);
        fens.forEach(g => g.classList.toggle('est-active', g === f));
        majTaches();
    }

    function ouvrir(f, focus) {
        f.dataset.etat = 'ouverte';
        devant(f);
        sauver();
        if (focus) f.querySelector('.win-titre').focus({ preventScroll: grand.matches });
        if (!grand.matches) f.scrollIntoView({ block: 'start' });
    }

    function cacher(f, quoi) {
        f.dataset.etat = quoi;
        f.classList.remove('est-active');
        const suivante = fens.filter(visible).sort((a, b) => b.style.getPropertyValue('--z') - a.style.getPropertyValue('--z'))[0];
        if (suivante) devant(suivante); else majTaches();
        sauver();
        // Le focus suit : bouton de la barre des tâches (réduite) ou icône du bureau (fermée)
        const vers = quoi === 'reduite' ? zone && zone.querySelector(`[data-fen="${f.id}"]`) : home.querySelector(`[data-ouvre="${f.id}"]`);
        if (vers) vers.focus({ preventScroll: true });
    }

    function agrandir(f) {
        const max = f.toggleAttribute('data-max');
        const b = f.querySelector('[data-b="max"]');
        b.setAttribute('aria-label', max ? 'Restaurer' : 'Agrandir');
        b.title = b.getAttribute('aria-label');
        devant(f);
        sauver();
    }

    // --- Barre des tâches ---
    function majTaches() {
        if (!actif || !zone) return;
        const ouvertes = fens.filter(f => etat(f) !== 'fermee');
        const cle = ouvertes.map(f => f.id + etat(f) + f.classList.contains('est-active')).join();
        if (zone.dataset.cle === cle) return;
        zone.dataset.cle = cle;
        const avecFocus = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.fen : null;
        zone.innerHTML = ouvertes.map(f => `<button type="button" class="w95-task${f.classList.contains('est-active') ? ' is-active' : ''}" data-fen="${f.id}" aria-pressed="${visible(f)}" title="${f.dataset.fenetre}">${iconeWindows(f.dataset.icone, 'w95-ico', f.dataset.iconeXp)}<span>${f.dataset.fenetre}</span></button>`).join('');
        if (avecFocus) { const b = zone.querySelector(`[data-fen="${avecFocus}"]`); if (b) b.focus(); }
    }

    function clicTache(e) {
        const b = e.target.closest('[data-fen]');
        if (!b || !actif) return;
        const f = document.getElementById(b.dataset.fen);
        if (visible(f) && f.classList.contains('est-active') && grand.matches) cacher(f, 'reduite'); else ouvrir(f);
    }

    // Bouton « Afficher le bureau »
    function montrerBureau() {
        const ouvertes = fens.filter(visible);
        if (ouvertes.length) ouvertes.forEach(f => { f.dataset.etat = 'reduite'; f.classList.remove('est-active'); });
        else fens.filter(f => etat(f) === 'reduite').forEach(f => { f.dataset.etat = 'ouverte'; });
        majTaches();
        sauver();
    }

    function toutRanger() {
        memo = {};
        fens.forEach(f => { f.dataset.etat = 'ouverte'; f.removeAttribute('data-max'); f.style.removeProperty('--z'); });
        if (grand.matches) ranger();
        devant(fens[0]);
        sauver();
    }

    // --- Déplacer par la barre de titre, redimensionner par le coin ---
    function glisser(f, titre) {
        titre.addEventListener('pointerdown', (e) => {
            if (e.button || e.target.closest('button') || !grand.matches || f.hasAttribute('data-max')) return;
            const r = f.getBoundingClientRect(), b = home.getBoundingClientRect(), k = r.width / f.offsetWidth || 1;   // k : zoom (confort)
            const dx = (e.clientX - r.left) / k, dy = (e.clientY - r.top) / k;
            const h = parseFloat(f.style.getPropertyValue('--h')) || 0, l = f.offsetWidth;
            titre.setPointerCapture(e.pointerId);
            // Écouteurs sur la page : si la capture se perd (deuxième souris, écran tactile), la fenêtre suit encore
            const bouger = (ev) => { if (ev.pointerId === e.pointerId && ev.buttons) memo[f.id] = { ...memo[f.id], ...poser(f, (ev.clientX - b.left) / k - dx, (ev.clientY - b.top) / k - dy, l, h) }; };
            const fin = () => {
                window.removeEventListener('pointermove', bouger);
                window.removeEventListener('pointerup', fin);
                window.removeEventListener('pointercancel', fin);
                sauver();
            };
            window.addEventListener('pointermove', bouger);
            window.addEventListener('pointerup', fin);
            window.addEventListener('pointercancel', fin);
        });
        titre.addEventListener('dblclick', (e) => { if (!e.target.closest('button') && grand.matches) agrandir(f); });
        // Au clavier, barre de titre sélectionnée : flèches = déplacer, Maj + flèches = redimensionner
        titre.addEventListener('keydown', (e) => {
            const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
            if (!d || e.target !== titre || !grand.matches || f.hasAttribute('data-max')) return;
            e.preventDefault();
            const x = f.offsetLeft, y = f.offsetTop, l = f.offsetWidth, h = f.offsetHeight, p = 20;
            const v = e.shiftKey ? [x, y, l + d[0] * p, borne(h + d[1] * p, 120, home.clientHeight)]
                : [x + d[0] * p, y + d[1] * p, l, parseFloat(f.style.getPropertyValue('--h')) || 0];
            memo[f.id] = { ...memo[f.id], ...poser(f, ...v) };
            sauver();
        });
        // Coin en bas à droite : poignée native du navigateur (resize: both) ; taille gardée au relâchement
        f.addEventListener('pointerup', () => {
            if (!f.style.width && !f.style.height) return;
            memo[f.id] = { ...memo[f.id], ...poser(f, f.offsetLeft, f.offsetTop, f.offsetWidth, f.offsetHeight) };
            f.style.width = f.style.height = '';
            sauver();
        });
    }

    // --- Icônes : comme sous Windows, un clic choisit, un double-clic ouvre ---
    // Au doigt et au clavier (Entrée), une seule action suffit. Rien ne change au survol.
    function choisir(tuile) {
        home.querySelectorAll('.tile.est-choisie').forEach(t => { if (t !== tuile) t.classList.remove('est-choisie'); });
        if (tuile) tuile.classList.add('est-choisie');
    }

    let pointeur = 'mouse';
    function clicIcone(e) {
        const tuile = e.target.closest('.tile');
        if (!tuile || !actif || e.detail === 0 || pointeur !== 'mouse' || e.ctrlKey || e.metaKey) return;
        choisir(tuile);
        if (e.detail < 2) { e.preventDefault(); e.stopPropagation(); }   // 2e clic : lien ou bouton suivi normalement
    }

    // --- Clic droit sur le bureau ---
    function menuContextuel(e) {
        if (!actif || e.target.closest('.fenetre, a, button, .w95-taskbar')) return;
        e.preventDefault();
        fermerMenu();
        menu = document.createElement('div');
        menu.className = 'w95-mb-menu win-contexte';
        menu.setAttribute('role', 'menu');
        menu.setAttribute('aria-label', 'Bureau');
        [['Ranger les fenêtres', toutRanger], ['Afficher le bureau', montrerBureau], null,
         ['Actualiser', () => location.reload()], ['Propriétés…', () => { location.href = '/debug'; }]].forEach(o => {
            if (!o) { menu.insertAdjacentHTML('beforeend', '<hr role="separator">'); return; }
            const b = document.createElement('button');
            b.type = 'button';
            b.setAttribute('role', 'menuitem');
            b.tabIndex = -1;
            b.textContent = o[0];
            b.addEventListener('click', () => { fermerMenu(); o[1](); });
            menu.appendChild(b);
        });
        document.body.appendChild(menu);
        menu.style.left = borne(e.clientX, 0, innerWidth - menu.offsetWidth - 4) + 'px';
        menu.style.top = borne(e.clientY, 0, innerHeight - menu.offsetHeight - 40) + 'px';
        WinMenus.vertical(menu, { fermer: fermerMenu }).premier();
    }
    function fermerMenu() { if (menu) { menu.remove(); menu = null; } }

    // --- Construction (une fois) ---
    function construire() {
        fens = Array.from(home.querySelectorAll('[data-fenetre]'));
        fens.forEach(f => {
            f.classList.add('fenetre');
            f.setAttribute('role', 'region');
            f.setAttribute('aria-label', f.dataset.fenetre);
            const t = document.createElement('div');
            t.className = 'win-titre';
            t.tabIndex = 0;
            t.setAttribute('role', 'group');
            t.setAttribute('aria-label', `Barre de titre ${f.dataset.fenetre} : flèches pour déplacer, Maj et flèches pour redimensionner`);
            t.innerHTML = `${iconeWindows(f.dataset.icone, 'w95-ico win-titre-ico', f.dataset.iconeXp)}<span>${f.dataset.fenetre}</span>${boutonsFenetre(f.dataset.fenetre)}`;
            f.prepend(t);
            t.querySelector('[data-b="min"]').addEventListener('click', () => cacher(f, 'reduite'));
            t.querySelector('[data-b="max"]').addEventListener('click', () => agrandir(f));
            t.querySelector('[data-b="fermer"]').addEventListener('click', () => cacher(f, 'fermee'));
            f.addEventListener('pointerdown', () => { if (actif && !f.classList.contains('est-active')) devant(f); });
            f.addEventListener('focusin', () => { if (actif && !f.classList.contains('est-active')) devant(f); });
            const m = memo[f.id];
            if (m && m.etat) f.dataset.etat = m.etat;
            if (m && m.max) agrandir(f);
            glisser(f, t);
        });
        home.querySelectorAll('[data-ouvre]').forEach(b => b.addEventListener('click', () => ouvrir(document.getElementById(b.dataset.ouvre), true)));
        // Volet « Autres tâches » repliable, comme dans l'Explorateur de XP
        home.querySelectorAll('button.xp-volet').forEach(b => b.addEventListener('click', () => {
            b.setAttribute('aria-expanded', String(b.getAttribute('aria-expanded') !== 'true'));
        }));
        const grille = home.querySelector('.nav-grid');
        grille.addEventListener('click', clicIcone, true);
        grille.addEventListener('dragstart', (e) => e.preventDefault());
        document.addEventListener('pointerdown', (e) => {
            pointeur = e.pointerType;
            if (actif && !e.target.closest('.tile')) choisir(null);
        });
        // Icône choisie : teintée de la couleur de sélection (windows.css, --win-selection)
        document.body.insertAdjacentHTML('beforeend', '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="win-selection" color-interpolation-filters="sRGB"><feFlood result="c"/><feComposite in="c" in2="SourceGraphic" operator="in"/><feComponentTransfer result="t"><feFuncA type="linear" slope=".5"/></feComponentTransfer><feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="t"/></feMerge></filter></svg>');
        document.addEventListener('contextmenu', menuContextuel);
        document.addEventListener('pointerdown', (e) => { if (menu && !menu.contains(e.target)) fermerMenu(); });
        window.addEventListener('resize', placer);
        // « État du robot » grandit quand la liste des stratégies arrive : tant que rien n'a été déplacé à la
        // main, les fenêtres de droite gardent leur espace
        new ResizeObserver(() => { if (!fens.some(f => memo[f.id] && memo[f.id].l)) placer(); }).observe(fens[1]);
        grand.addEventListener('change', placer);
        // Un match démarre : le chrono et les commandes reviennent à l'écran
        document.addEventListener('stk:match', (e) => {
            if (!actif || !e.detail.enCours) return;
            [fens[2], fens[0]].forEach(f => { if (!visible(f)) f.dataset.etat = 'ouverte'; devant(f); });
        });
    }

    return {
        activer(taches) {
            if (!fens.length) construire();
            actif = true;
            if (zone !== taches) { zone = taches; zone.addEventListener('click', clicTache); }
            zone.dataset.cle = '';
            placer();
            const premiere = fens.find(f => visible(f) && f.classList.contains('est-active')) || fens.find(visible);
            if (premiere) devant(premiere); else majTaches();
        },
        desactiver() { actif = false; fermerMenu(); },
        montrerBureau,
    };
})();

// Réduire / agrandir / fermer : vrais boutons, dessinés par windows.css (aussi dans l'en-tête des autres pages)
function boutonsFenetre(titre) {
    return `<span class="win-boutons">${[['min', 'Réduire'], ['max', 'Agrandir'], ['fermer', 'Fermer']].map(([b, n]) =>
        `<button type="button" data-b="${b}" aria-label="${n} (${titre})" title="${n}"></button>`).join('')}</span>`;
}
