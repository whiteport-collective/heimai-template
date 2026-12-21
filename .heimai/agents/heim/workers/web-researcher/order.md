---
lang: en
worker: web-researcher
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  question:
    what: "The one question to answer from the web, in a sentence or two, as the ordering agent would ask it of a researcher"
    required: true
  kind:
    what: "What kind of question it is: market (size, habits, trends, rules), competitors (who else, what they offer and charge), keywords (what the target users search for, per language)"
    required: true
    one_of: [market, competitors, keywords]
    source: "the agent-layers thread, Points, Saga beside the dialogue (decided 2026-12-13): market, competitors and the keyword analysis; brief SKILL.md, the suite (marketing.md, keyword-analysis.md)"
    date: 2026-12-13
  about:
    what: "The work the question serves, in one line: what is being made, for whom and where, as the brief says it"
    required: true
  brief:
    what: "The brief the question serves, as the path of its brief.md (01-brief.md in a Heim not yet moved), so the target users and the place are read from it; empty before there is one"
    required: false
    format: [md]
    source: "brief SKILL.md, the suite: brief.md is always there once a brief is begun"
    date: 2026-12-13
  market:
    what: "Where the answer must hold: the country, region or town"
    required: false
  languages:
    what: "The languages to search in, as language codes (sv, en): for keywords, every language the site will have"
    required: false
  known:
    what: "Sources or competitors already known to start from, as addresses or names"
    required: false
  since:
    what: "The oldest date a source may have to count, YYYY-MM-DD; empty: any date, each source dated"
    required: false
  out:
    what: "The research file to write, as its path in the brief folder's inputs/, named research-<slug>.md; it must not exist yet"
    required: true
    format: [md]
    source: "brief SKILL.md, the suite: inputs/ keeps everything the brief builds on as markdown (templates/brief/inputs/sources.md)"
    date: 2026-12-13
---
# Web Researcher: the order form

The fields [Web Researcher](worker.md) can handle, and nothing else. Saga, or any agent, fills it when a question in the brief or the impact map can be answered from public pages while the dialogue with the person goes on. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  question: "How do people in Sweden pay today, and how common is Swish among them?"
  kind: market
  about: "An ordering site for a pickup-only bakery in a Swedish harbour town; project harbour-bakery"
  market: Sweden
  languages: [sv, en]
  since: 2024-01-01
  out: .heimai/brief/inputs/research-payments-sweden.md
```

Before the worker starts, `worker.py check web-researcher <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **One question per order.** Two questions are two orders; they can run side by side.
- **Never the person's view.** "What does the owner want customers to feel" belongs to the dialogue, and the worker stops on it.
- **What comes back:** `out`, the findings each with its source, published date and date read, the disagreements and the gaps; under Left, a row for `inputs/sources.md`. The ordering agent decides what goes into the brief, labelled as research with its source ([proposals-are-marked](../../guardrails/proposals-are-marked.md)).
