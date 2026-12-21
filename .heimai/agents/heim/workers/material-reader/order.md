---
lang: en
worker: material-reader
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  about:
    what: "The work the material is read for, in one line: the client, what is being made and the project"
    required: true
  documents:
    what: "The client's documents, as the paths of Google Drive folder downloads (Drive zips the folder and turns each Google Doc into .docx)"
    required: false
    format: [zip]
    source: "docs-to-md tool.md: it reads a Google Drive folder download, a zip of .docx, .pdf and .md files"
    date: 2026-12-13
  sites:
    what: "The client's public sites, as their root addresses; each needs a sitemap.xml, and pages behind a sign-in are not read"
    required: false
  transcripts:
    what: "Meeting transcripts already out of the airlock (released, or exported as text from a meeting service), as the paths of their files"
    required: false
    format: [md, txt, jsonl]
    source: "meeting-live tool.md (final.jsonl), record-anything SKILL.md, From a file (transcript.txt), and the brief's inputs/ kept as markdown (brief SKILL.md, the suite)"
    date: 2026-12-13
  inputs:
    what: "The brief folder's inputs/, inside the Heim's git repo, as its path: each document folder and site gets a folder of its markdown copies under it"
    required: true
  digest:
    what: "The digest to write, as its path, usually <inputs>/digest-<slug>.md; it must not exist yet"
    required: true
    format: [md]
    source: "brief SKILL.md, the suite: inputs/ keeps everything the brief builds on as markdown"
    date: 2026-12-13
  originals:
    what: "The Heim's drive folder on this computer, so the tools keep every image; empty: the text only, and the images left out are counted"
    required: false
  focus:
    what: "The brief's topics to read most closely, when the ordering agent knows which are open; empty: all the same"
    required: false
    one_of: [vision, positioning, business-model, business-customers, target-users, concept, success, alternatives, constraints, voice, look]
    source: "brief SKILL.md, What the brief must cover; brief/references/existing-material.md, step 1 (voice and look if they appear)"
    date: 2026-12-13
---
# Material Reader: the order form

The fields [Material Reader](worker.md) can handle, and nothing else. Saga, or any agent starting a brief, fills it when the person has material (a pitch, notes, an old site, a meeting) and the reading can run while the dialogue goes on. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  about: "The harbour bakery's ordering site; project harbour-bakery"
  documents: [~/Downloads/harbour-bakery-drive.zip]
  sites: [https://harbour-bakery.example/]
  transcripts: [.heimai/brief/inputs/kickoff-meeting.md]
  inputs: .heimai/brief/inputs
  digest: .heimai/brief/inputs/digest-first-material.md
```

Before the worker starts, `worker.py check material-reader <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **At least one of `documents`, `sites` and `transcripts`.** An order with none is refused by the worker.
- **A Google Doc link is not a document:** the person downloads the folder (Drive, right-click, Download) and the zip goes in `documents`.
- **A recording is not a transcript.** It goes through the airlock and Record Anything first; only text that is out of the airlock goes in `transcripts`.
- **What comes back:** the markdown copies under `inputs`, and `digest`, the material sorted into the brief's topics, each point with where it stands, the disagreements and what was not read; under Left, the rows for `inputs/sources.md`. The ordering agent shows the points to the person one topic at a time and asks only about the gaps.
