"""HEI-12: one state folder per system, and a file at the old place moved once."""
import sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import paperclip as pc

H = Path("/home/u")


def test_three_systems():
    assert pc.state_dir("win32", {"LOCALAPPDATA": "C:/L"}, H) == Path("C:/L") / "heim"
    assert pc.state_dir("darwin", {}, H) == H / "Library" / "Application Support" / "heim"
    assert pc.state_dir("linux", {}, H) == H / ".local" / "state" / "heim"
    assert pc.state_dir("linux", {"XDG_STATE_HOME": "/x"}, H) == Path("/x/heim")


def test_old_file_moved_once():
    with tempfile.TemporaryDirectory() as d:
        old, new = Path(d) / "old", Path(d) / "new"
        old.mkdir()
        (old / "a.json").write_text("[1]")
        assert pc.state_file("a.json", new, old).read_text() == "[1]"
        assert not (old / "a.json").exists()
        (old / "a.json").write_text("[2]")
        assert pc.state_file("a.json", new, old).read_text() == "[1]"
