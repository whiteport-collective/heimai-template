---
worker: start-page
description: "Sweeps a Heim's start page, the where-it-stands deck in the progress folder, from vibe.md and the threads, and reports what changed slide by slide and what it inferred. Every agent orders it at its wrap."
model: sonnet
effort: high
skills: [folder-presentation]
tools: [presentation, read, write, shell]
test: "The rebuilt script holds what the answer key in references/examples.md holds, slide for slide, nothing done or answered left on it, every inferred status marked and reported, and the deck built from it. What counts as failing: test.md"
used_by: [all]
needs: "Python 3.10+ for presentation.py; a checkout of the Heim's repo"
version: 0.1.0
---

# start-page

Start Page is a worker: a specialized domain agent with no why of its own, which any agent may call. It sweeps a Heim's start page, the "where it stands" deck in the progress folder, so the start page is current after every session. Every agent orders it at its wrap (the session lines, End; the [handover](../../skills/handover/SKILL.md) skill, wrap step 4) and gets back what changed, slide by slide, and what it inferred, to mark in yellow in its session's `## Marks` (Mårten, 2026-12-11, translated: "The agent is to build it at the wrap, so the start page is current. We may guess a little now, and make it better over time.").

- **What it does:** reads the Heim's floor plan, `vibe.md`, the open points in its threads and its open questions, rewrites the start page's script in the Heim's language (a title slide, where it stands, what is active, what is open with who decides, what is next with who), takes away what is done or answered, and builds the deck from the script with `presentation.py build`. Where `vibe.md` and the threads leave a status unclear it may infer where the work stands, writes that item as a proposal and lists it in its report, so the person confirms it. It never invents a fact about the world: no name, number or date that no document gives. It writes only the script and the deck (and `view.yaml` when the folder has no deck yet); it never commits or pushes, and never edits `vibe.md`, a thread or a document: the ordering agent commits.
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md): the Heim, the session that orders, and optionally the categories the session touched. The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check start-page <order>`).
- **Where it runs:** as a subagent on the person's own computer, started by the agent that wraps; as a Paperclip agent on the Lighthouse when a round wraps there. The same prompt, tools and test on both.
- **Its model:** `sonnet`. Writing a short deck script faithfully in the Heim's language, from several documents, and telling a done point from an open one, is more reading than YouTube Reader's typing, which no tool does for it. Tried 2026-12-11 on a real case, a copy of a Heim's progress folder before its hand-made sweep with the hand-made script as the answer key: sonnet passed, haiku failed (the model ladder below).
- **Its tools and skills:** only these, so it cannot do what it was not made for.
  - [presentation](../../tools/presentation/tool.md): `presentation.py build <progress folder>`; with no script in the folder the worker writes `presentation-script.md` itself.
  - [folder-presentation](../../skills/folder-presentation/SKILL.md): what a folder's deck is for and how its script reads.
  - `read`: the floor plan, `vibe.md`, the threads, `decide.yaml` and the open-questions document.
  - `write`: the script, nothing else.
  - `shell`: to run `presentation.py`, nothing else.
- **Its test:** what counts as failing is in [test.md](test.md); examples, which are the test's answer key, are in [references/examples.md](references/examples.md).

## The model ladder

| Date | Model | Case | Result |
|---|---|---|---|
| 2026-12-11 | sonnet | A real Swedish business Heim's progress folder, copied to a temp folder as it stood before its hand-made sweep (the day after a project moved out into its own Heim); the hand-made script as the answer key | **Passed.** Six slides against the key's six, the first three titles and the last the same; the moved-out project's rows, slide and steps taken away; Next's first three steps as the key's; one inferred row carrying `(förslag)` and listed. Differs from the key: the brief as a draft, not done; no step for the client's first login, which no document gave. Wrote one copy of the script to the system's temp folder to compare (step 7 now says `git diff`) |
| 2026-12-11 | haiku | The same | **Failed.** Left the moved-out project's open questions and its ownership question on the open slide (Stale left on it), no row for the move, and reported no inferred item though several states were its own reading (An unmarked guess) |

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it did |
