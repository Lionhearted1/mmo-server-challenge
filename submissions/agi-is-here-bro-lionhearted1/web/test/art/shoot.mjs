// Screenshots of sandbox views in a headless browser, and a console-error check.
//   node test/art/shoot.mjs <outDir> name=query[@wait][#keys][~js] ...   (~js: evaluated in the page, then JSWAIT ms (250) later the shot)   (needs playwright; CHROME=path to a Chromium binary)
//   e.g. node test/art/shoot.mjs shots city=zoom=3@2500 tut_pitch=tut=pitch@1500
import { chromium } from 'playwright';
const [out, ...jobs] = process.argv.slice(2);
const base = process.env.BASE || 'http://127.0.0.1:8732/sandbox.html';
const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
let bad = 0;
for (const job of jobs) {
  const [, name, q, wait = '2500', keys = '', js = ''] = job.match(/^([^=]+)=([^@#~]*)(?:@(\d+))?(?:#([^~]*))?(?:~(.*))?$/);
  const page = await browser.newPage({ viewport: { width: +(process.env.W || 960), height: +(process.env.H || 600) } });
  const errs = [];
  page.on('pageerror', e => errs.push(String(e)));
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await page.goto(`${base}?${q}`, { waitUntil: 'load' });
  await page.waitForTimeout(+wait);
  for (const k of keys.split(',').filter(Boolean)) { await page.keyboard.press(k); await page.waitForTimeout(400); }
  if (js) { await page.evaluate(js); await page.waitForTimeout(+(process.env.JSWAIT || 250)); }
  await page.screenshot({ path: `${out}/${name}.png` });
  console.log(errs.length ? `FAIL ${name}: ${errs.join(' | ')}` : `ok   ${name}`);
  bad += errs.length ? 1 : 0;
  await page.close();
}
await browser.close();
process.exit(bad ? 1 : 0);
