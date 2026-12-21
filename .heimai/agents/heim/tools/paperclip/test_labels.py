"""#121: the label build starts a run, and comes off; build:mimir wakes Mimir; a refused run keeps its label."""
import argparse
import json
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import paperclip as pc

LISTED = [{"number": 91, "labels": [{"name": "open-glass"}, {"name": "build"}]},
          {"number": 92, "labels": [{"name": "build:mimir"}]},
          {"number": 93, "labels": [{"name": "open-glass"}]}]


def run_labels(run_result):
    calls, runs = [], []

    def gh(*args):
        calls.append(args)
        return json.dumps(LISTED) if args[:2] == ("issue", "list") else ""

    def fake_run(a):
        runs.append((a.ref, a.agent))
        return run_result(a)

    a = argparse.Namespace(build_repo=["o/r"], dry_run=False, company="HeimAI-Dev")
    with mock.patch.object(pc, "gh", gh), mock.patch.object(pc, "cmd_run", fake_run):
        pc.cmd_labels(a)
    return calls, runs


def test_build_starts_a_run_and_the_label_comes_off():
    calls, runs = run_labels(lambda a: 0)
    assert runs == [("o/r#91", "Develop Now"), ("o/r#92", "Mimir")]
    removed = [c for c in calls if c[:2] == ("issue", "edit")]
    assert ("issue", "edit", "91", "-R", "o/r", "--remove-label", "build") in removed
    assert ("issue", "edit", "92", "-R", "o/r", "--remove-label", "build:mimir") in removed


def test_already_running_takes_the_label_off_and_another_refusal_keeps_it():
    def refuse(a):
        if a.ref.endswith("#91"):
            raise SystemExit("#91 is already running in Paperclip (HEI-1); nothing new is made.")
        raise SystemExit("No agent named 'Mimir' in HeimAI-Dev.")
    calls, _ = run_labels(refuse)
    removed = [c[2] for c in calls if c[:2] == ("issue", "edit")]
    assert removed == ["91"]


if __name__ == "__main__":
    test_build_starts_a_run_and_the_label_comes_off()
    test_already_running_takes_the_label_off_and_another_refusal_keeps_it()
    print("test_labels 2 ok")
