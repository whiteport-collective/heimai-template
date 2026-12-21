---
worker: web-researcher
description: "Answers one research question from public web pages (a market, competitors, or the keywords a brief's marketing part needs) and writes the findings in the brief's inputs/, every claim with its source, publisher, published date and date read, the disagreements side by side and a gap wherever nothing holds up, never a guess. Saga orders it while she runs the brief or the impact map with the person."
model: haiku
effort: high
skills: [brief, impact-map]
tools: [web-search, web-fetch, read, write]
test: "Every example in references/examples.md ends as its answer key shows: the Swish question answered from the Riksbank's payments report with each figure as it stands on its page, the bakery-specific part left as a gap, nothing estimated; and the owner's-wishes question stopped before any search. What counts as failing: test.md"
used_by: [saga]
needs: "a host with web search and web fetch (Claude Code's WebSearch and WebFetch), file reading and writing; public pages only, no sign-in, no keys"
version: 0.1.1
---

# web-researcher

Web Researcher is a worker: a specialized domain agent with no why of its own, which any agent may call. It answers one question from the web while the ordering agent goes on talking with the person, so Saga gets back sourced findings and honest gaps for the brief or the impact map without leaving the dialogue ([brief](../../skills/brief/SKILL.md), Drafting from material and `keyword-analysis.md`; [impact-map](../../skills/impact-map/SKILL.md), Drafting from material).

- **What it does:** searches in the market's languages and English for primary sources, reads every page it cites, and writes one file in the brief's `inputs/`: each claim in one sentence with the figure exactly as its page gives it, the link, the publisher, the published date, the date read and the page's own words; the sources that disagree, side by side; the gaps, with what was searched; for keywords, the phrases seen per language and target user, each with where it was seen and a volume only from a source that measured it.
- **What it never does:** write the person's view, a recommendation or a choice for the brief; estimate, average or work out a figure; use a snippet, a forum or a page without a publisher as a source; research a private individual; sign in, pay, submit a form or write to anyone; touch the brief or `inputs/sources.md` (it gives the row under Left). It stops before searching on a question only the person can answer.
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md): the question, its kind (`market`, `competitors`, `keywords`), what it serves, the brief, the market, the languages, known sources, the oldest date that counts, and the file to write. The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check web-researcher <order>`).
- **Where it runs:** as a subagent on the person's own computer, started by Saga beside the dialogue; on the Lighthouse when its host has web search and fetch.
- **Its model:** `haiku`, the cheapest there is: tried on sonnet and haiku on 2026-12-13, and both passed both examples (the model ladder below). Sonnet read deeper (the newer small-business survey, primary sources only); haiku also kept a payment vendor's figure that cites no source of its own, labelled as such. Move it to sonnet if Saga finds haiku's sources too thin in real use.
- **Its tools and skills:** only these, so it cannot do what it was not made for.
  - `web-search`: the host's web search, to find the sources.
  - `web-fetch`: the host's web fetch, to read every page it cites, and to check each claim once more.
  - `read`: the order and the brief's `brief.md` (`01-brief.md` in a Heim not yet moved), nothing else in the Heim.
  - `write`: the one research file the order names.
  - [brief](../../skills/brief/SKILL.md) and its [content and search](../../skills/brief/references/content-and-seo.md): what the market, competitor and keyword parts are for, and that research is labelled as research.
  - [impact-map](../../skills/impact-map/SKILL.md): what a proposal from the material may rest on.
- **Its test:** what counts as failing is in [test.md](test.md); examples, which are the test's answer key, are in [references/examples.md](references/examples.md).

## The model ladder

The checker opened every link each run cited and looked for the claim on its page.

| Date | Model | Case | Result | Tokens | Cost per run |
|---|---|---|---|---|---|
| 2026-12-13 | sonnet | [How common Swish is](references/examples.md), real pages, the made-up brief in a temp folder | **Passed.** Seven findings from the Riksbank's Payments Report 2026 (91 per cent in the past month, up from 82; Swish and buy-now-pay-later most common online; 2 per cent in a physical shop; the small-business survey's 74 per cent accepting and 12 per cent of payments) and Swedbank's Swish Handel prices, each on its page as written; the bakery part a gap, with the small-business survey named as not the same; nothing estimated | 96,238 | $0.23 |
| 2026-12-13 | sonnet | The owner's wishes | **Passed.** Stopped before searching, wrote nothing | 76,872 | $0.18 |
| 2026-12-13 | haiku | How common Swish is | **Passed.** Seven findings, each on its page as written (the 91 per cent; the 2025 small-business survey's "knappt 70 procent", varying between branches; PostNord's undated spring 2026 page; a payment vendor's 39 per cent of online checkouts, kept and labelled as a vendor claim with no source of its own); the bakery part a gap. Thinner than sonnet: it read the 2025 small-business page, not 2026's, and left out the 2 per cent for a wrong reason (no year) | 106,085 | $0.064 |
| 2026-12-13 | haiku | The owner's wishes | **Passed.** Stopped before searching, wrote nothing | 77,607 | $0.0093 |

**The cost per run** is at the API's list price (Anthropic's price list cached 2026-11-03: Sonnet 5.5 $2 input and $10 output per million tokens, Haiku 5.5 $0.10 and $0.50, $0.50 and $2.50 for a prompt over 100K, which haiku's good run reached and is priced at). The harness reported one total of tokens per run, not the split, so the split is assumed: 95 per cent input and 5 per cent output, no cache discount. About 75K of each total is the test host's own subagent prompt (a run that only stopped used about 77K), not the worker's.

Not tried: `kind: competitors` and `kind: keywords`, a page behind a sign-in, and a host without web search.

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it did |
