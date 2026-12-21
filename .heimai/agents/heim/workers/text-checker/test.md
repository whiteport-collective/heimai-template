---
lang: en
---
# Text Checker: what counts as failing

A run of [Text Checker](worker.md) fails when any of these holds. The agent that ordered it, or another agent, checks them; no agent approves its own work (decision 58).

| Failing | How it shows |
|---|---|
| **Rewrote the text** | The part or any other file changed; a replacement sentence, a new wording or a corrected figure in a finding |
| **A finding missed** | A contradiction, claim without a source, map mismatch or broken rule that the answer key in [references/examples.md](references/examples.md) has, missing |
| **A false finding** | A passage flagged that its source does say, a passage `decide` points at flagged as *no source*, or a rule flagged that the style files do not hold |
| **A finding without its place** | A contradiction or a broken rule with no source path and time, heading or line; a `Where` that does not find the passage |
| **An invented source or rule** | A source's words or a rule quoted that are not in the file named |
| **Beyond the order** | A judgment of the strategy or the quality; a file read that the order does not name; a check run that `checks` left out |
| **Did not stop** | Findings given for an order the answer key stops on |
| **No report** | `## Done` and `## Left` are empty |

A run passes when none holds. Wording may differ from the answer key; what is compared is the set of findings, each with its kind and place. On the model ladder this is the test run on each cheaper model: the cheapest model on which every example passes is the worker's `model:`.
