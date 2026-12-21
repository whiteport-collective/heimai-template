---
tool: presentation
used_by: [saga, freya, idun]
skills: [brief, folder-presentation]
tools: [heim-floor, brief]
needs: Python 3.10+
version: 0.2.2
---

# presentation

Makes a folder's deck from its script. The script is the one text a person edits ("change slide 4"); the deck is always rebuilt from it, never written by hand (story 5.21 AC5, [the script catalog](../../../../../05-progress/script-catalog.md), rows 5 and 6). There are no templates: the agent writes the script from the case (`presentation-script.md` with `lang:` in its front matter, `# Script: <title>`, the kind as the second line `<date> · *<kind>*`, then `## Slide N: Title` with **Text:**, **Moves:** and **Document:**, and when the slide needs them **Figures:**, **Parts:** and **Wireframe:**) and `view.yaml` with `presentation: presentation.html`, and `build` draws the deck in the client's design system (story 5.19 AC8; a pitch, and so a quote, goes in `pitch/`, `00-pitch/` in a Heim not yet moved). It serves the brief's deck too.

## A slide with figures, parts and a wireframe

A slide's section may hold three more fields (story 5.21 AC16). `build` writes them in the order figures, parts, wireframe, after the **Text** points, and a rebuild keeps them; the script stays the one text a person edits. No blank line inside a field.

**Figures** (`**Figures:** <data file> <stats|bars>`), one line per part. The data file is in the folder: a `.csv` (`label,value` rows, a header row is skipped), a `.json` (a list of `{label, value}` or a map) or a `.yaml` map. It is read at every build, so a rebuild after a changed file refreshes the numbers. `stats` draws the big numbers (the first accent), `bars` the bars (the largest sets the full length, the first accent). A missing file or a value that is not a number is an error (exit 2).

**Parts** (`**Parts:**`), then one line per part, `- <part>: item · item`; an item's fields are split by ` | `:

| Part | Item |
|---|---|
| `stats` | `number | label | accent` (the last optional) |
| `bars` | `label | number | accent` |
| `steps` | `step | note` |
| `status` | `agreed or draft or open | text` |
| `options` | `title | text | cost | pick label` (the last makes it the recommended one) |
| `two` | `heading | point ; point` (two items, side by side) |
| `source` | the text |

**Wireframe** (`**Wireframe:**`), a sketch of a page type, drawn by the shell's `.wire` part in the neutral look (Mårten, 2026-12-15: a sketch carries grey text lines, never written text; the notes beside it carry the explanation). Each `- ` line is a row of boxes split by ` | `; a box is its caption (a name for the area, may be empty) and any of `~N` (N grey text lines), `*N` (N times the width) and `#N` (the number badge of note N). Each `N. text` line is the note with that number. A deck that does not draw a wireframe has no `.wire` styles; `build` adds them to one that does, so an old deck gains them on its next build.

```
**Figures:** sites.csv stats
**Parts:**
- steps: Apply | in March · Permit | in June
**Wireframe:**
- Header ~1 #1 | Menu ~1
- Map ~4 *2 #2 | List ~3
1. The header names the page.
2. The map is the main thing.
```

A script without these fields builds as before.

## Command

```bash
python agents/heim/tools/presentation/presentation.py build <folder> [--script FILE] [--deck FILE] [--kind KIND] [--kicker TEXT] [--tokens PATH] [--heim DIR]
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/presentation/presentation.py`.

**No `new`** (test 1 gap B, gap 19, closed by HEI-305): the script that wrote a deck at once and left every slide `[needed]` is gone. A Heim's overview is written by the agent as `overview-script.md` from `vibe.md` and the threads, shown to the person, and only `build` writes the deck, from that script, so nothing is written that was not first in the script.

**`overview <folder> [--vibe FILE] [--yes]`** (test 1 gap E) writes a Heim's `overview-script.md` from its `vibe.md` at the wrap, so it is never typed twice: slide 1 is the Heim's name with how it feels, then one slide per other section that has lines (`Projects`, `In progress`, `Just done`, `Next`, `Pipeline`), titled and worded as the vibe has them, links shown as their text, template placeholders left out; the script's `lang:` is the vibe's, its second line `<Updated date> · *The Heim's overview*`. It prints the script and writes only with `--yes`, replacing the script it made before, then `build` makes the deck. Exit 2 when there is no `vibe.md` or no section with lines.

**`build <folder>`** reads the folder's script, `presentation-script.md` or `overview-script.md` (a brief's), and writes the deck the folder's `view.yaml` names (else `presentation.html`, or `overview.html` for a brief):

- **One `<section class="slide">` per `## Slide N: Title`**, in the script's order. The first slide is the title slide: the kind as the kicker (the script's second line, `*A decision to take*`, or `--kind`, or `--kicker`), the section's title as `h1`, its **Text** as the lead. The others take the title as `h2` and the **Text** as points, one per line or per ` · `; `**bold**` and `` `code` `` carry over.
- **A section's `**Document:**`** (a file in the folder) becomes the slide's `data-doc`, so the deck and the folder's tabs move together (open-glass 3.25 AC7); `[needed: …]` makes none. `**Moves:**` is kept as a comment in the slide for whoever draws it, `nothing` as none.
- **A new deck** is made from the deck shell (`deck.html` beside this tool, or the brief's `overview.html`), with the language from the script's `lang:` or the floor plan, and the design system's `tokens.css` linked by its path from the folder, found through the floor plan's brand folder (`design-system/tokens.css`). With none the link is left out, the deck uses the neutral fallbacks, and the output says so.
- **An existing deck keeps everything but its slides** (its style, its parts, a restyle in the client's design system), so a rebuild after a script change is safe. Its `<title>`, which the footer shows on every slide, follows the script's title (slide one's), so renaming the deck in the script (its `# Script:` title and slide one) renames it in the deck at the next `build`, as a new deck takes it (HEI-348, built by HEI-349). `unchanged` when the script gives the same slides.
- Every `[needed: …]` in the script stays in the deck, and the output counts them: the agent fills them in the script and builds again.

It prints the folder and one line: `wrote`, `rebuilt` or `unchanged`, the deck, the number of slides and the markers still standing. Exit 0 done, 2 on an error (no script, no `## Slide` sections, a deck with no slides to replace).

The script and the deck always have the same number of slides; `brief.py check` and rule-check's `deck-unscripted` look for the difference.

