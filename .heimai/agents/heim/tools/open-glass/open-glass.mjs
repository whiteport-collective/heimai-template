#!/usr/bin/env node
// Opens a glass window linked to the agent's session (open-glass story 4.10, decision 54): the window's code is written in
// the session file's front matter (`glass: K7QM`) and the address printed, `?glass=K7QM` before the hash, for the agent to
// open. A session already linked keeps its code. `--code` links the session to a window the person already has open
// ("link yourself to K7QM"). The agent commits and pushes the session file; the window follows it within seconds.
//
//   node open-glass.mjs --session <session file> [--heim <id>] [--doc <path from the repo's root> | --folder <path>] [--code K7QM] [--base <url>]
import fs from "node:fs"
import os from "node:os"
import path from "node:path"

const CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
const isCode = (v) => typeof v === "string" && new RegExp(`^[${CHARS}]{4}$`).test(v.toUpperCase())

const arg = (name) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : undefined
}

const file = arg("session")
if (!file) {
  console.error("usage: open-glass.mjs --session <session file> [--heim <id>] [--doc <repo path> | --folder <repo path>] [--code K7QM] [--base <url>]")
  process.exit(2)
}
const body = fs.readFileSync(file, "utf8")
const front = body.match(/^---\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|$)/)
// Only the file named: never one found by the agent's name, since two sessions of one agent may run at once (story 4.10 AC1).
if (!front) {
  console.error(`${file} has no front matter: make the session file first (handover.py new --active)`)
  process.exit(1)
}
const status = front[1].match(/^status:[ \t]*(\S+)/m)?.[1]?.toLowerCase()
if (status && !["active", "taken"].includes(status)) {
  console.error(`${file} is ${status}, not a running session: link the session file you made at this session's start`)
  process.exit(1)
}
const nl = body.includes("\r\n") ? "\r\n" : "\n"
const had = (front[1].match(/^glass:[ \t]*(.*?)[ \t]*$/m)?.[1] ?? "")
  .replace(/^\[|\]$/g, "")
  .split(",")
  .map((s) => s.trim().toUpperCase())
  .filter(isCode)
const asked = arg("code")
if (asked !== undefined && !isCode(asked)) {
  console.error(`${asked} is not a window's code: four of ${CHARS}`)
  process.exit(2)
}
let code = asked?.toUpperCase() ?? had[0]
if (!code) code = Array.from({ length: 4 }, () => CHARS[Math.floor(Math.random() * CHARS.length)]).join("")
const codes = had.includes(code) ? had : [...had, code]
if (codes !== had) {
  const lines = front[1].split(/\r?\n/).filter((l) => !/^glass:/.test(l))
  lines.push(`glass: ${codes.length === 1 ? codes[0] : `[${codes.join(", ")}]`}`)
  fs.writeFileSync(file, `---${nl}${lines.join(nl)}${nl}---${nl}${body.slice(front[0].length)}`)
}

// The glass's address: --base, else `glass_url:` in the person's ~/.heimai/me.md, else the shared default.
const meGlass = () => {
  try {
    const me = fs.readFileSync(path.join(os.homedir(), ".heimai", "me.md"), "utf8")
    return me.match(/^glass_url:[ \t]*["']?([^\s"'#]+)/m)?.[1]
  } catch {
    return undefined
  }
}
const base = (arg("base") ?? meGlass() ?? "https://heim.heimai.org").replace(/\/+$/, "")
const heim = arg("heim")
// --doc and --folder are paths from the repo's root, as `git ls-files` prints them. The glass's documents begin at the root's `.heimai/`, so that
// prefix is dropped; any other path (a sub-Heim's brief, `<sub>/.heimai/brief/brief.md`) is from the repo's root, `~/` in the address.
// A document is `/d/<path>`, a folder `/f/<path>`.
const place = (name) => {
  const raw = arg(name)?.replaceAll("\\", "/").replace(/^\.?\/+/, "").replace(/\/+$/, "")
  return raw === undefined ? undefined : /^\.heimai(\/|$)/.test(raw) ? raw.replace(/^\.heimai\/?/, "") : `~/${raw}`
}
const doc = place("doc")
const folder = place("folder")
const hash = !heim ? "" : doc ? `#/${heim}/d/${encodeURI(doc)}` : folder ? `#/${heim}/f/${encodeURI(folder)}` : `#/${heim}`
console.log(JSON.stringify({ session: file, code, linked: codes, changed: codes !== had, url: `${base}/?glass=${code}${hash}` }))
