---
lang: en
worker: meeting-reporter
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  recording:
    what: "The recording's folder in the airlock on this computer, as its path: it holds the transcript, steps.jsonl and frames/"
    required: true
  transcript:
    what: "The transcript with the voices separated, as the path of its file in that folder: final.jsonl after a recording, transcript.txt from a file"
    required: true
    format: [jsonl, txt]
    source: "meeting-live tool.md (final.jsonl, the thorough transcript) and record-anything, From a file, step 2 (transcript.txt)"
    date: 2026-12-12
  voices:
    what: "Each voice's name and role as the person confirmed them, one per voice, as `<the label in the transcript>: <name> (<role>)`; a voice nobody placed is left out"
    required: true
  about:
    what: "What the meeting was about and the project it was held in, in one line, as the person said at the start"
    required: true
  plan:
    what: "The threads the meeting's work lives in, as the paths of their files, so the report can say what in the plan the meeting changed; empty when the meeting was not held in a project's name"
    required: false
    format: [md]
    source: "the thread template, templates/thread/thread.md: a thread is one Markdown file with a ## Points table"
    date: 2026-12-12
---
# Meeting Reporter: the order form

The fields [Meeting Reporter](worker.md) can handle, and nothing else. The agent that ran the meeting fills them after the person said yes to a deep analysis and confirmed the voices' names (Record Anything, Stop and After a meeting, steps 1 to 3). It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  recording: ~/Videos/Heim Recordings/2026-12-11_10-00-ordering-site
  transcript: ~/Videos/Heim Recordings/2026-12-11_10-00-ordering-site/final.jsonl
  voices: "me: Sam (the studio) · Voice 2: Nora (the bakery's owner) · Voice 3: Leo (the bakery's web person)"
  about: The bakery's ordering site, the first version's scope; project harbour-bakery
  plan: [projects/harbour-bakery/tasks/site/ordering-site.md]
```

Before the worker starts, `worker.py check meeting-reporter <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **Confirm the names first.** The guardrail is that the voices' names are confirmed before they go into a report; the worker writes only the names in `voices`.
- **The thorough transcript and the voices come first.** The worker reads what meeting-live's refine step and `screen-steps speakers` (or, until it is built, the transcript's own speaker labels) left in the folder; it runs neither.
- **What comes back:** `report.md` in the recording's folder, still inside the airlock. The ordering agent reads it, washes and releases the pictures and the report through `airlock release`, makes each change under `## The plan updated` in its thread, and orders the Start Page sweep.
