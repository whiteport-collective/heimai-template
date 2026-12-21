"""HEI-15: a `~` in ~/.heimai/me.md is expanded, so `heim_dev:` is never joined onto the working folder."""
import os, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import paperclip as pc


def test_tilde_expanded():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "me.md"
        f.write_text('heim_dev: "~/heim/HeimAI-Dev"\npaperclip_web: https://a.b/~c\n', encoding="utf-8")
        assert pc.me("heim_dev", f) == os.path.expanduser("~/heim/HeimAI-Dev")
        assert Path(pc.me("heim_dev", f)).is_absolute()
        assert pc.me("paperclip_web", f) == "https://a.b/~c"
        assert pc.me("missing", f) is None
