// City audio check (render/cityaudio.js): music by time of day, fading out when the city is paused, the Music slider,
// the car radio while riding, engine sounds near the camera, and every listed file loading.
//   node test/art/audio_check.mjs          (needs playwright; CHROME=path to a Chromium binary; sandbox served on :8732)
import { chromium } from 'playwright';
const base = process.env.BASE || 'http://127.0.0.1:8732/sandbox.html';
const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--autoplay-policy=no-user-gesture-required', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
let bad = 0;
const check = (label, ok, got) => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${label.padEnd(40)} ${typeof got === 'string' ? got : JSON.stringify(got)}`); };

async function open(q, before) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  page.errs = []; page.on('pageerror', e => page.errs.push(String(e))); page.on('console', m => { if (m.type() === 'error') page.errs.push(m.text()); });
  await page.goto(`${base}?${q}`, { waitUntil: 'load' }); await page.waitForTimeout(2500);
  if (before) await page.evaluate(before);
  await page.mouse.click(5, 790); await page.waitForTimeout(3500);        // the first tap starts audio
  return page;
}
const st = page => page.evaluate(() => window.cityAudio.state());
const list = page => page.evaluate(async () => { await window.cityAudio.lists; return window.cityAudio.city; });

// every file in the lists loads
{
  const page = await open('tod=0.3'), c = await list(page);
  const v = await page.evaluate(() => window.cityAudio.veh);
  const files = [...c.tracks.map(t => 'assets/music/city/' + t.file), ...Object.values(v.sounds).map(s => 'assets/sfx/vehicles/' + s.file)];
  const miss = await page.evaluate(async fs => (await Promise.all(fs.map(f => fetch(f, { method: 'HEAD' }).then(r => r.ok ? null : f)))).filter(Boolean), files);
  check(`all ${files.length} music and engine files load`, !miss.length, miss.length ? miss.join(', ') : 'ok');
  const unmapped = await page.evaluate(async () => { const { VEHICLES } = await import('./render/rides.js'); return Object.keys(VEHICLES.tiers).filter(k => !window.cityAudio.veh.vehicles[k]); });
  check('every vehicle type has an engine sound', !unmapped.length, unmapped.join(', ') || 'ok');

  let s = await st(page);
  const tr = c.tracks.find(t => t.title === s.track);
  check('daytime: a day track plays', s.on && s.playing && s.list === 'city' && s.part === 'day' && tr?.parts.includes('day'), s);
  const eng = await page.evaluate(() => Object.keys(window.cityAudio.engines).length);
  check('engine loops decoded', eng === Object.keys(v.sounds).length, `${eng} of ${Object.keys(v.sounds).length}`);
  await page.evaluate(async () => { const { carsAt } = await import('./render/traffic.js'); const a = window.cityAudio, t = a.now() + 0.5;
    for (const c of carsAt(t)) if (c.type.startsWith('sedan') && c.x > 0 && c.y > 0) { a.ear = { x: c.x, y: c.y }; break; } });
  await page.waitForTimeout(300); s = await st(page); await page.evaluate(() => { window.cityAudio.ear = null; });
  check('a car at the camera is heard', s.engines.car > 0.05, s.engines);

  await page.evaluate(() => window.sandboxCity().scene.pause()); await page.waitForTimeout(2500); s = await st(page);
  check('city paused (pitch, poach, duel): silent', !s.on && !s.playing, s);
  await page.evaluate(() => window.sandboxCity().scene.resume()); await page.waitForTimeout(1500); s = await st(page);
  check('city back: music again', s.on && s.playing, s);

  await page.evaluate(() => dispatchEvent(new CustomEvent('agiisherebro:settings', { detail: { music: 0, sfx: 80 } }))); await page.waitForTimeout(600); s = await st(page);
  check('Music slider at 0: stops', !s.playing && s.music === 0, s);
  await page.evaluate(() => dispatchEvent(new CustomEvent('agiisherebro:settings', { detail: { music: 60, sfx: 80 } }))); await page.waitForTimeout(800); s = await st(page);
  check('Music slider back up: plays', s.playing && s.music > 0, s);
  if (page.errs.length) { bad++; console.log('FAIL page errors: ' + page.errs.join(' | ')); }
  await page.close();
}

// night picks a night track
{
  const page = await open('tod=0.8'), c = await list(page), s = await st(page), tr = c.tracks.find(t => t.title === s.track);
  check('night: a night track plays', s.playing && s.part === 'night' && tr?.parts.includes('night'), s);
  if (page.errs.length) { bad++; console.log('FAIL page errors: ' + page.errs.join(' | ')); }
  await page.close();
}

// radio while riding (a test station borrowed from the city folder), city music with an empty radio
{
  const radio = () => { window.cityAudio.lists.then(() => { window.cityAudio.radio = { lowpass: 3500, tracks: [{ file: '../city/rain.mp3', title: 'Test station', vehicles: ['heli', 'jet', 'drone', 'prop', 'blimp', 'heli_black', 'jet_gold'] }] }; }); };
  let page = await open('tod=0.3&ride=fly&drop=8000,8000&ridet=3.5', radio), s = await st(page);
  check('riding with a station: radio plays', s.list === 'radio' && s.track === 'Test station' && s.playing, s);
  let waited = 0; while (waited < 90000 && (await page.evaluate(() => !!window.cityAudio.myRide(window.cityAudio.now())?.aboard))) { await page.waitForTimeout(1000); waited += 1000; }
  await page.waitForTimeout(3000); s = await st(page);
  check('stepped out: city music again', s.list === 'city' && s.playing, s);
  if (page.errs.length) { bad++; console.log('FAIL page errors: ' + page.errs.join(' | ')); }
  await page.close();
  page = await open('tod=0.3&ride=fly&drop=8000,8000&ridet=3.5'); s = await st(page);
  check('riding with an empty radio: city music', s.list === 'city' && s.playing, s);
  await page.close();
}
await browser.close();
process.exit(bad ? 1 : 0);
