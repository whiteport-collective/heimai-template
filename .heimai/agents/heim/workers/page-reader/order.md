---
lang: en
worker: page-reader
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  source:
    what: "The film of the document (a video file) or the folder of photos or frames, as its path on this computer"
    required: true
  work:
    what: "A new folder for the chosen pages, as its path: not under original/, and not one that already holds a scan"
    required: true
  out:
    what: "The Markdown file the text is written to, as its path where the person wants it (in the project, or in their folder); a file that does not exist yet"
    required: true
    format: [md]
    source: "document-scan SKILL.md, How, step 4: the text is saved as Markdown where it belongs"
    date: 2026-12-12
  pages:
    what: "How many pages or spreads the material shows, as a number, when the person knows it; the pick is checked against it before reading"
    required: false
  about:
    what: "What the document is (a title and author, a whiteboard from a meeting, a sign), in one line, for the text's source line"
    required: false
---
# Page Reader: the order form

The fields [Page Reader](worker.md) can handle, and nothing else. An agent that orders work from it reads this form and fills it as well as it can: each field's `what` says what goes there, and its limits say what fits. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  source: ~/Pictures/rye-booklet.mp4
  work: ~/scans/rye-booklet-pages
  out: projects/bakery/sources/winter-breads.md
  pages: 3
  about: "Winter Breads, a recipe booklet from the bakery"
```

Before the worker starts, `worker.py check page-reader <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **Give `pages` when the person knows it.** With it, a pick that does not match stops the worker before it reads, so a page filmed only mid-turn is filmed again instead of missing from the text. Without it, the worker reads what the pick gives and lists the dropped frames.
- **Not for text that already exists digitally** (a screenshot of a file, a PDF with text): take the source instead (the skill's When).
- **What comes back:** the text in `out`, in reading order, with a source line and the doubtful places marked; under `## Left`, the pages to film again. The ordering agent tells the person.
