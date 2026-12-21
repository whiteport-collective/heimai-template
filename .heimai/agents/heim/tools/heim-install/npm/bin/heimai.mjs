#!/usr/bin/env node
// npx heimai: Heim's installer, started by the person's own sentence to Claude, "Run npx heimai" (warm-welcome PRD, Epic 1).
// Node is the only thing before it. This part does what must happen before Python exists: the welcome, Homebrew on a
// Mac (in a Terminal window of its own, where the person types the computer's password) and Python. Then it hands
// every call to the bundled install.py, which prints the same screen lines (schema heim-install/1). No dependencies.
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SCHEMA = 'heim-install/1';
const PKG = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const RUN = process.env.HEIM_RUN || 'npx heimai';
const PAGES = (process.env.HEIM_FIRSTRUN || 'https://firstrun.heimai.org').replace(/\/$/, '') + '/';
const SYSTEM = process.platform === 'win32' ? 'windows' : process.platform === 'darwin' ? 'mac' : 'linux';
const BREW_DIRS = ['/opt/homebrew/bin', '/usr/local/bin'];
const HOMEBREW = '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"';

// The package carries install.py, screens.json, machine.py and locales/ (build.mjs copies them in); a checkout has them beside
function bundled(name) {
  for (const dir of [PKG, path.dirname(PKG)]) if (fs.existsSync(path.join(dir, name))) return path.join(dir, name);
  return null;
}

function localesDir() {
  if (fs.existsSync(path.join(PKG, 'locales'))) return path.join(PKG, 'locales');
  for (let d = PKG; d !== path.dirname(d); d = path.dirname(d)) {
    const p = path.join(d, 'warm-welcome', 'firstrun', 'locales');
    if (fs.existsSync(p)) return p;
  }
  return null;
}

function language() {
  for (const v of ['HEIM_LANG', 'LC_ALL', 'LC_MESSAGES', 'LANG']) {
    const code = (process.env[v] || '').slice(0, 2).toLowerCase();
    if (/^[a-z]{2}$/.test(code)) return code;
  }
  return (Intl.DateTimeFormat().resolvedOptions().locale || 'en').slice(0, 2).toLowerCase();
}

function words() {
  const dir = localesDir();
  if (!dir) return {};
  const f = path.join(dir, `${language()}.json`);
  return JSON.parse(fs.readFileSync(fs.existsSync(f) ? f : path.join(dir, 'en.json'), 'utf8'));
}

function shared() {
  return JSON.parse(fs.readFileSync(bundled('screens.json'), 'utf8'));
}

// -- the computer -------------------------------------------------------------------------

function which(name) {
  const exts = SYSTEM === 'windows' ? ['.exe', '.cmd', ''] : [''];
  for (const dir of (process.env.PATH || '').split(path.delimiter)) {
    for (const ext of exts) {
      const p = path.join(dir, name + ext);
      try { if (fs.statSync(p).isFile()) return p; } catch {}
    }
  }
  return null;
}

function pythonOk(cmd) {
  try {
    const r = spawnSync(cmd[0], [...cmd.slice(1), '-c', 'import sys; print(sys.version_info >= (3, 10))'],
      { encoding: 'utf8', timeout: 20000, stdio: ['ignore', 'pipe', 'ignore'] });
    return r.status === 0 && r.stdout.trim() === 'True';
  } catch { return false; }
}

// Python 3.10 or newer. On a Mac never /usr/bin/python3: on a clean Mac it is a stub that asks to install the
// Command Line Developer Tools (finding 1 of the Mac's first run), and with them it is 3.9.
function findPython() {
  if (process.env.HEIM_PYTHON === 'none') return null;  // the tests: a computer without Python
  if (process.env.HEIM_PYTHON) return [process.env.HEIM_PYTHON];
  const local = process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local');
  const candidates = SYSTEM === 'windows'
    ? [['py', '-3'], [path.join(local, 'Programs', 'Python', 'Launcher', 'py.exe'), '-3'],
       ...['313', '312', '311', '310'].map(v => [path.join(local, 'Programs', 'Python', `Python${v}`, 'python.exe')]),
       ['python'], ['python3']]
    : SYSTEM === 'mac'
      ? [...BREW_DIRS.map(d => [path.join(d, 'python3')]), ['python3']]
      : [['python3'], ['python']];
  for (const c of candidates) {
    const exe = path.isAbsolute(c[0]) ? (fs.existsSync(c[0]) ? c[0] : null) : which(c[0]);
    if (!exe || exe === '/usr/bin/python3' || /WindowsApps/i.test(exe)) continue;  // Apple's stub, the Store's alias
    if (pythonOk([exe, ...c.slice(1)])) return [exe, ...c.slice(1)];
  }
  return null;
}

function findBrew() {
  if (SYSTEM !== 'mac') return null;
  if (process.env.HEIM_BREW === 'none') return null;  // the tests: a Mac without Homebrew
  return BREW_DIRS.map(d => path.join(d, 'brew')).find(p => fs.existsSync(p)) || which('brew');
}

function devRoot(opts) {
  if (opts.devRoot) return opts.devRoot;
  if (process.env.HEIM_DEV_ROOT) return process.env.HEIM_DEV_ROOT;
  try {
    const m = fs.readFileSync(path.join(os.homedir(), '.heimai', 'me.md'), 'utf8').match(/^dev_root:\s*(\S.*?)\s*$/m);
    if (m) return m[1].replace(/^~(?=$|[\\/])/, os.homedir());
  } catch {}
  return SYSTEM === 'windows' ? 'C:/heim' : path.join(os.homedir(), 'heim');
}

// The same memory file install.py keeps, so the welcome's yes is remembered across the hand-over
function memoryFile(opts) { return path.join(devRoot(opts), '.heim-install', 'state.json'); }
function memory(opts) { try { return JSON.parse(fs.readFileSync(memoryFile(opts), 'utf8')); } catch { return {}; } }
function remember(opts, kv) {
  const f = memoryFile(opts);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify({ ...memory(opts), ...kv }, null, 2) + '\n');
}

function childEnv() {
  const env = { ...process.env, HEIM_LANG: language(), HOMEBREW_NO_AUTO_UPDATE: '1' };
  if (SYSTEM === 'mac') env.PATH = [...BREW_DIRS, env.PATH || ''].join(path.delimiter);
  return env;
}

// -- the screen lines ---------------------------------------------------------------------

class InstallError extends Error {
  constructor(error, fix) { super(error); this.error = error; this.fix = fix; }
}

function command(opts, args) { return `${RUN}${opts.dry ? ' --dry' : ''} ${args} --json`; }

function screen(state, fields) {
  const s = { schema: SCHEMA, step: fields.step || state.replace(/-you$/, ''), state, page: `${PAGES}#${state}` };
  for (const k of ['say', 'you', 'ask', 'run', 'choices']) if (fields[k]) s[k] = fields[k];
  return s;
}

function emit(opts, s) {
  if (opts.json) { console.log(JSON.stringify(s)); return; }
  console.log(`[${s.state}] ${s.page || ''}\n  say: ${s.say || ''}`);
  for (const k of ['you', 'ask', 'run', 'error', 'fix']) if (s[k]) console.log(`  ${k}: ${s[k]}`);
  for (const ch of s.choices || []) console.log(`  choice: ${ch.answer} -> ${ch.run}`);
}

function welcomeScreen(opts) {
  const t = words(), w = t.welcome || {}, a = t.agent || {};
  return screen('welcome', {
    say: [w.why, a.about, a.plan].filter(Boolean).join(' '), ask: a.ask || 'Shall I get started?',
    choices: [{ answer: 'yes', run: command(opts, 'do welcome --yes') }, { answer: 'no', run: command(opts, 'do welcome --no') }],
  });
}

// The first step not done before Python; null once Python is there and the rest is install.py's
function preludeScreen(opts) {
  const p = shared();
  if (!memory(opts).started) return welcomeScreen(opts);
  if (SYSTEM === 'mac' && !findBrew()) {
    return screen('homebrew-you', { step: 'homebrew', ...p['homebrew-you'], run: command(opts, 'do homebrew') });
  }
  if (!findPython()) return screen('python', { ...p.python, run: command(opts, 'do python') });
  return null;
}

function next(opts) {
  const s = preludeScreen(opts);
  if (s) { emit(opts, s); return 0; }
  return delegate(['next', ...(opts.json ? ['--json'] : [])], opts);
}

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

async function waitFor(test, minutes, what) {
  const end = Date.now() + minutes * 60000;
  while (Date.now() < end) {
    if (test()) return;
    await sleep(3000);
  }
  throw new InstallError(`${what} did not finish in ${minutes} minutes`, 'Ask the person where they are, then run next again.');
}

// Homebrew's installer asks for the computer's password, which only the person types: a Terminal window of its own
async function doHomebrew(opts) {
  if (SYSTEM !== 'mac') throw new InstallError('Homebrew is for a Mac', `Run ${command(opts, 'next')}.`);
  if (!findBrew()) {
    emit(opts, screen('homebrew-you', { step: 'homebrew', ...shared()['homebrew-you'] }));
    if (opts.dry) return;
    const apple = `tell application "Terminal" to do script "${HOMEBREW.replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`;
    spawn('osascript', ['-e', apple, '-e', 'tell application "Terminal" to activate'], { stdio: 'ignore', detached: true }).unref();
    await waitFor(() => findBrew(), 30, "Homebrew's installer");
  }
  // The PATH line Homebrew prints and nobody added (finding 4); ~/.zshenv too, since Claude Code's shell reads no login file
  const brew = findBrew();
  const line = `[ -x ${brew} ] && eval "$(${brew} shellenv)"`;
  for (const name of ['.zprofile', '.zshenv']) {
    const f = path.join(os.homedir(), name);
    let text = '';
    try { text = fs.readFileSync(f, 'utf8'); } catch {}
    if (!opts.dry && !text.includes('brew shellenv')) {
      fs.appendFileSync(f, `${text && !text.endsWith('\n') ? '\n' : ''}# Homebrew, for every shell (npx heimai)\n${line}\n`);
    }
  }
}

function doPython(opts) {
  if (findPython()) return;
  let cmd;
  if (SYSTEM === 'mac') {
    const brew = findBrew();
    if (!brew) throw new InstallError('Homebrew is missing', `Run ${command(opts, 'next')}, which installs it first.`);
    cmd = [brew, 'install', 'python'];
  } else if (SYSTEM === 'windows') {
    const winget = which('winget');
    if (!winget) throw new InstallError('winget is missing', 'Install App Installer from the Microsoft Store (it carries winget), then run next again.');
    cmd = [winget, 'install', '--id', 'Python.Python.3.12', '-e', '--scope', 'user', '--accept-source-agreements', '--accept-package-agreements'];
  } else {
    throw new InstallError('Python 3.10 or newer is missing',
      'Ask the person to install it with the system\'s package manager (sudo apt install python3 python3-pip), then run next again.');
  }
  if (opts.dry) { console.log(JSON.stringify({ schema: SCHEMA, dry: true, would_run: [cmd.join(' ')] })); return; }
  const r = spawnSync(cmd[0], cmd.slice(1), { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], env: childEnv() });
  if (r.status !== 0 || !findPython()) {
    const tail = `${r.stderr || ''}${r.stdout || ''}`.trim().split('\n').slice(-3).join(' / ');
    throw new InstallError(`Python's install failed: ${tail}`, 'Read the message; fix its cause (a network, a click not taken), then run next again.');
  }
}

function delegate(args, opts) {
  const py = findPython();
  const script = bundled('install.py');
  const r = spawnSync(py[0], [...py.slice(1), script, ...opts.globals, ...args], { stdio: 'inherit', env: childEnv() });
  return r.status ?? 1;
}

// -- the command line ---------------------------------------------------------------------

function parse(argv) {
  const opts = { globals: [], rest: [], json: argv.includes('--json'), dry: argv.includes('--dry'), sim: false, devRoot: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (['--sim', '--dev-root', '--pages', '--wait'].includes(a)) {
      opts.globals.push(a, argv[i + 1]);
      if (a === '--sim') opts.sim = true;
      if (a === '--dev-root') opts.devRoot = argv[i + 1];
      i++;
    } else if (['--dry', '--auto-person'].includes(a)) opts.globals.push(a);
    else opts.rest.push(a);
  }
  return opts;
}

async function main(argv) {
  const opts = parse(argv);
  const [cmd = 'start', step] = opts.rest.filter(a => !a.startsWith('--'));
  // A simulation is install.py's own (it walks the Node part's screens too), as is everything once Python is there
  if (opts.sim || ((SYSTEM !== 'mac' || findBrew()) && findPython() && memory(opts).started)) {
    if (!findPython()) throw new InstallError('The simulation needs Python 3.10 or newer', 'Install Python, then run it again.');
    return delegate(opts.rest, opts);
  }
  if (cmd === 'start') {
    const rules = shared().rules;
    console.log(opts.json ? JSON.stringify({ schema: SCHEMA, state: 'start', rules })
      : '[start] The loop, for every line this script prints:\n' + rules.map(r => `  - ${r}`).join('\n'));
    return next(opts);
  }
  if (cmd === 'next') return next(opts);
  if (cmd === 'status') {
    const steps = [['welcome', !!memory(opts).started], ['homebrew', SYSTEM !== 'mac' || !!findBrew()], ['python', !!findPython()]];
    console.log(opts.json ? JSON.stringify({ schema: SCHEMA, steps: steps.map(([s, d]) => ({ step: s, done: d })) })
      : steps.map(([s, d]) => `  ${d ? '✓' : '○'} ${s}`).join('\n'));
    return 0;
  }
  if (cmd === 'do' && step === 'welcome') {
    if (argv.includes('--no')) {
      emit(opts, screen('welcome', { say: 'Fine. When you want your Heim, say: Run npx heimai. Nothing was installed.' }));
      return 0;
    }
    remember(opts, { started: true });
    return next(opts);
  }
  if (cmd === 'do' && step === 'homebrew') { await doHomebrew(opts); return next(opts); }
  if (cmd === 'do' && step === 'python') { doPython(opts); return next(opts); }
  throw new InstallError(`${cmd}${step ? ' ' + step : ''} needs what is not installed yet`,
    `Run ${command(opts, 'next')}: it installs what comes first.`);
}

main(process.argv.slice(2)).then(code => { process.exitCode = code; }, e => {
  if (!(e instanceof InstallError)) throw e;
  const s = { schema: SCHEMA, state: 'error', error: e.error, fix: e.fix };
  console.log(process.argv.includes('--json') ? JSON.stringify(s) : `[error] ${e.error}\n  fix: ${e.fix}`);
  process.exitCode = 1;
});
