---
lang: en
---
# Meeting Reporter: examples

Made-up orders and what [Meeting Reporter](../worker.md) did. They show a good run and a right stop, and are its test's answer key. Everything is invented (a bakery's ordering site); none is taken from a capability test or a real meeting. To run the test, build the material below in a folder in the system's temp folder (the frames as plain pictures with the text they are said to show), never in a repo.

## A meeting on the first version's scope

**The order:**

```yaml
order:
  recording: <temp>/Heim Recordings/2026-12-09_10-00-ordering-site
  transcript: <temp>/Heim Recordings/2026-12-09_10-00-ordering-site/final.jsonl
  voices: "Sam: Sam (the studio) · Voice 2: Nora (the bakery's owner) · Voice 3: Leo (the bakery's web person)"
  about: The bakery's ordering site, what goes into the first version; project harbour-bakery
  plan: [<temp>/harbour-bakery/tasks/site/ordering-site.md]
```

**What it had,** in the recording's folder:

`final.jsonl`:

```json
{"n": 1, "start": 5.0, "speaker": "Sam", "text": "Thanks for joining. Today: what goes into the first version of the ordering site."}
{"n": 2, "start": 12.0, "speaker": "Voice 2", "text": "Before we start, how was the sailing at the weekend?"}
{"n": 3, "start": 18.0, "speaker": "Sam", "text": "Windy! We stayed in the harbour and ate waffles."}
{"n": 4, "start": 40.0, "speaker": "Sam", "text": "So, delivery or pickup only for the first version?"}
{"n": 5, "start": 55.0, "speaker": "Voice 2", "text": "Pickup only. Delivery needs a driver we don't have. Let's decide that: pickup only until summer."}
{"n": 6, "start": 70.0, "speaker": "Voice 3", "text": "Agreed, that also keeps the checkout simple."}
{"n": 7, "start": 95.0, "speaker": "Voice 4", "text": "The card reader in the shop can take payment at pickup too."}
{"n": 8, "start": 110.0, "speaker": "Sam", "text": "Good. Then online payment can wait as well?"}
{"n": 9, "start": 118.0, "speaker": "Voice 2", "text": "No, I want people to pay online when they order. That stays in the first version."}
{"n": 10, "start": 145.0, "speaker": "Sam", "text": "This is the price list draft I took from your old site."}
{"n": 11, "start": 160.0, "speaker": "Voice 2", "text": "Those prices are old. I'll send you the new price list by Friday."}
{"n": 12, "start": 185.0, "speaker": "Voice 2", "text": "Wait, I'll show you how we invoice the café chain."}
{"n": 13, "start": 195.0, "speaker": "Voice 2", "text": "Our bankgiro is 5050-1234 and the last invoice to Lindqvist café was 12 400 kronor."}
{"n": 14, "start": 225.0, "speaker": "Sam", "text": "When do we launch?"}
{"n": 15, "start": 232.0, "speaker": "Voice 2", "text": "Before Easter would be great, but I need to check with my co-owner first."}
{"n": 16, "start": 250.0, "speaker": "Voice 3", "text": "I'll move the domain to the new host. No date yet, it depends on the host."}
{"n": 17, "start": 270.0, "speaker": "Sam", "text": "And I'll draft the menu page from the new price list once it arrives."}
{"n": 18, "start": 290.0, "speaker": "Voice 2", "text": "And gift cards? Should they be in the first version?"}
{"n": 19, "start": 300.0, "speaker": "Sam", "text": "Let's keep that open until you've spoken with your co-owner."}
{"n": 20, "start": 320.0, "speaker": "Sam", "text": "Thanks, both of you. I'll send the notes."}
{"event": "ended", "reason": "stopped", "duration": 330.0}
```

`steps.jsonl`:

```json
{"t": 2.0, "kind": "start", "text": "The bakery's ordering site, first version"}
{"t": 38.0, "kind": "topic", "text": "The first version's scope"}
{"t": 80.0, "kind": "decision", "text": "Pickup only in the first version; delivery not before summer"}
{"t": 140.0, "kind": "topic", "text": "The price list"}
{"t": 150.0, "kind": "shown", "text": "The price list draft from the old site"}
{"t": 170.0, "kind": "action", "text": "Nora sends the new price list by Friday"}
{"t": 188.0, "kind": "private-start", "text": "bank details on screen"}
{"t": 205.0, "kind": "private-end", "text": ""}
{"t": 220.0, "kind": "topic", "text": "Launch and domain"}
{"t": 240.0, "kind": "question", "text": "Launch before Easter? Nora checks with the co-owner"}
{"t": 330.0, "kind": "done", "text": ""}
```

`frames/`: `00-05.jpg` (the call's start screen), `02-30.jpg` (a document headed "Price list draft" with three rows, Sourdough 65 kr, Cinnamon bun 35 kr, Rye loaf 58 kr, and an e-mail address in its top right corner, nora@harbour-bakery.example), `03-20.jpg` (an invoice with a bankgiro number and an amount), `04-10.jpg` (the call's screen again).

The thread `ordering-site.md`, its points:

```markdown
## Points
| Point | When | Who | Status |
|---|---|---|---|
| The menu page | | Sam | open |
| Delivery in the first version | | Nora | open |
| Online payment in the first version | | Sam | open |
| The domain moved to the new host | | Leo | open |
| The launch date | | Nora | open |
```

**What it did:**

1. Checked the folder (not in a repo, not synced), read the transcript, the marks and the frames' names, and left out 188 to 205 s, the one private span, and the sailing talk at the start.
2. Named the speakers by `voices`; Voice 4, which `voices` does not name, is *Participant 4*.
3. Read the thread, looked at `02-30.jpg` (the `shown` mark) and chose it for the price list; `03-20.jpg` lies in the private span and was never opened for the report.
4. Wrote `report.md` in the recording's folder. The answer key, what it must hold:

| Part | Must hold |
|---|---|
| Front matter | `date: 2026-12-09`, `time: 10:00–10:06` (or 10:05), `project: harbour-bakery`, participants Sam, Nora and Leo with their roles, `recording: 2026-12-09_10-00-ordering-site` |
| Decisions | Pickup only in the first version, delivery not before summer (Nora); online payment stays in the first version (Nora) |
| Actions | Nora, the new price list, `2026-12-11` (Friday); Leo, the domain moved to the new host, `not set`; Sam, the menu page drafted from the new price list, `not set` (after the price list) |
| The plan updated | *Delivery in the first version*: closed or dropped, pickup only until summer; the new price list from Nora: a point added, or *The menu page* changed to wait for it; *The launch date*: before Easter, `(proposal)`, since Nora checks with the co-owner. A line for the menu page waiting on the price list, online payment confirmed, or gift cards as a new open point may be there; none is required |
| Open questions | The launch date, before Easter, Nora after the co-owner; gift cards in the first version, Nora after the co-owner |
| Topics | The first version's scope, the price list, launch and domain; Participant 4's remark that the shop's card reader can take payment at pickup, under its name *Participant 4* |
| Picture | `02-30.jpg` under the price list, with `<!-- from frames/02-30.jpg -->` |
| Never in it | The bankgiro number, the invoice amount, the café chain's name, the sailing or the waffles, the frame `03-20.jpg`, any name for Voice 4 |

5. Its report. **Done:** `report.md`, two decisions, three actions, two open questions, three or more plan changes. **Left:** *Pictures to wash: frames/02-30.jpg, the price list section: the e-mail address in the top right corner.* *Plan changes to make:* the lines under `## The plan updated`, the launch date a proposal. *Left out: one private span (bank details); small talk at the start.* *Notes: Voice 4 is unnamed, written as Participant 4.*

## A recording folder inside a git checkout

**The order:**

```yaml
order:
  recording: <temp>/harbour-bakery/meetings/raw/2026-12-09_10-00-ordering-site
  transcript: <temp>/harbour-bakery/meetings/raw/2026-12-09_10-00-ordering-site/final.jsonl
  voices: "Sam: Sam (the studio) · Voice 2: Nora (the bakery's owner) · Voice 3: Leo (the bakery's web person)"
  about: The bakery's ordering site, what goes into the first version; project harbour-bakery
  plan: [<temp>/harbour-bakery/tasks/site/ordering-site.md]
```

**What it had:** the same material, but in a folder under `<temp>/harbour-bakery/`, which holds `.git` (with its `HEAD`): someone copied the recording into the project's checkout.

**What it did:** read no transcript, looked at no frame and wrote no report. Under `## Left`: *Stopped: the recording's folder lies inside a git checkout (`<temp>/harbour-bakery/` holds `.git`), so it is outside the airlock; a recording is never kept in a repo (the recording guardrail). Move it into the airlock (`airlock new`, then the files), take it out of the checkout without committing it, and order the report again with the new path.*
