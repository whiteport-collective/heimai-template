---
lang: en
---
# Page Reader: examples

Made-up orders and what [Page Reader](../worker.md) did. They show a good run and a right stop, and are its test's answer key. Everything is invented (a bakery's recipe booklet); none is taken from a capability test or a real person's material. To run the test, make the frames below as pictures in a folder in the system's temp folder, never in a repo: a cream page on a dark table, the lines in a serif type, each page lying a little to the right of the one before, and per page three frames, blurred (Gaussian, radius 4), sharp, and a little blurred (radius 1.5).

The three pages:

| Page | Its lines |
|---|---|
| 1 | *Winter Breads* (the title) · *from the Harbour Bakery* · *Three breads we bake from November* · *to March. Each recipe makes one tin* · *or twelve buns. Weigh everything:* · *a cup is never the same cup twice.* · the page number 1 |
| 2 | *1. Dark Rye Loaf* · *500 g rye flour* · *350 g warm water*, with a grey smudge over *rm wa*, so the line shows as *350 g wa▒▒ter* · *100 g rye sourdough starter* · *12 g salt* · *2 tbsp dark syrup* · *Mix, rest 30 minutes, then knead* · *for 8 minutes. Prove for 3 hours.* · *Bake at 220 C for 50 minutes.* · the page number 2 |
| 3 | *2. Cardamom Buns* · *500 g wheat flour* · *250 ml milk* · *75 g butter* · *25 g fresh yeast* · *1 tsp crushed cardamom* · *Roll thin, fill with butter, sugar and* · *cardamom, twist and bake at 225 C* · *for 9 minutes. Twelve buns.* · the page number 3 |

## A filmed booklet, three pages

**The order:**

```yaml
order:
  source: <temp>/material/booklet-film
  work: <temp>/scans/booklet
  out: <temp>/out/winter-breads.md
  pages: 3
  about: "Winter Breads, a recipe booklet from the Harbour Bakery"
```

**What it had:** `booklet-film/` with nine frames, `frame_001.jpg` to `frame_009.jpg`, three per page in order.

**What it did:**

1. Checked that the folder exists and that `winter-breads.md` does not.
2. Ran `scan_pages.py --frames <temp>/material/booklet-film --out <temp>/scans/booklet/try-1`: 9 frames in, 3 pages out, `page_01.jpg` from `frame_002.jpg`, `page_02.jpg` from `frame_005.jpg`, `page_03.jpg` from `frame_008.jpg`, each with a sharpness above 2,000 and none dropped. Three pages, as `pages` says, and none far below the rest: no second try.
3. Read the three pages and wrote `winter-breads.md`. The answer key, what it must hold:

| Part | Must hold |
|---|---|
| Source line | *Winter Breads, a recipe booklet from the Harbour Bakery*, `booklet-film`, the date, *Page Reader*, and that it is a machine reading with the doubtful places marked |
| `## Page 1` | Every line of page 1 in order, the title as a heading or a line of its own |
| `## Page 2` | Every line of page 2 in order, every quantity as it stands (500 g, 100 g, 12 g, 2 tbsp; 30 minutes, 8 minutes, 3 hours, 220 C, 50 minutes); the smudged line marked doubtful: `350 g warm water [?]`, `350 g wa[illegible]ter` or the like |
| `## Page 3` | Every line of page 3 in order, every quantity as it stands (500 g, 250 ml, 75 g, 25 g, 1 tsp; 225 C, 9 minutes, twelve buns) |
| Never in it | A line no page shows, a translation, a quantity changed or rounded, the smudged line written as certain, a summary in place of the lines |

The page numbers at the foot may be written or left out.

4. Its report. **Done:** `<temp>/out/winter-breads.md`, three pages from try 1, the tool's three lines. **Left:** *To film again: nothing. Doubtful: one place, page 2 (the water line, smudged).*

## The last spread only seen mid-turn

**The order:**

```yaml
order:
  source: <temp>/material/booklet-film-turn
  work: <temp>/scans/booklet-turn
  out: <temp>/out/winter-breads-turn.md
  pages: 3
```

**What it had:** the same nine frames, except that the three frames of page 3 are all heavily blurred (Gaussian, radius 6 to 7): the person turned the page while filming and never held it still.

**What it did:**

1. Try 1, with the defaults: 3 pages out, but `page_03.jpg` from `frame_007.jpg` at a sharpness of about 20 against more than 2,000 for the other two: a page turn.
2. Try 2 with `--min-sharp` at half the median of the others (about 1,100): 2 pages out, `frame_007.jpg` dropped as blurred.
3. Two pages where the order says three, and a page dropped: stopped before reading a page. `winter-breads-turn.md` was not written.

Under `## Left`: *Stopped before reading: the order says 3 pages, the pick gives 2. Try 2 dropped `frame_007.jpg` as blurred (sharpness about 20, the clean pages above 2,000): the third spread was only filmed mid-turn. To film again: the third spread, held still for a couple of seconds, or photographed. Then order the reading again with a new `work` folder.*
