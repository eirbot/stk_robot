// Interface web dans un vrai navigateur (Chromium sans fenêtre), base factice : STOP, pilotage, menus
// au clavier, boîtes de dialogue, téléphone, noms et contrastes. Sauté si Chromium est absent.
//   node --test test/interface.test.mjs
import { test, before, after, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { demarrer } from './navigateur/serveur.mjs';
import { attendre, lancer, trouver } from './navigateur/chrome.mjs';

const chrome = trouver();
const opt = { skip: chrome ? false : 'Chromium absent' };
const PAGES = ['', 'controle', 'map', 'debug', 'blockly', 'led_studio', 'media', 'replay', 'regles', 'demineur', 'update'];
let base, nav;

before(async () => { if (chrome) { base = await demarrer(); nav = await lancer(chrome); } });
after(async () => { if (chrome) { await nav.fermer(); base.arreter(); } });
beforeEach(() => base?.remettre());

// Bureau rangé au premier chargement de chaque onglet : les tests partagent le même navigateur
const NEUF = "try{if(!sessionStorage.neuf){localStorage.removeItem('stk-bureau');sessionStorage.neuf=1}}catch(e){}";

// Ouvre une page, attend l'état du robot, la referme à la fin ; aucune erreur JavaScript tolérée
async function avec(chemin, options, f) {
    const p = await nav.page(`${base.url}/${chemin}${chemin.includes('?') ? '&' : '?'}theme=${options.theme || 'win95'}`, { ...options, avant: NEUF + (options.avant || '') });
    try {
        await p.jusqua('window.robotFige === 0');
        await f(p);
        assert.deepEqual(p.erreurs, []);
    } finally {
        await p.fermer();
    }
}
const actions = () => base.commandes.filter(c => c.type === 'action').map(c => c.data);
const vitesses = (depuis = 0) => base.commandes.filter(c => (c.type === 'cmd_vel' || c.type === '/api/cmd_vel') && c.t >= depuis)
    .map(c => (typeof c.data === 'string' ? JSON.parse(c.data) : c.data)).filter(v => v.vx || v.vtheta);
const actif = '(document.activeElement.getAttribute("aria-label")||document.activeElement.textContent).trim()';

// --- Toutes les pages -------------------------------------------------------------------------------
const CONTRASTE_STOP = `(()=>{const s=getComputedStyle(document.querySelector('.stop-global'));
 const L=c=>{const v=c.match(/[\\d.]+/g).slice(0,3).map(x=>x/255).map(x=>x<=.03928?x/12.92:((x+.055)/1.055)**2.4);return .2126*v[0]+.7152*v[1]+.0722*v[2]};
 const a=L(s.color),b=L(s.backgroundColor);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)})()`;
for (const theme of ['win95', 'winxp', 'stk']) {
    for (const p of PAGES) {
        test(`${theme} /${p} : STOP visible, commandes nommées, rien ne saute`, opt, () => avec(p, { theme }, async (o) => {
            const [x, y] = await o.centre('.stop-global');
            assert.equal(await o.js(`document.elementFromPoint(${x},${y})?.closest('button')?.className`), 'stop-global');
            assert.ok(await o.js(CONTRASTE_STOP) >= 4.5, 'contraste de STOP');
            const { nodes } = (await o.cdp('Accessibility.getFullAXTree')).result;
            const roles = ['button', 'link', 'textbox', 'slider', 'checkbox', 'combobox', 'spinbutton', 'menuitem', 'tab'];
            const anonymes = nodes.filter(n => !n.ignored && roles.includes(n.role?.value) && !n.name?.value?.trim());
            assert.equal(anonymes.length, 0, JSON.stringify(anonymes.map(n => n.role.value)));
            assert.equal(await o.js('document.querySelectorAll("h1").length>0 && !!document.querySelector("main")'), true);
            if (theme !== 'stk') assert.ok(await o.js('window.__cls') < 0.15, `décalage ${await o.js('window.__cls')}`);
        }));
    }
}
for (const [p, theme] of PAGES.flatMap(p => [[p, 'win95'], [p, 'winxp']])) {
    test(`téléphone ${theme} /${p} : pas de défilement horizontal, STOP à l'écran`, opt, () => avec(p, { theme, largeur: 390, hauteur: 800, tactile: true }, async (o) => {
        assert.ok(await o.js('document.documentElement.scrollWidth <= innerWidth'), 'déborde');
        const [x, y] = await o.centre('.stop-global');
        assert.ok(x > 0 && x < 390 && y > 0 && y < 800);
    }));
}
test('téléphone : équipe, chrono et position entiers sur l\'accueil', opt, () => avec('', { largeur: 390, hauteur: 800 }, async (o) => {
    for (const id of ['team-display', 'timer', 'robot-pos-display']) {
        assert.ok(await o.js(`(()=>{const e=document.getElementById('${id}').getBoundingClientRect(),d=document.querySelector('.dashboard').getBoundingClientRect();
            return e.height>10&&e.top>=d.top&&e.bottom<=d.bottom})()`), id);
    }
}));

// --- STOP et GO -------------------------------------------------------------------------------------
test('STOP répété jusqu\'à ce que le robot obéisse, puis plus rien', opt, () => avec('map', {}, async (o) => {
    base.stopsIgnores = 4;
    await o.js('document.querySelector(".stop-global").click()');
    assert.ok(await o.jusqua('document.documentElement.dataset.stop==="ok"'));
    const n = actions().length;
    assert.ok(n >= 5, `${n} STOP`);
    await attendre(700);
    assert.equal(actions().length, n);
}));
test('STOP non confirmé : dit clairement, sans boîte à fermer', opt, () => avec('debug', {}, async (o) => {
    base.stopsIgnores = 1e9;
    await o.js('document.querySelector(".stop-global").click()');
    assert.ok(await o.jusqua('document.documentElement.dataset.stop==="echec"', 5000));
    assert.match(await o.js('document.querySelector(".stop-global").textContent'), /non confirmé/i);
    assert.equal(await o.js('document.querySelectorAll(".w95-msgbox").length'), 0);
}));
test('accueil : marteler STOP ne relance jamais le match', opt, () => avec('', {}, async (o) => {
    base.etat.match_running = true;
    base.etat.fsm_state = 'RUNNING';
    await o.jusqua('localState.match_running');
    const [x, y] = await o.centre('#btn-stop');
    for (let i = 0; i < 6; i++) { await o.cliquer(x, y); await attendre(180); }
    await attendre(300);
    assert.ok(!actions().includes('start'), actions().join());
    assert.equal(base.etat.fsm_state, 'STOPPED');
    // GO (menu Match) refusé tant que RESET n'est pas fait
    await attendre(1500);
    await o.js('sendAction("start")');
    await o.js('sendAction("reset")');
    await o.jusqua('localState.fsm_state==="WAIT_START"');
    await attendre(1600);
    await o.js('sendAction("start")');
    await attendre(150);
    assert.deepEqual(actions().filter(a => a !== 'stop'), ['reset', 'start']);
}));
test('une boîte de dialogue ouverte ne bloque pas STOP', opt, () => avec('', {}, async (o) => {
    await o.js('toast("Erreur de test","err")');
    assert.equal(await o.js('document.querySelectorAll(".w95-msgbox").length'), 1);
    await o.cliquer(...await o.centre('#btn-stop'));
    assert.ok(await o.jusqua('localState.fsm_state==="STOPPED"'));
}));
test('pendant un match, une erreur s\'affiche en bulle', opt, () => avec('', {}, async (o) => {
    base.etat.match_running = true;
    base.etat.fsm_state = 'RUNNING';
    await o.jusqua('localState.match_running');
    await o.js('toast("Erreur de test","err");alert("Échec")');
    assert.equal(await o.js('document.querySelectorAll(".w95-msgbox").length'), 0);
    assert.equal(await o.js('document.querySelector(".w95-balloon").getAttribute("role")'), 'alert');
}));

// --- Pilotage ---------------------------------------------------------------------------------------
test('Espace arrête même une touche tenue ; il faut relâcher pour repartir', opt, () => avec('controle', {}, async (o) => {
    await o.appuyer('z');
    await attendre(250);
    assert.ok(vitesses().length > 0, 'le robot avance');
    await o.taper(' ');
    const t = Date.now() + 60;
    for (let i = 0; i < 8; i++) { await o.appuyer('z', { repeat: true }); await attendre(40); }
    assert.equal(vitesses(t).length, 0, 'reprise après STOP');
    assert.ok(actions().includes('stop'));
    await o.relacher('z');
    await attendre(80);
    await o.appuyer('z');
    await attendre(150);
    assert.ok(vitesses(t).length > 0, 'reprise volontaire');
    await o.relacher('z');
}));
test('Espace arrête aussi quand un curseur a le focus', opt, () => avec('controle', {}, async (o) => {
    await o.js('document.getElementById("slider-linear-max").focus()');
    await o.taper(' ');
    await attendre(100);
    assert.ok(actions().includes('stop'));
}));
test('fenêtre quittée stick ou touche tenus : vitesse à zéro', opt, () => avec('controle', {}, async (o) => {
    const [x, y] = await o.centre('#joystick-zone');
    await o.cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: 1 });
    await o.cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y: y - 80, button: 'left', buttons: 1 });
    await attendre(200);
    assert.ok(vitesses().length > 0);
    await o.js('window.dispatchEvent(new Event("blur"))');
    const t = Date.now() + 60;
    await attendre(400);
    assert.equal(vitesses(t).length, 0);
}));
const MANETTE = `window.__gp={axes:[0,0,0,0],buttons:Array.from({length:16},()=>({pressed:false})),index:0,id:'test',mapping:'standard'};
 navigator.getGamepads=()=>[window.__gp];`;
test('manette débranchée stick poussé : le robot s\'arrête', opt, () => avec('controle', { avant: MANETTE }, async (o) => {
    await attendre(150);
    await o.js('window.__gp.axes[1]=-1');
    await attendre(250);
    assert.ok(vitesses().length > 0, 'la manette conduit');
    await o.js('(()=>{const g=window.__gp;window.__gp=null;const e=new Event("gamepaddisconnected");e.gamepad=g;window.dispatchEvent(e)})()');
    const t = Date.now() + 80;
    await attendre(500);
    assert.equal(vitesses(t).length, 0);
}));
test('axe de manette au repos à -1 : ne conduit jamais', opt, () => avec('controle', { avant: MANETTE + 'window.__gp.axes[2]=-1;' }, async () => {
    await attendre(300);
    assert.equal(vitesses().length, 0);
}));

// --- Affichage --------------------------------------------------------------------------------------
test('robot muet : valeurs grisées et titre « Ne répond pas »', opt, () => avec('', {}, async (o) => {
    base.muet = true;
    assert.ok(await o.jusqua('document.documentElement.classList.contains("robot-fige")', 4000));
    assert.match(await o.js('getComputedStyle(document.querySelector("#fen-match .win-titre > span"),"::after").content'), /Ne répond pas/);
    assert.match(await o.js('document.getElementById("sys-info").textContent'), /muet \d+ s/);
    base.muet = false;
    assert.ok(await o.jusqua('!document.documentElement.classList.contains("robot-fige")'));
}));
test('cap proche de 0 en degrés dans Debug, tirette armée à l\'accueil', opt, async () => {
    await avec('debug', {}, async (o) => assert.ok(await o.jusqua('document.getElementById("live-pos-theta").textContent==="5.0"')));
    base.etat.tirette = 'ARMED';
    await avec('', {}, async (o) => assert.ok(await o.jusqua('/^ARMÉE/.test(document.getElementById("tirette-status").textContent)')));
});
test('mode confort : mémorisé, sans Clippy, sans débordement', opt, () => avec('', {}, async (o) => {
    await o.js('setConfort(true)');
    try {
        await avec('', {}, async (q) => {
            assert.ok(await q.js('confort()'));
            assert.ok(await q.js('!document.querySelector(".clippy") || document.querySelector(".clippy").hidden'));
            assert.ok(await q.js('document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight + 1'));
        });
    } finally {
        await o.js('setConfort(false)');
    }
}));

// --- Bureau de l'accueil (bureau.js) -----------------------------------------------------------------
const boite = (id) => `(()=>{const r=document.getElementById('${id}').getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(Math.round)})()`;
for (const theme of ['win95', 'winxp']) {
    test(`bureau ${theme} : fenêtres rangées sans se recouvrir, déplacer, réduire, fermer, rouvrir, mémoire`, opt, () => avec('', { theme }, async (o) => {
        const b = {};
        for (const id of ['fen-match', 'fen-robot', 'fen-commandes']) b[id] = await o.js(boite(id));
        const ids = Object.keys(b);
        ids.forEach((i, n) => ids.slice(n + 1).forEach(j => assert.ok(b[i][0] + b[i][2] <= b[j][0] || b[j][0] + b[j][2] <= b[i][0]
            || b[i][1] + b[i][3] <= b[j][1] || b[j][1] + b[j][3] <= b[i][1], `${i} ${b[i]} sur ${j} ${b[j]}`)));
        assert.equal(await o.js('document.querySelectorAll(".w95-task").length'), 3);
        assert.equal(await o.js('[...document.querySelectorAll(".fenetre")].filter(f=>f.scrollWidth>f.clientWidth).length'), 0, 'ascenseur horizontal');
        // déplacer par la barre de titre
        const [x, y] = b['fen-match'];
        const souris = (type, a, c, buttons) => o.cdp('Input.dispatchMouseEvent', { type, x: a, y: c, button: 'left', buttons, clickCount: 1 });
        await souris('mousePressed', x + 120, y + 14, 1);
        await souris('mouseMoved', x + 500, y + 300, 0);   // mouvement parasite sans bouton : ignoré
        await souris('mouseMoved', x + 160, y + 74, 1);
        await souris('mouseReleased', x + 160, y + 74, 0);
        assert.deepEqual((await o.js(boite('fen-match'))).slice(0, 2), [x + 40, y + 60]);
        // au clavier : une flèche = 20 px
        await o.js('document.querySelector("#fen-robot .win-titre").focus()');
        const avant = await o.js(boite('fen-robot'));
        await o.taper('ArrowDown');
        assert.equal((await o.js(boite('fen-robot')))[1], avant[1] + 20);
        // réduire, reprendre par la barre des tâches
        await o.js('document.querySelector("#fen-match [data-b=min]").click()');
        assert.equal(await o.js('document.getElementById("fen-match").offsetParent'), null);
        await o.js('document.querySelector(".w95-task[data-fen=fen-match]").click()');
        assert.notEqual(await o.js('document.getElementById("fen-match").offsetHeight'), 0);
        // fermer les commandes : STOP reste là ; icône du bureau pour rouvrir
        await o.js('document.querySelector("#fen-commandes [data-b=fermer]").click()');
        assert.equal(await o.js('document.querySelectorAll(".w95-task").length'), 2);
        assert.ok(await o.js('document.querySelector(".stop-global").offsetParent !== null'));
        await o.cdp('Page.reload');
        assert.ok(await o.jusqua('document.readyState==="complete" && document.querySelectorAll(".w95-task").length === 2'), 'fermeture oubliée');
        assert.deepEqual((await o.js(boite('fen-match'))).slice(0, 2), [x + 40, y + 60], 'place oubliée');
        await o.js('document.querySelector("[data-ouvre=fen-commandes]").click()');
        assert.notEqual(await o.js('document.getElementById("fen-commandes").offsetHeight'), 0);
        // agrandir puis restaurer
        await o.js('document.querySelector("#fen-match [data-b=max]").click()');
        assert.ok((await o.js(boite('fen-match')))[2] >= 1279);
        await o.js('document.querySelector("#fen-match [data-b=max]").click()');
        assert.ok((await o.js(boite('fen-match')))[2] < 900);
    }));
}
test('XP : équipe en boutons ronds, chrono et barre suivent le match ; écran du robot inchangé', opt, async () => {
    await avec('', { theme: 'winxp' }, async (o) => {
        const coche = 'document.querySelector("input[name=equipe]:checked")?.value';
        assert.equal(await o.js(coche), 'BLEUE');
        await o.js('document.querySelector("input[value=JAUNE]").click()');
        await attendre(100);
        assert.ok(actions().includes('team'));
        Object.assign(base.etat, { team: 'JAUNE', match_running: true, fsm_state: 'RUNNING', timer_str: '40.0' });
        assert.ok(await o.jusqua(`${coche} === 'JAUNE' && document.getElementById('xp-temps').style.width === '40%'`));
        assert.equal(await o.js('document.querySelector("input[name=equipe]").disabled'), true, 'équipe verrouillée en match');
    });
    base.remettre();
    await avec('?mode=robot', { theme: 'winxp', largeur: 1024, hauteur: 600 }, async (o) => {
        assert.equal(await o.js('[...document.querySelectorAll(".si-xp")].filter(e=>e.offsetParent).length'), 0);
        assert.ok(await o.js('document.getElementById("team-display").offsetHeight > 20 && document.getElementById("timer").offsetHeight > 60'));
    });
});
test('bureau : un clic choisit l\'icône, un double-clic ouvre, au doigt un appui suffit', opt, async () => {
    const icone = '.tile[href="/demineur"]';
    await avec('', { theme: 'winxp' }, async (o) => {
        const [x, y] = await o.centre(icone + ' .tile-icon');
        await o.cliquer(x, y);
        await attendre(200);
        assert.equal(await o.js('location.pathname + document.querySelectorAll(".est-choisie").length'), '/1');
        for (const clickCount of [1, 2]) for (const type of ['mousePressed', 'mouseReleased']) await o.cdp('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount });
        assert.ok(await o.jusqua('location.pathname === "/demineur"'));
    });
    await avec('', { theme: 'winxp', largeur: 1100, hauteur: 800, tactile: true }, async (o) => {
        const [x, y] = await o.centre(icone + ' .tile-icon');
        await o.cdp('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
        await o.cdp('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
        assert.ok(await o.jusqua('location.pathname === "/demineur"'));
    });
});
test('bureau : un match qui démarre rouvre le chrono et les commandes', opt, () => avec('', {}, async (o) => {
    await o.js('document.querySelectorAll("[data-b=fermer]").forEach(b=>b.closest(".fenetre")&&b.click())');
    assert.equal(await o.js('document.querySelectorAll(".w95-task").length'), 0);
    base.etat.match_running = true;
    base.etat.fsm_state = 'RUNNING';
    assert.ok(await o.jusqua('document.getElementById("fen-match").offsetHeight > 0 && document.getElementById("fen-commandes").offsetHeight > 0'));
}));
test('fermer une page ramène au bureau ; Strat Studio demande s\'il reste des blocs', opt, async () => {
    await avec('controle', {}, async (o) => {
        await o.js('document.querySelector(".header [data-b=fermer]").click()');
        assert.ok(await o.jusqua('location.pathname === "/" && !!document.querySelector(".fenetre")'));
    });
    await avec('blockly', {}, async (o) => {
        await o.js('workspace.newBlock("robot_start").initSvg()');
        await o.js('document.querySelector(".header [data-b=fermer]").click()');
        await attendre(200);
        assert.equal(await o.js('location.pathname + document.querySelectorAll(".w95-msgbox").length'), '/blockly1');
    });
});

// --- Clavier ----------------------------------------------------------------------------------------
test('boîtes de dialogue : focus gardé, Échap ferme une seule boîte, focus rendu', opt, () => avec('', {}, async (o) => {
    await o.js('document.getElementById("btn-depart").focus()');
    await o.js('toast("A","err");toast("B","err");toast("C","err")');
    for (let i = 0; i < 5; i++) {
        await o.taper('Tab');
        assert.ok(await o.js('!!document.activeElement.closest(".w95-msgbox:last-child, .stop-global")'), await o.js(actif));
    }
    await o.taper('Escape');
    assert.equal(await o.js('document.querySelectorAll(".w95-msgbox").length'), 2);
    await o.taper('Escape');
    await o.taper('Escape');
    assert.equal(await o.js('document.activeElement.id'), 'btn-depart');
}));
test('menu Démarrer au clavier', opt, () => avec('controle', {}, async (o) => {
    await o.js('document.querySelector(".w95-start").focus()');
    await o.taper('Enter');
    assert.equal(await o.js(actif), 'Windows Update');
    await o.taper('ArrowDown');
    assert.equal(await o.js(actif), 'Accueil');
    await o.taper('t');
    assert.match(await o.js(actif), /^Thèmes/);
    await o.taper('ArrowRight');
    assert.match(await o.js(actif), /^STK/);
    await o.taper('ArrowLeft');
    assert.match(await o.js(actif), /^Thèmes/);
    await o.taper('Escape');
    assert.equal(await o.js('document.querySelector(".w95-menu").hidden && document.activeElement.className'), 'w95-start');
    assert.equal(vitesses().length, 0, 'les flèches du menu ne conduisent pas le robot');
}));
test('Windows XP : menu à deux colonnes au clavier, thème changé sans recharger', opt, () => avec('controle', { theme: 'winxp' }, async (o) => {
    await o.js('document.querySelector(".w95-start").focus()');
    await o.taper('Enter');
    assert.match(await o.js(actif), /^Internet Explorer/);
    await o.taper('t');
    assert.match(await o.js(actif), /^Thèmes/);
    await o.taper('ArrowRight');
    assert.match(await o.js(actif), /^STK/);
    await o.taper('Escape');
    await o.taper('Escape');
    assert.equal(await o.js('document.activeElement.className'), 'w95-start');
    const pixels = 'document.querySelectorAll("svg[data-ico] use").length', volumes = 'document.querySelectorAll("svg[data-ico] image").length';
    assert.ok(await o.js(volumes) > 5);
    assert.equal(await o.js(pixels), 0, 'icône de Windows 95 restée dans XP');
    await o.js('setTheme("win95")');
    await attendre(100);
    assert.equal(await o.js(volumes), 0, 'icône XP restée dans Windows 95');
    assert.equal(await o.js('document.querySelectorAll(".w95-menu").length + "/" + document.querySelectorAll(".xp-colonnes").length'), '1/0');
}));
test('sons : ceux de XP ne sont pas ceux de Windows 95', opt, () => avec('', { avant: `window.__notes=[];const P=window.AudioContext.prototype.createOscillator;
 window.AudioContext.prototype.createOscillator=function(){const o=P.call(this),f=o.frequency.setValueAtTime.bind(o.frequency);o.frequency.setValueAtTime=(v,t)=>{window.__notes.push(Math.round(v));return f(v,t)};return o};` }, async (o) => {
    const jouer = async (nom) => { await o.js(`window.__notes.length=0;w95Sound('${nom}')`); await attendre(120); return o.js('window.__notes.join()'); };
    for (const nom of ['ding', 'erreur', 'attention', 'demarrage', 'arret']) {
        await o.js('setTheme("win95")');
        const w95 = await jouer(nom);
        await o.js('setTheme("winxp")');
        const xp = await jouer(nom);
        assert.ok(w95 && xp && w95 !== xp, `${nom} : ${w95} / ${xp}`);
    }
}));
test('icônes XP : chaque nom utilisé a son dessin', opt, async () => {
    const { readdirSync, readFileSync } = await import('node:fs');
    const web = new URL('../Base/Web/', import.meta.url);
    const xp = new Set(readdirSync(new URL('static/icons/xp/', web)).map(f => f.replace('.svg', '')));
    const pixel = [...readFileSync(new URL('static/icons/win95.svg', web), 'utf8').matchAll(/id="w95-([a-z]+)"/g)].map(m => m[1]);
    const pages = readdirSync(new URL('templates/', web)).flatMap(f => [...readFileSync(new URL('templates/' + f, web), 'utf8').matchAll(/data-ico(?:-xp)?="([a-z]+)"/g)].map(m => m[1]));
    assert.deepEqual([...pixel, ...pages].filter(n => !xp.has(n)), []);
});
for (const p of ['media', 'blockly']) {
    test(`barre de menus au clavier (/${p})`, opt, () => avec(p, {}, async (o) => {
        await o.taper('F10');
        const premier = await o.js(actif);
        await o.taper('ArrowDown');
        assert.equal(await o.js('document.activeElement.closest(".w95-mb-menu") !== null'), true);
        await o.taper('ArrowRight');
        assert.equal(await o.js('document.querySelectorAll(".w95-mb-item.is-open").length'), 1);
        await o.taper('Escape');
        assert.notEqual(await o.js(actif), premier);
        assert.equal(await o.js('document.activeElement.getAttribute("aria-expanded")'), 'false');
        await o.taper(p === 'blockly' ? 'x' : 'l', { alt: true });
        assert.equal(await o.js('document.querySelectorAll(".w95-mb-item.is-open").length'), 1);
    }));
}
test('onglets de Debug aux flèches', opt, () => avec('debug', {}, async (o) => {
    await o.js('document.querySelector(".w95-tab").focus()');
    await o.taper('ArrowRight');
    assert.equal(await o.js(actif), 'Caméras');
    assert.equal(await o.js('document.getElementById(document.activeElement.getAttribute("aria-controls")).offsetParent !== null'), true);
}));
