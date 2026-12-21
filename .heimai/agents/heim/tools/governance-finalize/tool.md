---
tool: governance-finalize
used_by: [idun]
skills: [governance]
needs: Python 3.10+
version: 0.1.0
---

# governance-finalize

Writes down an approval that a person gave. Once the business's approver has said yes to the policy, it sets `Status: approved v<version> <date>, <role>` in every file of `<governance>/<org>/`, removes the "Tailor in dialog" lines, fills the approval block in `framework.md` and adds a row to its version history. It needs the approver's name and role; an agent never approves ([the guardrail](../../guardrails/governance.md)).

## Commands

```bash
python agents/heim/tools/governance-finalize/finalize.py --org northwind --version 1.0 \
  --approved-by "Åsa Berg" --role "Approver, owner"            # shows what would change
python agents/heim/tools/governance-finalize/finalize.py ... --yes                    # writes
```

`--heim <folder>` points at another Heim; `--date` sets the date (default today).

## What it does and refuses

- Refuses without `--approved-by` and `--role`, and refuses a synced copy (a folder with `.source`, exit 3): approve in the source Heim.
- Lists the placeholders still unfilled (`{supervisory authority}`, `{account}` …): the policy is approved as it stands unless they are filled first, so show them to the approver before the yes.
- Does not rebuild the documents index: check that the framework's Documents table lists every file before running it.
- Does not commit or sync. It prints the commit message; the sync to the business's other Heims waits for the person's yes.

Exit codes: 0 done or shown, 2 refused or no Heim, 3 a synced copy.
