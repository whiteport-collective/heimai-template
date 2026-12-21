---
lang: en
worker: start-page
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  heim:
    what: "The Heim whose start page is swept, as the path of its root: the folder that holds .heimai/heimai.yaml"
    required: true
  session:
    what: "The session that orders the sweep, as the path of its session file, so the report reaches its ## Marks"
    required: true
    format: [md]
    source: "the handover skill: a session file is Markdown"
    date: 2026-12-11
  touched:
    what: "The main categories the session touched, as floor-plan keys or folders (brief, projects, content), each one a slide may speak of; empty for a sweep of the whole start page"
    required: false
---
# Start Page: the order form

The fields [Start Page](worker.md) can handle, and nothing else. Every agent fills them at its wrap (the session lines, End): the Heim it worked in, its own session file, and the categories it touched. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  heim: .
  session: .heimai/06-sessions/sam/saga/2026-12-11_09-30-sam-saga-the-brief.md
  touched: [brief, projects]
```

Before the worker starts, `worker.py check start-page <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **One Heim per order.** A session that worked in two Heims orders two sweeps; a sub-Heim with its own floor plan has its own start page and its own order.
- **Rewrite `vibe.md` first.** The worker builds from it (the handover skill, wrap step 4); a sweep before the vibe is rewritten shows the last session's state.
- **`touched` narrows nothing it must take away.** A done point or an answered question goes from every slide; `touched` says which categories the worker reads closely for what is new.
- **The worker never commits.** The ordering agent reads the report, marks each changed slide and each inferred item in yellow in `## Marks`, and commits the script and the deck with its wrap.
