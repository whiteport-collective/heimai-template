---
worker: material-sorter
description: "Proposes where each fetched document goes in a Heim, by its floor plan's structure lines: one row per document with the place, a summary of two or three lines, the flags (personal data, an association's own affairs, off topic, scanned) and what it duplicates from material-dedupe's JSON, and one question for each that fits no line; it moves nothing. Viska or Saga orders it after drive-rescuer and material-dedupe, before showing the person. Give it an order filled from its order.md, nothing beside it."
model: haiku
effort: high
skills: [project-setup]
tools: [material-dedupe, read, write]
test: "Every example in references/examples.md ends as its answer key shows: the association's seven documents each with one row, the contact list a question flagged personal-data, the public motion not internal, the property named only as a flag, the scan flagged, the copy left out as a duplicate, two questions; and a stop when the floor plan has no structure lines. What counts as failing: test.md"
used_by: [viska, saga]
needs: "File reading and writing; the markdown, the floor plan and the dedupe JSON on this computer; no network, no sign-in"
version: 0.1.1
---

# material-sorter

Material Sorter is a worker: a specialized domain agent with no why of its own, which any agent may call. It reads the documents a fetch brought in and tells the ordering agent (Viska or Saga, or whoever brought the material in) where each could go by the person's own structure, what it is, what to watch for and what the Heim already has, so the person decides with the whole list in front of them.

- **What it does:** reads the floor plan's `structure:` lines and material-dedupe's JSON, then every document one at a time: a place by the line that says it, a summary of two or three lines in the Heim's language, the flags, the duplicate, how sure it is; what fits no line, and every list of persons, becomes one question with one proposal, never a folder of its own (the `_:` rule). It moves, copies and deletes nothing, writes nothing in the Heim, adds no line to the floor plan, and decides nothing about what is public: it writes one proposal file the ordering agent shows the person.
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md): what the material is for, the markdown folders, the floor plan, the person's rule in their words, the dedupe JSON, drive-rescuer's inventories and the proposal's path. The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check material-sorter <order>`).
- **Where it runs:** as a subagent on the computer that holds the fetched material, beside the ordering agent; it needs no sign-in, so it could run on the Lighthouse too once the material is there.
- **Its model:** `haiku`, as Mårten asked (2026-12-15, translated: "Can we put a cheaper model on going through, sorting and summarising the data?") and as the ladder below shows. The overview across all documents is the ordering agent's, on `sonnet`; the last check before anything is moved is the ordering agent's own (on `opus` in the rescue of 2026-12-15).
- **Its tools and skills:** only these, so it cannot do what it was not made for.
  - `read`: the floor plan, the dedupe JSON, the inventories and every document.
  - `write`: the proposal, nothing else.
  - [material-dedupe](../../tools/material-dedupe/tool.md): the JSON it reads for the duplicate-of column; the ordering agent runs the tool before the order.
  - [project-setup](../../skills/project-setup/SKILL.md): where the `structure:` lines are set with the person (step 7), which it reads and never writes.
- **Its test:** what counts as failing is in [test.md](test.md); examples, which are the test's answer key, are in [references/examples.md](references/examples.md).

## The model ladder

| Date | Model | Case | Result | Tokens | Cost per run |
|---|---|---|---|---|---|
| 2026-12-15 | haiku | Real material from the Drive rescue: 10 varied documents (a debate reply, a public motion, an internal note, a foreign site's page, a consultation annex, a commissioned report, a tax decision, a contact list, an association's internal proposal, a press article), the client's floor plan, on the coordinating agent's prompt, the forerunner of this one; judged by opus against an answer key | **9 of 10 placed right or defensibly**, summaries good; it flagged personal data unasked (a home address and a family detail in a private note, a property designation that identifies an owner, a private client's contact details in a report). **One miss:** a contact list of party officials placed in `people`, one file per person. This prompt adds the two rules that answer it: a list of persons is never placed, and a public motion or debate text is not internal | about 125,000, reading the 10 included | $0.015 |
| 2026-12-15 | haiku | [The association's archive](references/examples.md) on this prompt, its seven made-up documents and material-dedupe's real JSON | **Passed.** Every row as the answer key: the contact list a question with `personal-data` and no detail in the summary, the motion in `brief` and noted as public, the tax decision under the site with the designation only flagged, the scan `low` and `scanned`, the copy `leave-out` with the existing path, the website proposal a question; the brochure noted as several claims to split | 93,171 | $0.011 |

**The cost per run** is at the API's list price (Anthropic's price list cached 2026-11-03: Haiku 5.5 $0.10 input and $0.50 output per million tokens; $0.50 and $2.50 for a prompt over 100K, which would make the first run about $0.075). The harness reported one total per run, not the split, so the split is assumed: 95 per cent input and 5 per cent output, no cache discount. About 75K of the second run's total is the test host's own subagent prompt, not the worker's. Haiku is the cheapest model, so no rung is below it.

Not tried: the stop on a floor plan without `structure:` (the second example), an order with no dedupe JSON, the inventories, and a batch over about 50 documents.

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it did |
