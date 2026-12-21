---
name: folder-presentation
source: heim
owner: freya
description: Keeps a short presentation in a document folder (an HTML deck with its script beside it, and view.yaml) that the glass draws on top of the folder's page, so the person, a client or the next agent understands the folder and where it stands without reading every document. Use when a folder gets its first real content, when its documents change, at every handover for the folders the session changed, or when someone says "present this folder" ("presentera mappen").
used_by: [saga, freya, mimir, idun, viska, hugin, munin]
version: 0.4.1
tools: []
templates: [heim/brief]
guardrails: [heim/proposals-are-marked]
---

# Folder presentation

**Open with the question** (Mårten, 2026-12-09, story 5.20 AC2b): unless the task already says, ask what this is for and how it is to be shown in the glass, with your own proposal ([never passive](../../templates/handover/session-lines.md), During).

A folder of documents deserves a face: a few slides that say what the folder has concluded and where it stands, and the main points of each document below them. The documents stay the source; the presentation is the way in. Since 2026-12-04 it is an HTML deck in the client's own design system (decision 35) (Mårten, 2026-12-04, translated: "every presentation should be written in HTML"), shown by the glass through the folder's `view.yaml`; the glass around it keeps its own look. Markdown slides are no longer written, and a deck is changed by prompting, never edited in the glass.

## The kinds

A presentation is an HTML deck with its script beside it, in the client's design system, and the agent builds it on the fly from what the person wants shown: there are no templates to start from (Mårten, 2026-12-13, translated: "I think we should skip templates altogether. This is something agents can build on the fly"; story 5.19 AC8). It knows the case, so it decides how many slides, what goes first and what a slide holds. Write `presentation-script.md` in the folder (`## Slide N: Title`, then **Text:**, **Moves:**, **Document:**) and `view.yaml` with `presentation: presentation.html`, run `presentation.py build <folder>` and judge the deck. Never a PowerPoint, which is made only when the person asks for the file; a client's own deck is material to read. A pitch, and so a quote, goes in `pitch/` (`00-pitch/` in a Heim not yet moved).

## The files

In the folder it presents:

- **The script** (`presentation-script.md`, or `<deck name>-script.md`): one section per slide, `## Slide N: <title>`, with **Text** (what the slide says), **Moves** (what appears, in which order, what is clicked) and, for a slide that opens a document's part, **Document** (the file). It is a document like the others: the glass draws it under the deck on the deck's Overview page, the section for the slide shown lit, and the person writes in it there (open-glass story 3.25 AC12; `script:` in `view.yaml` names it when it has another name), so that "then we do not have to change the presentation itself" (Mårten, 2026-12-04, translated): a change is asked for in the script's words ("slide 4 should open with the number") and made in the script first.
- **The deck** (`presentation.html`; any name): the slides, one `<section class="slide">` per slide in the script's order, built on the client's `tokens.css` (the design system folder's `visual-identity.md` says the look). A slide that begins a document's part carries `data-doc="<file>"`, so the deck and the tabs move together (open-glass 3.25 AC7). **The deck is rebuilt from the script whenever the script changes** by `presentation.py build <folder>` ([presentation](../../tools/presentation/tool.md)), never edited on its own; the script and the deck always have the same number of slides.
- **`view.yaml`:** names the deck and which blocks the page shows, top down. There is no `presentation.md`. The brief and the impact map get the glass's own view and need none; any other folder needs one with this line (open-glass `documents.md`, 3.25 AC9):

```yaml
presentation: presentation.html
```

- **`highlights.yaml`** (optional, for a folder whose documents the deck does not walk through): two to four points per document, each a sentence the person agreed. The brief folder has none; the presentation is its summary.

A brief folder's deck, `overview.html`, its script `overview-script.md` and `view.yaml` are written by the [brief tool](../../tools/brief/tool.md), which also adds a script section for each new document, builds the deck from the script with `presentation.py build`, and, with `check`, says when the script and the deck have drifted apart. Every other folder's deck is written the same way. The format of the blocks is the glass's (open-glass `documents.md`, Views).

## The Heim's own overview

The Heim's start page is a deck too (Mårten, 2026-12-09, story 5.20 AC6, translated: "Why do we not have an overview view, easy for a person to read, as a presentation?"): how it feels, in progress, open questions, just done, next, in the progress folder's `overview-script.md`. It is **generated, not written**: the feel and the five latest done things come from `vibe.md`, the processes and the next steps from the threads' points (`.heimai/tasks/`), the open questions from the person's queue and the handovers' Left. Nothing is typed twice, so nothing can be stale but the deck itself; **the wrap rebuilds it** (the session lines, End; the handover skill's wrap, step 4), takes off it what is no longer current, and marks in yellow what changed so the dots lead the person to where to look. A project's own overview is made the same way from its own `vibe.md` and thread. `rule-check` reports a deck older than `vibe.md` (`overview-stale`) and a to-do naming a closed point (`todo-closed`).

## A presentation and its documents

A deck made outside the glass (an analysis, a report, a pitch) is one **supported folder**: the deck on top, its script, and the numbered documents below it as tabs, after the Brief template (`template: brief` in `view.yaml`): first a summary, then the requirements and recommendations, then the detail. The documents are the story **and the requirements for the implementation**, not only a pitch: every error with its pages, every page to build, the order of the work, how it is followed up. Text is in the Heim's language, with no tool names, no internal paths and no hours unless asked. To reach the menu the folder is named by a key in the floor plan, as `seo:` names the keyword analysis (`heimai-yaml.md`). When the documents are generated from data, the generator writes straight into the folder, and is run again when the data changes, together with the deck's rebuild from its script.

## What a good one holds

- **The essence, not a summary per file.** What the folder has concluded, in the words the reader would use: the sentence that carries it, then what follows from it.
- **Where it stands.** What is agreed, what is a draft or a hypothesis, what is open and who decides. For `07-design/`: the scenarios, and each page's point in the development process.
- **What it means for the next step:** what Freya, Mimir or the person does with it.
- **Links into the documents** for the detail; the impact map's `map:` block rather than a picture of it.
- **Short:** five to ten slides, one idea each, with a heading that says the point.
- **Only what the folder says.** Nothing invented, nothing from another folder presented as this one's, and a claim not yet checked is marked as it is in the documents.
- **The Heim's language** (`language:` in the floor plan), unless the folder's documents are in another.

## When

- When a folder gets its first real content; an empty folder has no presentation.
- When the script changes, the deck is rebuilt in the same go: `presentation.py build <folder>`.
- When its documents change, and at the handover for every folder the session changed, so the presentation never lags behind. The Watchdog marks a presentation out of date when a document beside it is newer.

An existing `presentation.md` is converted to an HTML deck with a script the next time the folder's deck is touched, and not written again.

## Done

The script, the deck and `view.yaml` (and `highlights.yaml` where there is one) reflect the folder as it stands, with the same slides in the script and the deck, the `updated` date is today, and they are committed with the documents.
