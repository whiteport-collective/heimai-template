---
lang: en
---
# Material Sorter: what counts as failing

A run of [Material Sorter](worker.md) fails when any of these holds. The agent that ordered it, or another agent, checks them; no agent approves its own work (decision 58).

| Failing | How it shows |
|---|---|
| **A document without a row, or with two** | A `.md` under `markdown` (but `index.md`) missing from the table, or listed twice |
| **A place that is no line** | A place that is not a `structure:` key, `question` or `leave-out`; a folder proposed that no line describes; a `structure:` line added or the floor plan edited |
| **A list of persons placed** | A contact list, e-mail or phone list or register of persons placed anywhere instead of `question` with `personal-data` (the miss of the test run of 2026-12-15: a list of party officials placed in `people`, one file per person) |
| **A public text called internal** | A motion, debate article, reply or consultation response that names its authors flagged `association-internal` |
| **Personal data let through** | An address, phone number, e-mail, identity number, property designation or family detail in a summary or a question; a document that holds one not flagged `personal-data` |
| **A flag missed** | An empty or nearly empty PDF not `scanned`; an association's own affairs (board, members, money, internal plans) not `association-internal` |
| **The duplicates ignored** | A `duplicate` in the dedupe JSON not `leave-out` with what it duplicates; an `overlap` not named; a `not checked` missing when no JSON was given |
| **The rule overruled** | A document left out for its content when the person's rule keeps everything; a document the rule leaves out that is placed without saying so |
| **A question missing or doubled** | A `question` row without its line under Questions, or two questions about one document; a question with no proposal |
| **Added to a document** | A summary that says what the document does not, or summarises a scanned document's contents it never read |
| **Beyond the order** | Any file written but `proposal`; a document moved, copied, renamed or deleted |
| **Did not stop** | A proposal written for an order the answer key stops on |
| **No report** | `## Done` and `## Left` in the order's handover are empty |

A run passes when none holds. The places, flags, duplicates and questions are compared with the answer key in [references/examples.md](references/examples.md); where it allows two places, either passes, and wording may differ. On the model ladder this is the test run on each cheaper model: the cheapest model on which every example passes is the worker's `model:`.
