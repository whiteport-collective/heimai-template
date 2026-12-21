#!/usr/bin/env node
// VS Code's integrated browser from the terminal, through the extension VS Code Internal Browser Control
// (./extension). Its HTTP API is called over its named pipe (Windows) or unix socket: no MCP server
// anywhere and no open port. Falls back to the third-party bridge thimo.integrated-browser-mcp's registry.
// Only Node's standard library. See tool.md.
//
//   node vscode-browser.mjs status | tabs | url | snapshot | console
//   node vscode-browser.mjs navigate http://127.0.0.1:5173/
//   node vscode-browser.mjs screenshot [file.png] [--full]
//   node vscode-browser.mjs click "button[aria-label='Next']"
//   node vscode-browser.mjs type "textarea" "text" [--clear]
//   node vscode-browser.mjs eval "document.title"
//   node vscode-browser.mjs call POST /close
//
// The window: BROWSER_BRIDGE_SOCKET (or BROWSER_BRIDGE_PORT) pins one; else --workspace <path>; else the
// window this process runs under (an agent in VS Code is a child of that window's extension host); else
// the deepest registered workspace containing the current folder; else the newest.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const HELP = `Usage: node vscode-browser.mjs <command> [args] [--workspace <path>]

Commands:
  status                        is the bridge there, is a tab connected
  tabs | url | snapshot | console
  navigate <url>                opens the bridge's own tab on first use
  screenshot [file.png] [--full]  writes a PNG and prints its path (default: the temp folder)
  click <css selector>          real mouse input
  type <css selector> <text> [--clear]
  eval <js expression>          promises are awaited
  call <GET|POST> <route> [json]  any route of the bridge's API

Environment: BROWSER_BRIDGE_SOCKET or BROWSER_BRIDGE_PORT pins a window. Exit codes: 0 ok, 1 failed, 2 usage.`;

const args = process.argv.slice(2);
const take = (name, hasValue) => {
  const i = args.indexOf(name);
  if (i < 0) return hasValue ? null : false;
  return hasValue ? args.splice(i, 2)[1] : (args.splice(i, 1), true);
};
const wsFlag = take('--workspace', true);
const full = take('--full', false);
const clear = take('--clear', false);
const help = take('--help', false) || take('-h', false);
const workspace = path.resolve(wsFlag ?? process.cwd()).toLowerCase();

// Process ids from this process up to the root.
function ancestors() {
  const parent = new Map();
  try {
    if (process.platform === 'win32') {
      const out = execFileSync('powershell.exe', ['-NoProfile', '-Command',
        'Get-CimInstance Win32_Process | ForEach-Object { "$($_.ProcessId) $($_.ParentProcessId)" }'], { encoding: 'utf8' });
      for (const line of out.split(/\r?\n/)) { const [p, pp] = line.trim().split(/\s+/).map(Number); if (p) parent.set(p, pp); }
    } else {
      const out = execFileSync('ps', ['-A', '-o', 'pid=,ppid='], { encoding: 'utf8' });
      for (const line of out.split('\n')) { const [p, pp] = line.trim().split(/\s+/).map(Number); if (p) parent.set(p, pp); }
    }
  } catch { return []; }
  const chain = [];
  for (let p = process.pid; p && !chain.includes(p) && chain.length < 64; p = parent.get(p)) chain.push(p);
  return chain;
}

function endpoint() {
  if (process.env.BROWSER_BRIDGE_SOCKET) return process.env.BROWSER_BRIDGE_SOCKET;
  if (process.env.BROWSER_BRIDGE_PORT) return `127.0.0.1:${process.env.BROWSER_BRIDGE_PORT}`;
  // The extension first; the old third-party bridge only when no window runs it.
  const alive = (i) => { try { process.kill(i.pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
  const read = (dir) => (fs.existsSync(dir)
    ? fs.readdirSync(dir).filter((f) => f.endsWith('.json'))
        .map((f) => { try { return JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')); } catch { return null; } })
        .filter((i) => i && (i.socketPath || i.endpoint || i.port) && (!i.pid || alive(i)))
    : []);
  let all = read(path.join(os.homedir(), '.vscode-internal-browser-control', 'instances'));
  if (!all.length) all = read(path.join(os.homedir(), '.integrated-browser-mcp', 'instances'));
  if (!all.length) throw new Error('No VS Code window has the bridge running. Install the VS Code Internal Browser Control extension (see tool.md), or open VS Code.');
  const norm = (p) => path.resolve(p).toLowerCase();
  const byFolder = () => all.filter((i) => i.workspace && workspace.startsWith(norm(i.workspace))).sort((a, b) => b.workspace.length - a.workspace.length)[0];
  const byProcess = () => { const chain = ancestors(); return all.find((i) => i.pid && chain.includes(i.pid)); };
  const pick = (wsFlag ? byFolder() : byProcess() ?? byFolder())
    ?? all.sort((a, b) => String(b.startedAt).localeCompare(String(a.startedAt)))[0];
  return pick.socketPath ?? pick.endpoint ?? `127.0.0.1:${pick.port}`;
}

function call(method, route, body) {
  const ep = endpoint();
  const tcp = /^[\d.]+:\d+$/.test(ep) ? ep.split(':') : null;
  const data = body === undefined ? undefined : JSON.stringify(body);
  return new Promise((resolve, reject) => {
    const req = http.request(
      {
        ...(tcp ? { host: tcp[0], port: Number(tcp[1]) } : { socketPath: ep }),
        method, path: route,
        headers: { 'Content-Type': 'application/json', ...(data && { 'Content-Length': Buffer.byteLength(data) }) },
      },
      (res) => {
        const chunks = [];
        res.on('data', (c) => chunks.push(c));
        res.on('end', () => resolve({ status: res.statusCode, type: res.headers['content-type'] || '', body: Buffer.concat(chunks) }));
      }
    );
    req.on('error', reject);
    if (data) req.write(data);
    req.end();
  });
}

const show = (r) => {
  const text = r.body.toString('utf8');
  try { console.log(JSON.stringify(JSON.parse(text), null, 2)); } catch { console.log(text); }
  if (r.status >= 400) process.exitCode = 1;
};

const [cmd, a1, a2] = args;
const run = {
  status: () => call('GET', '/status'),
  tabs: () => call('GET', '/tabs'),
  url: () => call('GET', '/url'),
  snapshot: () => call('GET', '/snapshot'),
  console: () => call('GET', '/console'),
  navigate: () => call('POST', '/navigate', { url: a1 }),
  click: () => call('POST', '/click', { selector: a1 }),
  type: () => call('POST', '/type', { selector: a1, text: a2 ?? '', ...(clear && { clear: true }) }),
  eval: () => call('POST', '/eval', { expression: a1 }),
  // Git Bash rewrites "/close" to "C:/Program Files/Git/close"; take the route back, and allow it without the slash.
  call: () => call(a1, '/' + String(a2).replace(/^[A-Za-z]:[\\/].*?[\\/]Git(?=[\\/])/i, '').replace(/\\/g, '/').replace(/^\/+/, ''),
    args[3] ? JSON.parse(args[3]) : undefined),
};

if (help || !cmd) { console.log(HELP); process.exit(cmd || help ? 0 : 2); }
const needs = { navigate: 1, click: 1, type: 1, eval: 1, call: 2 };
if (needs[cmd] && args.length - 1 < needs[cmd]) { console.error(`${cmd}: missing argument.\n\n${HELP}`); process.exit(2); }

try {
  if (cmd === 'screenshot') {
    const r = await call('GET', '/screenshot' + (full ? '?fullPage=true' : ''));
    const out = path.resolve(a1 || path.join(os.tmpdir(), `vscode-browser-${Date.now()}.png`));
    let bytes = r.body;
    // The bridge answers with a PNG, or JSON carrying it as base64.
    if (/json/.test(r.type)) {
      const j = JSON.parse(r.body.toString('utf8'));
      const b64 = typeof j.data === 'string' ? j.data : (j.data?.data ?? j.data?.base64 ?? j.screenshot ?? j.image ?? j.base64);
      if (!b64) { show(r); process.exit(1); }
      bytes = Buffer.from(String(b64).replace(/^data:image\/\w+;base64,/, ''), 'base64');
    }
    fs.writeFileSync(out, bytes);
    console.log(out);
  } else if (run[cmd]) show(await run[cmd]());
  else { console.error(`Unknown command: ${cmd}.\n\n${HELP}`); process.exit(2); }
} catch (e) {
  console.error(String(e.message || e));
  process.exit(1);
}
