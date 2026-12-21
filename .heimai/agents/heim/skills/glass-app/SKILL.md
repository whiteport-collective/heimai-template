---
name: glass-app
source: heim
owner: idun
description: "Builds an app in the glass, the place where a field of the person's work is seen and worked in (a view of every missing voucher, a board of the research, a studio for the posts): a folder with its heimapp.yaml, the app's files on the glass's runtime, drawn with the kit's parts, no build step and no deploy. Use when the person asks for a view, a page, a dashboard or \"en app i glaset\", when a field of work needs a place of its own (decision 63), or before writing a loose HTML page for something that will keep changing."
used_by: [idun, saga, freya, mimir, viska]
version: 0.1.0
tools: [heim/heimapp, heim/glass-move, heim/rule-check]
lang: en
---

# Build an app in the glass

Everything in the glass is an app that runs a folder ([decision 62](../../../../../../../00-decisions.md)). When the person's work needs a place of its own, the agent builds the app for it, in the Heim, and it is there at the next reload. A loose HTML page beside the work is a copy that goes stale; an app reads the folder's own files every time (Mårten, 2026-12-20, translated: "Saga in Coastwind does not know that we have a new way to build apps in the glass. That is a bit of a miss").

## When

- The person asks for a view, a list, a board or a studio for something in their Heim.
- A field of work they keep returning to ([decision 63](../../../../../../../00-decisions.md), the session lines' *Hear the need*): the app is the last link of the chain, after the tools, skills and workers.
- You are about to write an HTML page or a deck that shows data which will change. Build an app over the data instead; a deck is for a story told once.

Not for a document, which the glass already draws, or for a folder the folder app already shows well enough.

## First, what exists

1. **The apps there are:** each `apps/<app>/app.md` in the Heim's agents folder, by source (`heim/` is HeimAI's, `local/` the Heim's own). An app that nearly fits is run with its own settings, or copied into the Heim's own source and changed there; a second app for the same thing is never built.
2. **The kit's parts:** `apps/_runtime/heim-parts.js` (cards, lists, tabs, badges, buttons, questions, forms, drafts and the rest). An interface is drawn with them ([decision 64](../../../../../../../00-decisions.md)). When no part fits, say so in one line and propose the new part; it joins the kit only after the person has seen it.
3. **The runtime's README** (`apps/_runtime/README.md`) and one app like yours, read before writing: the folder app is the shortest, the impact map app writes back into its folder.

Before building, say back in a few lines what the app shows, from which files, what the person does in it, and where it goes in the menu, and build on their yes ([one question at a time](../../guardrails/one-question-at-a-time.md)).

## Where it lives

- **One Heim's app:** in the Heim's own source, `<agents folder>/local/apps/<app>/` (`own_source:` in the floor plan, `local` by default). Write it there, never in `agents/heim/`, which is a synced copy.
- **An app for every Heim:** in HeimAI-Dev's `agents/heim/apps/`, through Idun, released like any capability ([manage-capabilities](../manage-capabilities/SKILL.md), Release).
- **The data** stays the folder's own files, Markdown and YAML a person and an agent can both read. The app reads them and writes them back. It never keeps anything of its own anywhere else.

## The files

```
<agents>/local/apps/<app>/
  app.md        front matter: app, api: 1, entry: index.html, used_by, version (and takeover: true for a full-screen app)
                then: what it does, how its folder is ordered (so an agent knows how to fill it), its settings, Not yet
  index.html    links ../_runtime/heim-app.css and loads <app>.js as a module
  <app>.js      import { heim, html, mount, translate, useState, useEffect } from "../_runtime/heim-app.js"
                import { Card, List, Tabs, ... } from "../_runtime/heim-parts.js"
  lang.js       export default { en: {...}, sv: {...} }: every word the person sees, in both languages
```

- **Plain ES modules, no build step, nothing fetched from outside.** The app's only way out is the glass: `heim.tree()`, `heim.read(path)`, `heim.save(path, text, { sha })` (one commit), `heim.open(path)`, `heim.doc(path)`, `heim.prompt(...)`, always inside the folder it runs.
- **Words come from `lang.js`,** never written in the code (`translate(words, hello.language)`); the code holds no Swedish letters.
- **Small and in parts:** the reading and the rules in one module, the drawing in another, so the rules can be tested without a browser.

## The folder

1. The folder gets a `heimapp.yaml`: `app: <app>`, `source:` where the app is fetched from (`github:<owner>/<repo>/<agents path>/local/apps/<app>`, with `@<tag>` once released), and the app's own settings under them.
2. In the same commit, the cache: `heimapp.py cache --yes` writes heimai.yaml's `apps:` from the folders' files. `glass-move apps` does it for a Heim that was moved before.
3. The folder's place and name in the menu are heimai.yaml's `glass:`. Never a number in a name to force an order.

## Showing it

- **No deploy.** Commit and push, and the glass draws the app at the next reload. To show it before main, push a branch and choose it under Branch in the Heim menu.
- **Show it in the glass,** never only describe it: open the window ([open-glass](../open-glass/SKILL.md)), put a `new` mark on the folder in your session file, and look at it yourself first: every state (empty, full, a file that will not read, a save that conflicts), at the phone's width too.
- **Then offer to record** the screen while the person tries it ([record-anything](../record-anything/SKILL.md)), so their feedback becomes points without them writing.

## Done

- The app runs its folder from `heimapp.yaml`, and heimai.yaml's `apps:` agrees with the file.
- Every word comes from `lang.js` in English and Swedish, and every part comes from the kit. `rule-check` reports no `kit-unused`.
- The person has seen it in the glass with its mark, in each state, and what it does not do yet is under *Not yet* in `app.md`.

## When unsure

- Whether it is an app or a document: will it be read again tomorrow with other data in it? Then it is an app.
- Whether the glass can do something you need (a new message, storage, a server half): ask Idun before working around it. An app never reaches outside its frame.
