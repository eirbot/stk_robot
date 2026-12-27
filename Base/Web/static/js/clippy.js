// Clippy : trombone moqueur du thème Windows 95 (blagues, piques, sons rigolos).
// Actif seulement en thème win95, jamais sur l'écran 7" du robot.
// Sons synthétisés en Web Audio (aucun fichier son de Windows).
(function () {
    'use strict';

    const MUTE_KEY = 'stk-clippy-off';   // sessionStorage : « Ferme-la » vaut pour l'onglet
    const FIRST_DELAY = 8000;
    const MIN_GAP = 60000, MAX_GAP = 120000;
    const BUBBLE_MS = 14000;

    const JOKES = [
        "On dirait que vous essayez de gagner la Coupe de France de robotique. Voulez-vous de l'aide ?",
        "Que dit un robot à un autre robot ? Rien : ils se parlent en ZMQ.",
        "Pourquoi l'ESP32 est-il toujours calme ? Il a un watchdog qui le surveille.",
        "100 secondes de match, 6 mois de code. Rentable.",
        "Le LiDAR voit tout. Sauf vos erreurs de stratégie.",
        "Il semblerait que vous ayez écrit une stratégie. Voulez-vous la tester avant la finale, pour changer ?",
        "C'est moi ou l'odométrie dérive encore ?",
        "Combien d'ingénieurs Eirbot faut-il pour changer une ampoule ? Aucun : on la remplace par 60 LEDs RGB et 3 semaines de firmware.",
        "Je tiens des feuilles ensemble. Vous, vous tenez à peine le robot ensemble.",
        "Voulez-vous défragmenter votre stratégie ?",
        "Conseil du jour : la tirette, c'est le truc qu'on oublie toujours.",
        "Pourquoi le robot a-t-il traversé la table ? Parce que l'évitement était désactivé.",
        "Un robot qui ne bouge pas ne prend jamais de pénalité. Réfléchissez-y.",
        "Erreur 404 : points introuvables.",
        "J'ai calculé vos chances de victoire. Je préfère ne pas en parler.",
        "Astuce : Ctrl+Z ne fonctionne pas sur un robot qui tombe de la table.",
        "Saviez-vous que l'équipe jaune, c'est juste l'équipe bleue avec y → -y ? Moi aussi je suis symétrique.",
        "Le robot n'a pas de bug. Il a des fonctionnalités imprévues.",
    ];

    const PAGE_JOKES = {
        '/': "Bienvenue dans C:\\EIRBOT ! Ne supprimez pas System32, s'il vous plaît.",
        '/media': "On dirait que vous écoutez de la musique. Voulez-vous que je chante ? ♪ Daisy, Daisy…",
        '/controle': "Pilotage manuel détecté. J'ai prévenu les bordures.",
        '/map': "Le robot est ici. Enfin, d'après l'odométrie.",
        '/debug': "Vous déboguez ? Avez-vous essayé de l'éteindre et de le rallumer ?",
        '/blockly': "Une stratégie en blocs ? Comme au CP, mais en plus stressant.",
        '/led_studio': "Plus de LEDs = plus de points. C'est la règle. (Ce n'est pas la règle.)",
        '/replay': "Revoir le match ? Courage.",
        '/regles': "On dirait que vous lisez le règlement. C'est rare. Voulez-vous que je résume ? La porte, c'est 20 points.",
        '/demineur': "Astuce : les mines, c'est comme les robots adverses. Il vaut mieux les éviter.",
        '/update': "Des mises à jour ! Comme Windows : on sait quand ça commence, jamais quand ça finit.",
    };

    const ERROR_TAUNTS = [
        "Oups ! Voulez-vous de l'aide pour ignorer cette erreur ?",
        "Une erreur ? Je n'ai rien vu. Enfin si, mais je ne dirai rien.",
        "Ça, c'est pas moi. C'est le Go.",
    ];

    // --- Sons ---
    let ctx = null;
    function audio() {
        if (!ctx) {
            const AC = window.AudioContext || window.webkitAudioContext;
            if (!AC) return null;
            ctx = new AC();
        }
        if (ctx.state === 'suspended') ctx.resume();
        return ctx;
    }

    // Note simple : type d'onde, fréquence (ou [début, fin]), départ, durée, volume
    function note(type, freq, at, dur, vol) {
        const a = audio();
        if (!a) return;
        const t = a.currentTime + at;
        const o = a.createOscillator();
        const g = a.createGain();
        o.type = type;
        if (Array.isArray(freq)) {
            o.frequency.setValueAtTime(freq[0], t);
            o.frequency.exponentialRampToValueAtTime(freq[1], t + dur);
        } else {
            o.frequency.setValueAtTime(freq, t);
        }
        g.gain.setValueAtTime(0.01, t);
        g.gain.exponentialRampToValueAtTime(vol, t + 0.01);
        g.gain.exponentialRampToValueAtTime(0.01, t + dur);
        o.connect(g).connect(a.destination);
        o.start(t);
        o.stop(t + dur + 0.05);
    }

    // Cloche douce (sons de XP) : fondamentale + harmoniques, attaque rapide, longue résonance
    const cloche = (f, at, dur, vol) => { note('sine', f, at, dur, vol); note('sine', f * 2, at, dur * 0.6, vol * 0.35); note('triangle', f * 3, at, dur * 0.3, vol * 0.12); };

    // Un jeu de sons par Windows, mêmes noms. Mélodies maison ; pour XP, l'original est joué à la place
    // s'il est installé sur la base (/xp/son/<nom>, tools/xp_originaux.py)
    const JEUX = {
        synthese95: {
            ding: () => { note('sine', 1318, 0, 0.6, 0.25); note('sine', 1976, 0, 0.4, 0.08); },
            erreur: () => [523, 659, 784, 1046].forEach(f => note('triangle', f, 0, 1.0, 0.12)),
            attention: () => { note('sine', 1318, 0, 0.6, 0.25); note('sine', 1976, 0, 0.4, 0.08); },
            bulle: () => note('sine', 1318, 0, 0.5, 0.2),
            tada: () => [523, 659, 784, 1046].forEach((f, i) => note('square', f, i * 0.09, i === 3 ? 0.7 : 0.12, 0.06)),
            demarrage: () => [262, 392, 523, 659, 784, 1046].forEach((f, i) => note('triangle', f, i * 0.18, 1.8, 0.1)),
            arret: () => [784, 659, 523, 392].forEach((f, i) => note('triangle', f, i * 0.16, 1, 0.1)),
            session: () => [659, 523].forEach((f, i) => note('triangle', f, i * 0.16, 0.8, 0.1)),
            boing: () => { note('sine', [180, 720], 0, 0.15, 0.3); note('sine', [720, 140], 0.15, 0.35, 0.3); },
            pouet: () => { note('sawtooth', [330, 110], 0, 0.45, 0.08); },
        },
        xp: {
            ding: () => cloche(880, 0, 0.9, 0.2),
            erreur: () => { cloche(330, 0, 0.7, 0.22); cloche(247, 0.13, 0.9, 0.22); },
            attention: () => { cloche(587, 0, 0.7, 0.18); cloche(740, 0.1, 0.9, 0.18); },
            bulle: () => note('sine', [900, 1500], 0, 0.09, 0.2),
            notif: () => { cloche(988, 0, 0.5, 0.15); cloche(1319, 0.12, 0.9, 0.15); },
            tada: () => [392, 494, 587, 784].forEach((f, i) => cloche(f, i * 0.07, 1.3, 0.13)),
            demarrage: () => [[311, 0], [466, 0.22], [622, 0.5], [784, 0.85], [932, 1.25]].forEach(([f, t]) => cloche(f, t, 2.4, 0.12)),
            arret: () => [[932, 0], [622, 0.25], [466, 0.5], [311, 0.8]].forEach(([f, t]) => cloche(f, t, 1.8, 0.12)),
            session: () => [[784, 0], [523, 0.25]].forEach(([f, t]) => cloche(f, t, 1.4, 0.13)),
            ouaf: () => [0, 0.22].forEach(t => { note('sawtooth', [420, 150], t, 0.11, 0.12); note('square', [210, 90], t, 0.09, 0.07); }),
        },
    };
    const DROLES = { trombone: ['ding', 'erreur', 'tada', 'boing', 'pouet'], chien: ['ouaf', 'ouaf', 'notif', 'tada'] };

    // Originaux de XP, chargés à la première demande ; null = pas installé, son maison
    const originaux = {};
    async function original(nom) {
        if (originaux[nom] === undefined) {
            originaux[nom] = null;
            const r = await fetch('/xp/son/' + nom);
            if (r.ok && audio()) originaux[nom] = await ctx.decodeAudioData(await r.arrayBuffer());
        }
        return originaux[nom];
    }

    let enCours = null;   // un seul original à la fois : trois erreurs de suite ne se superposent pas
    async function play(nom) {
        if (document.documentElement.hasAttribute('data-confort')) return;
        const jeu = habillage().sons;
        try {
            const son = jeu === 'xp' && nom !== 'ouaf' ? await original(nom) : null;
            if (!son) { (JEUX[jeu][nom] || JEUX[jeu].ding)(); return; }
            if (enCours) enCours.stop();
            const src = ctx.createBufferSource(), g = ctx.createGain();
            src.buffer = son;
            g.gain.value = 0.5;
            src.connect(g).connect(ctx.destination);
            enCours = src;
            src.onended = () => { if (enCours === src) enCours = null; };
            src.start();
        } catch (e) { /* audio indisponible */ }
    }

    // --- Personnage ---
    const SVG = `
<svg viewBox="0 0 80 120" aria-hidden="true">
  <path d="M30 112 V30 a14 14 0 0 1 28 0 V96 a9 9 0 0 1 -18 0 V40 a4 4 0 0 1 8 0 V90"
        fill="none" stroke="#5a5a5a" stroke-width="7" stroke-linecap="round"/>
  <path d="M30 112 V30 a14 14 0 0 1 28 0 V96 a9 9 0 0 1 -18 0 V40 a4 4 0 0 1 8 0 V90"
        fill="none" stroke="#d8d8d8" stroke-width="3.5" stroke-linecap="round"/>
  <g class="clippy-eyes">
    <ellipse cx="30" cy="44" rx="10" ry="11" fill="#fff" stroke="#000" stroke-width="1.5"/>
    <ellipse cx="54" cy="44" rx="10" ry="11" fill="#fff" stroke="#000" stroke-width="1.5"/>
    <circle class="clippy-pupil" cx="33" cy="46" r="3.5"/>
    <circle class="clippy-pupil" cx="57" cy="46" r="3.5"/>
  </g>
  <path class="clippy-brows" d="M20 28 q10 -8 18 0 M46 28 q10 -8 18 0" fill="none" stroke="#000" stroke-width="2.5" stroke-linecap="round"/>
</svg>`;

    // Windows XP : Boulon, le chien robot de la fenêtre Rechercher
    const CHIEN = `
<svg viewBox="0 0 80 120" aria-hidden="true">
  <defs><linearGradient id="bou-p" x2="0" y2="1"><stop stop-color="#ffd98a"/><stop offset="1" stop-color="#dd8a1e"/></linearGradient>
  <linearGradient id="bou-o" x2="0" y2="1"><stop stop-color="#b5651d"/><stop offset="1" stop-color="#7a3d0c"/></linearGradient></defs>
  <ellipse cx="40" cy="114" rx="26" ry="4" opacity=".25"/>
  <path class="boulon-queue" d="M60 96q14-4 13-20" fill="none" stroke="#b5651d" stroke-width="7" stroke-linecap="round"/>
  <path d="M22 112q-4-34 18-38 22 4 18 38z" fill="url(#bou-p)" stroke="#7a3d0c" stroke-width="1.5"/>
  <path d="M31 112q0-20 9-24 9 4 9 24z" fill="#fff4dc"/>
  <ellipse cx="28" cy="111" rx="8" ry="4.5" fill="#fff4dc" stroke="#7a3d0c"/><ellipse cx="52" cy="111" rx="8" ry="4.5" fill="#fff4dc" stroke="#7a3d0c"/>
  <path d="M26 73q14 8 28 0v6q-14 8-28 0z" fill="#1c5fd6"/><circle cx="40" cy="82" r="4" fill="#ffd21f" stroke="#a87800"/>
  <path d="M40 14c17 0 25 12 25 29 0 19-11 31-25 31S15 62 15 43c0-17 8-29 25-29z" fill="url(#bou-p)" stroke="#7a3d0c" stroke-width="1.5"/>
  <path d="M19 22C6 22 3 38 6 54c1 6 9 6 11-1 1-8 3-19 9-27zM61 22c13 0 16 16 13 32-1 6-9 6-11-1-1-8-3-19-9-27z" fill="url(#bou-o)" stroke="#5c2c06" stroke-width="1.5"/>
  <ellipse cx="40" cy="58" rx="15" ry="12" fill="#fff4dc"/>
  <g class="clippy-eyes"><ellipse cx="31" cy="40" rx="6.5" ry="7.5" fill="#fff" stroke="#3a1c04"/><ellipse cx="49" cy="40" rx="6.5" ry="7.5" fill="#fff" stroke="#3a1c04"/>
  <circle class="clippy-pupil" cx="33" cy="42" r="3.2"/><circle class="clippy-pupil" cx="51" cy="42" r="3.2"/></g>
  <path class="clippy-brows" d="M24 29q7-5 13-1M43 28q6-4 13 1" fill="none" stroke="#7a3d0c" stroke-width="2.5" stroke-linecap="round"/>
  <ellipse cx="40" cy="52" rx="5" ry="3.7" fill="#2a1404"/><path d="M40 56v4q-5 5-9 1M40 60q5 5 9 1" fill="none" stroke="#3a1c04" stroke-width="1.7" stroke-linecap="round"/>
</svg>`;
    const PERSONNAGES = {
        trombone: { nom: 'Clippy', svg: SVG, blagues: JOKES },
        chien: { nom: 'Boulon', svg: CHIEN, blagues: JOKES.filter(b => !/feuilles/.test(b)).concat([
            "Ouaf ! J'ai cherché vos points partout. Même sous la table.",
            "Je peux rapporter la balle. Le robot, lui, rapporte surtout des pénalités.",
            "Que recherchez-vous ? Une stratégie qui marche ? Aucun résultat.",
            "J'ai enterré la vis M3 qui manquait. Bonne chance.",
            "Il est interdit de caresser le robot pendant le match. Moi, en revanche…",
            "Votre LiDAR me voit comme un obstacle. C'est vexant.",
        ]) },
    };
    const perso = () => PERSONNAGES[habillage().assistant];

    let root = null, bubble = null, textEl = null, timer = null, hideTimer = null;
    let lastJoke = -1, greeted = false;

    function active() {
        return document.documentElement.getAttribute('data-shell') === 'windows'
            && !document.body.classList.contains('robot-screen')
            && new URLSearchParams(location.search).get('mode') !== 'robot'
            && !muted() && !document.documentElement.hasAttribute('data-confort') && !enMatch;
    }

    let enMatch = false;   // pas de blagues pendant un match

    function muted() {
        try { return sessionStorage.getItem(MUTE_KEY) === '1'; } catch (e) { return false; }
    }

    function build() {
        root = document.createElement('div');
        root.className = 'clippy';
        root.dataset.perso = perso().nom;
        root.innerHTML = `
<div class="clippy-bubble" role="status">
  <p class="clippy-text"></p>
  <div class="clippy-actions">
    <button type="button" class="clippy-more">Encore !</button>
    <button type="button" class="clippy-shut">Ferme-la</button>
  </div>
</div>
<button type="button" class="clippy-body" aria-label="${perso().nom} : une blague" title="${perso().nom}">${perso().svg}</button>`;
        document.body.appendChild(root);
        bubble = root.querySelector('.clippy-bubble');
        textEl = root.querySelector('.clippy-text');
        root.querySelector('.clippy-body').onclick = () => say(randomJoke(), habillage().assistant === 'chien' ? 'ouaf' : 'boing');
        root.querySelector('.clippy-more').onclick = () => say(randomJoke());
        root.querySelector('.clippy-shut').onclick = () => {
            say("Très bien. Je boude.", 'session');
            try { sessionStorage.setItem(MUTE_KEY, '1'); } catch (e) { /* stockage bloqué */ }
            setTimeout(sync, 1800);
        };
    }

    function randomJoke() {
        let i;
        const blagues = perso().blagues;
        do { i = Math.floor(Math.random() * blagues.length); } while (i === lastJoke && blagues.length > 1);
        lastJoke = i;
        return blagues[i];
    }

    function say(text, sound) {
        if (!root) return;
        textEl.textContent = text;
        bubble.classList.add('is-open');
        root.classList.remove('is-wiggle');
        void root.offsetWidth; // relance l'animation
        root.classList.add('is-wiggle');
        const droles = DROLES[habillage().assistant];
        play(sound || droles[Math.floor(Math.random() * droles.length)]);
        clearTimeout(hideTimer);
        hideTimer = setTimeout(() => bubble.classList.remove('is-open'), BUBBLE_MS);
    }

    function schedule(delay) {
        clearTimeout(timer);
        timer = setTimeout(() => {
            if (!active()) return;
            if (!greeted) {
                greeted = true;
                const path = location.pathname.replace(/\/$/, '') || '/';
                say(PAGE_JOKES[path] || randomJoke(), 'ding');
            } else {
                say(randomJoke());
            }
            schedule(MIN_GAP + Math.random() * (MAX_GAP - MIN_GAP));
        }, delay);
    }

    // Affiche ou retire Clippy selon le thème courant
    function sync() {
        if (root && root.dataset.perso !== perso().nom) { root.remove(); root = null; }   // autre Windows
        if (active()) {
            if (!root) build();
            root.hidden = false;
            if (!timer) schedule(FIRST_DELAY);
        } else {
            if (root) root.hidden = true;
            clearTimeout(timer);
            timer = null;
        }
    }

    // Pique sur les erreurs (toast() de common.js, boîtes d'erreur Win95)
    function hookErrors() {
        document.addEventListener('stk:error', () => {
            if (active() && root) {
                setTimeout(() => say(ERROR_TAUNTS[Math.floor(Math.random() * ERROR_TAUNTS.length)]), 900);
            }
        });
    }

    // Tux est arrivé (tux.js) : Clippy n'apprécie pas la concurrence
    const TUX_TAUNTS = [
        "Ne l'écoutez pas ! Il n'a même pas de bouton Démarrer.",
        "Un pingouin ? Ici ? Appelez la sécurité.",
        "Linux, c'est bien, mais est-ce que Linux a un assistant comme moi ?",
    ];

    function hookTux() {
        document.addEventListener('stk:tux', () => {
            if (active() && root) setTimeout(() => say(TUX_TAUNTS[Math.floor(Math.random() * TUX_TAUNTS.length)], 'attention'), 1200);
        });
    }

    // Sons partagés avec les boîtes de dialogue Win95 (win95.js)
    window.w95Sound = play;

    function init() {
        hookErrors();
        hookTux();
        sync();
        new MutationObserver(sync).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
        document.addEventListener('stk:match', (e) => { enMatch = e.detail.enCours; sync(); });
        document.addEventListener('stk:confort', sync);
        // Les navigateurs bloquent le son avant une première interaction
        document.addEventListener('pointerdown', () => { if (active()) audio(); }, { once: true });
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
