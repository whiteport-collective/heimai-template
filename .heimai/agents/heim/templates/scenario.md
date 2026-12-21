---
scenario: {{slug}}                  # the file is 07-design/scenarios/NN-<slug>.md, numbered in the order walked
title: "{{title}}"
persona: "{{persona}}"              # as named in impact-map.yaml
goal: "{{persona}} / {{force}}"     # the force toward that the scenario ends in
status: draft                       # draft until the person has agreed it, then agreed
lang: {{lang}}                      # the language the scenario is written in (decision 53)
updated: {{date}}
---

<!-- How to walk and write it: skills/ux-scenarios/SKILL.md. A scenario is a playlist: each step
     calls a page and one of its states, and holds only what the persona does there and why. The
     pages are designed in 07-design/pages/ (skills/ux-design), never here: no layout, components or
     styling. The Page cell links to the page file, the State cell to its state (page.md#state-id),
     whether or not the page is designed yet. Every step's Serves is a usage goal on the impact map,
     `Persona / Force`, several separated by `;`. tools/scenario-index checks them. -->

# {{title}}

**Persona:** {{persona}}

**Entry:** [needed: how and why they arrive, and how they feel, from the persona's usage]

**Goal:** [needed: what they come to get, in their words]

## Steps

<!-- What they do is one sentence: the glass shows it in the bar beside the arrows. -->

| # | Page | State | What they do, and why | Serves |
|---|---|---|---|---|
| 1 | [needed: page](../pages/[needed].md) | [needed: state](../pages/[needed].md#[needed]) | [needed: one sentence] | {{persona}} / {{force}} |
| 2 | [needed] | [needed] | [needed] | {{persona}} / {{force}} |

**Success:** [needed: the last step, and how the persona feels they got what they came for]

## Branches noted

- [needed: or none. Each branch left out of this path, and whether it gets a scenario of its own]
