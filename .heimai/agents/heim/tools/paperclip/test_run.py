"""Decision 66, #117 and #118: `run` makes a Paperclip run from a GitHub issue, named by its number, and sets the board."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import paperclip as pc

URL = "https://github.com/o/r/issues/113"
ISSUE = {"number": 113, "title": "Öppna ärenden's view in the glass", "url": URL, "state": "OPEN"}
FIELDS = {"fields": [{"id": "F1", "name": "Title"}, {"id": "F2", "name": "Status", "options": [
    {"id": "o1", "name": "Todo"}, {"id": "o2", "name": "In Progress"}, {"id": "o3", "name": "Done"}]}]}


class GH:
    """gh, mocked: answers the reads, records every call."""
    def __init__(self, issue=ISSUE, on_board=True):
        self.issue, self.on_board, self.calls = issue, on_board, []

    def __call__(self, *args):
        self.calls.append(args)
        if args[:2] == ("issue", "view"):
            return json.dumps(self.issue)
        if args[:2] == ("project", "list"):
            return json.dumps({"projects": [{"id": "P0", "number": 3, "title": "Other"}, {"id": "P4", "number": 4, "title": "Heim development"}]})
        if args[:2] == ("project", "field-list"):
            return json.dumps(FIELDS)
        if args[:2] == ("project", "item-list"):
            items = [{"id": "I9", "status": "Todo", "content": {"url": URL}}] if self.on_board else []
            return json.dumps({"items": [{"id": "I1", "status": "Done", "content": {"url": URL + "0"}}, *items]})
        if args[:2] == ("project", "item-add"):
            return json.dumps({"id": "I-new"})
        return ""


class API:
    """Paperclip's API, mocked."""
    def __init__(self, open_=()):
        self.open_, self.calls = list(open_), []

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        if path == "/companies":
            return [{"id": "c1", "name": "HeimAI-Dev", "issuePrefix": "HEI"}]
        if path.endswith("/agents"):
            return [{"id": "a-dn", "name": "Develop Now"}, {"id": "a-idun", "name": "Idun"}, {"id": "a-m", "name": "Mimir"}]
        if method == "GET" and "/issues" in path:
            return self.open_
        if method == "POST":
            return {"id": "i1", "identifier": "HEI-400"}
        return {}


def args(**kw):
    base = dict(ref="o/r#113", agent="Develop Now", reviewer="Idun", board_user="local-board", company="HeimAI-Dev", dry_run=False)
    return mock.Mock(**{**base, **kw})


def run(a, gh=None, api=None):
    """cmd_run with gh and Paperclip mocked: (exit code, gh, api, what it printed)."""
    gh, api, out = gh or GH(), api or API(), io.StringIO()
    with mock.patch.object(pc, "gh", gh), mock.patch.object(pc, "call", api), contextlib.redirect_stdout(out):
        code = pc.cmd_run(a)
    return code, gh, api, out.getvalue()


def test_the_run_is_named_by_the_github_issue_links_it_and_wakes_the_agent():
    code, gh, api, out = run(args())
    assert code == 0
    post = next(c for c in api.calls if c[0] == "POST")
    assert post[2]["title"] == "#113 Öppna ärenden's view in the glass"
    assert f"**GitHub issue:** [o/r#113]({URL})" in post[2]["description"]
    assert "The GitHub issue is the task" in post[2]["description"]
    assert "`pc/113-oppna-arendens-view-in-the`" in post[2]["description"] and "Closes #113" in post[2]["description"]
    assert [s["type"] for s in post[2]["executionPolicy"]["stages"]] == ["review", "approval"]
    assert ("PATCH", "/issues/i1", {"assigneeAgentId": "a-dn"}) in api.calls
    assert "#113" in out and "HEI-400" not in out


def test_the_board_follows_the_run_in_progress():
    _, gh, _, _ = run(args())
    assert ("project", "item-edit", "--id", "I9", "--project-id", "P4", "--field-id", "F2",
            "--single-select-option-id", "o2") in gh.calls
    _, gh, _, _ = run(args(), gh=GH(on_board=False))
    assert any(c[:2] == ("project", "item-add") for c in gh.calls)
    assert any(c[:4] == ("project", "item-edit", "--id", "I-new") for c in gh.calls)


def test_a_dry_run_makes_and_changes_nothing():
    code, gh, api, out = run(args(dry_run=True))
    assert code == 0 and api.calls == []
    assert not any(c[1] in ("item-edit", "item-add") for c in gh.calls)
    assert "from Todo to In Progress" in out


def test_a_closed_or_already_running_issue_is_refused():
    try:
        run(args(), gh=GH(issue={**ISSUE, "state": "CLOSED"}))
        assert False
    except SystemExit as e:
        assert "closed" in str(e.code)
    running = {"identifier": "HEI-3", "title": "#113 x", "status": "in_progress", "description": f"**GitHub issue:** [o/r#113]({URL})"}
    try:
        run(args(), api=API(open_=[running]))
        assert False
    except SystemExit as e:
        assert "already running" in str(e.code)


def test_the_person_hears_the_number_and_the_title_not_the_hei_number():
    gh_run = {"identifier": "HEI-400", "title": "#113 Issues in the glass", "status": "todo", "id": "i1",
              "description": f"**GitHub issue:** [o/r#113]({URL})"}
    assert pc.shown(gh_run) == "#113 Issues in the glass" and pc.shown_id(gh_run) == "#113"
    assert pc.shown({"identifier": "HEI-7", "title": "A point"}) == "HEI-7 A point"
    with tempfile.TemporaryDirectory() as d, mock.patch.object(pc, "EVENTS_SEEN", Path(d) / "seen.json"), \
            mock.patch.object(pc, "call", API(open_=[gh_run])), mock.patch.object(pc, "tell") as tell:
        (Path(d) / "seen.json").write_text("{}", encoding="utf-8")
        pc.cmd_events(mock.Mock(company="HeimAI-Dev", dry_run=True, checkout=d))
    event, text = tell.call_args[0][1], tell.call_args[0][2]
    assert event == "planned" and text == "#113 Issues in the glass" and tell.call_args[1]["link"] == URL


def test_done_closes_a_github_run_without_a_thread():
    issue = {"id": "i1", "companyId": "c1", "status": "in_review", "title": "#113 x", "description": f"**GitHub issue:** [o/r#113]({URL})"}
    calls = []

    def api(method, path, body=None):
        calls.append((method, path, body))
        if path == "/companies":
            return [{"id": "c1", "name": "HeimAI-Dev"}]
        if method == "PATCH":
            issue["status"] = "done"
        return issue

    with mock.patch.object(pc, "call", api), mock.patch.object(pc, "set_status") as set_status, \
            contextlib.redirect_stdout(io.StringIO()):
        pc.cmd_done(mock.Mock(company="HeimAI-Dev", identifier="HEI-400", thread=None, point=None, note="Merged. Try it: x"))
    assert not set_status.called and ("PATCH", "/issues/i1", {"status": "done", "comment": "Merged. Try it: x"}) in calls


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
