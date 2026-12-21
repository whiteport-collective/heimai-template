---
tool: aivss-score
used_by: [idun]
skills: [governance]
needs: Python 3.10+
version: 0.1.0
---

# aivss-score

Sums an agent's ten AIVSS amplification factors and names its band, for the agentic risk score in a policy's risk file (dialog step 3.5). The factors and what 0, 0.5 and 1 mean for each are in the [risk template](../../templates/governance/risk.md#agentic-risk-score); the scoring is judgment, the sum is not.

## Commands

```bash
python agents/heim/tools/aivss-score/score.py --agent "Booking agent" \
  --autonomy 0.5 --tools 0.5 --language 1 --context 0 --non-determinism 0.5 \
  --opacity 0.5 --persistence 0.5 --identity 0 --multi-agent 0.5 --self-modification 0 [--json]
```

Every factor is required and is 0, 0.5 or 1; anything else is refused (exit 2).

## Output

The factor sum out of 10, the band and what it requires (Low up to 4: the default as written; Moderate up to 7: a named approver, outbound controls, a tested kill switch; High above 7: pre-deployment sign-off and the defences built before go-live), the caveat, and a row ready for the risk file's table. `--json` gives `{"agent", "factors", "factor_sum", "band", "meaning", "caveat"}`.

The bands are a Heim heuristic. AIVSS v0.8 uses the factor sum inside a per-vulnerability formula with a CVSS v4.0 base score, and its own severity bands apply to that final score; the tool prints this every time.
