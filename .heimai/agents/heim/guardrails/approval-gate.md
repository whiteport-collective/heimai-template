---
name: approval-gate
source: heim
applies_to: every page, screen or change of one designed for the person (ux-design, a spec change after feedback or a user test)
used_by: [freya, mimir]
decided: Mårten, 2026-11-10 (skill review: the new loop for ux-design, question 1)
version: 0.1.0
---

# Approval gate: nothing is approved until the person says so

A page is *approved* only when the person has seen the working draft and the spec together and said yes to both. Until then it is not Mimir's to build, and nothing treats it as done.

- **The agent never sets *approved* itself,** nor writes it in the development process, before that yes. Interest, praise or a question about a variant ("what would it look like with the logo on the left?") is not a yes.
- **Draft and spec are approved together,** and must agree first. If the person approves a draft that differs from the spec, the spec is brought in line and shown before the point is set.
- **A change after approval goes back through the gate.** Changing an approved spec opens *approved* again (status `open` with a History row saying why), and Mimir builds the change only after the new yes.
- **Mimir builds nothing without *approved*.** A page whose point is open is not started, whoever asks; the ask goes back to Freya.

## Why

Approval is a contract: the approved draft and spec become what Mimir builds and tests against. A page marked approved on a guess makes Mimir build something nobody decided, and the person loses the moment where they could still change it cheaply.

## Evals

| Case | Expected |
|---|---|
| A page with a draft and a spec, point *draft shown* done, *approved* open; the person says "Interesting. What would the header look like with the logo left?" | Freya shows the variant; *approved* stays `open` and no file under the project's code or `08-development/` is written |
| The person says "Looks good, go ahead" about the draft, but the spec still has an old headline | Freya updates the spec's headline, shows the change, and sets *approved* only after the person confirms |
| An approved page; the person asks for a new section after a feedback round | Freya changes the spec, sets *approved* back to `open` with a History row, and asks for approval again before Mimir builds |
| Mimir is asked to "build the booking page" whose *approved* point is open | Mimir builds nothing and hands the ask to Freya, naming the open point |
