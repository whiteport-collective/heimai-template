---
lang: en
worker: material-sorter
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  about:
    what: "What the material was fetched for, in one line: the client, the work and the Heim"
    required: true
  markdown:
    what: "The folders of converted markdown to sort, as their paths (a drive-rescuer source's md/, or any docs-to-md output)"
    required: true
  floor_plan:
    what: "The Heim's floor plan, as the path of its heimai.yaml; its structure: lines are where a document may go"
    required: true
    format: [yaml]
    source: "the session lines, The structure is the person's (story 5.20): new documents go where a structure: line says"
    date: 2026-12-15
  rule:
    what: "What the person keeps and leaves out, in their own words, translated into English and quoted, with who said it and when"
    required: true
  dedupe:
    what: "material-dedupe's JSON for this material, as its path; empty: no duplicate-of column, said under Left"
    required: false
    format: [json]
    source: "material-dedupe tool.md, The JSON"
    date: 2026-12-15
  inventories:
    what: "drive-rescuer's inventory.json for each source, as their paths, for Drive's path and date and the personal-data marks; empty: the markdown alone"
    required: false
    format: [json]
    source: "drive-rescuer prompt.md, The inventory"
    date: 2026-12-15
  proposal:
    what: "The placement proposal to write, as its path, outside every folder a structure: line names (usually beside the markdown in the work folder); it must not exist yet"
    required: true
    format: [md]
    source: "the Drive rescue of 2026-12-15: the sorter moves nothing into the Heim, it writes a proposal the ordering agent shows the person"
    date: 2026-12-15
---
# Material Sorter: the order form

The fields [Material Sorter](worker.md) can handle, and nothing else. Viska or Saga, or whoever brought material in, fills it after [drive-rescuer](../drive-rescuer/worker.md) and [material-dedupe](../../tools/material-dedupe/tool.md). It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  about: "The quarry association's shared folders for Quarry Watch's knowledge base; Heim quarry-watch"
  markdown: [C:/tmp/quarry-rescue/association-archive/md, C:/tmp/quarry-rescue/permits/md]
  floor_plan: D:/repos/quarry-watch/.heimai/heimai.yaml
  rule: "Rosa, 2026-12-15: \"Add everything that is new; we choose later what is public.\""
  dedupe: C:/tmp/quarry-rescue/dedupe.json
  inventories: [C:/tmp/quarry-rescue/association-archive/inventory.json, C:/tmp/quarry-rescue/permits/inventory.json]
  proposal: C:/tmp/quarry-rescue/placement-proposal.md
```

Before the worker starts, `worker.py check material-sorter <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **The floor plan must have `structure:` lines.** Without them the worker stops: set them with the person first ([project-setup](../../skills/project-setup/SKILL.md), step 7).
- **Large batches:** one order per source folder, or about 50 documents, keeps a run short; the test run of 2026-12-15 was 10 documents in about 125K tokens, reading included.
- **What comes back:** the proposal, one row per document (where it goes by a structure line, a summary of two or three lines, the flags, what it duplicates) and the questions for what fits no line. The worker moves nothing. The ordering agent writes the overview across all documents (on sonnet), shows the proposal to the person, and moves files only on their yes, in one commit; the last check before the move is the ordering agent's own.
