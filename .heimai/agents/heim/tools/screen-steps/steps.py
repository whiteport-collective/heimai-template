#!/usr/bin/env python3
"""
steps.py: screen-steps, what a recording from meeting-live becomes (tool.md beside this file).

    python steps.py mark <the recording's folder> <kind> "<text>"

mark appends one line to steps.jsonl in the folder, {"t": <seconds>, "kind": …, "text": …}, with t on the recording's
clock: the same as `start` in transcript.jsonl, the time in me.wav and them.wav and the frames' names. The clock is
meeting-live's (`t0` in the transcript's joined row). A mark after the recording has ended is put at its end.
The other commands in tool.md are not built yet.
"""

import argparse
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

KINDS = ("start", "do", "check", "problem", "fix", "private-start", "private-end", "step", "struggle", "hint",
         "feedback", "decision", "action", "question", "shown", "topic", "done", "gave-up", "note")


def _meeting_live():
    spec = importlib.util.spec_from_file_location("meeting_live", HERE.parent / "meeting-live" / "meeting_live.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ml = _meeting_live()


def mark(folder, kind, text=""):
    """Returns (exit code, the one line)."""
    d = Path(folder)
    if kind not in KINDS:
        return 1, f"screen-steps: no kind {kind!r}; the kinds: {', '.join(KINDS)}"
    rows = ml.transcript_rows(d)
    now = ml.clock(d, rows)
    if now is None:
        return 1, f"screen-steps: no recording's clock in {d} (no transcript.jsonl with its joined row): start it first"
    ended = next((r for r in reversed(rows) if r.get("event") == "ended" and r.get("duration") is not None), None)
    after = ""
    if ended and now > ended["duration"]:
        now, after = float(ended["duration"]), " (the recording had ended: at its end)"
    row = {"t": round(now, 1), "kind": kind, "text": text}
    with open(d / "steps.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0, f"Marked {kind} at {ml.mmss(now)}{after}: {d / 'steps.jsonl'}"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="screen-steps", description="What a recording from meeting-live becomes.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mark", help="one line in steps.jsonl, on the recording's clock")
    m.add_argument("folder", help="the recording's folder, as meeting-live start printed it")
    m.add_argument("kind", help=", ".join(KINDS))
    m.add_argument("text", nargs="?", default="", help="what it is, in one line (may be empty, as for private-end)")
    a = ap.parse_args(argv)
    code, line = mark(a.folder, a.kind, a.text)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
