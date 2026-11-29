// Records her watch page for the video, on our server, with nobody at the keyboard: a headless browser opens
// the page `python3 -m doris watch` serves and keeps what it shows, in real time. It adds nothing to the page
// and changes nothing on it. With --stop-when it also presses the page's own Stop button, once, as a person
// would on camera: a real click on the real button, logged with its time.
//
//   node shoot_rec.js --url http://127.0.0.1:8770/ --out DIR --name NAME [--until-file PATH] [--max-seconds N]
//                     [--stop-when TEXT --stop-also TEXT --stop-delay-ms N --after-stop-seconds N]
//
// Writes DIR/NAME.webm (the browser's own screen recording, if this browser can make one), DIR/NAME-frames/
// (a screenshot about every half second, named by the clock in epoch milliseconds: real time, never sped up)
// and DIR/NAME.json (when it started and stopped, what it clicked and when, what the page said then).
// PW_MODULE names the Playwright module to load; PW_CHROME the browser binary (else Playwright's own).
const fs = require('fs');
const path = require('path');

function arg(name, fallback) {
  const i = process.argv.indexOf('--' + name);
  return i > 0 && i + 1 < process.argv.length ? process.argv[i + 1] : fallback;
}
const url = arg('url'), out = arg('out'), name = arg('name');
const untilFile = arg('until-file', ''), maxSeconds = Number(arg('max-seconds', '1800'));
const stopWhen = arg('stop-when', ''), stopAlso = arg('stop-also', '');
const stopDelay = Number(arg('stop-delay-ms', '2500')), afterStop = Number(arg('after-stop-seconds', '25'));
const W = Number(arg('width', '1600')), H = Number(arg('height', '900'));
if (!url || !out || !name) { console.error('needs --url, --out and --name'); process.exit(2); }

const log = { url, name, width: W, height: H, events: [] };
const note = (what, more) => { log.events.push(Object.assign({ t_ms: Date.now(), what }, more || {})); console.log(new Date().toISOString(), what, more ? JSON.stringify(more) : ''); };
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const { chromium } = require(process.env.PW_MODULE || 'playwright');
  const frames = path.join(out, name + '-frames');
  fs.mkdirSync(frames, { recursive: true });
  const launch = { headless: true };
  if (process.env.PW_CHROME) launch.executablePath = process.env.PW_CHROME;
  const browser = await chromium.launch(launch);
  log.browser = browser.version();
  let context, video = true;
  const base = { viewport: { width: W, height: H }, timezoneId: 'America/Los_Angeles', locale: 'en-US' };
  if (process.env.REC_NO_VIDEO) video = false;
  context = await browser.newContext(video ? Object.assign({ recordVideo: { dir: out, size: { width: W, height: H } } }, base) : base);
  let page;
  try {
    page = await context.newPage();
  } catch (exc) {                       // no screen recording in this browser: the frames alone
    note('video refused, frames only', { why: String(exc).slice(0, 200) });
    video = false;
    await context.close().catch(() => {});
    context = await browser.newContext(base);
    page = await context.newPage();
  }
  log.video = video;
  log.started_ms = Date.now();
  note('page opened');
  await page.goto(url, { waitUntil: 'load', timeout: 20000 });
  note('page loaded', { title: await page.title() });

  const deadline = Date.now() + maxSeconds * 1000;
  let clicked = 0, seen = 0, endAt = 0, last = '', n = 0;
  while (Date.now() < deadline) {
    const t = Date.now();
    try { await page.screenshot({ path: path.join(frames, t + '.jpg'), type: 'jpeg', quality: 80 }); n += 1; } catch (exc) { note('frame failed', { why: String(exc).slice(0, 120) }); }
    if (stopWhen && !clicked) {
      let text = '';
      try { text = await page.evaluate(() => document.body.innerText); } catch (exc) { text = ''; }
      const hit = text.includes(stopWhen) && (!stopAlso || text.includes(stopAlso));
      if (hit && !seen) { seen = Date.now(); note('saw the step to stop on', { text: stopWhen, also: stopAlso }); }
      if (!hit && seen) { note('the step passed before the click'); seen = 0; }
      if (seen && Date.now() - seen >= stopDelay) {
        await page.click('form.stop button[type=submit]');
        clicked = Date.now();
        note('clicked Stop', { after_seeing_ms: clicked - seen });
        endAt = clicked + afterStop * 1000;
      }
    }
    if (endAt && Date.now() >= endAt) break;
    if (untilFile && fs.existsSync(untilFile)) { note('asked to end'); break; }
    const line = await page.evaluate(() => (document.querySelector('#status') || document.body).innerText.slice(0, 300)).catch(() => '');
    if (line && line !== last) { last = line; note('page says', { text: line.replace(/\s+/g, ' ').slice(0, 300) }); }
    const spent = Date.now() - t;
    if (spent < 500) await sleep(500 - spent);
  }
  log.frames = n;
  log.clicked_ms = clicked || null;
  log.final_text = (await page.evaluate(() => document.body.innerText).catch(() => '')).slice(0, 6000);
  log.ended_ms = Date.now();
  note('ending');
  const v = video ? page.video() : null;
  await context.close();
  if (v) {
    try { const p = await v.path(); fs.renameSync(p, path.join(out, name + '.webm')); log.video_file = name + '.webm'; }
    catch (exc) { note('video not kept', { why: String(exc).slice(0, 200) }); }
  }
  await browser.close();
  fs.writeFileSync(path.join(out, name + '.json'), JSON.stringify(log, null, 1));
  console.log('RECORDED', name, 'frames', n, 'video', log.video_file || 'none', 'clicked', clicked ? 'yes' : 'no');
  process.exit(stopWhen && !clicked ? 3 : 0);
})().catch(exc => { console.error('recorder failed:', exc); try { fs.writeFileSync(path.join(out, name + '.json'), JSON.stringify(log, null, 1)); } catch (e) {} process.exit(1); });
