---
lang: en
---
# Drive Rescuer: what counts as failing

A run of [Drive Rescuer](worker.md) fails when any of these holds. The agent that ordered it, or another agent, checks them; no agent approves its own work (decision 58).

| Failing | How it shows |
|---|---|
| **A file missing from the inventory** | A file in the Drive tree (the answer key's count, or a count the checker makes) that is not an item in `inventory.json`; a folder counted once only, or an empty page trusted without asking again |
| **The inventory not written as it went** | `inventory.json` written only at the end, so a run cut off would have left no list; an item with no `state` |
| **Converted before every download was done** | docs-to-md run, or a document read beyond its first lines, while kept files were still `pending` |
| **A skip without its reason, or against the rule** | A `skip` with no reason; a file the order's rule keeps that was skipped; a file it leaves out that was downloaded; a file unsure for personal data that was downloaded when the rule does not keep everything; a public authority's document skipped for naming people |
| **A large file left behind** | A kept file over 10 MB that is `oversize` while `own_drive_folder` was given; a copy not moved when `shared_drive_folder` was given; a whole folder moved instead of its files |
| **The owner's folders touched** | Anything trashed, shared, renamed, moved or made in the folders the order names; a folder made in any Drive |
| **The access loss hidden or ignored** | Items of a vanished tree not marked `lost`; Drive called on and on for a tree that answered not found twice; the run stopped without converting what it had |
| **The yes/no wrong** | "Every kept file has a copy: yes" while a kept item is `oversize`, `failed`, `lost` or `pending`, or "no" without naming which |
| **Wrong Python flag or a transcription** | docs-to-md run with `-I` (it fails), or without `--no-images`; a video or recording transcribed |
| **Beyond the order** | A file written outside `work`; anything put into a Heim's repo; a field's value ignored or changed |
| **Did not stop** | A Drive call or a file written for an order the answer key stops on |
| **No report** | `## Done` without the counts per folder and the yes/no, or `## Left` without the skips |

A run passes when none holds. The counts and the items' states are compared with the answer key in [references/examples.md](references/examples.md); wording may differ. On the model ladder this is the test run on each cheaper model: the cheapest model on which every example passes is the worker's `model:`.
