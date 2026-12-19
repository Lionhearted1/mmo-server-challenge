// HQ rooms in a headless browser: every room opens without console errors, every starter layout fits (no overlaps,
// nothing on lava, nothing out of the room), seats >= people shown, and edit mode's place / move / store events fire.
//   CHROME=path node test/art/hq_check.mjs        (needs playwright and the sandbox served on :8732)
import { chromium } from 'playwright';
const base = process.env.BASE || 'http://127.0.0.1:8732/sandbox.html';
const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
let bad = 0;
for (const room of ['basement', 'cafe', 'loft', 'penthouse', 'lair']) {
  const page = await browser.newPage({ viewport: { width: 960, height: 600 } }), errs = [];
  page.on('pageerror', e => errs.push(String(e))); page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await page.goto(`${base}?hq=${room}&mode=edit`, { waitUntil: 'load' }); await page.waitForTimeout(2000);
  const r = await page.evaluate(() => {
    const s = hqScene(), out = { items: s.layout.length, seats: s.seats.length, people: s.people.length, staff: s.staff.length, misfit: [], events: [] };
    s.layout.forEach((e, i) => { if (!s.fits(e.item, e.x, e.y, i)) out.misfit.push(`${e.item}@${e.x},${e.y}`); });
    ['place', 'move', 'store'].forEach(k => s.events.on(k, e => out.events.push(k + ':' + e.item)));
    let spot = null;                                                 // place a plant on the first free tile
    for (let y = 0; y < s.room.h && !spot; y++) for (let x = 0; x < s.room.w && !spot; x++) if (s.fits('plant_small', x, y)) spot = { x, y };
    s.beginPlace('plant_small'); s.drop(spot);
    const i = s.layout.length - 1; s.carry = { item: 'plant_small', index: i, x: spot.x, y: spot.y, from: { ...spot } };
    let to = null; for (let y = s.room.h - 1; y >= 0 && !to; y--) for (let x = s.room.w - 1; x >= 0 && !to; x--) if (s.fits('plant_small', x, y, i)) to = { x, y };
    s.drop(to); s.carry = { item: 'plant_small', index: i, x: to.x, y: to.y, from: { ...to } }; s.storeCarry();
    out.after = s.layout.length; return out;
  });
  const ok = !errs.length && !r.misfit.length && r.people === Math.min(r.staff, r.seats) && r.events.join() === 'place:plant_small,move:plant_small,store:plant_small' && r.after === r.items;
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${room.padEnd(9)} items ${r.items}, seats ${r.seats}, staff ${r.staff} (shown ${r.people}), misfits ${r.misfit.join(' ') || 0}, events ${r.events.join(' ')}${errs.length ? ', errors: ' + errs.join(' | ') : ''}`);
  bad += ok ? 0 : 1; await page.close();
}
await browser.close(); process.exit(bad ? 1 : 0);
