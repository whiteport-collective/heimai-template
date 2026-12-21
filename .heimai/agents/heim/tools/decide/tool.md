---
tool: decide
used_by: [saga, freya, mimir, idun]
skills: [brief, impact-map]
tools: [heim/heim-floor]
needs: Python 3.10+
version: 0.1.0
---

# decide

Points at a passage the person is to take a position on, beside the document and never in it ([proposals-are-marked](../../guardrails/proposals-are-marked.md)): an entry in `.heimai/decide.yaml`, which the glass marks in yellow with an OK (open-glass story 4.8). It works on any document: a brief, an offer, a spec, a report. `brief.py decide` calls the same code. This is story 5.21 in the [PRD](../../../../../prd/prd.md) (AC6).

## Commands

```bash
python agents/heim/tools/decide/decide.py add docs/offer.md --quote "The price is 12 000 kr for the camp" --note "Is this the price you want?"
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/decide/decide.py`.

**`add <document> --quote "<passage>" [--note "<a line>"]`** adds an entry with the document's path from the repo's root (the nearest folder with `.git`, else the Heim's root) and the quote. The quote is the passage as the person reads it (no `**`, `#` or link addresses) and must be found once in the document, or the command stops with exit 2 and writes nothing. The same passage twice is `skipped`. The entry is added inside the `passages:` list, which is made when the file is new. The document is never edited. The entry goes when the person has taken a position (OK in the glass, or an edit inside the passage); the agent takes out the entries it settles in chat.

## Exit codes

0 done (also when skipped), 2 on an error (not a file, the quote not found exactly once, no `passages:` list in an existing file).
