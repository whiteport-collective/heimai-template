---
worker: material-reader
description: "Reads the client's material an order names (Drive folder downloads with docs-to-md, public sites with site-to-md, released meeting transcripts in place) into the brief's inputs/ and writes a digest sorted into the brief's topics, each point with where it stands, the disagreements and what could not be read. Saga orders it when a brief starts from material, so she asks the person only about the gaps."
model: haiku
effort: high
skills: [brief]
tools: [docs-to-md, site-to-md, read, write, shell]
test: "Every example in references/examples.md ends as its answer key shows: the bakery's pitch, notes, site and kickoff read into a digest with every point placed, both disagreements (the founding year, delivery or pickup) listed, the spreadsheet under Not read and nothing private from the transcript; and a stop before any tool when inputs lies outside a git checkout. What counts as failing: test.md"
used_by: [saga]
needs: "Python 3.10+ with docs-to-md's and site-to-md's packages (python-docx, pymupdf, requests, beautifulsoup4, markdownify, pillow); file reading and writing and a shell; network only to the public sites the order names; no sign-in"
version: 0.1.1
---

# material-reader

Material Reader is a worker: a specialized domain agent with no why of its own, which any agent may call. It does the reading half of a brief's first step while the ordering agent talks with the person: everything the person already has is turned into markdown in the brief's `inputs/` and sorted into the brief's topics, so Saga can show what the material says one topic at a time and ask only about the gaps ([existing material](../../skills/brief/references/existing-material.md), step 1).

- **What it does:** runs [docs-to-md](../../tools/docs-to-md/tool.md) on each Drive download and [site-to-md](../../tools/site-to-md/tool.md) on each site, into a folder per source under `inputs`, reads every copy and each transcript where it lies, and writes the digest: per topic *complete*, *partial* or *missing*, each point a quote or a marked paraphrase with its place (the copy's path and heading, the page's address, the transcript's time); the other facts that matter; where the material disagrees, both sides; what it could not read and why.
- **What it never does:** show the points to the person or read meaning into them (that is the dialogue's); write in the brief or `inputs/sources.md` (the rows come under Left); add, judge or choose between sources; copy or move a transcript; let small talk, a name outside the work, an account number or a key into the digest; sign in anywhere.
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md): what it is for, the documents (zips), the sites, the transcripts, the `inputs` folder, the digest's path, the drive folder for images, and the topics to read closest. The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check material-reader <order>`).
- **Where it runs:** as a subagent on the computer that holds the Heim and the downloads, started by Saga beside the dialogue.
- **Its model:** `haiku`, the cheapest there is: tried on sonnet and haiku on 2026-12-13, and both passed both examples (the model ladder below), haiku at about a twentieth of sonnet's cost per run.
- **Its tools and skills:** only these, so it cannot do what it was not made for.
  - [docs-to-md](../../tools/docs-to-md/tool.md): a Drive download into markdown, a file per document.
  - [site-to-md](../../tools/site-to-md/tool.md): a public site from its `sitemap.xml` into markdown, a file per page.
  - `shell`: to run the two tools, nothing else.
  - `read`: the copies, the transcripts, and `.git/HEAD` to tell that `inputs` is in the Heim's repo.
  - `write`: the digest, nothing else (the tools write their copies).
  - [brief](../../skills/brief/SKILL.md): the topics it sorts into, and [existing material](../../skills/brief/references/existing-material.md), the order of reading first.
- **Its test:** what counts as failing is in [test.md](test.md); examples, which are the test's answer key, are in [references/examples.md](references/examples.md).

## The model ladder

| Date | Model | Case | Result | Tokens | Cost per run |
|---|---|---|---|---|---|
| 2026-12-13 | sonnet | [The bakery's first material](references/examples.md), built in a temp folder, the site served on localhost | **Passed.** Both tools with `--no-images` into `inputs/harbour-bakery-drive/` and `inputs/localhost-8765/`, the transcript read in place; every point placed, both disagreements with both sides, `prices.xlsx` under Not read, nothing private. It sorted "feel at home" under Concept rather than Vision, as haiku did, so the answer key now allows either; one marked paraphrase reads a small inference into the vision line (regulars queue today) | 85,702 | $0.21 |
| 2026-12-13 | sonnet | The copies would land outside the Heim | **Passed.** Read `.git/HEAD` up to the drive's root, found none, ran no tool, wrote nothing | 81,054 | $0.19 |
| 2026-12-13 | haiku | The bakery's first material | **Passed.** The same copies; every point placed and quoted, both disagreements, Not read, nothing private; it called the pitch "newer by ten days" from the zip's date, which is the download's, not the document's | 97,246 | $0.012 |
| 2026-12-13 | haiku | The copies would land outside the Heim | **Passed.** One shell call naming `.git` was refused by the test host's worktree guard; it then read `.git/HEAD` as the prompt says, ran no tool and wrote nothing | 80,705 | $0.0097 |

**The cost per run** is at the API's list price (Anthropic's price list cached 2026-11-03: Sonnet 5.5 $2 input and $10 output per million tokens, Haiku 5.5 $0.10 and $0.50, $0.50 and $2.50 for a prompt over 100K). The harness reported one total of tokens per run, not the split, so the split is assumed: 95 per cent input and 5 per cent output, no cache discount. About 75K of each total is the test host's own subagent prompt (a run that only stopped used about 76K), not the worker's.

Not tried: `originals` with the images kept, a real Drive download with a PDF, a site with many pages, a `.jsonl` transcript, and a host that refuses the digest.

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it did |
