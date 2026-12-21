// VS Code Internal Browser Control: lets a terminal script drive VS Code's integrated browser.
// A local HTTP API on a named pipe (Windows) or unix socket, owner-only, no TCP port, no MCP.
//
// How it reaches the browser (no proposed API needed): it starts a debug session of type
// "editor-browser" (js-debug's integrated-browser launcher) with noDebug, waits for the child
// browser session js-debug spawns, asks that session for a CDP proxy with the custom DAP request
// "requestCDPProxy" ({host, port, path}), and talks CDP over that WebSocket. See tool.md.
'use strict';
const vscode = require('vscode');
const fs = require('node:fs');
const core = require('./bridge');

const LAUNCH_NAME = 'VS Code Internal Browser Control';
const BROWSER_TYPES = new Set(['editor-browser', 'pwa-editor-browser', 'chrome', 'pwa-chrome']);

let out;
let server;
let instanceFile;
let socketPath;
let tab = null;
let tabSession = null; // the child debug session the tab came from
let launching = null;
const startedAt = new Date().toISOString();

const log = (m) => out && out.appendLine(`[${new Date().toISOString()}] ${m}`);
const workspacePath = () => (vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders[0] ? vscode.workspace.workspaceFolders[0].uri.fsPath : '');

function launchedByUs(s) {
  for (let p = s.parentSession; p; p = p.parentSession) {
    if (p.name === LAUNCH_NAME || (p.configuration && p.configuration.name === LAUNCH_NAME)) return true;
  }
  return false;
}

// Start an integrated-browser debug session at url and connect CDP to it through js-debug.
async function launch(url) {
  const child = new Promise((resolve) => {
    let candidate = null;
    let grace = null;
    const done = (s) => { clearTimeout(timer); clearTimeout(grace); sub.dispose(); resolve(s); };
    const timer = setTimeout(() => done(candidate), 15000);
    const sub = vscode.debug.onDidStartDebugSession((s) => {
      if (!BROWSER_TYPES.has(s.type) || !s.parentSession) return;
      if (launchedByUs(s)) return done(s);
      // A browser child whose parent name we cannot see: take it if nothing better turns up soon.
      if (!candidate) { candidate = s; grace = setTimeout(() => done(candidate), 1500); }
    });
  });
  log(`launching editor-browser debug session at ${url}`);
  const ok = await vscode.debug.startDebugging(
    undefined,
    { type: 'editor-browser', request: 'launch', name: LAUNCH_NAME, url, internalConsoleOptions: 'neverOpen' },
    { noDebug: true, suppressDebugToolbar: true, suppressDebugView: true, suppressDebugStatusbar: true }
  );
  if (!ok) throw new Error('VS Code refused to start the editor-browser debug session (is the built-in JavaScript Debugger enabled?)');
  const s = await child;
  if (!s) throw new Error('Timed out waiting for the integrated browser session');
  log(`child session ${s.type} "${s.name}" (${s.id}); requesting CDP proxy`);
  const proxy = await core.withTimeout(Promise.resolve(s.customRequest('requestCDPProxy')), 30000, 'requestCDPProxy');
  const wsUrl = `ws://${proxy.host}:${proxy.port}${proxy.path || ''}`;
  log(`CDP proxy ${wsUrl}`);
  const t = await core.BrowserTab.connect(wsUrl, { preferUrl: url, log });
  t.onClose(() => {
    log('CDP connection closed');
    if (tab === t) { tab = null; tabSession = null; }
  });
  tab = t;
  tabSession = s;
  return t;
}

const backend = {
  tab: () => tab,
  ensureTab: (url) => {
    if (tab && tab.connected) return Promise.resolve(tab);
    if (!launching) launching = launch(url).finally(() => { launching = null; });
    return launching;
  },
  close: async () => {
    const s = tabSession;
    if (tab) tab.close();
    tab = null;
    tabSession = null;
    if (s) {
      let root = s;
      while (root.parentSession) root = root.parentSession;
      await vscode.debug.stopDebugging(root);
    }
  },
  status: () => ({
    bridge: 'vscode-internal-browser-control',
    version: require('./package.json').version,
    mode: 'debug-session (editor-browser + js-debug requestCDPProxy)',
    workspace: workspacePath(),
    pid: process.pid,
    socketPath,
    startedAt,
    connected: !!(tab && tab.connected),
    url: tab ? tab.lastUrl : null,
    vscode: vscode.version,
  }),
};

async function start() {
  core.cleanStaleInstances();
  const ws = workspacePath();
  server = core.createApi(backend);
  let hash = core.hashOf(ws || `no-workspace:${process.pid}`);
  try {
    socketPath = await core.listen(server, core.pipePath(hash));
  } catch (e) {
    if (e.code !== 'EADDRINUSE') throw e;
    hash = core.hashOf(`${ws}:${process.pid}`); // same folder open in another window
    server = core.createApi(backend);
    socketPath = await core.listen(server, core.pipePath(hash));
  }
  instanceFile = core.registerInstance(hash, { socketPath, workspace: ws, pid: process.pid, startedAt });
  log(`listening on ${socketPath}; registered ${instanceFile}`);
}

function stop() {
  try { if (tab) tab.close(); } catch { /* gone */ }
  tab = null;
  try { if (server) server.close(); } catch { /* gone */ }
  server = null;
  if (instanceFile) { try { fs.unlinkSync(instanceFile); } catch { /* gone */ } instanceFile = null; }
  if (process.platform !== 'win32' && socketPath) { try { fs.unlinkSync(socketPath); } catch { /* gone */ } }
}

async function activate(context) {
  out = vscode.window.createOutputChannel('VS Code Internal Browser Control');
  context.subscriptions.push(
    out,
    vscode.commands.registerCommand('vscodeInternalBrowserControl.status', () => {
      const s = backend.status();
      vscode.window.showInformationMessage(`Internal Browser Control: ${s.connected ? 'connected to ' + s.url : 'no tab'}; API on ${s.socketPath}`);
      out.show(true);
    }),
    vscode.debug.onDidTerminateDebugSession((s) => {
      if (!tabSession) return;
      for (let p = tabSession; p; p = p.parentSession) {
        if (p.id === s.id) {
          log(`debug session ${s.name} ended; dropping tab`);
          if (tab) tab.close();
          tab = null;
          tabSession = null;
          return;
        }
      }
    }),
    { dispose: stop }
  );
  try {
    await start();
  } catch (e) {
    log(`failed to start: ${e && e.stack ? e.stack : e}`);
    vscode.window.showErrorMessage(`VS Code Internal Browser Control failed to start: ${e.message || e}`);
  }
}

function deactivate() { stop(); }

module.exports = { activate, deactivate };
