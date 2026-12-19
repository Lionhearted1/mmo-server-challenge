// End-to-end check of the operator panel's commands, seen from real game clients.
// Needs a server started with --admin (ADMIN_PASSWORD set) and the bridge in front of it:
//   ADMIN_PASSWORD=... node web-admin/teleport-e2e.mjs [ws://127.0.0.1:8090/ws] [http://127.0.0.1:7999]
// Two clients join; the panel teleports one next to the other and away again, gives and takes LP and money.
// Each client checks the core visibility rules around the jumps: INFO before any position, a LEAVE for
// everyone it could see before the jump, and no positions for a player after its LEAVE.
import { readFileSync } from 'node:fs';

const WS = process.argv[2] || 'ws://127.0.0.1:8090/ws';
const PANEL = process.argv[3] || 'http://127.0.0.1:7999';
globalThis.location = { protocol: 'http:', host: WS.replace(/^ws:\/\//, '').replace(/\/ws$/, '') };
const { Net } = await import('../web/game/net.js');
const cityRows = readFileSync(new URL('../data/city.txt', import.meta.url), 'utf8').split('\n');
const solid = (x, y) => cityRows[Math.min(399, Math.floor(y / 25))]?.[Math.min(399, Math.floor(x / 25))] === '1';
const sleep = ms => new Promise(r => setTimeout(r, ms));
let failures = 0;
const check = (ok, what, extra = '') => { console.log(`${ok ? 'PASS' : 'FAIL'}  ${what}${extra ? '  ' + extra : ''}`); if (!ok) failures++; };

class Client {
  constructor(name) {
    this.net = new Net(); this.known = new Set(); this.violations = []; this.leaves = []; this.infos = [];
    this.net.addEventListener('welcome', e => { this.me = e.detail; });
    this.net.addEventListener('tickEnd', e => { this.pos = e.detail; this.tick = e.detail.tick; });
    this.net.addEventListener('company', e => { this.co = e.detail; });
    this.net.addEventListener('energy', e => { this.energy = e.detail; });   // HypePad builds only
    this.net.addEventListener('board', e => { this.boards = (this.boards || 0) + 1; });
    this.net.addEventListener('info', e => { this.known.add(e.detail.id); this.infos.push({ id: e.detail.id, tick: this.tick }); });
    this.net.addEventListener('leave', e => e.detail.ids.forEach(id => { this.known.delete(id); this.leaves.push({ id, tick: this.tick }); }));
    this.net.addEventListener('state', e => e.detail.recs.forEach(r => { if (!this.known.has(r.id)) this.violations.push(`tick ${e.detail.tick}: position for ${r.id} without INFO (or after its LEAVE)`); }));
    this.net.connect(name);
  }
  async ready() { for (let i = 0; i < 100 && !(this.me && this.pos && this.co); i++) await sleep(50); if (!this.me) throw new Error('no WELCOME'); }
  async until(f, ms = 3000) { for (let t = 0; t < ms; t += 50) { if (f()) return true; await sleep(50); } return f(); }
}

const pw = process.env.ADMIN_PASSWORD;
if (!pw) { console.error('set ADMIN_PASSWORD'); process.exit(2); }
const login = await fetch(PANEL + '/api/login', { method: 'POST', body: pw }).then(r => r.json());
check(login.ok, 'panel login');
const auth = { Authorization: 'Bearer ' + login.token };
const cmd = async line => { const j = await fetch(PANEL + '/api/cmd', { method: 'POST', headers: auth, body: line }).then(r => r.json()); console.log(`      ${line} -> ${j.ok ? j.message : 'refused: ' + j.error}`); return j; };
const free = (x, y) => x >= 0 && y >= 0 && x <= 10000 && y <= 10000 && !solid(x, y);
const spot = (x, y, r) => { for (let a = 0; a < 64; a++) { const t = a / 64 * Math.PI * 2, px = x + Math.cos(t) * r, py = y + Math.sin(t) * r; if (free(px, py)) return [Math.round(px), Math.round(py)]; } throw new Error('no free spot'); };

const A = new Client('Alpha'), B = new Client('Bravo');
await A.ready(); await B.ready();
const [a, b] = [A.me.id, B.me.id];
console.log(`      A=${a} at ${A.pos.x.toFixed(0)},${A.pos.y.toFixed(0)}  B=${b} at ${B.pos.x.toFixed(0)},${B.pos.y.toFixed(0)}`);

// 1. B lands 30 units from A (inside the 50-unit ring: the hardest case for the fan-out)
let [tx, ty] = spot(A.pos.x, A.pos.y, 30);
if (Math.hypot(tx - B.pos.x, ty - B.pos.y) < 320) { await cmd(`tp ${a} ${spot(A.pos.x, A.pos.y, 3000).join(' ')}`); await sleep(300); [tx, ty] = spot(A.pos.x, A.pos.y, 30); }
let t0 = A.tick;
check((await cmd(`tp ${b} ${tx} ${ty}`)).ok, 'teleport B next to A');
check(await B.until(() => Math.hypot(B.pos.x - tx, B.pos.y - ty) < 1), 'B is told its new position', `${B.pos.x.toFixed(1)},${B.pos.y.toFixed(1)}`);
check(await A.until(() => A.known.has(b)), 'A gets INFO for B', `${A.tick - t0} ticks`);
check(await B.until(() => B.known.has(a)), 'B gets INFO for A');

// 2. money and LP reach the player's own client
const cash0 = B.co.cash, rp0 = B.co.rp;
check((await cmd(`give ${b} cash 500`)).ok && await B.until(() => B.co.cash === cash0 + 500), 'give money: the client sees the new wallet', `${cash0} -> ${B.co.cash}`);
check((await cmd(`take ${b} money 200`)).ok && await B.until(() => B.co.cash === cash0 + 300), 'take money', `-> ${B.co.cash}`);
check((await cmd(`take ${b} cash 999999`)).ok && await B.until(() => B.co.cash === 0), 'take more money than there is stops at 0');
check((await cmd(`give ${b} lp 75`)).ok && await B.until(() => B.co.rp === rp0 + 75), 'give LP', `-> ${B.co.rp}`);
check(!(await cmd(`tp ${b} ${tx + 40} ${ty}`)).ok, 'a short hop is refused');

// 3. B jumps 2,000 units away: A must drop B, B must drop A, and nobody gets a stale position
const [fx, fy] = spot(tx, ty, 2000);
t0 = A.tick;
check((await cmd(`tp ${b} ${fx} ${fy}`)).ok, 'teleport B far away');
check(await A.until(() => !A.known.has(b)), 'A gets a LEAVE for B', `${A.leaves.filter(l => l.id === b).map(l => l.tick - t0).join(',')} ticks`);
check(await B.until(() => !B.known.has(a)), 'B gets a LEAVE for A');
await sleep(1000);
check(!A.known.has(b) && !B.known.has(a), 'still apart a second later');

// 4. A jumps to 100 units from B (the 5 Hz ring)
const [nx, ny] = spot(B.pos.x, B.pos.y, 100);
check((await cmd(`tp ${a} ${nx} ${ny}`)).ok, 'teleport A 100 units from B');
check(await B.until(() => B.known.has(a)), 'B gets INFO for A');
check(await A.until(() => A.known.has(b)), 'A gets INFO for B');
await sleep(1000);

// 5. HypePad builds: energy from the panel, and an open TOP tab keeps working across a teleport
if (B.energy) {
  const e0 = B.energy.value;
  check((await cmd(`take ${b} energy 5`)).ok && await B.until(() => B.energy.value === Math.max(0, e0 - 5)), 'take energy: the client sees it', `${e0} -> ${B.energy.value}`);
  check((await cmd(`give ${b} energy 3`)).ok && await B.until(() => B.energy.value === Math.max(0, e0 - 5) + 3), 'give energy', `-> ${B.energy.value}`);
  check((await cmd(`give ${b} energy 999999`)).ok && await B.until(() => B.energy.value === B.energy.max), 'give more energy than the max stops at the max');
  B.net.sub(2, 0);   // TOP tab, by LP
  check(await B.until(() => B.boards > 0), 'B has the leaderboard open');
  check((await cmd(`tp ${b} ${spot(B.pos.x, B.pos.y, 1500).join(' ')}`)).ok, 'teleport B with the tab open');
  const n0 = B.boards;
  check(await B.until(() => B.boards > n0, 5000), 'the leaderboard keeps updating after the jump', `${B.boards - n0} more`);
  B.net.unsub();
} else console.log('      (no energy on this build: HypePad checks skipped)');

for (const [n, c] of [['A', A], ['B', B]]) check(c.violations.length === 0, `${n}: no position without INFO or after LEAVE`, c.violations.slice(0, 3).join('; '));
await fetch(PANEL + '/api/logout', { method: 'POST', headers: auth });
console.log(failures ? `${failures} FAILED` : 'ALL PASS');
process.exit(failures ? 1 : 0);
