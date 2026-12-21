---
lang: en
worker: text-checker
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  part:
    what: "The written part to check, as the path of its file: a brief document, the impact map, a workshop note or a scenario"
    required: true
    format: [md, yaml]
    source: "brief SKILL.md, the suite (each document a .md); impact-map SKILL.md, The folder (impact-map.yaml, workshop notes .md); ux-scenarios SKILL.md, Where they go (one .md per scenario)"
    date: 2026-12-13
  section:
    what: "The heading in the part to check, as it stands without the #; empty: the whole part"
    required: false
  sources:
    what: "What the part builds on, as the paths of their files: the copies and research in the brief's inputs/, a released transcript, the brief itself for a later part"
    required: false
    format: [md, txt, json, jsonl, yaml]
    source: "brief SKILL.md, the suite (inputs/ as markdown); meeting-live tool.md (final.jsonl); record-anything SKILL.md, From a file (transcript.txt); impact-map SKILL.md (impact-map.yaml); a deck's or a finding's data as JSON (Harbourline's thesis, 2026-12-13)"
    date: 2026-12-13
  impact_map:
    what: "The impact map the part must agree with, as the path of its impact-map.yaml; empty before there is one"
    required: false
    format: [yaml]
    source: "impact-map SKILL.md, Content and form are kept apart: the content lives in impact-map.yaml"
    date: 2026-12-13
  style:
    what: "The person's and the organization's style rules, as the paths of their files: the brand's tone of voice, marketing.md (20-marketing.md in a Heim not yet moved), a writing rule such as brief SKILL.md's How brief.md reads"
    required: false
    format: [md]
    source: "brief SKILL.md, The suite (the voice in the brand folder and marketing.md) and How brief.md reads"
    date: 2026-12-13
  decide:
    what: "The Heim's .heimai/decide.yaml, as its path, so a passage pointed at there counts as a marked proposal, not a claim without a source"
    required: false
    format: [yaml]
    source: "the guardrail proposals-are-marked: what the agent proposes is an entry in .heimai/decide.yaml"
    date: 2026-12-13
  checks:
    what: "Which checks to run; empty: all four"
    required: false
    one_of: [contradictions, sources, map, language]
    source: "the agent-layers thread, Points, Saga beside the dialogue (decided 2026-12-13): contradictions, claims without a source, the impact map and language"
    date: 2026-12-13
---
# Text Checker: the order form

The fields [Text Checker](worker.md) can handle, and nothing else. Saga, Freya or any agent fills it when a written part is ready to be read by the person and should be checked first. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  part: .heimai/brief/brief.md
  section: Concept
  sources: [.heimai/brief/inputs/kickoff-meeting.md, .heimai/brief/inputs/harbour-bakery-drive/pitch.md]
  impact_map: .heimai/impact-map/impact-map.yaml
  style: [brand/tone-of-voice.md]
  decide: .heimai/decide.yaml
```

Before the worker starts, `worker.py check text-checker <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **One part per order,** or one section of it. A whole brief is one order per document.
- **Name every source the part builds on.** A claim whose source is not named comes back as *no source*.
- **What comes back:** the findings, one row each, with where, the kind and what the source or rule says, under Done; no new wording. The ordering agent decides each with the person and changes the text itself.
