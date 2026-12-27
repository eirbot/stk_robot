// Fausse base pour tester l'interface : vraies pages et vrais fichiers, WebSocket et API factices.
// Écoute sur 127.0.0.1, port libre. Aucun robot, aucune base.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const WEB = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'Base', 'Web');
const TYPES = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.svg': 'image/svg+xml',
    '.jpg': 'image/jpeg', '.png': 'image/png', '.woff2': 'font/woff2' };

function trame(texte) {
    const d = Buffer.from(texte);
    const h = d.length < 126 ? Buffer.from([0x81, d.length]) : Buffer.from([0x81, 126, d.length >> 8, d.length & 255]);
    return Buffer.concat([h, d]);
}

export async function demarrer() {
    const b = {
        commandes: [],            // { t, via, type, data }
        muet: false,              // le robot ne publie plus rien
        stopsIgnores: 0,          // nombre de STOP perdus avant que le robot n'obéisse
        etat: {}, clients: new Set(),
    };
    b.remettre = () => {
        b.commandes.length = 0;
        b.muet = false;
        b.stopsIgnores = 0;
        b.etat = { match_running: false, match_finished: false, fsm_state: 'WAIT_START', team: 'BLEUE', timer_str: '100.0',
                   tirette: 'WAIT_INSERT', theta: 5 };
    };
    b.remettre();

    // Transitions de Rasp/core/match_state.py
    function action(a) {
        const e = b.etat;
        if (a === 'start' && !e.match_running) Object.assign(e, { match_running: true, match_finished: false, fsm_state: 'RUNNING' });
        if (a === 'stop' && b.stopsIgnores-- <= 0) Object.assign(e, { match_running: false, fsm_state: 'STOPPED' });
        if (a === 'reset') Object.assign(e, { match_running: false, match_finished: false, fsm_state: 'WAIT_START' });
    }
    function noter(via, type, data) {
        b.commandes.push({ t: Date.now(), via, type, data });
        if (type === 'action') action(data);
    }

    const srv = http.createServer((q, r) => {
        const p = new URL(q.url, 'http://x').pathname;
        let corps = '';
        q.on('data', d => { corps += d; });
        q.on('end', () => {
            const repondre = (code, type, d) => { r.writeHead(code, { 'Content-Type': type }); r.end(d); };
            if (p.startsWith('/api/')) {
                if (q.method === 'POST') {
                    if (p.startsWith('/api/action/')) noter('http', 'action', p.split('/').pop());
                    else noter('http', p, corps);
                }
                const listes = ['/api/list_blockly_strats', '/api/list_audio_files', '/api/videos'];
                return repondre(200, 'application/json', listes.includes(p) ? '["s1","s2"]'.slice(0, p.includes('strats') ? undefined : 0) || '[]' : '{"status":"ok"}');
            }
            const xp = /^\/xp\/icone\/([a-z]+)$/.exec(p);   // comme xporiginaux.go, sans les originaux
            if (xp || p === '/xp/fond') return repondre(200, 'image/svg+xml', fs.readFileSync(path.join(WEB, 'static', xp ? `icons/xp/${xp[1]}.svg` : 'img/xp/colline.svg')));
            const f = path.normalize(path.join(WEB, p.startsWith('/static/') ? p : `templates/${p === '/' ? 'index' : p.slice(1)}.html`));
            if (!f.startsWith(WEB) || !fs.existsSync(f)) return repondre(404, 'text/plain', '');
            repondre(200, TYPES[path.extname(f)] || 'application/octet-stream', fs.readFileSync(f));
        });
    });

    srv.on('upgrade', (q, s) => {
        const cle = crypto.createHash('sha1').update(q.headers['sec-websocket-key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
        s.write(`HTTP/1.1 101 X\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${cle}\r\n\r\n`);
        b.clients.add(s);
        s.on('error', () => {});
        s.on('close', () => b.clients.delete(s));
        let buf = Buffer.alloc(0);
        s.on('data', d => {
            buf = Buffer.concat([buf, d]);
            while (buf.length >= 6) {
                let l = buf[1] & 127, o = 2;
                if (l === 126) { l = buf.readUInt16BE(2); o = 4; }
                if (buf.length < o + 4 + l) return;
                const masque = buf.subarray(o, o + 4), c = Buffer.from(buf.subarray(o + 4, o + 4 + l));
                for (let i = 0; i < l; i++) c[i] ^= masque[i % 4];
                const op = buf[0] & 15;
                buf = buf.subarray(o + 4 + l);
                if (op === 8) { s.end(); return; }
                if (op === 1) { const m = JSON.parse(c); noter('ws', m.type, m.data ?? m.payload); }
            }
        });
    });

    let n = 0;
    const minuterie = setInterval(() => {
        if (b.muet) return;
        const { tirette, theta, ...etat } = b.etat;
        const data = { ...etat, telemetry: { x: 1000, y: 200, theta, voltage: 18.4, tirette, rasp_ip: '1.2.3.4' }, obstacle_type: 0 };
        if (n++ % 10 === 0) Object.assign(data, { config: { static_strat: 's1', lidar_mode: 'MATCH' }, robot_online: true, strat_id: 's1' });
        for (const s of b.clients) s.write(trame(JSON.stringify({ type: 'state_update', data })));
    }, 100);

    await new Promise(ok => srv.listen(0, '127.0.0.1', ok));
    b.url = `http://127.0.0.1:${srv.address().port}`;
    b.arreter = () => { clearInterval(minuterie); for (const s of b.clients) s.destroy(); srv.closeAllConnections(); srv.close(); };
    return b;
}
