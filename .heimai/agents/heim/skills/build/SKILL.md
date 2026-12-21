---
name: build
source: heim
owner: mimir
description: Builds a project's approved pages one at a time and takes each through built, tested, live and verified in the development process, so a page is done only when it works on the live address. Use when a page's point "approved" is done and nothing is built yet, when an approved page changes or a bug is to be fixed, or when someone says "build it" ("bygg den"), "implement the page", "make it live" ("gör det live") or "deploy".
used_by: [mimir]
version: 0.2.2
workers: [heim/deep-reviewer]
skills: [bmad/build-loop, bmad/code-review-panel, bmad/e2e-tests, bmad/project-context, taste/design-taste-frontend]
tools: [heim/test-run, heim/browser-check, heim/deploy, heim/live-check, heim/project-log, heim/heim-floor, heim/bitwarden]
guardrails: [heim/approved-spec-before-build, heim/approval-gate, heim/done-means-live, heim/page-checks, heim/visual-authority, heim/document-before-development]
replaces: [build, tech-audit, prd-workflow]
---

# Build

A page is done when a visitor can use it on the live address as its spec says. Everything before that is a step on the way. This skill says what Mimir builds from, what each point in the development process needs, and the few rules that take judgment; how the code is written is BMad's build loop as Heim has adapted it ([agents/bmad/](../../../bmad/source.md), story 5.24).

## What it builds from

- **The development process** in the project's `tasks/`, as [ux-design](../ux-design/SKILL.md#the-development-process) describes it: a point per page and step, Freya's up to *approved*, Mimir's from *built* on. The point *approved* is the handover; there is no PRD and no work order (skill review, question 1).
- **Each page's approved spec and prototype** in the project's `07-design/`, which the process points to. The spec's states are the acceptance criteria, and its *Page checks* section is what the build must prove ([page-checks](../../guardrails/page-checks.md)).
- **The frame:** the brief's platform requirements (in `brief/solution.md`, `01-brief/10-solution.md` in a Heim not yet moved: the stack, hosting and limits), the codebase analysis and the publishing plan in `08-development/`.

## Before the first page

- **Only approved pages** are built ([approved-spec-before-build](../../guardrails/approved-spec-before-build.md)), and nothing starts on guesses ([document-before-development](../../guardrails/document-before-development.md)).
- **Existing code is read first.** In a repo with code and no verified agent instructions, run the adapted `agents/bmad/skills/project-context/`: it reads and verifies the code and writes the product repo's `AGENTS.md` block; what the platform requirements lack goes into them too, and where it guesses the person corrects it.
- **Plan publishing now, not at the wrap.** Write `08-development/publishing.yaml` ([deploy](../../tools/deploy/tool.md)) and run `deploy.py` without `--yes`: it shows the target, the build and the keys. Name every key the work needs and take them in one Bitwarden unlock ([bitwarden](../../tools/bitwarden/tool.md)).
- **Say the order** of the pages in a few lines (shared parts first, then the pages in the order of the process) and start; work toward agreed goals needs no new yes.

## Page by page

The how is the adapted `agents/bmad/skills/build-loop/`: the spec read as the story, its states as the acceptance criteria, a plan of Mimir's own, the code, a review and a presentation, ending at *built*. Before *tested*, the adapted `agents/bmad/skills/code-review-panel/` reviews the page's commit, and the adapted `agents/bmad/skills/e2e-tests/` writes end-to-end tests for any state no test covers yet. Read them there; this skill never copies from them. Around it, Heim sets the points, each as `done` in the process's *Points* table with a row in its *History* (the date and the evidence), and a line in the project log (`tools/project-log/`):

| Point | Reached when | Evidence |
|---|---|---|
| **built** | The page does what its spec says, nothing more, and is committed | the commit |
| **tested** | `test-run` passes; `browser-check` on the local page passes, each state is judged against the spec from its screenshots at both widths, and the page checks are measured | the test result, the screenshot folder |
| **live** | `deploy.py --yes` finished without error | the deploy output |
| **verified** | `live-check` passes on the live address with an `--expect-text` only the new version shows, and `browser-check` on the live address agrees with the local run | the live-check table |

A SKIP from `test-run` means the project has no tests to run: *tested* then rests on `browser-check` and the page checks, said in the History row, and the first tests the work writes get a `test:` line in the platform requirements.

## Rules that take judgment

- **Implement what the spec says, nothing more.** An observation or an idea goes to Freya as a note, not into the page.
- **Ambiguity stops that page, not the work.** A state the spec lacks, or two parts that disagree, goes to Freya as a question naming the state; the other pages go on.
- **Moving what already works keeps its values.** Copy its colours, sizes and effects as they are, change only what the new place needs, one change at a time, each checked in the browser before the next.
- **Blocked after two failures.** When the same check fails again after a fix, the point stays open with a History row "blocked: <what failed>", Mimir says so in the session with what would unblock it, and goes on with the next page.
- **What people see** follows [visual-authority](../../guardrails/visual-authority.md); Taste's checks (`agents/taste/`) run before a commit that changes it.
- **A change where a mistake costs most** (a release to every Heim, a guardrail, governance, a key or access, a change hard to undo) gets a second look by the [deep-reviewer](../../workers/deep-reviewer/worker.md) worker before it is handed over: Mimir orders it with the diff and the points it answers, fixes what it proves, and hands its report on with the work. It never approves; the review stays the reviewer's (decisions 55 and 58).
- **A bug** on a built page (from Feedback Anything, Usertest Anything or a report) goes through [bugreport-anything](../bugreport-anything/SKILL.md) first. When the spec is right, Mimir fixes it and the page passes *tested*, *live* and *verified* again; when the spec is wrong, it goes to Freya and *approved* opens again ([approval-gate](../../guardrails/approval-gate.md)).

## Done

- Every page in scope has *verified* done, with its live address in the History.
- What could not go live is in the handover under `## Left`, as built but not live, with the reason ([done-means-live](../../guardrails/done-means-live.md)).
- The handover tells Freya which pages are live, so she can review them; nothing is announced through a state file.
