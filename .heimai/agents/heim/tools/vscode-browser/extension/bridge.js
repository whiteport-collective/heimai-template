// vscode-internal-browser-control core: the HTTP API over a named pipe / unix socket, a CDP client and the tab driver.
// No vscode import here, so it runs and is tested standalone (test/bridge.test.mjs).
'use strict';
const crypto = require('node:crypto');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');

const HOME_DIR = path.join(os.homedir(), '.vscode-internal-browser-control');
const INSTANCES_DIR = path.join(HOME_DIR, 'instances');
const SOCKETS_DIR = path.join(HOME_DIR, 'sockets');

const hashOf = (s) => crypto.createHash('md5').update(String(s)).digest('hex').slice(0, 12);
const pipePath = (hash) =>
  process.platform === 'win32' ? `\\\\.\\pipe\\vscode-internal-browser-control-${hash}` : path.join(SOCKETS_DIR, `${hash}.sock`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const withTimeout = (p, ms, what) =>
  Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error(`${what} timed out after ${ms}ms`)), ms))]);

// ---------------------------------------------------------------------------------------------
// Minimal WebSocket client (RFC 6455, client side): text frames, fragmentation, ping/pong, close.
// Enough for a CDP connection to 127.0.0.1; no dependency and no build step.
function openWebSocket(url, { onMessage, onClose }) {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const key = crypto.randomBytes(16).toString('base64');
    const req = http.request({
      host: u.hostname.replace(/^\[|\]$/g, ''),
      port: u.port || 80,
      path: u.pathname + u.search,
      headers: { Connection: 'Upgrade', Upgrade: 'websocket', 'Sec-WebSocket-Key': key, 'Sec-WebSocket-Version': '13' },
    });
    req.on('response', (res) => reject(new Error(`WebSocket upgrade refused: HTTP ${res.statusCode}`)));
    req.on('error', reject);
    req.on('upgrade', (res, socket, head) => {
      const accept = crypto.createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
      if (res.headers['sec-websocket-accept'] !== accept) {
        socket.destroy();
        return reject(new Error('WebSocket handshake failed'));
      }
      socket.setNoDelay(true);
      let chunks = head && head.length ? [Buffer.from(head)] : [];
      let have = chunks.length ? chunks[0].length : 0;
      let fragments = [];
      let closed = false;

      const writeFrame = (opcode, payload) => {
        if (closed && opcode !== 0x8) return;
        const data = Buffer.isBuffer(payload) ? payload : Buffer.from(payload ?? '', 'utf8');
        const len = data.length;
        const header = len < 126 ? Buffer.alloc(2) : len < 65536 ? Buffer.alloc(4) : Buffer.alloc(10);
        header[0] = 0x80 | opcode;
        if (len < 126) header[1] = 0x80 | len;
        else if (len < 65536) { header[1] = 0x80 | 126; header.writeUInt16BE(len, 2); }
        else { header[1] = 0x80 | 127; header.writeBigUInt64BE(BigInt(len), 2); }
        const mask = crypto.randomBytes(4);
        const masked = Buffer.alloc(len);
        for (let i = 0; i < len; i++) masked[i] = data[i] ^ mask[i & 3];
        socket.write(Buffer.concat([header, mask, masked]));
      };
      const finish = () => {
        if (closed) return;
        closed = true;
        socket.destroy();
        onClose && onClose();
      };
      const parse = () => {
        for (;;) {
          if (have < 2) return;
          let buf = chunks.length === 1 ? chunks[0] : Buffer.concat(chunks);
          chunks = [buf];
          const fin = (buf[0] & 0x80) !== 0;
          const opcode = buf[0] & 0x0f;
          const masked = (buf[1] & 0x80) !== 0;
          let len = buf[1] & 0x7f;
          let off = 2;
          if (len === 126) { if (have < 4) return; len = buf.readUInt16BE(2); off = 4; }
          else if (len === 127) { if (have < 10) return; len = Number(buf.readBigUInt64BE(2)); off = 10; }
          const maskKey = masked ? buf.subarray(off, off + 4) : null;
          if (masked) off += 4;
          if (have < off + len) return;
          let payload = buf.subarray(off, off + len);
          if (maskKey) { payload = Buffer.from(payload); for (let i = 0; i < len; i++) payload[i] ^= maskKey[i & 3]; }
          const rest = buf.subarray(off + len);
          chunks = rest.length ? [rest] : [];
          have = rest.length;
          if (opcode === 0x8) { writeFrame(0x8, payload.subarray(0, 2)); return finish(); }
          if (opcode === 0x9) { writeFrame(0xa, payload); continue; }
          if (opcode === 0xa) continue;
          if (opcode === 0x1 || opcode === 0x2 || opcode === 0x0) {
            fragments.push(Buffer.from(payload));
            if (fin) {
              const msg = Buffer.concat(fragments).toString('utf8');
              fragments = [];
              try { onMessage && onMessage(msg); } catch { /* handler errors stay in the handler */ }
            }
          }
        }
      };
      socket.on('data', (d) => { chunks.push(d); have += d.length; parse(); });
      socket.on('close', finish);
      socket.on('error', finish);
      resolve({
        send: (text) => writeFrame(0x1, text),
        close: () => { try { writeFrame(0x8, Buffer.from([0x03, 0xe8])); } catch { /* already gone */ } setTimeout(finish, 200); },
        get closed() { return closed; },
      });
    });
    req.end();
  });
}

// ---------------------------------------------------------------------------------------------
// CDP connection over that WebSocket. Commands default to the page session once attached.
class Cdp {
  static async connect(wsUrl) {
    const cdp = new Cdp();
    cdp.ws = await openWebSocket(wsUrl, { onMessage: (m) => cdp._onMessage(m), onClose: () => cdp._onClose() });
    return cdp;
  }
  constructor() {
    this.nextId = 0;
    this.pending = new Map();
    this.listeners = new Set();
    this.closeListeners = new Set();
    this.sessionId = undefined; // default session for send()
    this.closed = false;
  }
  send(method, params = {}, { sessionId, timeoutMs = 30000 } = {}) {
    if (this.closed) return Promise.reject(new Error('CDP not connected'));
    const id = ++this.nextId;
    const msg = { id, method, params };
    const sid = sessionId === undefined ? this.sessionId : sessionId;
    if (sid) msg.sessionId = sid;
    return new Promise((resolve, reject) => {
      const t = setTimeout(() => { this.pending.delete(id); reject(new Error(`CDP ${method} timed out after ${timeoutMs}ms`)); }, timeoutMs);
      this.pending.set(id, { resolve: (v) => { clearTimeout(t); resolve(v); }, reject: (e) => { clearTimeout(t); reject(e); } });
      this.ws.send(JSON.stringify(msg));
    });
  }
  on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  onClose(fn) { this.closeListeners.add(fn); }
  close() { this.ws && this.ws.close(); }
  _onMessage(text) {
    let m;
    try { m = JSON.parse(text); } catch { return; }
    if (m.id !== undefined) {
      const p = this.pending.get(m.id);
      if (!p) return;
      this.pending.delete(m.id);
      m.error ? p.reject(new Error(m.error.message || JSON.stringify(m.error))) : p.resolve(m.result || {});
    } else if (m.method) {
      for (const fn of this.listeners) fn(m.method, m.params || {}, m.sessionId);
    }
  }
  _onClose() {
    if (this.closed) return;
    this.closed = true;
    for (const p of this.pending.values()) p.reject(new Error('CDP connection closed'));
    this.pending.clear();
    for (const fn of this.closeListeners) fn();
  }
}

// ---------------------------------------------------------------------------------------------
// One browser tab, driven over CDP.
const CONSOLE_MAX = 500;

class BrowserTab {
  // wsUrl: the CDP endpoint (from js-debug's requestCDPProxy in VS Code, or any CDP browser).
  static async connect(wsUrl, { preferUrl, log = () => {} } = {}) {
    const cdp = await Cdp.connect(wsUrl);
    const tab = new BrowserTab(cdp, log);
    await tab._attach(preferUrl);
    return tab;
  }
  constructor(cdp, log) {
    this.cdp = cdp;
    this.log = log;
    this.console = [];
    this.lastUrl = '';
    cdp.on((method, p) => this._onEvent(method, p));
  }
  get connected() { return !this.cdp.closed; }
  onClose(fn) { this.cdp.onClose(fn); }
  close() { this.cdp.close(); }

  async _attach(preferUrl) {
    // Same bootstrap as a CDP client on js-debug's proxy: attach to the browser target, find the
    // page, attach to it flattened. If the proxy routes implicitly, commands go without a session.
    let browserSession;
    try {
      browserSession = (await this.cdp.send('Target.attachToBrowserTarget', {}, { sessionId: null, timeoutMs: 5000 })).sessionId;
    } catch (e) {
      this.log(`attachToBrowserTarget failed (${e.message}); implicit routing`);
    }
    if (browserSession) {
      try {
        const { targetInfos = [] } = await this.cdp.send('Target.getTargets', {}, { sessionId: browserSession });
        const pages = targetInfos.filter((t) => t.type === 'page');
        const norm = (u) => String(u || '').replace(/\/$/, '');
        const page = pages.find((t) => preferUrl && norm(t.url) === norm(preferUrl)) || pages[0];
        if (page) {
          const { sessionId } = await this.cdp.send('Target.attachToTarget', { targetId: page.targetId, flatten: true }, { sessionId: browserSession });
          if (sessionId) this.cdp.sessionId = sessionId;
          this.targetId = page.targetId;
          this.lastUrl = page.url || '';
          this.log(`attached to page ${page.url || page.targetId}`);
        } else this.log('no page target found; implicit routing');
      } catch (e) {
        this.log(`page attach failed (${e.message}); implicit routing`);
      }
    }
    await Promise.all([this.cdp.send('Runtime.enable'), this.cdp.send('Page.enable')]);
    await this.cdp.send('Log.enable').catch(() => {});
  }

  _onEvent(method, p) {
    const push = (e) => { this.console.push({ ts: new Date().toISOString(), ...e }); if (this.console.length > CONSOLE_MAX) this.console.shift(); };
    if (method === 'Runtime.consoleAPICalled') {
      const text = (p.args || []).map((a) => (a.value !== undefined ? (typeof a.value === 'string' ? a.value : JSON.stringify(a.value)) : a.unserializableValue ?? a.description ?? a.type)).join(' ');
      const frame = p.stackTrace && p.stackTrace.callFrames && p.stackTrace.callFrames[0];
      push({ level: p.type, text, url: frame ? `${frame.url}:${frame.lineNumber + 1}` : undefined });
    } else if (method === 'Runtime.exceptionThrown') {
      const d = p.exceptionDetails || {};
      push({ level: 'error', text: (d.exception && d.exception.description) || d.text, url: d.url });
    } else if (method === 'Log.entryAdded') {
      const e = p.entry || {};
      push({ level: e.level, text: e.text, url: e.url, source: e.source });
    } else if (method === 'Page.frameNavigated' && p.frame && !p.frame.parentId) {
      this.lastUrl = p.frame.url;
    }
  }

  async evaluate(expression, { timeoutMs = 30000 } = {}) {
    const r = await this.cdp.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, { timeoutMs });
    if (r.exceptionDetails) {
      const d = r.exceptionDetails;
      throw new Error((d.exception && d.exception.description) || d.text || 'evaluation failed');
    }
    const v = r.result || {};
    return v.value !== undefined ? v.value : v.unserializableValue ?? (v.type === 'undefined' ? null : v.description ?? null);
  }

  async location() {
    try { return await this.evaluate('({ url: location.href, title: document.title })', { timeoutMs: 5000 }); }
    catch { return { url: this.lastUrl, title: '' }; }
  }

  async waitForLoad(timeoutMs = 15000) {
    const end = Date.now() + timeoutMs;
    while (Date.now() < end) {
      try { if ((await this.evaluate('document.readyState', { timeoutMs: 2000 })) === 'complete') return true; } catch { /* navigating */ }
      await sleep(150);
    }
    return false;
  }

  async navigate(url) {
    const r = await this.cdp.send('Page.navigate', { url });
    if (r.errorText) throw new Error(`navigate failed: ${r.errorText}`);
    await sleep(100);
    const loaded = await this.waitForLoad();
    return { ...(await this.location()), loaded };
  }

  async point(selector) {
    const p = await this.evaluate(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)});
      if (!el) return null;
      el.scrollIntoView({ block: 'center', inline: 'center' });
      const r = el.getBoundingClientRect();
      return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height };
    })()`);
    if (!p) throw new Error(`No element matches: ${selector}`);
    return p;
  }

  async click(selector) {
    const p = await this.point(selector);
    if (!p.w || !p.h) {
      await this.evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
      return { clicked: true, method: 'script', reason: 'element has no size' };
    }
    const { x, y } = p;
    await this.cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'none' });
    await this.cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
    await this.cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 });
    return { clicked: true, method: 'input', x, y };
  }

  async type(selector, text, { clear = false } = {}) {
    const ok = await this.evaluate(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)});
      if (!el) return false;
      el.scrollIntoView({ block: 'center' });
      el.focus();
      if (${clear ? 'true' : 'false'}) {
        if (typeof el.select === 'function') el.select(); else document.execCommand('selectAll');
      } else if (typeof el.setSelectionRange === 'function' && typeof el.value === 'string') {
        try { el.setSelectionRange(el.value.length, el.value.length); } catch {}
      }
      return true;
    })()`);
    if (!ok) throw new Error(`No element matches: ${selector}`);
    await this.cdp.send('Input.insertText', { text: String(text ?? '') });
    const value = await this.evaluate(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); return el ? (el.value ?? el.textContent) : null; })()`);
    return { typed: true, value };
  }

  async screenshot({ fullPage = false } = {}) {
    const r = await this.cdp.send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: !!fullPage });
    return r.data;
  }

  snapshot() {
    return this.evaluate(`(() => {
      const visible = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
      const sel = (el) => el.id ? '#' + CSS.escape(el.id)
        : el.getAttribute('name') ? el.tagName.toLowerCase() + '[name="' + el.getAttribute('name') + '"]'
        : el.getAttribute('aria-label') ? el.tagName.toLowerCase() + '[aria-label="' + el.getAttribute('aria-label') + '"]'
        : el.tagName.toLowerCase();
      const items = [...document.querySelectorAll('a[href],button,input,textarea,select,[role=button],[role=link],[contenteditable=true],[tabindex]:not([tabindex="-1"])')]
        .filter(visible).slice(0, 300).map((el) => ({
          tag: el.tagName.toLowerCase(), role: el.getAttribute('role') || undefined,
          name: (el.getAttribute('aria-label') || el.innerText || el.getAttribute('placeholder') || el.value || el.getAttribute('title') || '').trim().slice(0, 120),
          selector: sel(el), href: el.getAttribute('href') || undefined, disabled: el.disabled || undefined,
        }));
      return { url: location.href, title: document.title, text: (document.body ? document.body.innerText : '').slice(0, 20000), interactive: items };
    })()`);
  }
}

// ---------------------------------------------------------------------------------------------
// HTTP API. backend = { status(): object, tab(): BrowserTab|null, ensureTab(url): Promise<BrowserTab>, close(): Promise }
function readJson(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', (c) => { size += c.length; if (size > 1 << 20) { reject(new Error('body too large')); req.destroy(); } else chunks.push(c); });
    req.on('end', () => {
      if (!chunks.length) return resolve({});
      try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))); } catch { reject(new Error('body is not JSON')); }
    });
    req.on('error', reject);
  });
}

class ApiError extends Error { constructor(status, msg) { super(msg); this.status = status; } }

function createApi(backend) {
  const need = () => {
    const t = backend.tab();
    if (!t || !t.connected) throw new ApiError(409, 'No browser tab yet. POST /navigate {url} opens one.');
    return t;
  };
  const routes = {
    'GET /status': async () => backend.status(),
    'GET /tabs': async () => {
      const t = backend.tab();
      if (!t || !t.connected) return [];
      return [{ tabId: 'main', active: true, connected: true, ...(await t.location()) }];
    },
    'GET /url': async () => need().location(),
    'GET /snapshot': async () => need().snapshot(),
    'GET /console': async (_b, q) => {
      const t = backend.tab();
      const all = t ? t.console : [];
      const limit = Math.min(CONSOLE_MAX, Math.max(1, Number(q.get('limit')) || 100));
      return all.slice(-limit);
    },
    'GET /screenshot': async (_b, q) => need().screenshot({ fullPage: q.get('fullPage') === 'true' }),
    'POST /navigate': async (b) => {
      if (!b.url) throw new ApiError(400, 'Missing url');
      const t = backend.tab();
      if (t && t.connected) return t.navigate(String(b.url));
      const fresh = await backend.ensureTab(String(b.url));
      await fresh.waitForLoad();
      const at = await fresh.location();
      // The launch normally opens the url itself; if the tab came up elsewhere, go there now.
      const norm = (u) => String(u || '').replace(/\/$/, '');
      return norm(at.url) === norm(b.url) ? { ...at, loaded: true } : fresh.navigate(String(b.url));
    },
    'POST /eval': async (b) => {
      if (!b.expression) throw new ApiError(400, 'Missing expression');
      return need().evaluate(String(b.expression));
    },
    'POST /click': async (b) => {
      if (!b.selector) throw new ApiError(400, 'Missing selector');
      return need().click(String(b.selector));
    },
    'POST /type': async (b) => {
      if (!b.selector) throw new ApiError(400, 'Missing selector');
      return need().type(String(b.selector), b.text ?? '', { clear: !!b.clear });
    },
    'POST /close': async () => { await backend.close(); return { closed: true }; },
  };

  return http.createServer(async (req, res) => {
    const send = (status, body) => {
      const s = JSON.stringify(body);
      res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': Buffer.byteLength(s) });
      res.end(s);
    };
    // A browser page cannot reach a named pipe, but refuse anything that looks like one anyway.
    if (req.headers.origin) return send(403, { ok: false, error: 'Cross-origin requests are refused' });
    const u = new URL(req.url, 'http://vscode-internal-browser-control');
    const route = routes[`${req.method} ${u.pathname}`];
    if (!route) return send(404, { ok: false, error: `No route ${req.method} ${u.pathname}`, routes: Object.keys(routes) });
    try {
      const body = req.method === 'POST' ? await readJson(req) : {};
      send(200, { ok: true, data: await route(body, u.searchParams) });
    } catch (e) {
      send(e.status || 500, { ok: false, error: String((e && e.message) || e) });
    }
  });
}

// Listen on the pipe/socket, owner-only. On Windows a pipe's default DACL gives write access only to
// the creating user (plus SYSTEM and Administrators), and readableAll/writableAll stay off.
async function listen(server, socketPath) {
  if (process.platform !== 'win32') {
    fs.mkdirSync(path.dirname(socketPath), { recursive: true, mode: 0o700 });
    try { fs.chmodSync(path.dirname(socketPath), 0o700); } catch { /* not ours to change */ }
    try { fs.unlinkSync(socketPath); } catch { /* none left over */ }
  }
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen({ path: socketPath, readableAll: false, writableAll: false }, () => { server.off('error', reject); resolve(); });
  });
  if (process.platform !== 'win32') {
    fs.chmodSync(socketPath, 0o600);
    if (fs.statSync(socketPath).mode & 0o077) { server.close(); throw new Error('socket is group/world accessible'); }
  }
  return socketPath;
}

function registerInstance(hash, info) {
  fs.mkdirSync(INSTANCES_DIR, { recursive: true });
  const file = path.join(INSTANCES_DIR, `${hash}.json`);
  fs.writeFileSync(file, JSON.stringify(info, null, 2));
  return file;
}

// Drop instance files whose VS Code process is gone.
function cleanStaleInstances() {
  let files = [];
  try { files = fs.readdirSync(INSTANCES_DIR).filter((f) => f.endsWith('.json')); } catch { return; }
  for (const f of files) {
    const file = path.join(INSTANCES_DIR, f);
    try {
      const i = JSON.parse(fs.readFileSync(file, 'utf8'));
      try { process.kill(i.pid, 0); } catch (e) {
        if (e.code === 'ESRCH') {
          fs.unlinkSync(file);
          if (process.platform !== 'win32' && i.socketPath) { try { fs.unlinkSync(i.socketPath); } catch { /* gone */ } }
        }
      }
    } catch { try { fs.unlinkSync(file); } catch { /* gone */ } }
  }
}

module.exports = {
  HOME_DIR, INSTANCES_DIR, SOCKETS_DIR,
  hashOf, pipePath, withTimeout, sleep,
  openWebSocket, Cdp, BrowserTab, createApi, listen, registerInstance, cleanStaleInstances,
};
