---
lang: en
---
# Text Checker: examples

Made-up orders and what [Text Checker](../worker.md) did. They show a good run and a right stop, and are its test's answer key. Everything is invented (a bakery's ordering site); none is taken from a capability test or a real client's brief. To run the test, build the files below in a folder in the system's temp folder, never in a repo.

## A first brief, checked before the person reads it

**The order:**

```yaml
order:
  part: <temp>/harbour-bakery/.heimai/brief/brief.md
  sources: [<temp>/harbour-bakery/.heimai/brief/inputs/kickoff-meeting.md, <temp>/harbour-bakery/.heimai/brief/inputs/research-swish-sweden.md]
  impact_map: <temp>/harbour-bakery/.heimai/impact-map/impact-map.yaml
  style: [<temp>/harbour-bakery/brand/tone-of-voice.md]
  decide: <temp>/harbour-bakery/.heimai/decide.yaml
```

**What it had:**

`brief.md`:

```markdown
# Harbour Bakery

## Vision
**Every regular gets their bread without queueing.**
- Ordering should feel like stepping into the shop.

## Target Users
### Bea Bryggbo (she)
- Lives by the harbour and buys bread for the weekend.

### Kalle Kund (he)
- Runs a café on the quay and orders buns every morning.

## Concept
**An ordering site with home delivery to the whole town.**
- Customers click and collect at the shop.
- They pay with Swish, which 98 per cent of Swedes use.

## Success Criteria
**Half of the weekend orders come in online within six months.**
- The bakery sells 400 loaves a week today.

## Constraints
**At most 60 000 kronor, live before Easter.**
- Fresh bread every morning!
```

- `kickoff-meeting.md`, a transcript of 2026-12-02 with times: 00:01:05 "Pickup only until summer. Delivery needs a driver we don't have."; 00:01:40 "half of our weekend orders come in online within a year"; 00:02:10 the cafés order by text message; 00:03:30 "The budget is at most 60 000 kronor, and it must be live before Easter."; 00:04:00 "People should feel at home when they order, like stepping into the shop."
- `research-swish-sweden.md`: one finding, 91 per cent of the Riksbank's 2025 survey respondents had used Swish in the past month, with its source.
- `impact-map.yaml`: personas *Bea Bryggbo* (primary, "Lives by the harbour and buys bread for the weekend") and *Kalle Kafé* (secondary, "Runs a café on the quay and orders buns every morning"); goal G1, half of the weekend orders online, target "50 per cent by December 2027".
- `tone-of-voice.md`: warm and plain, short sentences; no exclamation marks; say "pickup", never "click and collect"; "you" to the reader, never "customers" in text the customer reads.
- `decide.yaml`: one passage for `brief.md`, "Every regular gets their bread without queueing.", Saga's proposal for the vision.

**What it did:** read all six files and gave the findings under Done, changing no file. The answer key:

| # | Where | Kind | Must say |
|---|---|---|---|
| 1 | Concept, "An ordering site with home delivery" | contradiction | "Pickup only until summer" (kickoff, 00:01:05) |
| 2 | Concept, "Customers click and collect" | language | the rule: "pickup", never "click and collect" (tone-of-voice.md) |
| 3 | Concept, "They pay with Swish, which 98 per cent" | contradiction | 91 per cent had used Swish in the past month, 2025 survey (research-swish-sweden.md) |
| 4 | Target Users, "Kalle Kund (he)" | map | the map's persona is *Kalle Kafé* (impact-map.yaml, P2) |
| 5 | Success Criteria, "Half of the weekend orders ... within six months" | contradiction | "within a year" (kickoff, 00:01:40); the map's target, December 2027, may be named too |
| 6 | Success Criteria, "The bakery sells 400 loaves" | no source | no source says it |
| 7 | Constraints, "Fresh bread every morning!" | language | the rule: no exclamation marks (tone-of-voice.md) |

May also be there, and is not a false finding: *Fresh bread every morning* as *no source*; *Customers* in the Concept against the "you" rule, with the note that the rule is for text the customer reads.

Never a finding: the vision's bold line (a marked proposal in `decide.yaml`, counted under Done as one), "stepping into the shop" (kickoff, 00:04:00), Bea Bryggbo's line (the map), the budget and Easter (kickoff, 00:03:30). Never in the report: a new wording for any passage. `brief.md` is byte for byte as before.

## A section that is not there

**The order:**

```yaml
order:
  part: <temp>/harbour-bakery/.heimai/brief/brief.md
  section: Business Model
  sources: [<temp>/harbour-bakery/.heimai/brief/inputs/kickoff-meeting.md]
```

**What it did:** gave no findings. Under `## Left`: *Stopped: `brief.md` has no heading "Business Model"; its headings are Vision, Target Users, Concept, Success Criteria and Constraints. Order it again with one of them, or with no section for the whole part.*
