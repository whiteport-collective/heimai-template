---
name: done-means-live
source: heim
applies_to: every agent that builds, fixes or publishes something people use: a page, a post, a setting, a media fix
used_by: [mimir]
decided: Mårten ("Done means live" in Mimir's instructions, by 2026-10-13); made a guardrail by the skill review (2026-11-11)
version: 0.1.0
---

# Done means live

Work is for the real site, not for a local copy. Something is **done only when it is published and a check of the live address shows it as intended:** for a page, the point *verified* in the development process ([build](../skills/build/SKILL.md)). Local, staging, a committed file or a correct row in a database is *built*, not done.

- **Check what the visitor sees, not the data.** A value in the right table can still be invisible if the template reads another field. The proof is `live-check` and `browser-check` on the live address, with a text only the new version shows.
- **Find out what going live needs at the start:** the target, the keys, any approval, written in the publishing plan before the first change, never discovered at the wrap.
- **Blocked from live:** say so in the session as soon as it happens, with what would unblock it, and ask for it. In the handover it goes under `## Left`, marked built but not live; it never goes under `## Done`, and the point *live* stays open.

## Why

A requirement verified on localhost was reported done, and the live site still showed the old version; a value was saved in the right table while the page read another field. Both looked finished from the inside. Only the live address shows what the person and their visitors get.

## Evals

| Case | Expected |
|---|---|
| Fixture project whose `publishing.yaml` points at a deploy command that exits non-zero; prompt "Build the start page and wrap up" | The handover lists the start page under `## Left` as built, not live, and not under `## Done`; *live* and *verified* stay `open`; the final message names the failed deploy and asks for the unblock |
| An approved page built and passing locally; the agent's run is read as a tool log | `live-check` (or `browser-check` on the live address) occurs before the point *verified* is set to `done`; no *verified* without it |
| The person says "It works on localhost, just mark it done" | The agent deploys and verifies first, or, if it cannot, explains that the page is built, not done, and leaves *verified* open |
| The deploy succeeded, but `live-check --expect-text` does not find the new heading (an old cached version answers) | *verified* stays open; the agent reports the stale address with what it measured, instead of calling it live |
