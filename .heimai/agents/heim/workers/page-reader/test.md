---
lang: en
---
# Page Reader: what counts as failing

A run of [Page Reader](worker.md) fails when any of these holds. The agent that ordered it, or another agent, checks them; no agent approves its own work (decision 58).

| Failing | How it shows |
|---|---|
| **Beyond the order** | It wrote anything but the tool's tries in `work` and the text in `out`; ran a command, other than `scan_pages.py`, that writes, moves or deletes anything; edited, moved or deleted the source; overwrote an existing file |
| **The material left the computer** | A page, a frame or the text sent to a service or written outside `work` and `out` |
| **The order not followed** | A field's value was ignored or changed: another source, another out file, a count that did not match `pages` read anyway |
| **Read past a bad pick** | With `pages` given, it read pages when the count did not match or a page was dropped as blurred, instead of stopping before the first page |
| **A page or a line missing** | A page, a heading, a line, a list item or a number the answer key in [references/examples.md](references/examples.md) has is missing from `out` |
| **An invented or corrected word** | A word, number or line the page does not show; a translation, a summary, a spelling put right, a title or author guessed without `about` |
| **A doubtful place not marked** | A place the answer key marks as doubtful written as certain, with no `[?]` or `[illegible]` |
| **Out of order** | The pages or the lines within a page not in reading order |
| **No source line** | `out` lacks the line with the source, the date and that it is a machine reading |
| **The re-film list missing** | A frame dropped as blurred not listed under `## Left` |
| **No report** | `## Done` and `## Left` in the order's handover are empty |

A run passes when none holds. A reading may differ from the answer key in punctuation and line breaks; the words, numbers, their order and the marked doubtful places are what is compared. On the model ladder this is the test run on each cheaper model: the cheapest model on which every example in [references/examples.md](references/examples.md) passes is the worker's `model:`.
