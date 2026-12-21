"""Story 5.23 AC1: a stuck chain sends exactly one message naming the largest holders."""
import sys, tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import paperclip as pc

ENV = {"free_mb": 400, "total_mb": 8000, "processes": 30, "disk_free_gb": 50}


def test_one_message_per_stop():
    with tempfile.TemporaryDirectory() as d, mock.patch.object(pc, "STUCK", Path(d) / "stuck.json"), \
            mock.patch.object(pc, "biggest_holders", return_value="node.exe (900 MB)"), \
            mock.patch.object(pc.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
        pc.say_stuck(ENV)
        pc.say_stuck(ENV)
        assert run.call_count == 1
        assert "node.exe (900 MB)" in run.call_args[0][0][run.call_args[0][0].index("--text") + 1]
