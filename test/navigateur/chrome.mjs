// Pilotage minimal de Chromium sans fenêtre (protocole DevTools), sans dépendance npm.
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export const attendre = (ms) => new Promise(ok => setTimeout(ok, ms));

export function trouver() {
    return ['chromium', 'chromium-browser', 'google-chrome-stable', 'google-chrome']
        .map(n => spawnSync('which', [n]).stdout?.toString().trim()).find(Boolean);
}

export async function lancer(binaire) {
    const profil = fs.mkdtempSync(path.join(os.tmpdir(), 'stk_ihm_'));
    const p = spawn(binaire, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profil}`, '--no-first-run',
        '--disable-extensions', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', 'about:blank'], { stdio: 'ignore' });
    const fichier = path.join(profil, 'DevToolsActivePort');
    for (let i = 0; i < 100 && !(fs.existsSync(fichier) && fs.readFileSync(fichier, 'utf8').includes('\n')); i++) await attendre(100);
    const base = `http://127.0.0.1:${fs.readFileSync(fichier, 'utf8').split('\n')[0]}`;

    async function page(url, { largeur = 1280, hauteur = 800, avant = '', tactile = false } = {}) {
        const cible = await (await fetch(`${base}/json/new?about:blank`, { method: 'PUT' })).json();
        const ws = new WebSocket(cible.webSocketDebuggerUrl);
        await new Promise(ok => { ws.onopen = ok; });
        let id = 0;
        const attente = new Map(), erreurs = [];
        ws.onmessage = (e) => {
            const m = JSON.parse(e.data);
            if (m.id) { attente.get(m.id)(m); attente.delete(m.id); }
            else if (m.method === 'Runtime.exceptionThrown') erreurs.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
        };
        const cdp = (method, params = {}) => new Promise(ok => { attente.set(++id, ok); ws.send(JSON.stringify({ id, method, params })); });
        await cdp('Page.enable');
        await cdp('Runtime.enable');
        await cdp('Emulation.setDeviceMetricsOverride', { width: largeur, height: hauteur, deviceScaleFactor: 1, mobile: tactile });
        if (tactile) await cdp('Emulation.setTouchEmulationEnabled', { enabled: true });
        await cdp('Page.addScriptToEvaluateOnNewDocument', { source: `window.__cls=0;new PerformanceObserver(l=>{for(const e of l.getEntries())window.__cls+=e.value}).observe({type:'layout-shift',buffered:true});${avant}` });
        const js = async (expression) => {
            const r = (await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result;
            if (r.exceptionDetails) throw new Error(`${expression.slice(0, 80)} : ${r.exceptionDetails.exception?.description}`);
            return r.result.value;
        };
        const jusqua = async (expression, ms = 4000) => {
            for (const fin = Date.now() + ms; Date.now() < fin; await attendre(40)) if (await js(expression)) return true;
            return false;
        };
        const VK = { Enter: 13, Escape: 27, Tab: 9, ' ': 32, ArrowUp: 38, ArrowDown: 40, ArrowLeft: 37, ArrowRight: 39, F10: 121 };
        const touche = async (type, key, { alt = false, repeat = false } = {}) => cdp('Input.dispatchKeyEvent', {
            type, key, code: key === ' ' ? 'Space' : key.length === 1 ? 'Key' + key.toUpperCase() : key, modifiers: alt ? 1 : 0, autoRepeat: repeat,
            windowsVirtualKeyCode: VK[key] || key.toUpperCase().charCodeAt(0),
            text: type === 'keyDown' && !alt ? (key === 'Enter' ? '\r' : key.length === 1 ? key : undefined) : undefined });
        const o = {
            cdp, js, jusqua, erreurs,
            appuyer: (k, opt) => touche('keyDown', k, opt),
            relacher: (k, opt) => touche('keyUp', k, opt),
            taper: async (k, opt) => { await touche('keyDown', k, opt); await touche('keyUp', k, opt); },
            cliquer: async (x, y) => {
                for (const type of ['mousePressed', 'mouseReleased']) await cdp('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
            },
            centre: (sel) => js(`(()=>{const r=document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()`),
            fermer: async () => { ws.close(); await fetch(`${base}/json/close/${cible.id}`); },
        };
        await cdp('Page.navigate', { url });
        await jusqua('document.readyState==="complete"&&location.href!=="about:blank"', 8000);
        return o;
    }

    return { page, fermer: async () => {
        const fini = new Promise(ok => p.once('exit', ok));
        p.kill();
        await fini;
        fs.rmSync(profil, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
    } };
}
