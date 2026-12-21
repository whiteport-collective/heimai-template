---
tool: governance-diff
used_by: [idun]
skills: [governance]
needs: Python 3.10+, git (for --rev)
version: 0.1.0
---

# governance-diff

The input to the conflict check: what changed between two versions of a policy, rule by rule, per file. A rule is a bold-led paragraph or bullet (`**P2. …**`), a table row keyed by its first cell, or the other prose of a section, each under its heading. The `Status:`, `Level:` and "Tailor in dialog" lines are ignored, since they differ in every copy. With `--org`, each changed rule says whether the business's policy names a rule with the same key and whether its framework mentions it. It only lists; whether a change is a conflict is the judgment in the [governance skill](../../skills/governance/SKILL.md#the-conflict-check). Reads only.

## Commands

```bash
# the default as it was before the last sync, against today's, with the business's policy beside it
python agents/heim/tools/governance-diff/diff.py governance-compliance/heim --rev HEAD~1 --org governance-compliance/northwind

# two folders
python agents/heim/tools/governance-diff/diff.py <new-folder> --old <old-folder> [--json]
```

`--rev` reads the old version of the same folder from git (`git show <rev>:<path>`), so the commit before the sync replaced the default is enough. Exactly one of `--old` and `--rev` is given.

## Output

Per file, `+` added, `~` changed (with the text from where it first differs, before and after) and `-` removed, then the counts. `--json` gives `{"schema": "heim-governance-diff/1", "old", "new", "org", "changes": [{"file", "change", "rule", "old", "new", "org_has_rule", "org_records_difference"}]}`; `change` is `added`, `changed`, `removed`, `file added` or `file removed`, and the two `org_` keys appear only with `--org`.

A renamed heading shows as its rules removed and added again; read those pairs together. Tried on 2026-11-19 between the older default and the Heim default with HeimAI's policy as `--org`: 14 added, 15 changed, 10 removed, every one a real change.

Exit codes: 0 listed, 2 a folder or revision that cannot be read.
