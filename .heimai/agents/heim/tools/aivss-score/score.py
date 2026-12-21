#!/usr/bin/env python3
"""Sum an agent's ten AIVSS amplification factors and name its band.

Each factor is 0, 0.5 or 1. The bands (Low up to 4, Moderate up to 7, High above) are a
Heim heuristic, not AIVSS's own severity scale. See tool.md.
"""
from __future__ import annotations

import argparse
import json
import sys

FACTORS = ("autonomy", "tools", "language", "context", "non-determinism",
           "opacity", "persistence", "identity", "multi-agent", "self-modification")
CAVEAT = ("The bands are a Heim heuristic. AIVSS v0.8 uses the factor sum inside a per-vulnerability "
          "formula with a CVSS v4.0 base score, and its own severity bands apply to that final score.")


def band(total: float) -> tuple[str, str]:
    if total <= 4:
        return "Low", "The default policy is enough."
    if total <= 7:
        return "Moderate", ("Every policy file applies; access and agents at full depth (tool inventory, kill switch, "
                            "memory scope, prompt injection defence); a named approver.")
    return "High", ("As Moderate, plus a named pre-deployment approver and sign-off date in agents before the agent "
                    "goes live; the kill switch and prompt injection defence are built before go-live.")


def main() -> int:
    ap = argparse.ArgumentParser(description="AIVSS factor sum and band for one agent (see tool.md).")
    ap.add_argument("--agent", default="", help="the agent's name, for the output")
    for f in FACTORS:
        ap.add_argument(f"--{f}", type=float, required=True, metavar="0|0.5|1")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    values = {f: getattr(a, f.replace("-", "_")) for f in FACTORS}
    bad = [f"{k}={v}" for k, v in values.items() if v not in (0, 0.5, 1)]
    if bad:
        print(f"Refused: each factor is 0, 0.5 or 1 ({', '.join(bad)}).", file=sys.stderr)
        return 2
    total = round(sum(values.values()), 1)
    level, meaning = band(total)
    if a.json:
        print(json.dumps({"agent": a.agent, "factors": values, "factor_sum": total, "band": level,
                          "meaning": meaning, "caveat": CAVEAT}, indent=2))
        return 0
    print(f"{a.agent + ': ' if a.agent else ''}Factor_Sum {total} of 10, {level}")
    print("  " + "  ".join(f"{k} {v:g}" for k, v in values.items()))
    print(f"  {meaning}")
    print(f"  {CAVEAT}")
    print(f"  Row for risk.md: | {a.agent or '<agent>'} | " + " ".join(f"{v:g}" for v in values.values())
          + f" | {total} | {level} | <date, who> |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
