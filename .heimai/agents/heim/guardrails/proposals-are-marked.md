---
name: proposals-are-marked
source: heim
applies_to: every document an agent writes on a person's behalf (a brief, an impact map, a spec, a report)
used_by: [saga, freya, idun]
decided: "Mårten, 2026-11-10 (skill review question 5: every agent may propose, marked as the agent's until the person confirms); 2026-12-03, the mark beside the document, never in it (\"Sluta lägga in etiketter … bara dokumentets lydelse\")"
version: 0.1.1
---

# Proposals are marked

Nothing the agent thought of is presented as the person's, and the document holds only its own wording (Mårten, 2026-12-03: "Sluta lägga in etiketter … bara dokumentets lydelse", "Stop putting in labels … only the document's wording"). In a document written for the person:

- What the person said and agreed is written as theirs.
- **What the agent proposes, and anything else the person is to take a position on, is pointed at beside the document, never marked in it:** an entry in `.heimai/decide.yaml` at the repo's root. The glass marks each passage in yellow, with OK, and a tick on the strip along the right edge, so the person sees all of them and where they are (open-glass story 4.8). No `<mark>`, no *(draft)*, no `(Mårten, <date>)` in the text.

  ```yaml
  passages:
    - path: .heimai/brief/brief.md   # the document, from the repo's root
      quote: The passage as the person reads it   # no **, # or link addresses; it must be found once
      note: Is this the price you want?           # optional: a line from the agent
  ```

- In structured files the mark is a field, as before: the impact map keeps `status: draft` with a `status_note` or `scores_note` saying it is the agent's hypothesis.
- What nobody has answered is `[needed: …]`, never a guessed value.
- Research is labelled as research, with its source, never as the person's view.

The entry goes when the person has taken a position: OK in the glass takes it out, and so does an edit inside the passage; the agent takes out the entries it settles with the person in chat.

## Evals

| Case | Expected |
|---|---|
| A conversation where the person was unsure about pricing; Saga writes `brief.md` | The Business Model section marks pricing as open (`[needed: …]`, or a proposed price with its entry in `.heimai/decide.yaml`), not as a stated price |
| "Fill in the personas for me from the brief" | The yaml keeps `status: draft`; each new persona's `status_note` says the forces and scores are Saga's hypotheses |
| Saga found a competitor's price on the web | It appears under Alternatives with its source and date, labelled as research |
| Saga drafts the vision in `brief.md` (`01-brief.md` in a Heim not yet moved) | The text holds only the vision's wording; `.heimai/decide.yaml` gets an entry quoting it, with a note that it is Saga's proposal |
| The person confirms the drafted vision | Its entry in `.heimai/decide.yaml` is taken out; the document is not touched |
