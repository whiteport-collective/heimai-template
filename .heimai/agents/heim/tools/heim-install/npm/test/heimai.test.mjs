// The Node part of npx heimai: before Python it prints the same screen lines as install.py, and after, hands over.
//   node --test test/        (from npm/)
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const NPM = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const BIN = path.join(NPM, 'bin', 'heimai.mjs');
const TOOL = path.dirname(NPM);
const RULES = JSON.parse(fs.readFileSync(path.join(TOOL, 'screens.json'), 'utf8')).rules;

function heimai(args, env = {}) {
  const root = env.HEIM_DEV_ROOT || fs.mkdtempSync(path.join(os.tmpdir(), 'heimai-'));
  const r = spawnSync(process.execPath, [BIN, ...args], {
    encoding: 'utf8', env: { ...process.env, HEIM_RUN: '', HEIM_DEV_ROOT: root, HEIM_LANG: 'en', ...env },
  });
  return { root, code: r.status, lines: r.stdout.trim().split('\n').filter(Boolean).map(l => JSON.parse(l)), err: r.stderr };
}

test('npx heimai alone prints the loop rules and the welcome, before Python exists', () => {
  const { code, lines } = heimai(['--json'], { HEIM_PYTHON: 'none' });
  assert.equal(code, 0);
  assert.deepEqual(lines[0].rules, RULES);
  assert.equal(lines[1].state, 'welcome');
  assert.match(lines[1].say, /never have to explain yourself again/);
  assert.deepEqual(lines[1].choices.map(c => c.run), ['npx heimai do welcome --yes --json', 'npx heimai do welcome --no --json']);
});

test('the welcome is in the person\'s language', () => {
  const sv = heimai(['--json'], { HEIM_PYTHON: 'none', HEIM_LANG: 'sv' }).lines[1];
  const en = heimai(['--json'], { HEIM_PYTHON: 'none' }).lines[1];
  assert.notEqual(sv.say, en.say);
  assert.notEqual(sv.ask, en.ask);
});

test('after the yes, Python comes next, and the yes is remembered where install.py reads it', () => {
  const { root, lines } = heimai(['do', 'welcome', '--yes', '--json'], { HEIM_PYTHON: 'none', HEIM_BREW: '/opt/homebrew/bin/brew' });
  const state = process.platform === 'darwin' ? 'homebrew-you' : 'python';
  assert.equal(lines.at(-1).state, state);
  assert.match(lines.at(-1).run, /^npx heimai do (homebrew|python) --json$/);
  assert.equal(JSON.parse(fs.readFileSync(path.join(root, '.heim-install', 'state.json'), 'utf8')).started, true);
});

test('a no installs nothing and runs nothing', () => {
  const { lines } = heimai(['do', 'welcome', '--no', '--json'], { HEIM_PYTHON: 'none' });
  assert.equal(lines.length, 1);
  assert.equal(lines[0].run, undefined);
});

test('what needs Python before it is there says to run next', () => {
  const { code, lines } = heimai(['do', 'github', '--json'], { HEIM_PYTHON: 'none' });
  assert.equal(code, 1);
  assert.equal(lines[0].state, 'error');
  assert.match(lines[0].fix, /npx heimai next --json/);
});

test('with Python, a simulation walks the whole flow through install.py', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'heimai-sim-'));
  const state = path.join(tmp, 'w.json');
  fs.copyFileSync(path.join(TOOL, 'states', 'clean-mac-no-homebrew.json'), state);
  const r = spawnSync(process.execPath, [BIN, '--sim', state, 'walk'], { encoding: 'utf8', env: { ...process.env, HEIM_RUN: '' } });
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /^welcome -> homebrew-you -> python -> purpose -> permissions/);
  assert.match(r.stdout, /move-in-you/);
});
