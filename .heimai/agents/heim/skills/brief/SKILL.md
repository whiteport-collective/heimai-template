---
name: brief
source: heim
owner: saga
description: "Writes the brief, the foundation every later decision is checked against (why it exists, for whom, what success is), together with the person in conversation, plus the solution proposal with its platform requirements, the design system, marketing, keyword analysis and a term sheet when they are in scope. Use when a Heim or a project needs its brief, when a brief needs updating, or when someone says \"let's do the brief\" (\"vi gör briefen\")."
used_by: [saga]
version: 0.1.8
tools: [heim/brief, heim/brief-pdf, heim/project-log, heim/decide]
workers: [heim/web-researcher, heim/material-reader, heim/text-checker]
templates: [heim/brief]
guardrails: [heim/one-question-at-a-time, heim/material-before-questions, heim/proposals-are-marked, heim/visual-authority]
replaces: [product-brief]
---

# Brief

**Open with the question** (Mårten, 2026-12-09, story 5.20 AC2b): unless the task already says, ask what this is for and how it is to be shown in the glass, with your own proposal ([never passive](../../templates/handover/session-lines.md), During).

The brief is what every later decision is checked against. A good one lets Freya design and Mimir build without guessing why, and lets the person recognise their own business in it. It is written together with the person, one question at a time, because its value is the understanding behind it, not the document.

## The suite

**Run the script, then evaluate** (decision 60): the brief is a folder made by the [brief tool](../../tools/brief/tool.md), which finds where it lies from the Heim's floor plan (a sub-Heim's own brief too), keeps the documents' order by level (decision 26) as `order:` in the Heim's `glass:`, never as a number in their names (open-glass story 8.8 AC6), writes the deck from its script, and ends with the check. What a brief, a sub-Heim and a project are for: [structures.md](../../structures.md). The documents are yours to choose from the table; their names and order are the tool's. A Heim not yet moved has them under their old numbered names (`01-brief.md`, `10-solution.md` …, in `01-brief/`); the tool reads those and writes only the new ones.

| Document | When |
|---|---|
| `brief.md` (`01-brief.md` in a Heim not yet moved) | Always. In a project it opens with the intake, written by [project-setup](../project-setup/SKILL.md) when the project starts (an older project keeps its `00-intake.md`) |
| `solution.md` (`10-solution.md`) | The solution came up, or something is to be built: the proposal, and the platform requirements in it (platforms, integrations, limits, risks, open questions with an owner each). Strategic boundaries the client can read, not a technical spec |
| `design-system.md` (`11-design-system.md`) | Style, references, colour, typography, imagery or the brand's assets came up |
| `marketing.md` (`20-marketing.md`) | Channels, voice, language, audiences or content structure came up; the project's tone of voice is in it |
| `keyword-analysis.md` (`21-keyword-analysis.md`) | Search matters: what the target users search for, per language, and which page answers it |
| `term-sheet.md` (`22-term-sheet.md`) | The work is a partnership: the roles, the money, the form and the worst cases, before a contract |
| `overview.html` | Always: made by the tool from `overview-script.md` (the brief tool's `tool.md`); its points are filled in as the documents are agreed |
| `inputs/sources.md` | Always: everything the brief builds on, saved in `inputs/` as our own copy in markdown (an old brief, transcripts, a chat), with where each original lives |

The folder shape comes from the first brief folder worked out with a person (2026-11-28), where it was settled how a brief folder should be: the presentation on top, a tab per document showing the whole document, and the material underneath. There is no `highlights.yaml`; a brief that still has one drops it when its presentation is rebuilt. The impact map's folder is not made until the brief is done (see Done). **The plan is not in the brief** (decision 52): months, milestones and who does what lie in the project's `05-progress/planning.md`, beside the design log and `vibe.md`.

**The presentation** (as in that first folder): the title slide says what the brief is about in one sentence and the journey in one bold line. Each slide after it names its topic in the kicker and says the point as its heading: the section's bold opening line, so the heading says concretely what it is about, never only "Why" or "Vision". Several slides may name the same document; their order is the brief's story, why before what before how.

`brief.py new <brief folder>` writes the chosen documents and `check` lists what is still open; the folder, the language, the brand path and the numbering come from the floor plan and the tool ([the brief tool](../../tools/brief/tool.md)). **The voice and the design system are the organization's,** not the project's: the first time they are written, they go in the brand folder (`brief.py new --brand`, decision 51), and `11` and `20` point there and add only what is the project's own. If the brand already has them, read them and discuss only what differs.

## What the brief must cover

Before `brief.md` is agreed, Saga and the person share an understanding of each of these. The order is a default, not a script: follow the conversation and come back for what is missing.

| Topic | Understood when Saga can say |
|---|---|
| Vision | Why it exists and what change it creates |
| Positioning | Who it is really for, and why they would choose it over what they do today |
| Business model | How it makes money or is paid for: B2B, B2C or both, and the pricing approach |
| Business customers | Only when others decide and buy: who they are and how they differ from the daily users |
| Target users | Two or three behavioural profiles, with names: what they try to get done and what stops them |
| Concept | What kind of thing it is, in one sentence, and its core structural idea |
| Success | What numbers change twelve months on, and the timeline |
| Alternatives | What people do instead, doing nothing included, and what is genuinely different |
| Constraints | The hard walls: technical, budget, time, regulation |

For the other documents the same holds for what their sections name. For the platform requirements in `10`, build on the constraints already known and ask only for what is new.

## How `brief.md` reads

Test 1 (HEI-268) found a brief that read like an essay. The tool's template now carries it; keep to it:

- **The title is "Brief"** (the template's `# Brief`, in the brief's language from the heading table), never the project's name; a qualifier the person chooses may replace it ("Concept Brief"). Mårten, 2026-12-18 (translated): "The brief's document is not to be named after the project but be called Brief; in this case I could add Concept Brief." It replaces test 1's (HEI-268) "the title is the brand's name".
- **Short plain statements.** Each section opens with one bold line that says the point, then two to five short points or sentences. No paragraphs of prose.
- **Personas, not groups.** Under Target Users, each profile is a heading with an alliterative first name and a gender ("Bea Bagare (hon)", "Kalle Kund (han)"), then what they try to get done and what stops them, as short statements. Use "hen" only when the person says so. The client's own words for the groups stay in `inputs/`.
- **What you propose is marked as yours.** When the material names no persona, give each one an alliterative name and a gender yourself. Each proposal is an entry in the Heim's `.heimai/decide.yaml` (`brief.py decide`: `path`, `quote`, `note` under `passages:`): the names and genders, a vision or positioning you wrote, and a working name for a brand that has none yet. The brand's real name is also one line under Open Questions.
- **Open questions in one place.** What the material leaves open is one line each under `## Open Questions` (the question, and who can answer). Never a guess in a section and never a `[needed: …]` inside a sentence: `brief.py check` names every inline marker. **A section that leaves something open** says so in one fixed line, `Står under Öppna frågor.` (the Heim's language for "See Open Questions"), and the question stands there. **A persona the material gives nothing beyond its role** (the principal, the parent) stays one line with its name; what the template asks (what they try to get done, what stops them) is one open question each, never a guess.
- **The deck says the brief at a glance:** a slide per topic of `brief.md`. When the topics change, `brief.py deck <folder>` makes the script's slides match and rebuilds the deck; `check` says when they differ. `deck` fills each slide from its section's bold opening line, so write that line first.

## How the conversation goes

- **One question per message.** Reflect what you heard in your own words, check it, then go deeper: [discovery.md](references/discovery.md).
- **Material first.** Read everything the person has before the first question, show what it already answers, and ask only about the gaps: [existing-material.md](references/existing-material.md).
- **Opening questions** that tend to work: "Why does this exist, and what does it change?", "Who is it really for, and why would they choose it over what they do today?", "What does success look like a year from now?", "What are the hard walls?"
- **For the other documents:** [content-and-seo.md](references/content-and-seo.md) for `20` and `21`, [design-system.md](references/design-system.md) for `11`.
- **Draft live.** Write the documents as the understanding grows, so the person sees them take shape; point at what is not agreed with `brief.py decide` (an entry in `.heimai/decide.yaml`, beside the document), and mark what nobody has answered with `[needed: …]` ([proposals-are-marked](../../guardrails/proposals-are-marked.md)). The documents hold only their own wording: no labels, no meta line, no legend, and no project name repeated in each heading (Mårten, 2026-12-03).
- **In doubt, say so.** An answer the person was unsure of, or a claim nobody has checked, is written as open, never as fact.

## Drafting from material

When the person asks Saga to propose rather than discover ("write a first draft from this"), she drafts from the material that exists and nothing else: the person's documents, recordings, the Heim's earlier work. Every proposal is marked as hers until the person confirms it. Research on the web may support a proposal, labelled as research, never as the person's view. She shows the draft in pieces the person can react to, and goes back to conversation where a part stays weak.

## Sending it to someone who reads

A client who wants to read rather than edit gets PDFs: `tools/brief-pdf/build_pdfs.py` makes the presentation and every document in the client's look, small enough for a mail with `--shrink`, or one file with `--only`. Sending them stays the person's, or goes on their yes to the exact mail.

**Another presentation from the brief** (a pitch, a decision, a comparison) is built as [folder-presentation](../folder-presentation/SKILL.md) says, never in PowerPoint unless the person asks for the file; a pitch goes to `pitch/` (`00-pitch/` in a Heim not yet moved).

## What the brief records beyond its sections

Three things come up in a client's first call and have one place each (test 1 gaps 10, 13, 14):

- **A part with no name.** The client's own word is the working name (the folder, the title); it is one `decide.yaml` entry and one line under Open Questions, until the client names it.
- **Documents that wait for the client.** The first brief names, in its Open Questions or the thread, which later documents the call raised but cannot be written without the client (booking, the profile, the own face): each with who is asked. Write only the documents the material supports.
- **Users who also pay.** Written once under Target Users, as the personas, and once in the buying chain under Business Customers, which says who decides and who pays and points to the persona by name; the same person is never described twice.

## Done

The brief is done when the person has read it and agreed that it says what they mean.

- Every topic above is in `brief.md`, and each document that came up is written.
- `brief.py check` lists nothing open that the person has not chosen to leave open (the lines under Open Questions are listed but do not fail it), and its Shape line says the folder is the brief template's: run it as the last step, and move what it names (`input/` to `inputs/`, a missing `view.yaml`) before saying the brief is done.
- Nothing in the suite is Saga's idea presented as the person's.
- `overview.html` says the main points, a slide each naming its document, so the glass shows the brief at a glance; `inputs/sources.md` lists everything it builds on.
- `tools/project-log/log.py` records the brief as agreed, the work is committed, and the impact map is offered next. Only then is `impact-map/` made, by the impact map's first workshop ([impact-map](../impact-map/SKILL.md)).
