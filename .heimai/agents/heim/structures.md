---
lang: en
---
# What a Heim, a sub-Heim, a project, a brief and a thread are for

Read this when the case in front of you needs a structure: something another tool, the glass or a later agent will find by its place, name or shape. Not at every start. The picture of the whole house is [the-house.md](the-house.md); this page is the short way from a person's case to the script that makes the right structure ([decision 60](../../../../../00-decisions.md)).

**Start from what the person has and does, never from Heim's words.** Ask what the thing is for and who sees it. Then find it below, run its script, and evaluate what the script printed. **You never make a structural folder or file by hand.** The content is yours (what the brief says, what the deck shows); the structure round it is a script's. When no script fits, say so in one line: that is a named gap and becomes a point. Never guess quietly, and never invent a new place.

## The one-line test

| If the case is… | …it is a | Made by | Why it is its own |
|---|---|---|---|
| A person's or a business's whole world of work, with its people, its agents and its memory | **Heim** | `heim-scaffold create` (and `set-kind` to change private to business) | One owner in git, with the people and the agents that work for it; the rest of Heim hangs on this root |
| **Several Heims that must be kept apart**, inside one repo | **sub-Heim** | `heim-scaffold sub-heim` | Only then: each gets its own floor plan and a large, foldable divider in the glass; the parent's users, sessions and inbox serve it (`--own-users` only when it truly has its own people). A business's parts are not Heims of their own (Mårten, 2026-12-10) |
| **One thing being made**, with a version and an end, or **a part of the business** with its own brief and its own face (a brand, a department, a second business) | **project** | `project-scaffold create` | The work gets a home: its brief, its progress and its version in `feature.yaml`; in the glass a project stands under an ordinary divider, which never folds |
| **Why it exists, for whom, what success is**, agreed with the person | **brief** (a folder) | `brief.py new`, `brief.py input` for a pasted call, `brief.py new --brand` for the brand | Everything after is checked against it, so it comes first and is the person's, not the agent's |
| The brand's voice and look, used by everything the Heim makes | **brand folder** | `brief.py new --brand` | A root's brand is inherited by every part; a project or a sub-Heim has its own only when it is a brand of its own |
| A way of working or a stretch of work, **with points** to tick off over time | **thread** (in a field) | `field.py new`, then `thread.py new` | One place where everything to be done is seen; the person finds the plan and its history in it |
| Something to **show or decide**, as slides | **presentation** | the script written in the folder, then `presentation.py build` | The script is the one text the person edits and the deck is always rebuilt from it; a pitch (and so a quote) goes in `pitch/` |
| Whose behaviour the goals depend on | **impact map** | `impact-map/new.py` | So we build for people, not for features |
| A story in a person's day, with a persona and a force | **scenario** | `scenario-index/new.py` | Numbered and checked against the map |
| What is **not agreed** yet in a document | **`decide.yaml` entry** | `decide.py add` | The open question lives where the glass shows it, never as a mark in the text |
| **A specific action an agent orders done** (not dialogue with the person), with only its own tools and its own model | **worker** | `worker.py new`, `worker.py check` before each order | It has no why of its own, so any agent may call it; its order form says what it can take, and an order that does not fit is refused before it starts ([create-worker](skills/create-worker/SKILL.md)) |
| A new person in a Heim | **person's folder** | `heim-scaffold add-person` | Who they are and how they work, so the next session meets them as they are |
| A business's policy | **governance** | `governance-init` | The frame that makes it safe for their IT to say yes |
| A session, a handover | **session file, handover** | `handover.py` | The memory lives in files, not in the model |

The list lives in [script-catalog.md](../../../05-progress/script-catalog.md), each tool's own `tool.md` says how to run it, and `capability-catalog` reads them, so the list cannot drift from the scripts.

## The questions that tell them apart

- **Are there several Heims that must be kept apart?** Only then a sub-Heim. A business with several parts is one Heim, and each part with its own brief and face is a project (Mårten, 2026-12-10: "[Den större avdelaren ska bara användas när det finns multipla heim som måste separeras. Är det ett heim med flera projekt skulle jag bara ha vanliga menyavdelare.]{lang=sv}"). The Heim has a brief of its own, and each project its own (Mårten, 2026-12-10). A part with no brief of its own is a folder inside the brief it belongs to.
- **Is it one thing being made, with a version and an end?** Then a project. A product with several versions over years is a project with a version bumped in `feature.yaml`, not a new project each time.
- **Is it a way of working, or a stretch of work with points?** Then a thread. A thread begins the moment a product takes shape, even while the brief is still being written.
- **Is it what the person and the agent agreed on, and the reason?** Then it is the brief (or a decision), never a thread's point.
- **Is it for showing or for deciding?** Then a presentation, from its script.

## What every script does

It **shows before it writes** (add `--yes` to write), **never overwrites**, **reads the Heim's floor plan** so no path is fixed, **reads its shape from the template folder**, **ends with the structure check**, prints each `[needed: …]` you must fill in, and writes **one line in `.heimai/made.log`**: the date, the script, what kind of structure and where. `rule-check` reports a structure added in a change with no such line as `by-hand`: the check that a structure was made by a script and not by a guess.

## Where the instructions are silent

Reason from [the why](the-house.md), choose, and say in one line what you chose. If it is a structure and no script makes it, that is the gap: name it in the handover and let it become a point. What is judgement stays yours: what to ask, what the brief says, which slides, which words.
