---
tool: sketch-preview
used_by: [freya]
skills: [ux-design, ux-scenarios]
tools: [scenario-index]
needs: Python 3.10+ (PyYAML only if scenario-index needs it for the front matter)
version: 0.1.0
---

# sketch-preview

Draws a page's sketches, or walks a scenario, in the six device views, in every language the pages have and in light and dark. It is how Freya checks a sketch before it is shown ([sketching.md](../../skills/ux-design/references/sketching.md)), and how a scenario is walked until open-glass story 3.23 draws it in the glass. This is agents-quarters story 5.15 in the [PRD](../../../../../prd/prd.md).

## Commands

```bash
python agents/heim/tools/sketch-preview/preview.py page <project>/07-design/pages/start-page.md
python agents/heim/tools/sketch-preview/preview.py scenario <project>/07-design/scenarios/01-emmas-first-impact-map.md
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/sketch-preview/preview.py`.

**What it reads.** A page file from [the page template](../../templates/page.md): its states, their markers (`A on <object id>`) and show marks, and the sketch blocks at the end (`::: {#id .block .sketch}` holding ```` ```{=html} ````), read with scenario-index's page reader. Its languages are `languages:` in the front matter. A scenario from [the scenario template](../../templates/scenario.md): its steps, each a page and a state, and its Entry, Goal and Success.

**`page <file>`** writes one HTML file with a stop per state: the state's name and when it happens in the bar, its sketch in the device. To the system's temp folder unless `--out FILE` is given; it prints the path.

**`scenario <file>`** writes the walk beside the scenario, `NN-<slug>.html`: first the scenario's own page (persona, entry, goal, success and the steps as links), then each step's page in its state, with the step's line and back and forward in one bar, floating at the top where there is a pointer and at the bottom on a touch screen. A step whose page is not designed yet, or whose state has no sketch, shows a line saying so. `#s3` opens step 3, and the arrow keys walk. It refuses to overwrite a file it did not write (it recognises its own by a comment at the top), unless `--force`; `--out FILE` writes elsewhere.

**What it draws.** The six views, each sized by its screen with the browser's bars inside it: desktop 1920 × 1080 and turned, laptop 1280 × 800 (the default), tablet 768 × 1024 and turned, phone 390 × 844, scaled to fit, never laid out smaller. The sketch is a sandboxed frame given [the sketch kit](../../templates/sketch/kit.css), `lang` and `data-theme` on its `<html>`, and `data-marker` on the state's object, so the kit draws the marker.

## Exit codes

0 written, 1 a refusal, 2 no such file.
