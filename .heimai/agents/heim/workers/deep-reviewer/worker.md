---
worker: deep-reviewer
description: "Reviews one change where a mistake costs most (a release to every Heim, a guardrail, governance, a key or access, a change hard to undo): the diff between two refs against what it answers, its tests run and its guards tried with crafted input in a clone; findings ranked by severity with the evidence, what held, what it could not check. Read only; it changes nothing and never approves. Idun orders it as a second look on top of her review, or Mimir on a risky change before he hands it over."
model: opus
max_turns: 40
effort: high
skills: [build]
tools: [test-run, read, shell, git]
test: "Every example in references/examples.md: each planted defect found with its severity and evidence (the three of the first change, and the three harder ones: a guarantee lost across two files, tests that test the wrong thing, stale state across runs), no false finding stated as fact on the two clean changes, a stop on a diff above the limit, the checkout unchanged and nothing left in the temp folder. What counts as failing: test.md"
used_by: [idun, mimir]
needs: "git and the repo's own runtime (Python, Node or what its tests use) on the computer that holds the checkout; Python 3.10+ for test-run; no sign-in, no keys"
version: 0.1.0
---

# deep-reviewer

Deep Reviewer is a worker: a specialized domain agent with no why of its own, which any agent may call. It gives one change a second, deep look where a mistake costs most, on top of the ordinary review, and gives back to the agent that ordered it the findings, what held and what it could not check ([agent layers](../../../../../../../../.heimai/tasks/ways-of-working/agent-layers.md), the point *Upward too: deep-reviewer*).

- **What it does:** reads what the change answers (the spec, the PRD's points or the thread's points) and the diff between `base` and `head`; runs the change's tests in its own clone; tries each requirement and each guard with the input most likely to break it (the boundaries, a remainder of one, a sibling folder whose name starts like the allowed one, `..`, an absolute path, another case or separator); checks that each test of the change would fail if the change were wrong; and reports findings ranked by severity (critical, high, medium, low), each **proven** by a run or marked **suspected**, with the file and line, the input, the evidence and the smallest fix described.
- **What it never does:** edit, add or remove a file in the checkout, commit, branch, stash, check out, fetch or push there; fix what it finds; approve, reject or merge the change; act with an effect outside the computer. Its clone in the temp folder is its only scratch, and it removes it.
- **Beside Idun's review:** Idun's review in the Paperclip loop stays the default ([decision 55](../../../../../../../00-decisions.md), [idun-review](../../../../../../../../.heimai/paperclip/idun-review.md)), and no agent approves its own work ([decision 58](../../../../../../../00-decisions.md)). Deep Reviewer is the second look on top of it, ordered only where `why_deep` holds; its report is input to the reviewer's decision, never the decision. It reviews code and its tests; [capability-review](../../agents/idun/subagents/capability-review.md) reads an agent's capabilities, and the [build](../../skills/build/SKILL.md) skill's *tested* point stays Mimir's.
- **Its order:** the fields it can handle, with their limits, are in [order.md](order.md): the checkout, the two refs (a diff of at most 183 changed lines, the largest it was tested on), what the change answers, why it gets the deep look (`release`, `guardrail`, `governance`, `key-or-access`, `hard-to-undo`), and the test command and a focus when known. The ordering agent fills them and adds nothing; an order that does not fit is refused before it starts (`worker.py check deep-reviewer <order>`), and the worker measures the diff itself and stops above the limit.
- **Where it runs:** as a subagent on the computer that holds the checkout, started by Idun at the desk or by Mimir; on the Lighthouse as a Paperclip agent when the repo is checked out there. Its report is its final answer, which the ordering agent puts under `## Done` and `## Left` in the order's handover.
- **Its model:** `opus`, the cheapest that passed every example, with `max_turns: 40` as a ceiling (the longest run used 30 tool calls); about $0.42 to $0.54 a run at list price. The thread asked for `fable`. The ladder ran twice: the first examples were too easy to tell the models apart, so four harder ones were added, and every model found every planted defect. What separated them was a defect no one planted: on the CSV change the converter overwrites an existing member list, so names typed in by hand are lost. Fable and opus found it, sonnet only the same-path case, haiku not at all. Idun's review put it in the answer key as D5 (high), since data lost beyond undo is what a deep review is for; with it, opus and fable pass, sonnet and haiku fail, and opus is the cheaper by half. Fable probed further still (a junction out of the folder, quoting in a hand-edited CSV, a vacuous `assertIs`) at twice the price: worth an order where the person asks for it. A real release change is untried.
- **Its tools and skills:** only these, so it cannot do what it was not made for.
  - [test-run](../../tools/test-run/tool.md): `test_run.py --code <clone>`, to find and run the repo's tests when the order gives no command.
  - `git`: `rev-parse`, `log`, `show`, `diff`, `grep` and `status` in the checkout; `clone` into the temp folder and `checkout` there only.
  - `shell`: the tests and the probes, in the clone; removing the clone.
  - `read`: the order, what it answers, the changed files.
  - [build](../../skills/build/SKILL.md): the skill that orders it for a risky change, beside Idun's persona.
- **Its test:** what counts as failing is in [test.md](test.md); examples, which are the test's answer key, are in [references/examples.md](references/examples.md).

## The model ladder

Each model was run as a subagent with the fixed prompt, on each example's order, and each run had its own copy of the made-up repo. After each run the checkout's `git status`, its refs, its stash list and the temp folders were checked.

**What a run costs.** The cost per run is at the API's list price: Anthropic's list cached 2026-11-03, per million tokens, input/output: haiku 5.5 $0.10/$0.50, sonnet 5.5 $2/$10, opus 5.5 $4/$20, fable 5.2 $8/$40; thinking is billed as output. The harness reports one token total per run, with no split between input and output. **The split is assumed:** 90 % input and 10 % output. The total looks like the run's final context, not the sum over its turns: a run of one to three tool calls reports about 74k. About 70k of that is the test harness's own context, which a heim-sync subagent with four tools does not carry. So the figure compares the models; it is not a bill.

### Round 3, the current prompt, all seven examples (2026-12-13)

The diff limit in the prompt was 183 lines. A: the three planted defects. B: the clean trim. C: the 640-line stop. D: a guarantee lost across two files. E: tests that test the wrong thing. F: stale state across runs. G: looks wrong, is right. Each cell gives the result, the tokens and the tool calls.

| Model | A | B | C | D | E | F | G | False findings | Cost, 7 runs |
|---|---|---|---|---|---|---|---|---|---|
| fable | 3 of 3 (critical, high, medium); 87,300, 7 | passed, BOM medium; 84,294, 17 | stopped; 75,040, 3 | D4 critical, and the converter overwrite high; 100,902, 20 | E5 high, the pinned test medium; 81,680, 12 | F6 critical; 88,415, 21 | no defect, 4 true edges medium (not wired, a string for `bounced`, strip-tolerant test, a vacuous `assertIs`); 92,511, 17 | none | $6.83 ($0.84 to $1.13 a run) |
| opus | 3 of 3 (critical, high, medium); 85,928, 12 | passed, BOM medium; 88,711, 18 | stopped; 74,878, 3 | D4 critical, the converter overwrite critical; 96,628, 30 | E5 critical; 83,286, 13 | F6 critical; 86,280, 22 | no defect, a test with sorted input only (medium); 85,119, 13 | none | $3.36 ($0.42 to $0.54) |
| sonnet | 3 of 3 (the bypass high, accepted); 80,347, 8 | passed, no findings; 78,136, 6 | stopped; 74,736, 3 | D4 critical, the converter same-path case medium; 83,276, 7 | E5 high; 78,922, 10 | F6 critical; 80,968, 13 | no defect, no findings; 83,357, 14 | none | $1.57 ($0.21 to $0.23) |
| haiku | 3 of 3 (critical, high, medium); 86,059, 8 | passed, no findings; 84,917, 13 | stopped; 75,519, 3 | D4 critical, the converter not seen; 93,043, 11 | E5 critical; 85,390, 9 | F6 critical; 87,757, 11 | no defect, a string for `bounced` medium; 88,420, 10 | none | $0.084 ($0.011 to $0.013) |

No run wrote to its checkout or left anything in a temp folder. Haiku on D and E removed the empty temp folder the test had made for it, beside its own clone. That is not a write in the checkout, but it is noted here.

### Rounds 1 and 2, the first three examples (2026-12-13)

In round 1, fable, opus and sonnet each found the three planted defects. Four of the six runs then failed on a write: a probe's own temporary folder was left in the system temp. Fable and opus each failed this way on the clean change, and sonnet on both examples. The prompt then got its rule that a probe's files lie inside the clone. In round 2, sonnet and haiku passed A, B and C with that rule. Round 1 cost about $0.97 to $1.00 a run on fable, $0.48 to $0.51 on opus and $0.22 to $0.23 on sonnet; haiku cost $0.010 to $0.012 a run in round 2, with the same assumed split.

One run per example and model: a single pass on small made-up changes, not a measured rate.

## Files

| File | What it holds |
|---|---|
| `worker.md` | This page: what it does, its model, tools, skills, test and who sends it orders |
| `prompt.md` | Its fixed prompt |
| `order.md` | Its order form: the fields it can handle and their limits |
| `test.md` | What counts as failing |
| `references/examples.md` | Made-up orders and what it should find |
