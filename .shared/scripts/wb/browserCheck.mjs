#!/usr/bin/env node
// Opens a workbook page in headless Chromium and checks new interactive pieces in it (clicks, keyboard, phone, motion).
// Usage: node browserCheck.mjs spec.json out.json
// spec: { root, page, shots, targets: [{ id, selector, clicks: [selector...] }], baselineErrors: [] }
// Uses only Node built-ins (http, WebSocket) and a Chromium already on the machine:
// $WB_CHROME, google-chrome, chromium, or Playwright's cached headless shell. Without one it reports
// { available: false } and the workflow carries on with the static checks.
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn, execFileSync } from 'node:child_process';

const [specPath, outPath] = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(specPath, 'utf8'));
const write = (o) => fs.writeFileSync(outPath, JSON.stringify(o, null, 2) + '\n');

function findChrome() {
  const cands = [process.env.WB_CHROME];
  for (const n of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser']) {
    try { cands.push(execFileSync('which', [n], { encoding: 'utf8' }).trim()); } catch {}
  }
  const pw = path.join(os.homedir(), '.cache', 'ms-playwright');
  if (fs.existsSync(pw)) {
    for (const d of fs.readdirSync(pw).sort().reverse()) {
      for (const sub of ['chrome-linux/headless_shell', 'chrome-headless-shell-linux64/chrome-headless-shell',
                         'chrome-linux/chrome', 'chrome-linux64/chrome']) cands.push(path.join(pw, d, sub));
    }
  }
  return cands.find((c) => c && fs.existsSync(c));
}

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
  '.gif': 'image/gif', '.json': 'application/json', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf',
  '.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.mp4': 'video/mp4', '.webm': 'video/webm' };

function serve(root) {
  const srv = http.createServer((req, res) => {
    const rel = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const file = path.join(root, rel);
    if (!file.startsWith(path.resolve(root))) { res.writeHead(403).end(); return; }
    fs.readFile(file, (err, data) => {
      if (err) { res.writeHead(404).end(); return; }
      res.writeHead(200, { 'Content-Type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream',
                           'Cache-Control': 'no-store' }).end(data);
    });
  });
  return new Promise((ok) => srv.listen(0, '127.0.0.1', () => ok(srv)));
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function main() {
  const chrome = findChrome();
  if (!chrome) { write({ available: false, why: 'no Chromium found (set WB_CHROME)' }); return; }
  const srv = await serve(spec.root);
  const base = `http://127.0.0.1:${srv.address().port}/`;
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'wbChrome'));
  const proc = spawn(chrome, ['--headless', '--no-sandbox', '--disable-gpu', '--no-first-run', '--mute-audio',
    '--remote-debugging-port=0', `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
  const cleanup = () => { try { proc.kill('SIGKILL'); } catch {} srv.close(); fs.rmSync(prof, { recursive: true, force: true }); };
  try {
    let port;
    for (let i = 0; i < 100 && !port; i++) {
      await sleep(100);
      try { port = fs.readFileSync(path.join(prof, 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch {}
    }
    if (!port) throw new Error('Chromium did not start');
    const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    const ws = new WebSocket(list.find((t) => t.type === 'page').webSocketDebuggerUrl);
    await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
    let id = 0; const pending = new Map(); const events = [];
    ws.onmessage = (m) => {
      const d = JSON.parse(m.data);
      if (d.id && pending.has(d.id)) { const p = pending.get(d.id); pending.delete(d.id); d.error ? p.bad(new Error(d.error.message)) : p.ok(d.result); }
      else if (d.method) events.push(d);
    };
    const cdp = (method, params = {}) => new Promise((ok, bad) => { const i = ++id; pending.set(i, { ok, bad }); ws.send(JSON.stringify({ id: i, method, params })); });
    const evalJs = async (expr) => {
      const r = await cdp('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
      return r.result.value;
    };
    for (const d of ['Page', 'Runtime', 'Log', 'Network', 'DOM']) await cdp(`${d}.enable`);

    const problems = () => {
      const out = [];
      for (const e of events.splice(0)) {
        if (e.method === 'Runtime.exceptionThrown') out.push('exception: ' + (e.params.exceptionDetails.exception?.description || e.params.exceptionDetails.text).split('\n')[0]);
        else if (e.method === 'Runtime.consoleAPICalled' && e.params.type === 'error') out.push('console.error: ' + e.params.args.map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 300));
        else if (e.method === 'Log.entryAdded' && e.params.entry.level === 'error') out.push('log: ' + e.params.entry.text.slice(0, 300) + (e.params.entry.url ? ` (${e.params.entry.url.replace(base, '')})` : ''));
        else if (e.method === 'Network.responseReceived' && e.params.response.status >= 400) out.push(`missing file (${e.params.response.status}): ${e.params.response.url.replace(base, '')}`);
      }
      return [...new Set(out)];
    };
    const load = async (w, h, reduce) => {
      await cdp('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < 600 });
      await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: reduce ? 'reduce' : 'no-preference' }] });
      await cdp('Page.navigate', { url: base + encodeURI(spec.page) });
      for (let i = 0; i < 100; i++) { await sleep(150); if (await evalJs('document.readyState') === 'complete') break; }
      await sleep(1200);
    };
    // Make a target visible: open its dialogs and disclosures, unhide ancestors, scroll to it.
    const reveal = (sel) => `(() => {
      const el = document.querySelector(${JSON.stringify(sel)});
      if (!el) return { found: false };
      for (let n = el; n && n !== document.body; n = n.parentElement) {
        if (n.tagName === 'DIALOG' && !n.open) { try { n.showModal(); } catch { n.setAttribute('open', ''); } }
        if (n.tagName === 'DETAILS') n.open = true;
        if (n.hidden) n.hidden = false;
        if (getComputedStyle(n).display === 'none') n.style.setProperty('display', 'block', 'important');
        if (getComputedStyle(n).visibility === 'hidden') n.style.setProperty('visibility', 'visible', 'important');
      }
      el.scrollIntoView({ block: 'center' });
      const r = el.getBoundingClientRect();
      const trace = [];
      if (!r.width || !r.height) for (let n = el; n && n !== document.documentElement; n = n.parentElement) {
        const cs = getComputedStyle(n); const b = n.getBoundingClientRect();
        trace.push(n.tagName.toLowerCase() + (n.id ? '#' + n.id : '') + '.' + String(n.className).split(' ')[0] + ' ' + cs.display + '/' + cs.visibility + ' ' + Math.round(b.width) + 'x' + Math.round(b.height) + (n.hidden ? ' hidden' : ''));
      }
      return { found: true, x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, trace };
    })()`;
    const shot = async (sel, name) => {
      const r = await evalJs(reveal(sel));
      if (!r.found) return { found: false };
      await sleep(900);
      const r2 = await evalJs(reveal(sel));
      const clip = { x: Math.max(0, r2.x - 8), y: Math.max(0, r2.y - 8), width: Math.max(40, Math.min(r2.w + 16, 2400)), height: Math.max(40, Math.min(r2.h + 16, 3000)), scale: 1 };
      const img = await cdp('Page.captureScreenshot', { format: 'png', clip, captureBeyondViewport: true });
      const file = path.join(spec.shots, name);
      fs.writeFileSync(file, Buffer.from(img.data, 'base64'));
      return { found: true, file, width: Math.round(r2.w), height: Math.round(r2.h), trace: r2.trace };
    };
    // Things that react to a click but cannot get keyboard focus.
    const keyboardGaps = async (sel) => {
      const doc = await cdp('DOM.getDocument', { depth: 0 });
      const { nodeIds } = await cdp('DOM.querySelectorAll', { nodeId: doc.root.nodeId, selector: `${sel}, ${sel} *` });
      const gaps = [];
      for (const nodeId of nodeIds.slice(0, 1500)) {
        const { object } = await cdp('DOM.resolveNode', { nodeId });
        const { listeners } = await cdp('DOMDebugger.getEventListeners', { objectId: object.objectId });
        if (!listeners.some((l) => ['click', 'pointerdown', 'mousedown', 'touchstart'].includes(l.type))) continue;
        const r = await cdp('Runtime.callFunctionOn', { objectId: object.objectId, returnByValue: true, functionDeclaration: `function () {
          const native = this.matches('a[href], button, input, select, textarea, summary, [contenteditable=""], [contenteditable="true"]');
          const t = this.getAttribute('tabindex');
          if (native || (t !== null && +t >= 0) || this.closest('button, a[href], label') !== this) return null;
          return this.tagName.toLowerCase() + (this.id ? '#' + this.id : '') + (this.className && typeof this.className === 'string' ? '.' + this.className.trim().split(/\\s+/).join('.') : '');
        }` });
        if (r.result.value) gaps.push(r.result.value);
      }
      return [...new Set(gaps)].slice(0, 20);
    };

    fs.mkdirSync(spec.shots, { recursive: true });
    const result = { available: true, chrome: path.basename(chrome), targets: {}, pageErrors: [], newPageErrors: [] };
    await load(1280, 900, false);
    result.pageErrors = problems();
    const baseline = new Set(spec.baselineErrors || []);
    result.newPageErrors = result.pageErrors.filter((e) => !baseline.has(e));
    for (const t of spec.targets) {
      const o = { screenshots: [] };
      const d = await shot(t.selector, `${t.id}_desktop.png`);
      o.found = d.found;
      if (!d.found) { result.targets[t.id] = o; continue; }
      o.screenshots.push(d.file); o.size = [d.width, d.height]; if (d.trace?.length) o.hiddenBy = d.trace;
      { // The same moment, as the student sees the whole screen: where it sits in the lesson.
        const img = await cdp('Page.captureScreenshot', { format: 'png' });
        const file = path.join(spec.shots, `${t.id}_inPage.png`);
        fs.writeFileSync(file, Buffer.from(img.data, 'base64'));
        o.screenshots.push(file);
      }
      o.keyboardGaps = await keyboardGaps(t.selector);
      // Something else drawn on top of it (a float, a sticky bar that is not the page's own, a stray overlay).
      o.coveredBy = await evalJs(`(() => {
        const el = document.querySelector(${JSON.stringify(t.selector)}); const r = el.getBoundingClientRect();
        // A fixed or sticky layer that does not also contain the target (a header bar, a toolbar) may pass over it.
        const pinned = (n) => { for (; n; n = n.parentElement) { const p = getComputedStyle(n).position; if ((p === 'fixed' || p === 'sticky') && !n.contains(el)) return true; } return false; };
        const hits = new Set();
        for (let i = 1; i < 6; i++) for (let j = 1; j < 6; j++) {
          const x = r.left + r.width * i / 6, y = Math.max(0, r.top) + (Math.min(innerHeight, r.bottom) - Math.max(0, r.top)) * j / 6;
          const top = document.elementFromPoint(x, y);
          if (top && !el.contains(top) && !top.contains(el) && !pinned(top))
            hits.add(top.tagName.toLowerCase() + (top.id ? '#' + top.id : '') + (typeof top.className === 'string' && top.className ? '.' + top.className.trim().split(/\\s+/)[0] : ''));
        }
        return [...hits].slice(0, 6);
      })()`);
      o.clicks = [];
      for (const [i, c] of (t.clicks || []).entries()) {
        if (/^wait:\d+$/.test(c)) { await sleep(Math.min(15000, +c.slice(5))); continue; }
        if (c.startsWith('waitFor:')) {
          // Wait (up to 15 s) until the element exists, is shown and is not disabled.
          const sel = c.slice(8); let ready = false;
          for (let k = 0; k < 75 && !ready; k++) {
            ready = await evalJs(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); return !!e && !e.disabled && e.getClientRects().length > 0; })()`);
            if (!ready) await sleep(200);
          }
          o.clicks.push({ selector: c, error: ready ? null : 'never became ready within 15 s', newErrors: problems() });
          continue;
        }
        problems();
        let err = null;
        try {
          const ok = await evalJs(`(() => { const b = document.querySelector(${JSON.stringify(c)}); if (!b) return false; b.click(); return true; })()`);
          if (!ok) err = 'no element matches';
        } catch (e) { err = String(e.message).split('\n')[0]; }
        await sleep(900);
        // Whole screen: a click often opens a dialog or workspace outside the figure.
        const img = await cdp('Page.captureScreenshot', { format: 'png' });
        const file = path.join(spec.shots, `${t.id}_click${i + 1}.png`);
        fs.writeFileSync(file, Buffer.from(img.data, 'base64'));
        o.screenshots.push(file);
        o.clicks.push({ selector: c, error: err, newErrors: problems() });
      }
      // Conditions the builder says must hold after the clicks, e.g. the feedback text that should now show.
      o.asserts = [];
      for (const js of t.asserts || []) {
        let value, error = null;
        try { value = await evalJs(`(() => (${js}))()`); } catch (e) { error = String(e.message).split('\n')[0]; }
        o.asserts.push({ js, ok: !error && !!value, value: typeof value === 'object' ? JSON.stringify(value) : value, error });
      }
      // The clicks are one sequence (open the workspace, then use it); close whatever is open at the end.
      for (const type of ['keyDown', 'keyUp']) await cdp('Input.dispatchKeyEvent', { type, key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
      await sleep(300);
      result.targets[t.id] = o;
    }
    await load(390, 844, false);
    problems();
    for (const t of spec.targets) {
      if (!result.targets[t.id]?.found) continue;
      const m = await shot(t.selector, `${t.id}_phone.png`);
      if (m.found) { result.targets[t.id].screenshots.push(m.file); result.targets[t.id].phoneWidth = m.width; }
      result.targets[t.id].phoneOverflow = await evalJs(`(() => { const el = document.querySelector(${JSON.stringify(t.selector)}); return el ? el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).overflowX === 'visible' : false; })()`);
    }
    await load(1280, 900, true);
    problems();
    for (const t of spec.targets) {
      if (!result.targets[t.id]?.found) continue;
      await evalJs(reveal(t.selector));
      await sleep(800);
      result.targets[t.id].reducedMotionRunningAnimations = await evalJs(`(() => { const el = document.querySelector(${JSON.stringify(t.selector)});
        return document.getAnimations().filter((a) => a.playState === 'running' && el && a.effect?.target && el.contains(a.effect.target)
          && (a.effect.getComputedTiming().iterations === Infinity)).length; })()`);
    }
    write(result);
    ws.close();
  } finally { cleanup(); }
}
main().catch((e) => { write({ available: true, crashed: String(e.stack || e).slice(0, 2000) }); process.exitCode = 0; });
