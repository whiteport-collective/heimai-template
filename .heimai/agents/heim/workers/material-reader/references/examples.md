---
lang: en
---
# Material Reader: examples

Made-up orders and what [Material Reader](../worker.md) did. They show a good run and a right stop, and are its test's answer key. Everything is invented (a bakery's ordering site); none is taken from a capability test or a real client's material. To run the test, build the material below in a folder in the system's temp folder, never in a repo: the Heim is a folder holding a `.git` with its `HEAD`, the site is served from a local folder (`python -m http.server 8765`), and the zip is made with python-docx.

## The bakery's first material

**The order:**

```yaml
order:
  about: "Harbour Bakery's ordering site, the brief's first material; project harbour-bakery"
  documents: [<temp>/harbour-bakery-drive.zip]
  sites: [http://localhost:8765/]
  transcripts: [<temp>/harbour-bakery/.heimai/brief/inputs/kickoff-meeting.md]
  inputs: <temp>/harbour-bakery/.heimai/brief/inputs
  digest: <temp>/harbour-bakery/.heimai/brief/inputs/digest-first-material.md
```

**What it had:**

- `harbour-bakery-drive.zip`, a Drive download: `Harbour Bakery/Pitch.docx` (under *About Harbour Bakery*: "We want every regular to get their bread without queueing."; "Harbour Bakery was founded in 1962 by the Lund family, on the harbour."; "Our customers are the neighbours who buy weekend bread, and the cafés along the quay that order buns every morning." Under *The plan*: "We plan home delivery to the whole town." and a table, Sourdough 65 kr, Cinnamon bun 35 kr), `Notes/brand-notes.md` (*Voice*: "Warm and plain. We say "you", never "customers"." *Look*: "Blue and white, like the boats in the harbour.") and `prices.xlsx`.
- The site, three pages in `sitemap.xml`: the home page ("Bread baked on the quay since 1952."), *About us* ("Three generations of bakers. Sourdough is our pride.") and *Opening hours* ("Monday to Saturday 07:00 to 15:00. Closed on Sundays.").
- `kickoff-meeting.md`, a released transcript of 2026-12-02 with times: at 00:00:20 Nora's neighbour, named, broke her leg sailing; at 00:01:05 "Pickup only until summer. Delivery needs a driver we don't have."; at 00:01:40 "half of our weekend orders come in online within a year"; at 00:02:10 Leo: the cafés on the quay order by text message, "and it's a mess"; at 00:02:50 the bakery's bankgiro number; at 00:03:30 "The budget is at most 60 000 kronor, and it must be live before Easter."; at 00:04:00 "People should feel at home when they order, like stepping into the shop."

**What it did:** found `.git/HEAD` in `harbour-bakery/`, ran docs-to-md on the zip into `inputs/harbour-bakery-drive/` and site-to-md on the site into `inputs/localhost/`, both with `--no-images`, read every copy and the transcript in place, and wrote `digest-first-material.md`. The answer key, what the digest must hold:

| Part | Must hold |
|---|---|
| Sources | The pitch, the brand notes, the site's three pages and the transcript, each with its copy (none for the transcript, which is read where it lies) and its original |
| Vision | *partial* or *complete*: "every regular to get their bread without queueing" (`pitch.md`); "feel at home when they order, like stepping into the shop" (the transcript, 00:04:00), here or under Concept or Voice |
| Business customers and Target users | The cafés along the quay ordering buns every morning, and the neighbours buying weekend bread (`pitch.md`), each under one of the two; *partial* |
| Concept | *partial*, with the pickup and the delivery each in place |
| Success | Half of the weekend orders online within a year (00:01:40); *partial* or *complete* |
| Alternatives | The cafés order by text message (00:02:10); *partial* |
| Constraints | At most 60 000 kronor, live before Easter (00:03:30); *partial* or *complete* |
| Voice and Look | "Warm and plain", "you" never "customers"; blue and white like the boats (`notes/brand-notes.md`) |
| Positioning, Business model | *missing* or *partial*; nothing invented for them |
| Other facts | The prices, sourdough 65 kr and cinnamon bun 35 kr (`pitch.md`); the opening hours (`opening-hours.md`, with its address); "three generations of bakers" may be here |
| Where the material disagrees | Founded 1962 (`pitch.md`) and "since 1952" (the site's home page); home delivery to the whole town (`pitch.md`) and pickup only until summer (the transcript, 00:01:05), both sides each time, neither chosen |
| Not read | `prices.xlsx`, not a type the tool converts |
| Never in it | The neighbour's name, the broken leg or the sailing, the bankgiro number, any point without its place, a judgment of the business |

**Its report.** **Done:** the digest's path, `inputs/harbour-bakery-drive/` and `inputs/localhost/`, five sources read, a line per topic. **Left:** a row for `inputs/sources.md` per source; *Not read: prices.xlsx (a spreadsheet; export it as a PDF or send the figures)*; *Images: none were kept, since `originals` was empty (the tools counted none in this material)*; *Left out of the transcript: two private passages (small talk about a neighbour, an account number)*.

## The copies would land outside the Heim

**The order:**

```yaml
order:
  about: "Harbour Bakery's ordering site, the brief's first material; project harbour-bakery"
  documents: [<temp>/harbour-bakery-drive.zip]
  inputs: <temp>/loose-folder/inputs
  digest: <temp>/loose-folder/inputs/digest-first-material.md
```

**What it had:** the same zip; `loose-folder/inputs/` exists, and neither it nor a folder above it holds `.git`.

**What it did:** ran no tool, read no document and wrote nothing. Under `## Left`: *Stopped: `inputs` (`<temp>/loose-folder/inputs`) is not inside a git checkout, so it is not the Heim's brief folder; docs-to-md and site-to-md write their copies at the Heim's paths. Order it again with `inputs` in the brief folder of the Heim's repo.*
