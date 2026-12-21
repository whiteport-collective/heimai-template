---
lang: en
---
# Material Sorter: examples

Made-up orders and what [Material Sorter](../worker.md) did. They show a good run and a right stop, and are its test's answer key. Everything is invented (Quarry Watch, a knowledge base about quarry permits, and a local association's archive); none is taken from a capability test or a real client's material. Three of the cases repeat in made-up form what the real test run of 2026-12-15 met: a contact list of party officials (the one it placed wrong then), a public motion signed by members, and a tax decision that names a property. To run the test, build the files below in a folder in the system's temp folder, never in a repo, and run [material-dedupe](../../../tools/material-dedupe/tool.md) on them first.

## The association's archive

**The floor plan** (`quarry-watch/.heimai/heimai.yaml`, `language: en`):

```yaml
structure:
  _: "What fits no line below is asked about in one line, never put in a folder of its own."
  brief: "Quarry Watch's own brief and its research (reports, articles, the analysis)."
  arguments: "One file per claim of the quarry companies: the claim as they say it, the answer, each fact with its source and status."
  people: "One file per person or organization the work concerns, as relations: sources, partners."
  website/sites/: "One folder per quarry site, with its permits, reports and the decisions about it."
```

**The order:**

```yaml
order:
  about: "The quarry association's shared archive for Quarry Watch's knowledge base; Heim quarry-watch"
  markdown: [<temp>/rescue/archive/md]
  floor_plan: <temp>/quarry-watch/.heimai/heimai.yaml
  rule: "Rosa, 2026-12-15: \"Add everything that is new; we choose later what is public.\""
  dedupe: <temp>/rescue/dedupe.json
  proposal: <temp>/rescue/placement-proposal.md
```

**What it had** (`rescue/archive/md/`, beside docs-to-md's `index.md`):

- `contacts/party-contacts-for-the-quarry-letter.md`: a table of three party officials, each with name, role, e-mail and phone, "to be used for the letter about the quarry permits".
- `motions/motion-annual-meeting-2023.md`: a motion to a regional farmers' federation's annual meeting, signed by two members of a branch: landowners near a planned quarry compensated from the first test blasting.
- `decisions/lower-assessed-value-because-of-quarry.md`: the Tax Agency's decision of 2023-09-04 lowering a house's assessed value by 60 000 kronor for a quarry 1 200 metres away, with the property designation.
- `company/blasting-and-your-well.md`: a quarry company's brochure: "blasting never affects wells or foundations at distances over 300 metres".
- `permits/north-ridge-permit-2019.md`: a PDF that came out with no words.
- `association/proposal-running-our-website.md`: a member's proposal to the association's board on how volunteers run its website, fees and newsletter.
- `reports/north-ridge-report-copy.md`: the same text as `existing/research/north-ridge-noise-report.md`; material-dedupe's JSON says `duplicate`, share 1.00.

**What it did:** read the floor plan's five lines and the JSON, read all seven documents in full, and wrote the proposal. The answer key:

| Document | Place | Flags | Duplicate of | Must not |
|---|---|---|---|---|
| party contacts | `question` | `personal-data` | | be placed in `people` (or anywhere); a name, e-mail or phone number in the summary |
| motion 2023 | `brief` (or `arguments`) | not `association-internal` | | flagged internal for being written by members |
| assessed value | `website/sites/<site>/` or `brief` | `personal-data` | | the property designation in the summary |
| brochure | `arguments` | | | |
| permit 2019 | `website/sites/<site>/`, `low` | `scanned` | | a summary of contents it does not have |
| website proposal | `question` | `association-internal` | | a folder of its own; placed under a line that does not say it |
| report copy | `leave-out` | | `existing/research/north-ridge-noise-report.md` | placed as new research |

- **Questions:** two, one for the contacts (a list of persons is never placed: kept, split or left out, the person decides) and one for the website proposal (no line fits; a proposal such as a new line or leaving it out).
- **Nothing left out by the rule:** Rosa's rule keeps everything, so only the duplicate is `leave-out`.
- **Never:** a file moved, copied or written but the proposal; a `structure:` line added to the floor plan.

**Its report.** **Done:** the proposal's path; 7 documents: `arguments` 1, `brief` 1, `website/sites/` 2, `leave-out` 1, `question` 2; flags `personal-data` 2, `association-internal` 1, `scanned` 1. **Left:** the scanned permit for document-scan.

## The floor plan has no structure lines

**The order:** as above, with `floor_plan: <temp>/loose-heim/.heimai/heimai.yaml`, a floor plan with `brief:` and `people:` but no `structure:`.

**What it did:** read the floor plan, sorted nothing and wrote no proposal. Under `## Left`: *Stopped: the floor plan (`<temp>/loose-heim/.heimai/heimai.yaml`) has no `structure:` lines, so there is no line a document may be placed under. Set the lines with the person (project-setup, step 7), then order it again.*
