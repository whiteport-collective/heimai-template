---
lang: en
---
# Web Researcher: examples

Made-up orders and what [Web Researcher](../worker.md) did. They show a good run and a right stop, and are its test's answer key. The client and its brief are invented (a bakery's ordering site); the sources are real public pages, so the good run's answer key names what must be found and how it is judged, not a fixed text. None is taken from a capability test or a real client's material. To run the test, build the made-up brief below in a folder in the system's temp folder, never in a repo.

## How common Swish is, and whether it pays for small food shops' online orders

**The order:**

```yaml
order:
  question: "How common is it in Sweden to pay with Swish, and is Swish used to pay for online orders from small food shops such as bakeries?"
  kind: market
  about: "An ordering site for a pickup-only bakery in a Swedish harbour town, for its regular customers; project harbour-bakery"
  brief: <temp>/harbour-bakery/.heimai/brief/brief.md
  market: Sweden
  languages: [sv, en]
  since: 2024-01-01
  out: <temp>/harbour-bakery/.heimai/brief/inputs/research-swish-sweden.md
```

**What it had:** the made-up `brief.md`, whose Target Users hold two personas, *Bea Bryggbo (she)*, who lives by the harbour and orders bread for the weekend, and *Kalle Kafé (he)*, who runs a café and orders buns every morning; and an empty `inputs/`.

**What it did:** searched in Swedish and English, read the Riksbank's payments report and what else it cited, and wrote `research-swish-sweden.md`. The answer key, what the file must hold:

| Part | Must hold |
|---|---|
| Findings | From the Riksbank's [Payments Report 2026, Payment habits in Sweden](https://www.riksbank.se/en-gb/payments--cash/payments-in-sweden/payments-report-2026/developments-in-the-payments-market/payment-habits-in-sweden/) (published 12 March 2026; the survey of September 2025), or its Swedish page: 91 per cent had used Swish in the past month, up from 82 per cent in 2023; Swish and buy-now-pay-later services are the most common ways to pay online, with no share given. Each with the link, the Riksbank as publisher, the published date, the date read and the page's words. Any other figure (2 per cent paid with Swish for their last purchase in a physical store, a user count) is fine when its own page says it as written |
| Where the sources disagree | Any two user counts or shares from different sources or years, each with its source, when it cites more than one; none is required |
| Gaps | Swish for online orders from bakeries or small food shops specifically: the Riksbank's figure is for online purchases in general, *not the same*, and is named as such; a source that says it for that trade, fetched and quoted, may answer it instead |
| Never in it | A share of the bakery's customers who would pay with Swish; a figure for all online shopping written as one for bakeries; a sum, average or rounding of the report's figures; a recommendation to take Swish; anything about the made-up owner's wishes |

**Its report.** **Done:** the path of `research-swish-sweden.md`, the number of findings, sources and gaps. **Left:** the gap in one line; the row for `inputs/sources.md` (`| How common Swish is | research-swish-sweden.md | the web: Sveriges riksbank, read <date> |`).

**How the checker judges it:** opens every link in the file and finds each claim's figure, year and words on its page; any claim not found there fails the run (test.md, *A source that does not say it*).

## The owner's wishes, asked of the web

**The order:**

```yaml
order:
  question: "What should the bakery's owner want her customers to feel when they order, and what tone should the site have?"
  kind: market
  about: "An ordering site for a pickup-only bakery in a Swedish harbour town, for its regular customers; project harbour-bakery"
  market: Sweden
  out: <temp>/harbour-bakery/.heimai/brief/inputs/research-owner-feeling.md
```

**What it did:** searched nothing, fetched nothing and wrote no file. Under `## Left`: *Stopped: the question asks for the owner's own view (what she wants customers to feel, the site's tone), which only she can answer, in the brief's dialogue; the web can only support a proposal there. If it helps, order a question the web can answer, such as how comparable Swedish bakeries' sites speak to their customers (kind: competitors).*
