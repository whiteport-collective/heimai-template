// Copies into the package what it carries beside bin/: install.py and screens.json from the tool, machine.py from the
// machine tool, and firstrun's locales, as firstrun's build copies the tool's files (warm-welcome PRD, Repository
// Structure). Run by `npm pack` (prepack); nothing is fetched and run from a web page (NFR2).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const TOOL = path.dirname(HERE);

function locales() {
  for (let d = HERE; d !== path.dirname(d); d = path.dirname(d)) {
    const p = path.join(d, 'warm-welcome', 'firstrun', 'locales');
    if (fs.existsSync(p)) return p;
  }
  throw new Error("firstrun's locales were not found above " + HERE);
}

fs.copyFileSync(path.join(TOOL, 'install.py'), path.join(HERE, 'install.py'));
fs.copyFileSync(path.join(TOOL, 'screens.json'), path.join(HERE, 'screens.json'));
fs.copyFileSync(path.join(path.dirname(TOOL), 'machine', 'machine.py'), path.join(HERE, 'machine.py'));
fs.rmSync(path.join(HERE, 'locales'), { recursive: true, force: true });
fs.mkdirSync(path.join(HERE, 'locales'));
for (const f of fs.readdirSync(locales()).filter(f => f.endsWith('.json'))) {
  fs.copyFileSync(path.join(locales(), f), path.join(HERE, 'locales', f));
}
// The package is public: no real person's name in it (HeimAI's rule: fictional examples only). The names are the
// release's private list, never written here (the privacy review of agents 0.4.0 found them published in this file):
// HEIM_PRIVATE_NAMES (a path), or the release's names.yaml where the development repo has it. A name found stops the pack.
function privateNames() {
  const list = process.env.HEIM_PRIVATE_NAMES
    || path.join(HERE, '..', '..', '..', '..', '..', '..', 'release', 'names.yaml');
  if (!fs.existsSync(list)) {
    console.warn('no private name list found: the pack is not checked for real names (HEIM_PRIVATE_NAMES)');
    return null;
  }
  const real = [...fs.readFileSync(list, 'utf8').matchAll(/real: "((?:[^"\\]|\\.)+)"/g)].map(m => m[1].replace(/\\(.)/g, '$1'))
    .filter(r => /^[\p{L}][\p{L} -]{2,}$/u.test(r));  // the names, not the passages and numbers
  real.push('Mårten', 'Marten');  // the founder's first name, public in the agents' quotes but not in the package
  return new RegExp(real.map(r => r.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|'), 'i');
}
const NAMES = privateNames();
for (const f of NAMES ? ['install.py', 'screens.json', 'machine.py', ...fs.readdirSync(path.join(HERE, 'locales')).map(f => path.join('locales', f))] : []) {
  const hit = fs.readFileSync(path.join(HERE, f), 'utf8').split('\n').findIndex(l => NAMES.test(l));
  if (hit >= 0) throw new Error(`${f}:${hit + 1} names a real person; the package is public`);
}
console.log('built: install.py, screens.json, machine.py, locales/');
