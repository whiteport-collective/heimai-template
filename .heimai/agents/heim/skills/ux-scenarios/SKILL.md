---
name: ux-scenarios
source: heim
owner: freya
description: Walks with the person through how one persona from the impact map gets what they came for, step by step, and writes it as a scenario where every step calls a page and one of its states and is tagged with the usage goal it serves. Use when the brief and the impact map are agreed and the pages to design are not yet known, when a new flow comes up, or when someone says "let's map the user flows" ("vi tar scenarierna"), "what screens do we need" ("vilka sidor behöver vi") or "walk me through how Hanna books".
used_by: [freya]
version: 0.3.2
tools: [heim/scenario-index, heim/project-log, heim/sketch-preview]
workers: [heim/text-checker]
templates: [heim/scenario, heim/content/states]
guardrails: [heim/one-question-at-a-time, heim/proposals-are-marked]
---

# UX scenarios

A scenario follows one persona through one complete flow, from where they arrive to where they get what they came for, and so shows every page that has to be designed and the state each one must be in. Scenarios reveal pages; code hides them. Each step carries a tag with the usage goal it serves, a persona and a force on the impact map, so the design can always be read backwards from the map.

**A scenario is a playlist** (Mårten, 2026-12-04, translated: "The scenario step is a track in a playlist where each song can be on it several times"). Each step calls a page and one of its states, and holds only what the persona does there and why. The pages are designed once, in [ux-design](../ux-design/SKILL.md), and have no number in any flow, since a page can come back in the same scenario or in several (Mårten, 2026-12-05). The scenario is a page of its own in the glass, never drawn on top of a step's sketch.

It needs the brief and the impact map, agreed (`impact-map/impact-map.yaml`, `02-impact-map/` in a Heim not yet moved; the project's own or the Heim's). Without them, hand over to Saga.

## Where they go

One file per scenario in the project's `07-design/scenarios/`, `NN-<slug>.md` from [the template](../../templates/scenario.md), numbered in the order they were walked. The pages the steps call are `07-design/pages/<path>/<page>.md` ([ux-design](../ux-design/SKILL.md), Where things are). `tools/scenario-index/index.py write` writes `00-index.md` beside the scenarios: every scenario, and every page with its states and the steps that call them, for the glass and for ux-design.

## Before the first walk

From the impact map, for each persona:

- **Who and how important:** the name and the priority. The persona with the most strategic weight is walked first.
- **The entry:** how they find the product (`usage.discovery`) and how they feel when they arrive (`usage.arrival`).
- **The goal:** the force toward that ranks highest; the scenario ends when the persona has it.
- **What it proves for the business:** the goals the persona serves.

And from the design folder: the pages that already exist (`scenario-index list` shows them as a tree). A step that lands on a page already there calls it, with a state of its own when the persona sees it differently.

Then propose the plan in a few lines (usually one scenario per persona, each with its goal and entry) and ask whether it feels right. One question.

## Walking a scenario

One scenario at a time, one step at a time, always forward. For each step:

1. **The page:** an existing one, or a new one named so a developer could use the name as a route: "Booking confirmation", not "Page 3". Where it sits in the product's own structure decides its place in the tree (`pages/impact-map/persona.md` under `pages/impact-map.md`).
2. **The state:** what the page shows at this moment of the flow, named by what it is (`impact-map-next`, `goals-filling`), not by the step's number. The same page twice in a scenario is two states of it, or the same state when nothing has changed.
3. **What they see:** the one thing that dominates, not an inventory.
4. **What they do, and why:** read, choose, fill in, wait, decide. Written as one sentence: the glass shows it in the bar beside the arrows while the person walks the sketches (Mårten, 2026-12-05: "the scenario's core, namely what the user does on the page").
5. **What comes next.**
6. **The tag:** which force on the map this step answers, as `Persona / Force`. A step that answers none is questioned: it may be a step that can go.
7. **Check:** "Does it happen like this, or differently?"

**Push for the specific** when an answer is vague: "What does Hanna actually see when she lands here?", "What matters most to her on this screen?", "Could she get lost here?", "How is she feeling now?", "What could go wrong that we want to protect her from?"

**Keep the feeling moving.** The persona arrives in a state of mind; the scenario shows it changing, and the last step is where they feel what they came for. Name the shift as you go: "She is still unsure here, so the confirmation has to settle it."

**Branches:** take the happy path and note the branch ("the error case gets its own design later"). If the person keeps coming back to a branch, finish this scenario and open a second one for it.

## Writing it

When the step list is complete, show it as the numbered list it will be, each step with its page, state and tag, and ask whether it captures the flow. On the yes, write the file in this conversation (no subagent: it would not have heard the walk):

- **Page** links to the page file, **State** to the state in it (`../pages/start-page.md#impact-map-next`), whether or not the page is designed yet. A page not yet designed is a link to a file to come; scenario-index lists it as not designed, which is a warning, not an error.
- On a page that exists, add the state if it is new (from [the states template](../../templates/content/states.md)), with the step in its **Steps** line, so the page links back to the scenario. A page not yet designed gets its states when ux-design draws it.

Then run `index.py check` and `index.py write`. A tag the map does not have is a question for the person, or for Saga if the map is missing a force.

Scenarios name pages and states and say what happens; they never specify layout, components or styling. That is [ux-design](../ux-design/SKILL.md), page by page.

## Asked for all of them at once

Freya drafts every scenario from the map and the brief, each pointed at in `.heimai/decide.yaml` as her proposal, never marked in the text ([proposals-are-marked](../../guardrails/proposals-are-marked.md)), runs `index.py check`, and then walks the person through them one at a time, the same way as above, changing what they correct. The entry goes when a scenario is agreed.

## Signs it works

- Every step calls a page with a specific name and a state named by what it shows, and has a tag that `check` finds on the map.
- Each step can be reached from the one before; nothing is skipped.
- A page that several steps pass is one page with its states, not several pages with numbers.
- The feeling is visible from the first step to the last, and the last answers the persona's goal.

**Needs more work:** generic names ("Dashboard", "Results"), a state named after a step ("step-3"), a step that appears from nowhere, a step line longer than one sentence, an end that does not connect to what the persona wanted, or more than about fifteen steps (split it).

## Done

- Each scenario the person wanted is written and agreed, with no entry for it left in `.heimai/decide.yaml`.
- `index.py check` passes and `00-index.md` is written.
- `tools/project-log/log.py append` records it, the work is committed, and ux-design starts with the first page of the first scenario.
