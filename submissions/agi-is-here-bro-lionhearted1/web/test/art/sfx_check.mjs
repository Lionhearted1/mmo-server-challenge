// UI sounds check: clicks through the sandbox like a player and lists which sound each step made.
// Fails if a sound file doesn't decode, a step makes no sound or the wrong one, or the page logs an error.
//   node test/art/sfx_check.mjs            (needs playwright; CHROME=path to a Chromium binary; sandbox served on :8732)
import { chromium } from 'playwright';
const base = process.env.BASE || 'http://127.0.0.1:8732/sandbox.html';
const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--autoplay-policy=no-user-gesture-required', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
const errs = []; page.on('pageerror', e => errs.push(String(e))); page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
await page.goto(base, { waitUntil: 'load' }); await page.waitForTimeout(2500);
await page.evaluate(async () => {
  const { sfx } = await import('./render/sfx.js'); window.__heard = [];
  const play = sfx.play.bind(sfx); sfx.play = (n, o) => { const ok = play(n, o); window.__heard.push(ok ? n : `(${n} skipped: ${sfx.ctx?.state})`); return ok; };
});
await page.mouse.click(5, 790); await page.waitForTimeout(600);                 // first tap unlocks audio and decodes the sound files
const ready = await page.evaluate(async () => { const { sfx } = await import('./render/sfx.js'); return sfx.loaded.length >= 33 && sfx.ctx.state; });
let bad = ready === 'running' ? 0 : 1; console.log(`every sound file decoded, audio ${ready}`);
const heard = () => page.evaluate(() => window.__heard.splice(0));
async function step(label, want, act) {
  await heard(); await act(); await page.waitForTimeout(500); const got = await heard();
  const ok = want.every(w => got.includes(w)) && (want.length || !got.some(g => !g.startsWith('('))); if (!ok) bad++;
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${label.padEnd(34)} ${got.join(', ') || '(silent)'}${ok ? '' : `  wanted ${want.join(', ') || 'silence'}`}`);
}
const click = sel => () => page.evaluate(s => document.querySelector(s).click(), sel);   // a DOM click (the pad slides, so mouse positions can land on the city)
if (await page.$('.sc-title')) { await page.fill('.sc-name', 'Sound Check Labs'); await step('PLAY on the title screen', ['start'], click('.sc-play')); await page.waitForTimeout(1500); await heard(); }
await step('open HypePad', ['pad_open'], click('.hc-padbtn'));
await step('MARKET tab', ['tab'], click('.hc-tab[data-tab=market]'));
await step('pick a ticker', ['cursor'], click('[data-tk="1"]'));
await step('qty +', ['cursor'], click('[data-q="1"]'));
await step('BUY shares', ['buy'], click('[data-trade=buy]'));
await step('SELL shares', ['sell'], click('[data-trade=sell]'));
await step('SHOP tab', ['tab'], click('.hc-tab[data-tab=shop]'));
await step('BUY an item', ['buy'], click('[data-buy]:not([disabled])'));
await step('HQ tab', ['tab'], click('.hc-tab[data-tab=hq]'));
await step('COLLECT earnings', ['collect'], click('[data-collect]:not([disabled])'));
await step('ITEMS tab', ['tab'], click('.hc-tab[data-tab=inv]'));
await step('ARM a consumable', ['equip'], click('[data-use]'));
await step('RIDE tab (Surge)', ['tab'], click('.hc-tab[data-tab=ride]'));
await step('pick a place', ['pin'], click('[data-sg-to="1"]'));
await step('choose a ride class', ['cursor'], click('[data-sg-mode=fly]'));
await step('tap the Surge map', ['pin'], () => page.evaluate(() => { const c = document.querySelector('.sg-mapwrap canvas'), r = c.getBoundingClientRect(), o = { clientX: r.left + r.width * 0.3, clientY: r.top + r.height * 0.6, pointerId: 1, bubbles: true };
  c.dispatchEvent(new PointerEvent('pointerdown', o)); c.dispatchEvent(new PointerEvent('pointerup', o)); }));
await step('BOOK the ride', ['book'], click('[data-sg-book]'));
await step('open HypePad again', ['pad_open'], click('.hc-padbtn'));
await step('close HypePad (TAB)', ['pad_close'], click('.hc-padbtn'));
await step('settings window', ['menu'], () => page.evaluate(() => { window.sandboxScreens.settings(); }));
await step('toggle a setting', ['toggle_off'], click('.sc-tog.on'));
await step('toggle it back', ['toggle_on'], click('.sc-tog:not(.on)'));
await step('move the sound slider', ['cursor'], () => page.evaluate(() => { const r = document.querySelector('[data-s=sfx]'); r.value = 60; r.dispatchEvent(new Event('input', { bubbles: true })); }));
await step('DONE', ['select'], click('.ui-panel .ui-btn.ok'));
await step('Esc menu, then Esc', ['menu', 'back'], async () => { page.evaluate(() => window.sandboxScreens.menu()); await page.waitForTimeout(300); await page.keyboard.press('Escape'); });
await step('a good toast on its own', ['notify'], () => page.evaluate(() => window.sandboxUI.toast('Hello', 'good')));
await step('a gold toast', ['fanfare'], () => page.evaluate(() => window.sandboxUI.toast('Promoted!', 'gold')));
await step('a bad toast', ['error'], () => page.evaluate(() => window.sandboxUI.toast('Walk closer', 'bad')));
await step('mute, then click', [], async () => { await page.evaluate(async () => (await import('./render/sfx.js')).sfx.setVolume(0)); await click('.hc-padbtn')(); });
await page.evaluate(async () => (await import('./render/sfx.js')).sfx.setVolume(80));
// HQ edit mode: pick up, set down, blocked, store, cancel
await page.goto(base + '?hq=loft&mode=edit', { waitUntil: 'load' }); await page.waitForTimeout(2500);
await page.evaluate(async () => { const { sfx } = await import('./render/sfx.js'); window.__heard = []; const play = sfx.play.bind(sfx); sfx.play = (n, o) => { const ok = play(n, o); window.__heard.push(ok ? n : `(${n} skipped)`); return ok; }; });
await page.mouse.click(5, 790); await page.waitForTimeout(600);
const hq = js => () => page.evaluate(js);
await step('HQ: pick a new item', ['pickup'], hq(`hqScene().beginPlace(Object.keys(hqScene().cat.items).find(k => !hqScene().cat.items[k].wall))`));
await step('HQ: set it down where it fits', ['place'], hq(`(() => { const s = hqScene(), c = s.carry, it = s.cat.items[c.item];
  for (let y = 0; y < s.room.h; y++) for (let x = 0; x < s.room.w; x++) if (s.fits(c.item, x, y, -1)) return s.drop({ x: x + (it.w >> 1), y: y + it.h - 1 }); })()`));
await step('HQ: pick up a placed item', ['pickup'], hq(`(() => { const s = hqScene(), i = s.layout.length - 1, e = s.layout[i];   // a tap on the item just placed
  s.pick = () => i; s.tileAt = () => ({ x: e.x, y: e.y, wy: 999 }); s.onTap({ x: 0, y: 0, button: 0 }); delete s.pick; delete s.tileAt; })()`));
await step('HQ: try a spot that is taken', ['bump'], hq(`(() => { const s = hqScene(), c = s.carry, it = s.cat.items[c.item], o = s.layout.find((e, i) => i !== c.index && !s.cat.items[e.item].wall);
  s.drop({ x: o.x + (it.w >> 1), y: o.y + it.h - 1 }); })()`));
await step('HQ: put it in storage (Del)', ['store'], hq(`hqScene().storeCarry()`));
await step('HQ: Esc while carrying', ['pickup', 'back'], hq(`(() => { const s = hqScene(); s.beginPlace(Object.keys(s.cat.items)[0]); setTimeout(() => s.cancel(), 100); })()`));
if (errs.length) { bad++; console.log('page errors:', errs.join(' | ')); }
console.log(bad ? `${bad} problem(s)` : 'all steps made the right sound');
await browser.close(); process.exit(bad ? 1 : 0);
