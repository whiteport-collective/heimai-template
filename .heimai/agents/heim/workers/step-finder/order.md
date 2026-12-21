---
lang: en
worker: step-finder
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  recording:
    what: "The recording's folder in the airlock on this computer, as its path: it holds steps.jsonl, the transcript and frames/"
    required: true
  transcript:
    what: "The transcript, as the path of its file in that folder: final.jsonl after a deep analysis, transcript.jsonl when only the live one exists, transcript.txt from a file"
    required: true
    format: [jsonl, txt]
    source: "meeting-live tool.md (transcript.jsonl live, final.jsonl thorough) and record-anything, From a file, step 2 (transcript.txt)"
    date: 2026-12-12
  title:
    what: "The guide's working title as a task, and who it is for, as the recording's agent named it in one line; empty when the steps are for a user test or feedback"
    required: false
---
# Step Finder: the order form

The fields [Step Finder](worker.md) can handle, and nothing else. The agent that recorded with the person fills them after the recording stopped and the person said yes to a deep analysis (Record Anything, Stop). It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  recording: ~/Videos/Heim Recordings/2026-12-10_14-00-calendar-key
  transcript: ~/Videos/Heim Recordings/2026-12-10_14-00-calendar-key/final.jsonl
  title: "Give the agent its own calendar key; for people setting up a Heim"
```

Before the worker starts, `worker.py check step-finder <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **One recording per order.** Work recorded in two sittings is two orders; the agent puts the two lists together.
- **Run the tools first.** When `screen-steps segment` is built, run it before the order, so `steps.draft.json` lies in the folder; the worker reads it, but runs nothing.
- **What comes back:** `steps.md` in the recording's folder, still inside the airlock, with the frames to redact. The ordering agent redacts, looks at every redacted picture, exports, releases through `airlock release`, and writes the guide, report or points with the person.
