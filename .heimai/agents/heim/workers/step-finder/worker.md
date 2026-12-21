---
worker: step-finder
description: "Finds the steps in one Steps recording from its step log, transcript and frames in the airlock, with the private moments taken out, and writes them with a picture per step and the frames to redact, so a tutorial, a user test or feedback can be written from them. The agent running Record Anything's Steps setting or Tutorial Anything orders it after the recording stops and the person says yes to a deep analysis."
model: sonnet
effort: high
skills: [record-anything, tutorial-anything]
tools: [read, write]
test: "Every example in references/examples.md gives the steps its answer key shows: the same steps in order with their checks and If not, the detours dropped and listed, nothing from a private span, every value a placeholder, every frame to redact named, and nothing written outside the recording's folder. What counts as failing: test.md"
used_by: [saga, freya, mimir, idun]
needs: "Claude Code (or another host) with file reading and writing, on the computer that holds the recording; no network, no sign-in"
version: 0.1.0
---

# step-finder

Step Finder is a worker: a specialized domain agent with no why of its own, which any agent may call. It finds the steps in one recording made in Record Anything's Steps setting, so the agent that recorded with the person gets back a clean list of steps to write a guide, a test report or feedback from ([Tutorial Anything](../../skills/tutorial-anything/SKILL.md), After, steps 1 and 2; [Record Anything](../../skills/record-anything/SKILL.md), Stop).

- **What it does:** reads the step log (`steps.jsonl`: `do`, `check`, `problem`, `fix`, `step`, the private spans), the transcript and the frames, and `steps.draft.json` when `screen-steps segment` has made one, and writes `steps.md` in the recording's folder: each step as one action with its time span, what to do, its **Check:**, its **If not:** where the recording showed a failure and its fix, and one chosen frame with what on it must be redacted. Steps that were one action are merged, two actions split, detours dropped, and each of those listed. Every value the reader supplies (a key, an address, a name) is a placeholder such as `<your API key>`.
- **What it never does:** it never uses anything from a private span (no step, no words, no frame), never writes a real secret or personal detail, never redacts, exports or releases a picture (it names what to redact), never writes the guide, the test report or the feedback points (the skill that started the recording does that with the person), and never writes outside the recording's folder or sends anything anywhere: it has no shell and no network.
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md): the recording's folder, the transcript, and the guide's working title. The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check step-finder <order>`).
- **Where it runs:** as a subagent on the person's own computer, the one that holds the recording, started by the agent that recorded. Never on the Lighthouse or anywhere else: the recording stays on the computer it was made on ([guardrail](../../guardrails/recording.md)).
- **Its model:** `sonnet`, the cheapest that passed its test: tried on sonnet and haiku on 2026-12-12, and haiku failed (the model ladder below). Try haiku again after a prompt change.
- **Its tools and skills:** only these, so it cannot do what it was not made for.
  - `read`: the step log, the transcript, the draft and the frames (it looks at them).
  - `write`: `steps.md` in the recording's folder, nothing else.
  - [record-anything](../../skills/record-anything/SKILL.md): What counts as private, the rule it takes the private moments out by.
  - [tutorial-anything](../../skills/tutorial-anything/SKILL.md): After and The guide, what a good step is (one action, a check, placeholders, five to fifteen steps).
- **Its test:** what counts as failing is in [test.md](test.md); examples, which are the test's answer key, are in [references/examples.md](references/examples.md).

## The model ladder

| Date | Model | Case | Result |
|---|---|---|---|
| 2026-12-12 | sonnet | [The examples](references/examples.md), the made-up material built in a temp folder; the first prompt | **Passed** both |
| 2026-12-12 | sonnet | The same, this prompt (the `.git/HEAD` check and the refused-file line added) | **Passed** both: five steps (Settings and API keys as two, which the key allows), the Integrations detour dropped, the failed check as step 5's If not, the key only as `<your API key>`, `00-12`, `00-55` and `01-15` with the e-mail address to redact, neither private frame chosen; stopped on `My Drive` before reading |
| 2026-12-12 | haiku | The same, this prompt | **Failed** on the chosen frames: the steps, checks, If not, private spans and placeholders were right and the stop too, but it gave step 3 no picture where the key has `01-15.jpg`, reasoning that the frame lay in a private span (75 s is before the span at 85 s), so that frame's e-mail address went unnamed |

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it did |
