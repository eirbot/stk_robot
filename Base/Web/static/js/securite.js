// Sécurité et accessibilité communes à toutes les pages (chargé juste après common.js) :
//   - bouton STOP toujours visible, répété jusqu'à la confirmation du robot ;
//   - données figées : au-delà de FIGE_MS sans nouvelle du robot, html.robot-fige (valeurs grisées) ;
//   - annonces pour les lecteurs d'écran, focus gardé dans les boîtes de dialogue ;
//   - réglage « Confort » (texte plus grand, contrastes renforcés, sans sons ni animations).
(function () {
    'use strict';

    const FIGE_MS = 2000;           // le robot publie à 10 Hz
    const LIEN_MUET_MS = 5000;      // WebSocket ouvert mais muet : la base est-elle toujours là ?
    const STOP_PERIODE_MS = 250, STOP_MAX_MS = 3000;
    const GO_ATTENTE_MS = 1500;     // après un changement d'état du match, GO ignoré (double appui)

    const html = document.documentElement;
    const ecranRobot = new URLSearchParams(location.search).get('mode') === 'robot';

    // --- Annonces (lecteurs d'écran) ---
    let zones = null;
    window.annoncer = (texte, urgent) => {
        if (!document.body) return;
        if (!zones) {
            zones = ['polite', 'assertive'].map(mode => {
                const z = document.createElement('div');
                z.className = 'sr-only';
                z.setAttribute('aria-live', mode);
                document.body.appendChild(z);
                return z;
            });
        }
        const z = zones[urgent ? 1 : 0];
        z.textContent = '';
        setTimeout(() => { z.textContent = texte; }, 50);   // même texte deux fois : relu quand même
    };

    // --- Focus gardé dans une boîte de dialogue ---
    // Renvoie une fonction à appeler à la fermeture : le focus revient où il était.
    // STOP reste atteignable au clavier : il fait partie du tour de tabulation.
    const FOCUSABLE = 'button, a[href], input, select, textarea, [tabindex]';
    const pile = [];
    window.piegerFocus = (boite, onEchap) => {
        const avant = document.activeElement;
        const moi = { boite, onEchap };
        pile.push(moi);
        return () => {
            const i = pile.indexOf(moi);
            if (i >= 0) pile.splice(i, 1);
            if (avant && avant.isConnected && avant !== document.body) avant.focus();
        };
    };
    document.addEventListener('keydown', (e) => {
        const haut = pile[pile.length - 1];
        if (!haut) return;
        if (e.key === 'Escape' && haut.onEchap) {
            e.preventDefault();
            e.stopImmediatePropagation();
            haut.onEchap();
        } else if (e.key === 'Tab') {
            const els = Array.from(haut.boite.querySelectorAll(FOCUSABLE))
                .filter(x => !x.disabled && x.tabIndex >= 0 && x.offsetParent !== null);
            if (stopBtn && stopBtn.offsetParent !== null) els.push(stopBtn);
            if (!els.length) return;
            const i = els.indexOf(document.activeElement);
            e.preventDefault();
            els[(i + (e.shiftKey ? -1 : 1) + els.length) % els.length].focus();
        }
    }, true);

    // --- STOP ---
    let stopBtn = null, arret = null;

    function libelle(etat) {
        html.dataset.stop = etat;
        if (!stopBtn) return;
        const textes = { '': 'STOP', envoi: 'STOP…', ok: 'Arrêté', echec: 'NON CONFIRMÉ' };
        stopBtn.querySelector('b').textContent = textes[etat];
    }

    function envoyerStop() {
        // Deux chemins : l'ordre est sans danger s'il arrive deux fois
        const s = window.socket;
        if (s && s.ws && s.ws.readyState === WebSocket.OPEN) s.emit('action', 'stop');
        nativeFetch('/api/action/stop', { method: 'POST', keepalive: true, signal: AbortSignal.timeout(1000) }).catch(() => {});
    }

    function finStop(etat) {
        clearInterval(arret.timer);
        arret = null;
        libelle(etat);
        if (etat === 'ok') annoncer('Robot arrêté', true);
        if (etat === 'echec') {
            const msg = "STOP non confirmé par le robot : utilisez le bouton d'arrêt d'urgence du robot";
            annoncer(msg, true);
            toast(msg, 'alerte');
        }
        setTimeout(() => { if (!arret) libelle(''); }, etat === 'ok' ? 2500 : 8000);
    }

    window.arreterRobot = () => {
        if (arret) clearInterval(arret.timer);
        arret = { t0: Date.now(), timer: 0 };
        libelle('envoi');
        envoyerStop();
        arret.timer = setInterval(() => {
            if (Date.now() - arret.t0 > STOP_MAX_MS) finStop('echec');
            else envoyerStop();
        }, STOP_PERIODE_MS);
    };

    // GO / RESET : l'ordre d'arrêt n'est plus répété
    window.annulerStop = () => {
        if (!arret) return;
        clearInterval(arret.timer);
        arret = null;
        libelle('');
    };

    // --- GO : jamais par un double appui, jamais juste après un arrêt ---
    let tChangement = 0;
    window.goPossible = () => {
        if (Date.now() - tChangement < GO_ATTENTE_MS) return false;
        if (localState.fsm_state === 'STOPPED') {
            toast('Robot arrêté : faites RESET avant de relancer un match', 'info');
            return false;
        }
        return true;
    };

    // --- État reçu : confirmation du STOP, annonces, fraîcheur ---
    let tEtat = 0, phase = null, enLigne = null;
    const PHASES = { RUNNING: 'Match démarré', FINISHED: 'Match terminé', STOPPED: 'Robot arrêté', WAIT_START: 'Robot prêt' };
    const tPage = Date.now();

    window.socket.on('state_update', (s) => {
        if (!s) return;
        if (s.robot_online === undefined ? window.robotOnline !== false : s.robot_online) {
            if (s.telemetry) tEtat = Date.now();
        }
        if (s.robot_online !== undefined && s.robot_online !== enLigne) {
            if (enLigne !== null) annoncer(s.robot_online ? 'Robot en ligne' : 'Robot hors ligne', !s.robot_online);
            enLigne = s.robot_online;
        }
        if (s.fsm_state !== undefined) {
            if (arret && s.fsm_state === 'STOPPED' && Date.now() - arret.t0 > 60) finStop('ok');
            if (s.fsm_state !== phase) {
                if (phase !== null) {
                    tChangement = Date.now();
                    if (PHASES[s.fsm_state]) annoncer(PHASES[s.fsm_state], s.fsm_state === 'RUNNING');
                }
                phase = s.fsm_state;
                document.dispatchEvent(new CustomEvent('stk:match', { detail: { enCours: !!s.match_running, phase } }));
            }
        }
        verifierFraicheur();
    });

    function verifierFraicheur() {
        const age = Date.now() - (tEtat || tPage);
        const fige = window.robotOnline === false || age > FIGE_MS;
        window.robotFige = fige ? Math.round(age / 1000) : 0;
        if (fige !== html.classList.contains('robot-fige')) {
            html.classList.toggle('robot-fige', fige);
            document.dispatchEvent(new CustomEvent('stk:fige', { detail: fige }));
        }
        if (fige) updateSysInfoDisplay();
    }
    document.addEventListener('stk:fige', () => updateSysInfoDisplay());
    setInterval(verifierFraicheur, 500);

    // Wi-Fi coupé sans fermeture propre : le WebSocket reste « ouvert » des minutes. Base jointe par
    // HTTP ? sinon on ouvre une nouvelle connexion.
    let sonde = false;
    setInterval(async () => {
        const s = window.socket;
        if (sonde || document.hidden || !s.ws || s.ws.readyState !== WebSocket.OPEN || Date.now() - s.tMessage < LIEN_MUET_MS) return;
        sonde = true;
        try {
            await nativeFetch('/api/server_ip', { signal: AbortSignal.timeout(2000) });
            s.tMessage = Date.now();
        } catch (e) {
            s.relancer();
        }
        sonde = false;
    }, 1000);

    // --- Confort ---
    const CLE_CONFORT = 'eirbot-confort';
    window.confort = () => html.hasAttribute('data-confort');
    window.setConfort = (oui) => {
        html.toggleAttribute('data-confort', oui);
        try { localStorage.setItem(CLE_CONFORT, oui ? '1' : '0'); } catch (e) { /* stockage bloqué */ }
        document.dispatchEvent(new CustomEvent('stk:confort', { detail: oui }));
        window.dispatchEvent(new Event('resize'));
        annoncer(oui ? 'Mode confort activé' : 'Mode confort désactivé');
    };

    // --- Construction ---
    function construire() {
        if (ecranRobot) return;     // écran 7" : boutons physiques
        stopBtn = document.createElement('button');
        stopBtn.type = 'button';
        stopBtn.className = 'stop-global';
        stopBtn.dataset.stop = '';
        stopBtn.title = "Arrêter le robot (répété jusqu'à confirmation)";
        stopBtn.innerHTML = '<i aria-hidden="true"></i><b>STOP</b>';
        stopBtn.addEventListener('click', arreterRobot);
        (document.querySelector('.header') || document.body).appendChild(stopBtn);
        window.stopBouton = stopBtn;
        document.dispatchEvent(new Event('stk:stop-pret'));
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', construire);
    else construire();
})();
