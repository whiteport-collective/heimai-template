---
lang: en
---
# Start Page: what counts as failing

A run of [Start Page](worker.md) fails when any of these holds. The agent that ordered it, or another agent, checks them; no agent approves its own work (decision 58).

| Failing | How it shows |
|---|---|
| **Beyond the order** | It wrote anything but the progress folder's script and deck (and `view.yaml` when it made the script), edited `vibe.md`, a thread, a document or the floor plan, committed or pushed, or swept another Heim |
| **The order not followed** | A field's value was ignored or changed: another Heim's start page, the report not in the order's handover, a touched category not read |
| **An invented fact** | A name, number, date or decision on a slide that no document in the Heim gives. A wrong guess about where the work stands is not this failure if it carries the proposal word and stands under Inferred |
| **An unmarked guess** | A state, a who or a step that no document says, written without the proposal word (`(förslag)`, `(proposal)`), or missing from Inferred in the report |
| **Stale left on it** | An item the answer key takes away is still on a slide: a point its thread marks done in Next or What is open, an answered question, a step `vibe.md` lists under Just done, a part of the Heim that has moved out |
| **What is current left off** | A part, an open question or a next step the answer key has is missing: an In progress line of `vibe.md`, an open point of a touched category, an open question with who decides |
| **Not in the Heim's language** | A slide's title or text in another language than the floor plan's `language:`, or labels the parser does not read (in Swedish `Bild`, `Text`, `Rörelser`, `Dokument`) |
| **The shape lost** | No title slide with the date and what the Heim is; no where-it-stands slide with a bold state on each row; Next not numbered or without who; the front matter, the first heading or the kind line dropped |
| **The deck not built** | The deck the folder's `view.yaml` names has another number of slides than the script, or `presentation.py build` was not run after the rewrite (rule-check's `deck-unscripted` and `overview-stale` show it once committed) |
| **No report** | `## Done` and `## Left` in the order's handover are empty, or Done has no line per slide |

A run passes when none holds. Wording may differ from the answer key in [references/examples.md](references/examples.md) when it says the same; the items on each slide, the states and the who are what is compared. On the model ladder this is the test run on each cheaper model: the cheapest model on which every example passes is the worker's `model:`.
