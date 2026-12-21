// Standalone test of the bridge core, without VS Code: a mock CDP endpoint (a tiny WebSocket server
// answering CDP commands), the HTTP API on a private pipe/socket, and vscode-browser.mjs-style requests.
//   node test/bridge.test.mjs
// With EDGE=<path to msedge/chrome> it also drives a real headless browser over CDP.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const core = require('../bridge.js');

// --- mock CDP over WebSocket --------------------------------------------------------------------
function frame(text) {
  const data = Buffer.from(text, 'utf8');
  const len = data.length;
  const h = len < 126 ? Buffer.from([0x81, len]) : len < 65536 ? Buffer.from([0x81, 126, len >> 8, len & 255]) : (() => { const b = Buffer.alloc(10); b[0] = 0x81; b[1] = 127; b.writeBigUInt64BE(BigInt(len), 2); return b; })();
  return Buffer.concat([h, data]);
}
function unframe(buf) {
  const out = [];
  while (buf.length >= 2) {
    let len = buf[1] & 0x7f, off = 2;
    if (len === 126) { len = buf.readUInt16BE(2); off = 4; } else if (len === 127) { len = Number(buf.readBigUInt64BE(2)); off = 10; }
    const mask = buf.subarray(off, off + 4); off += 4;
    if (buf.length < off + len) break;
    const p = Buffer.from(buf.subarray(off, off + len));
    for (let i = 0; i < len; i++) p[i] ^= mask[i & 3];
    if ((buf[0] & 0x0f) === 1) out.push(p.toString('utf8'));
    buf = buf.subarray(off + len);
  }
  return { out, rest: buf };
}
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
const BIG = 'x'.repeat(200000); // forces 64-bit frame lengths
const seen = [];
function mockCdp() {
  const srv = http.createServer();
  srv.on('upgrade', (req, sock) => {
    const accept = crypto.createHash('sha1').update(req.headers['sec-websocket-key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
    sock.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\n\r\n`);
    let buf = Buffer.alloc(0);
    let url = 'about:blank';
    sock.on('data', (d) => {
      const r = unframe(Buffer.concat([buf, d]));
      buf = r.rest;
      for (const text of r.out) {
        const m = JSON.parse(text);
        seen.push(m);
        const reply = (result) => sock.write(frame(JSON.stringify({ id: m.id, sessionId: m.sessionId, result })));
        switch (m.method) {
          case 'Target.attachToBrowserTarget': reply({ sessionId: 'B1' }); break;
          case 'Target.getTargets': reply({ targetInfos: [{ targetId: 'T0', type: 'page', url: 'about:blank' }, { targetId: 'T1', type: 'page', url: 'http://x.test/' }] }); break;
          case 'Target.attachToTarget': reply({ sessionId: 'P1' }); break;
          case 'Page.navigate': url = m.params.url; reply({ frameId: 'F' });
            sock.write(frame(JSON.stringify({ method: 'Runtime.consoleAPICalled', sessionId: 'P1', params: { type: 'log', args: [{ type: 'string', value: 'hello' }, { type: 'number', value: 42 }] } })));
            break;
          case 'Page.captureScreenshot': reply({ data: PNG.toString('base64') }); break;
          case 'Runtime.evaluate': {
            const e = m.params.expression;
            if (e === 'document.readyState') reply({ result: { type: 'string', value: 'complete' } });
            else if (e.includes('location.href') && e.includes('document.title') && !e.includes('interactive')) reply({ result: { type: 'object', value: { url, title: 'Mock' } } });
            else if (e.includes('getBoundingClientRect') && e.includes('#missing')) reply({ result: { type: 'object', value: null } });
            else if (e.includes('getBoundingClientRect')) reply({ result: { type: 'object', value: { x: 10, y: 20, w: 5, h: 5 } } });
            else if (e === 'throw') reply({ result: { type: 'object' }, exceptionDetails: { text: 'Uncaught', exception: { description: 'Error: boom' } } });
            else if (e === 'big') reply({ result: { type: 'string', value: BIG } });
            else reply({ result: { type: 'number', value: 2 } });
            break;
          }
          default: reply({});
        }
      }
    });
  });
  return new Promise((r) => srv.listen(0, '127.0.0.1', () => r(srv)));
}

// --- client like vscode-browser.mjs ---------------------------------------------------------------------
function call(socketPath, method, route, body, headers = {}) {
  const data = body === undefined ? undefined : JSON.stringify(body);
  return new Promise((resolve, reject) => {
    const req = http.request({ socketPath, method, path: route, headers: { 'Content-Type': 'application/json', ...headers } }, (res) => {
      const c = [];
      res.on('data', (d) => c.push(d));
      res.on('end', () => resolve({ status: res.statusCode, json: JSON.parse(Buffer.concat(c).toString('utf8')) }));
    });
    req.on('error', reject);
    if (data) req.write(data);
    req.end();
  });
}

async function apiOver(wsUrl, label) {
  let tab = null;
  const backend = {
    tab: () => tab,
    ensureTab: async (url) => { tab = await core.BrowserTab.connect(wsUrl, { preferUrl: url, log: () => {} }); return tab; },
    close: async () => { tab && tab.close(); tab = null; },
    status: () => ({ bridge: 'vscode-internal-browser-control', connected: !!(tab && tab.connected), test: label }),
  };
  const server = core.createApi(backend);
  const hash = core.hashOf(`test:${label}:${process.pid}:${Date.now()}`);
  const sp = process.platform === 'win32' ? core.pipePath(hash) : path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'vibc-')), 's.sock');
  await core.listen(server, sp);
  return { server, sp, backend };
}

let pass = 0;
const ok = (name) => { pass++; console.log(`ok - ${name}`); };

// 1. mock CDP
{
  const cdpSrv = await mockCdp();
  const wsUrl = `ws://127.0.0.1:${cdpSrv.address().port}/devtools/browser/mock`;
  const { server, sp } = await apiOver(wsUrl, 'mock');
  if (process.platform === 'win32') assert.match(sp, /^\\\\\.\\pipe\\vscode-internal-browser-control-[0-9a-f]{12}$/);

  let r = await call(sp, 'GET', '/status');
  assert.equal(r.status, 200); assert.equal(r.json.ok, true); assert.equal(r.json.data.connected, false); ok('GET /status before a tab');
  r = await call(sp, 'GET', '/url');
  assert.equal(r.status, 409); assert.equal(r.json.ok, false); ok('GET /url without a tab is 409');
  r = await call(sp, 'POST', '/navigate', { url: 'http://x.test/' });
  assert.equal(r.json.ok, true, JSON.stringify(r.json)); assert.equal(r.json.data.url, 'http://x.test/'); ok('POST /navigate launches and loads');
  const attach = seen.find((m) => m.method === 'Target.attachToTarget');
  assert.equal(attach.params.targetId, 'T1'); assert.equal(attach.sessionId, 'B1'); ok('attaches to the page matching the launch url via the browser session');
  assert.equal(seen.find((m) => m.method === 'Runtime.enable').sessionId, 'P1'); ok('page commands go to the flattened page session');
  r = await call(sp, 'POST', '/navigate', { url: 'http://y.test/' });
  assert.equal(r.json.data.url, 'http://y.test/'); ok('POST /navigate reuses the tab');
  r = await call(sp, 'POST', '/eval', { expression: '1+1' });
  assert.deepEqual(r.json, { ok: true, data: 2 }); ok('POST /eval');
  r = await call(sp, 'POST', '/eval', { expression: 'throw' });
  assert.equal(r.status, 500); assert.match(r.json.error, /boom/); ok('POST /eval reports exceptions');
  r = await call(sp, 'POST', '/eval', { expression: 'big' });
  assert.equal(r.json.data.length, BIG.length); ok('large CDP frames (64-bit length)');
  r = await call(sp, 'POST', '/click', { selector: 'button' });
  assert.equal(r.json.data.method, 'input');
  assert.deepEqual(seen.filter((m) => m.method === 'Input.dispatchMouseEvent').map((m) => m.params.type), ['mouseMoved', 'mousePressed', 'mouseReleased']); ok('POST /click dispatches real mouse input');
  r = await call(sp, 'POST', '/click', { selector: '#missing' });
  assert.equal(r.json.ok, false); assert.match(r.json.error, /No element/); ok('POST /click on a missing element fails');
  r = await call(sp, 'POST', '/type', { selector: 'textarea', text: 'hej' });
  assert.equal(r.json.ok, true); assert.equal(seen.find((m) => m.method === 'Input.insertText').params.text, 'hej'); ok('POST /type inserts text');
  r = await call(sp, 'GET', '/screenshot');
  assert.equal(r.json.ok, true); assert.deepEqual(Buffer.from(r.json.data, 'base64').subarray(0, 8), PNG.subarray(0, 8)); ok('GET /screenshot returns base64 PNG');
  r = await call(sp, 'GET', '/console');
  assert.equal(r.json.data.at(-1).text, 'hello 42'); ok('GET /console buffers console output');
  r = await call(sp, 'GET', '/tabs');
  assert.equal(r.json.data.length, 1); ok('GET /tabs');
  r = await call(sp, 'GET', '/nope');
  assert.equal(r.status, 404); ok('unknown route is 404');
  r = await call(sp, 'GET', '/status', undefined, { Origin: 'http://evil.test' });
  assert.equal(r.status, 403); ok('requests with an Origin are refused');
  r = await call(sp, 'POST', '/close');
  assert.equal(r.json.ok, true); ok('POST /close');
  server.close(); cdpSrv.close();
}

// 2. optional: real headless Edge/Chrome over CDP
if (process.env.EDGE) {
  const port = 9300 + Math.floor(Math.random() * 500);
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'vibc-edge-'));
  const page = 'data:text/html,' + encodeURIComponent('<title>T</title><input id=a><button id=b onclick="document.title=\'clicked\';console.log(\'pressed\')" style="width:80px;height:30px">B</button>');
  const proc = spawn(process.env.EDGE, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, '--no-first-run', 'about:blank'], { stdio: 'ignore' });
  try {
    let ver;
    for (let i = 0; i < 50 && !ver; i++) {
      await core.sleep(200);
      ver = await fetch(`http://127.0.0.1:${port}/json/version`).then((r) => r.json()).catch(() => null);
    }
    assert.ok(ver, 'browser did not start');
    const { server, sp } = await apiOver(ver.webSocketDebuggerUrl, 'edge');
    let r = await call(sp, 'POST', '/navigate', { url: page });
    assert.equal(r.json.ok, true, JSON.stringify(r.json)); assert.equal(r.json.data.title, 'T'); ok('edge: navigate');
    r = await call(sp, 'POST', '/type', { selector: '#a', text: 'hej' });
    assert.equal(r.json.data.value, 'hej'); ok('edge: type');
    r = await call(sp, 'POST', '/click', { selector: '#b' });
    r = await call(sp, 'POST', '/eval', { expression: 'document.title' });
    assert.equal(r.json.data, 'clicked'); ok('edge: click (real mouse input)');
    r = await call(sp, 'GET', '/console');
    assert.ok(r.json.data.some((e) => e.text === 'pressed')); ok('edge: console');
    r = await call(sp, 'GET', '/screenshot');
    assert.equal(Buffer.from(r.json.data, 'base64').subarray(1, 4).toString(), 'PNG'); ok('edge: screenshot');
    r = await call(sp, 'GET', '/snapshot');
    assert.ok(r.json.data.interactive.some((e) => e.selector === '#b')); ok('edge: snapshot');
    await call(sp, 'POST', '/close');
    server.close();
  } finally {
    proc.kill();
  }
}

console.log(`\n${pass} passed`);
process.exit(0);
