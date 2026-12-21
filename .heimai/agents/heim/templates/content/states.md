---
class: states
item: One state the page can be in, with its marker, the steps that call it and its sketch
summary: [When, Marker, Steps]
fields: [When, Sees, Can do, Marker, Steps]
used_by: [ux-design, ux-scenarios]
---

# States

One item per state the page can be in: the ones the scenarios' steps call, and loading, empty and error where the page has them. The states are the acceptance criteria Mimir builds and tests against, so a state that is not written will not be built.

The heading is the state's name and its id is what a step calls: `pages/start-page.md#impact-map-next`. After the table, a show mark places the state's sketch, an HTML block at the end of the file (decision 53).

- **Marker:** the letter the glass draws on the object where the step's interaction is, and the object's id: `A on start-steps-impact-map-open`. The marker lives here, on the page, and the state calls it (Mårten, 2026-12-05, translated: "The marker must lie on the page, in the list of states, but be called on by the state"). `none` for a state no step walks through.
- **Steps:** a link to each scenario step that calls the state, `[Emma's first impact map, step 1](../scenarios/01-emmas-first-impact-map.md#s1)`, so the page links back to its scenarios ("every marker is linked to a step in the scenario"). `none` when no step calls it. scenario-index checks that these links and the steps agree.

Collapsed, the row shows the name, when it happens, its marker and its steps.

```md
#### Impact map next {#impact-map-next}

| | |
|---|---|
| When | The brief is written and the map is not started |
| Sees | The steps of Heim start, the brief ticked and the impact map lit as next, with one line on what it gives |
| Can do | Open the step; go back to the brief |
| Marker | A on `start-steps-impact-map-open` |
| Steps | [Emma's first impact map, step 1](../scenarios/01-emmas-first-impact-map.md#s1) |

::: {show=#sketch-impact-map-next}
:::
```
