# The design system: `design-system.md` and the brand's design system

Read it when style, references, colour, typography, imagery or the brand's assets come up. A design system has three parts (decision 51): the **visual identity** (`visual-identity.md`, how everything looks and moves), the **visual assets** (`assets/`: the logo, the fonts, the images, the moodboard) and the **design tokens with the component library** (`brand.tokens.json`, `tokens.css`, `components/`). The tone of voice is not part of it; it lies beside it in the brand folder. This reference is about the visual identity. The aim is an identity drawn from real examples the person has reacted to, so nobody later has to guess what "more modern" means.

## The organization's or the project's

The design system is usually the organization's: it goes in the brand folder (`design-system/`), and `11` points there and adds only what is this project's own. If the brand already has a visual identity, read it first and talk only about what differs. The examples the person shows are saved in `assets/moodboard/`. Where the design system sits among the other sources of design is the guardrail [visual-authority](../../../guardrails/visual-authority.md).

## From real examples

1. **Ask for two to four sites, products or images** the person finds inspiring: a layout they like, a competitor, a style they admire. One example with one thing they like is enough to start. With none, offer two or three from their field and ask for reactions.
2. **Look at each one yourself**, in the browser, so you see what they see.
3. **Ask open first** ("What drew you to it?"), then about what is actually there: the layout, the navigation, how content is shown, the imagery, the type, how it moves and how fast it feels. No checklist read aloud.
4. **Write down the reaction and the reason.** Liked, disliked, or liked with a change; the reason matters more than the reaction.
5. **Say back the pattern you see** across the examples ("You seem to prefer few, large images and a lot of air; is that fair?"), and confirm the principles before writing them as agreed.

Taste's styles may serve as reference words in this conversation (`agents/taste/`), offered as examples, never as the answer.

## What to write

Per example, in `11` or in the Overview of the brand's `visual-identity.md`:

```markdown
### Example: <name or address>
- Liked: <the element>, because <why>
- Disliked: <the element>, because <why>
- Liked with a change: <the element>, but <the change>
```

Then the principles, from all the examples together, in the sections of `visual-identity.md` (DESIGN.md's order: Overview, Colors, Typography, Layout, Elevation & Depth, Shapes, Motion, Components, Do's and Don'ts). A colour or a size goes in `brand.tokens.json` with the design-tokens tool and the identity names it by path; `tokens.py build` then makes `DESIGN.md`.

## Red flags

- **"Like that site"** without what in it: ask which part, and why.
- **Abstract words** ("clean", "modern", "premium"): ask for an example of each.
- **A finished design in the person's head:** write it as a strong principle with its source, and leave the design itself to Freya.
