---
lang: en
worker: deep-reviewer
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  repo:
    what: "The checkout of the repo the change is in, as its path on this computer; the worker only reads it"
    required: true
  base:
    what: "The ref the change starts from: a branch, tag or commit, such as origin/main"
    required: true
  head:
    what: "The ref of the change: a branch, tag or commit; the diff base...head is at most 183 changed lines (insertions plus deletions), the largest it has been tested on, so a larger change is split into several orders"
    required: true
    source: "the worker's own model ladder in worker.md: the largest diff it was tested on, the members-csv example in references/examples.md, 166 insertions and 17 deletions; raise it only after a run on a larger diff passes"
    date: 2026-12-13
  answers:
    what: "What the change answers: the spec, the PRD's points or the thread's points, as paths in the repo or quoted in their words"
    required: true
  why_deep:
    what: "Why this change gets the second look: release (to every Heim), guardrail, governance, key-or-access, hard-to-undo"
    required: true
    one_of: [release, guardrail, governance, key-or-access, hard-to-undo]
    source: "the agent-layers thread, the point Upward too: deep-reviewer, 2026-12-13: ordered where a mistake costs most"
    date: 2026-12-13
  tests:
    what: "The command that runs the change's tests, as the repo runs it; empty, the test-run tool finds them"
    required: false
  focus:
    what: "What to look at hardest, in a line, when the ordering agent already suspects something; empty, the whole change"
    required: false
---
# Deep Reviewer: the order form

The fields [Deep Reviewer](worker.md) can handle, and nothing else. An agent that orders work from it reads this form and fills it as well as it can: each field's `what` says what goes there, and its limits say what fits. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  repo: ~/code/club-mailer
  base: origin/main
  head: pc/attachments
  answers: "prd/attachments.md, FR4 and FR5"
  why_deep: key-or-access
  tests: "python -m unittest discover -s tests"
```

Before the worker starts, `worker.py check deep-reviewer <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit. The size of the diff is not a limit `check` can measure: the worker measures it first and stops above 183 changed lines.

- **Order it where a mistake costs most,** as `why_deep` lists: a release to every Heim, a guardrail, governance, a key or access, a change hard to undo. The ordinary review stays the default (Idun's in the Paperclip loop, decision 55); this is the second look on top of it, never instead of it.
- **One change per order,** at most 183 changed lines. A larger change is split by its commits or its folders into several orders; the limit is what the worker has been shown to handle, not a reviewer's rule of thumb.
- **It never approves.** Its report is findings, what it checked and found sound, and what it could not check; the reviewer who ordered it weighs them and decides (decision 58).
- **What comes back:** its final answer, which the ordering agent puts under `## Done` and `## Left` in the order's handover.
