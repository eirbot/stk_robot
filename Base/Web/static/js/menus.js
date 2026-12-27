// Menus et onglets utilisables au clavier (interfaces « windows » : win95.js, Strat Studio).
// Comportement seulement ; l'aspect est dans windows.css.
//   WinMenus.barre(nav)       : barre de menus (Alt + lettre soulignée, F10, flèches, Échap)
//   WinMenus.vertical(el, o)  : menu vertical (flèches, Début, Fin, première lettre, Échap)
//   WinMenus.onglets(liste)   : onglets (flèches)
window.WinMenus = (function () {
    'use strict';

    const visible = (el) => el.offsetParent !== null && !el.disabled;

    // Déplacement dans une liste d'éléments ; renvoie true si la touche a servi
    function deplacer(els, e, precedent, suivant) {
        const i = els.indexOf(document.activeElement);
        let k = -1;
        if (e.key === suivant) k = (i + 1) % els.length;
        else if (e.key === precedent) k = (i - 1 + els.length) % els.length;
        else if (e.key === 'Home') k = 0;
        else if (e.key === 'End') k = els.length - 1;
        else if (e.key.length === 1 && /\S/.test(e.key) && !e.altKey && !e.ctrlKey && !e.metaKey) {
            const c = e.key.toLowerCase();
            for (let n = 1; n <= els.length && k < 0; n++) {
                const j = (i + n) % els.length;
                if (els[j].textContent.trim().toLowerCase().startsWith(c)) k = j;
            }
        }
        if (k < 0 || !els.length) return false;
        e.preventDefault();
        els[k].focus();
        return true;
    }

    let n = 0;

    function barre(nav) {
        const items = Array.from(nav.querySelectorAll('.w95-mb-item'));
        const titres = items.map(i => i.querySelector('button'));
        const menuDe = (item) => item.querySelector('.w95-mb-menu');
        const entrees = (item) => Array.from(menuDe(item).querySelectorAll('button')).filter(visible);
        // Repère « navigation » autour, rôle menubar à l'intérieur (display: contents : même mise en page)
        const barreEl = document.createElement('div');
        barreEl.style.display = 'contents';
        barreEl.setAttribute('role', 'menubar');
        barreEl.setAttribute('aria-label', "Menus de l'application");
        barreEl.append(...nav.childNodes);
        nav.append(barreEl);
        nav.setAttribute('role', 'navigation');
        nav.setAttribute('aria-label', "Menus de l'application");

        const fermer = () => items.forEach((it, k) => {
            it.classList.remove('is-open');
            titres[k].setAttribute('aria-expanded', 'false');
        });
        const ouvrir = (k, premier) => {
            fermer();
            items[k].classList.add('is-open');
            titres[k].setAttribute('aria-expanded', 'true');
            if (premier !== undefined) {
                const es = entrees(items[k]);
                if (es.length) es[premier < 0 ? es.length - 1 : premier].focus();
            }
        };
        const ouvert = () => items.findIndex(i => i.classList.contains('is-open'));
        const viser = (k) => { titres.forEach((t, j) => { t.tabIndex = j === k ? 0 : -1; }); titres[k].focus(); };

        items.forEach((item, k) => {
            const t = titres[k], menu = menuDe(item);
            menu.id = menu.id || 'win-menu-' + (++n);
            menu.setAttribute('role', 'menu');
            menu.setAttribute('aria-label', t.textContent.trim() === '?' ? 'Aide' : t.textContent.trim());
            if (t.textContent.trim() === '?') t.setAttribute('aria-label', 'Aide');
            menu.querySelectorAll('button').forEach(b => { b.setAttribute('role', 'menuitem'); b.tabIndex = -1; });
            menu.querySelectorAll('hr').forEach(h => h.setAttribute('role', 'separator'));
            item.setAttribute('role', 'none');
            t.setAttribute('role', 'menuitem');
            t.setAttribute('aria-haspopup', 'menu');
            t.setAttribute('aria-expanded', 'false');
            t.setAttribute('aria-controls', menu.id);
            t.tabIndex = k ? -1 : 0;
            t.addEventListener('click', (e) => {
                e.stopPropagation();
                if (item.classList.contains('is-open')) fermer();
                // e.detail === 0 : activé au clavier -> focus dans le menu
                else ouvrir(k, e.detail === 0 ? 0 : undefined);
            });
            // Un menu ouvert : survoler un autre titre l'ouvre, comme sous Windows
            t.addEventListener('mouseenter', () => { if (ouvert() >= 0) ouvrir(k); });
        });

        nav.addEventListener('keydown', (e) => {
            const k = items.findIndex(i => i.contains(document.activeElement));
            if (k < 0) return;
            const dansTitre = document.activeElement === titres[k];
            let servi = true;
            if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
                const j = (k + (e.key === 'ArrowRight' ? 1 : -1) + items.length) % items.length;
                const etaitOuvert = ouvert() >= 0;
                viser(j);
                if (etaitOuvert) ouvrir(j, 0);
            } else if (e.key === 'Escape') {
                servi = ouvert() >= 0 || !dansTitre;
                fermer();
                viser(k);
            } else if (dansTitre && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
                ouvrir(k, e.key === 'ArrowDown' ? 0 : -1);
            } else if (!dansTitre) {
                servi = deplacer(entrees(items[k]), e, 'ArrowUp', 'ArrowDown');
                if (e.key === 'Tab') fermer();
            } else {
                servi = false;
            }
            if (servi) { e.preventDefault(); e.stopPropagation(); }   // pas de conduite du robot aux flèches
        });

        document.addEventListener('keydown', (e) => {
            if (nav.offsetParent === null || document.querySelector('.w95-msgbox-shield, .pin-overlay')) return;
            if (e.key === 'F10' && !e.shiftKey) { e.preventDefault(); viser(0); return; }
            if (!e.altKey || e.ctrlKey || e.metaKey || e.key.length !== 1) return;
            const c = e.key.toLowerCase();
            const k = titres.findIndex(t => { const u = t.querySelector('u'); return u && u.textContent.toLowerCase() === c; });
            if (k >= 0) { e.preventDefault(); viser(k); ouvrir(k, 0); }
        });
        document.addEventListener('click', fermer);
        return { fermer };
    }

    function vertical(el, { fermer, sousMenu }) {
        const entrees = (racine) => Array.from(racine.querySelectorAll('[role^="menuitem"]'))
            .filter(b => visible(b) && b.closest('[role="menu"]') === racine);
        el.addEventListener('keydown', (e) => {
            const actif = document.activeElement, menu = actif.closest('[role="menu"]');
            let servi = true;
            if (e.key === 'Escape') {
                if (menu !== el && sousMenu) sousMenu.fermer(); else fermer();
            } else if (e.key === 'ArrowRight' && actif.getAttribute('aria-haspopup')) {
                sousMenu.ouvrir();
                const es = entrees(el.querySelector('[role="menu"]'));
                if (es.length) es[0].focus();
            } else if (e.key === 'ArrowLeft' && menu !== el) {
                sousMenu.fermer();
            } else if (e.key === 'Tab') {
                fermer();
                servi = false;
            } else {
                servi = deplacer(entrees(menu), e, 'ArrowUp', 'ArrowDown');
            }
            if (servi) { e.preventDefault(); e.stopPropagation(); }
        });
        return { premier: () => { const es = entrees(el); if (es.length) es[0].focus(); } };
    }

    function onglets(liste, choisir) {
        liste.setAttribute('role', 'tablist');
        liste.addEventListener('keydown', (e) => {
            const tabs = Array.from(liste.querySelectorAll('[role="tab"]'));
            if (deplacer(tabs, e, 'ArrowLeft', 'ArrowRight')) {
                e.stopPropagation();
                choisir(tabs.indexOf(document.activeElement));
            }
        });
    }

    return { barre, vertical, onglets };
})();
