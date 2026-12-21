---
name: open-glass
source: heim
type: format, addresses and a script (open-glass.mjs, a window linked to a session)
used_by: [heim/skills/open-glass/SKILL.md]
skills: [open-glass, demo-anything]
see_also: [vscode-browser (../vscode-browser/tool.md)]
version: 0.1.1
---

# Open Glass: addresses and tours

How an agent moves through the glass and lights things up. The glass is https://heim.heimai.org (live) or http://localhost:5179 (local, `npm run dev` in `open-glass/app/web` with `wrangler dev` on 8787; README "Running locally"). Drive it with the VS Code browser tool and look at the screenshot.

## Addresses

The address lives in the hash. `<heim>` is the Heim's id: the repo's name as the glass lists it, the last part of `git remote get-url origin` (`heim-test`, `HeimAI-Dev`, `friends-of-the-coast`); a sub-Heim has no id of its own and is reached through its root's. Segments are URL-encoded.

**Paths in an address are relative to the root Heim's `.heimai/`**, where its documents begin: `.heimai/brief/brief.md` is `#/<heim>/d/brief/brief.md`. A path outside the root's `.heimai/` is from the repo's root and starts with `~/`: a sub-Heim at `<sub>/` (its own `.heimai/` inside) has its brief at `#/<heim>/d/~/<sub>/.heimai/brief/brief.md` and its brief folder at `#/<heim>/f/~/<sub>/.heimai/brief`. Without the `~/` the glass looks in the root's `.heimai/` and says the file is not in the Heim. A sub-Heim's brief lies in its own `.heimai/brief/` (the `brief:` of its floor plan; `01-brief/` in a Heim not yet moved), never in the root's.

| What | Address |
|---|---|
| The Heim's start | `#/<heim>` |
| Tasks, all fields | `#/<heim>/tasks` |
| A field | `#/<heim>/tasks/<field id>`: the field's folder (`health`), the same in every language; an older link by title (`H%C3%A4lsa`, `Health`) still finds it |
| A process (lane), as a page | `#/<heim>/tasks/<field>/<lane title>`; a routine shows its statistics here |
| A point (event), as a page | `#/<heim>/tasks/<field>/<lane>/<event id>`: ids are `<process id>#d<date>` for a routine's day, `<process id>#p:<point>` for a process's own point, `<process id>#<date>-<name>` for a recurring payment |
| A folder | `#/<heim>/f/<folder>` |
| A document in preview | `#/<heim>/d/<path>` (relative to the Heim's documents) |
| The whole repo, a file | `#/<heim>/repo/<path>` (HTML and PDF in the viewer, `[data-tour-surface]`) |
| A tour at a step | `#/<heim>/tour/<step, from 1>/<tour file>` |

## A tour

A markdown file in the person's own Heim, `tours/<YYYY-MM-DD>-<name>.md` (open-glass story 5.3):

```markdown
# Daily routines, story 2.4
Mimir · 2026-11-14 · open

## The Health field
Go: #/my-heim/tasks/health
Show: ui "Morning routine"

One sentence on what the person sees and why.
Think about: an optional comment, one line.
```

- **One sentence and at most one comment line under each step** (Mårten, 2026-12-15, translated: "The explanation in the tour is to be one sentence and possibly a comment"); the detail goes in the demo file. `rule-check` reports a step with more (`tour-wordy`).

- The lines under a step are shown as plain text in the tour panel: no `**`, backticks or links (2026-12-07).
- `Show: ui "<label>"`: an element, found by its `data-tour` name, its aria-label, its title, or the smallest element whose text is the label.
- `Show: ui "▶"`: the page's play control, **pressed** once each time the step is opened, after the glass has landed on its `Go:` (open-glass story 5.3 AC3h): a scenario's Walk and the walk's forward in the glass, or a sketch's own ▶ inside a repo's HTML page. Walk a scenario by giving each step the walk's own address (`#/<heim>/d/<scenario>#s<n>`), and use ▶ for the press you want the person to see; a repo page whose state its address does not hold (sketch-preview's walk) is pressed again when the step is opened again, so going back there is with the page's own ◀.
- `Show: text "<quote>"`: words on the page, lit as with a highlighter pen (not inside a sandboxed HTML page).
- `Show: region <x> <y> <w> <h>`: a box in per cent of the file shown (a slide, an image, a PDF; follows the viewer's zoom).
- The status after `·` is `open`; `closed` (or `done`) takes it off the menu. Replies are added by the glass under the step as `> <login>, <date>: <text>`.
- **A tour for one session only:** add `· session <session-id>` to the line (`Mimir · 2026-11-14 · open · session 2026-11-14_19-10-nora`), and link the tour from the session file's `## In progress` ([handover](../../skills/handover/SKILL.md), During the session). The menu never offers it; open it with its link in your own glass. The open tour is kept per browser tab, so it never opens in another agent's glass.
- An element that is hard to find by its text gets a `data-tour="<name>"` attribute in the glass's code.
- **Every release gets a tour** (Mårten, 2026-11-15: "När du releasar något i fortsättningen ska du alltid lägga en tour på det som är nytt eller ändrat", whenever you release something, always put a tour on what is new or changed): after a deploy, before the release is reported done, write `tours/<date>-release-<what>.md` in the person's own Heim with a step per thing that is new, changed or removed, each going to where it shows. Check every step on the live address, then close the previous release tour (`closed`) so the menu offers only the newest. Written in the person's language (`language:` in `~/.heimai/me.md`), since it is read to them.

## A window linked to your session

A glass window is linked to the agent sessions that name it (open-glass story 4.10, decision 54). Each window has a four-letter code of its own, kept in its address before the hash (`https://heim.heimai.org/?glass=K7QM#/<heim>/d/<path>`) and shown in the person's menu at the foot of the glass's menu, as Window K7QM beside Language. The session file's `code:` is the session's own four letters (`handover.py new` makes it, for the list of agents in the window's menu); `glass:` is the window's code. A session is linked when its session file says `glass: K7QM` in its front matter (several windows: `glass: [K7QM, AB2C]`). Usually one window, one session.

```bash
T=agents/heim/tools/open-glass/open-glass.mjs   # in HeimAI-Dev: heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/open-glass/
node $T --session <your session file> --heim <heim id> --doc <repo path>                       # you open the window
node $T --session <your session file> --heim <heim id> --folder <repo path>                    # the same, for a folder
node $T --session <your session file> --code K7QM                                             # "link yourself to K7QM"
```

`--folder` (HEI-337, test 1 gap B) makes a folder's address, `#/<heim>/f/<path>`, with the same rule for the path as `--doc`. **The glass's own address** is `--base`, else `glass_url:` in the person's `~/.heimai/me.md` (the template writes `https://heim.heimai.org`; test 1 gap E: one address, so a session never opens another build), else `https://heim.heimai.org`, so a person whose glass lives elsewhere gets the right link without `--base`. `--doc` takes the file's path from the repo's root, as `git ls-files` prints it, and makes the address: a leading `.heimai/` is dropped, any other path (a sub-Heim's own `.heimai/`) gets `~/` in front. `--heim` is the Heim's id as above. It writes the code in the session file (a session already linked keeps its code; `--code` adds the person's window) and prints `{session, code, linked, changed, url}`. **Name your own session file, never look it up by your name:** two sessions of one agent may run at once (two Sagas, one in Claude Code and one in Paperclip), so `--session` takes the path of the file you made at this session's start with `handover.py new --active` (the path it printed), and the script writes that file and no other. It refuses a session file that is not `active` or `taken`. In the person's menu each session shows its task, start, tool and `computer:` (which `new --active` writes), so they can tell two of the same agent apart. Commit and push the session file; the window reads the sessions folder every five seconds and follows the session within seconds. Open `url` for the person when you opened the window; `--base http://localhost:5179` for the glass on localhost. The person can also tick a running session in the window's menu, which writes the same line in their name.

**Across a wrap the window follows** (Mårten, 2026-12-09): the handover keeps the session's `glass:`, and the next session's file gets it from `handover.py new --active --continues`, so the person's window follows the work without a new link.

Linked, the session file carries both ways:

- **`## Queue`**, from the person to the agents: what they do in the window (a tick, a prompt, an edit, an OK, a reply) goes here instead of the Heim's `queue.md`, as the same lines, each with ` · id:<id> · with:<session>,<session>` naming every session the window follows. Sweep it as `queue.md` ([queue-sweep](../../skills/queue-sweep/SKILL.md), A session's queue).
- **`## Marks`**, from you to the person: what you want them to look at, one line each, `- <kind> · [<title>](<file from the repo's root>) · "<passage as it reads>" · <why>` (a document in another Heim's repo by its GitHub address, `https://github.com/<owner>/<repo>/blob/<branch>/<path>`, a folder with `tree`: the glass draws it in that Heim, open-glass story 4.10 AC19), the kind `new`, `changed`, `finding`, `answer` or `question` (`new` for a piece you made, `changed` for one you changed: every output carries one, story 5.19). The glass draws each in yellow with a comment card (your name, the kind and the why) in the windows that follow your session only, and other windows show the text plain. An answer that lies in several places is several lines. **A `new` mark moves the window** (open-glass story 4.10 AC14): a window that follows your session opens the place of your newest `new` mark by itself, says so in one line with Back, and offers it as a card instead while the person is typing or marking. The place may be a document, a folder (end it with `/`), a deck with `#<slide>`, or a glass address (`#/<heim>/…`); for a folder or a deck leave out the passage: `- new · [Arguments](heimdocs/arguments/) · the claims, answered`. A folder of many files is one mark on the folder. OK in the card puts a 👍 line in `## Queue` and leaves the mark in `## Marks`, faded in the window (open-glass story 4.10 AC10): the glass never writes there, so take the mark out with the 👍 line; a reply puts a 💬 Reply line there. **A mark lives one round** (decision 54): at your next turn, before anything else, take out every mark you made, read or not; reading up on what you changed is the person's. Only a `question`, a direct question the person must take a position on, stays until a 👍 or 💬 line answers it. Never `<mark>` in a document.
- **Your change shows at once.** Commit and push each change the moment it is made, with its marks in the same commit: a document your marks name loads by itself in the linked window, merged paragraph by paragraph when the person is writing in it, never with Load changes. Load changes stays for changes from outside the dialog.

## Languages and blocks in a document

The glass draws each word in the language the document marks (open-glass story 4.9, decision 53); it does not guess, except in a document without `lang:`, where it guesses and shows a warning. The agent that writes a document marks its languages as it writes, with Pandoc's marks:

- the whole document: `lang: sv` in its frontmatter;
- a passage in another language: `::: {lang=en}` on the line before it and `:::` on the line after;
- a word or phrase in another language in the middle of the text: `[term sheet]{lang=en}`. A name, or a loanword the language has made its own, gets no mark.

A block (a sketch, a flow, a table in HTML) goes at the end of the document in `::: {#payment-flow .block}` … `:::`, holding ```` ```{=html} ```` or ```` ```mermaid ````, and is drawn where `::: {show=#payment-flow}` `:::` stands. The HTML is drawn in a frame and never run. `{#id}` on a heading gives it its id.

## Checking a step

```bash
B=agents/heim/tools/vscode-browser/vscode-browser.mjs   # in HeimAI-Dev: heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/vscode-browser/
node $B navigate "http://localhost:5179/#/my-heim/tour/1/tours/2026-11-14-daily-routines.md"
node $B screenshot C:/tmp/step1.png      # look: is the ring on the right thing?
node $B click "button[aria-label='Nästa steg']"   # the label is in the glass's language; here Swedish for "Next step"
```

A branch is chosen per Heim in the glass's Heim menu (Branch, open-glass story 7.2 AC6): that Heim's content, files and writes then come from the branch, its name shows under the Heim's name, and only that browser sees it, so a tour in a branch is checked before it is merged. The choice stays until it is changed back, so a glass left on an old branch hides everything done on main since: on 2026-11-15 a person saw a great many things missing (Mårten, 2026-11-15, translated: "a huge number of things"), because their Heim was shown at an old agent branch, 38 commits behind main. Show the person a Heim on main unless they asked for a branch, say which branch it reads, and choose main again when done.

A text shown in the glass is written without a BOM: Windows PowerShell 5.1's `Set-Content -Encoding UTF8` adds one, and then the tour's `# title` is not found. Write with an editor tool or `[IO.File]::WriteAllText`.

## Coming

Story 5.4: the agent calls `POST /api/show` and the glass the person already has open goes there at once.
