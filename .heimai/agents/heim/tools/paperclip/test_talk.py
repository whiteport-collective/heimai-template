"""What the chain talks about, in the Heim (Mårten, 2026-12-18): one document per issue, and a glass link for Telegram."""
import sys, tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import paperclip as pc

ISSUE = {"identifier": "HEI-7", "title": "**Bold title** (more)\nsecond line", "description": "Do the thing.",
         "updatedAt": "2026-12-18T11:00:00.000Z", "status": "blocked"}
NAMES = {"a1": {"name": "Idun"}}


def test_the_document_holds_the_state_the_task_and_the_conversation_in_order():
    notes = [{"authorAgentId": "a1", "body": "## Done\nBuilt it.", "createdAt": "2026-12-18T10:00:00Z"},
             {"authorUserId": "u1", "body": "Thanks", "createdAt": "2026-12-18T10:30:00Z"},
             {"authorAgentId": "a1", "body": "First", "createdAt": "2026-12-18T09:00:00Z"}]
    with mock.patch.object(pc, "me", return_value=None):
        text = pc.talk_text(ISSUE, "blocked", "Idun", notes, NAMES, "https://pc/HEI/issues/HEI-7")
    assert text.startswith("---\nlang: en\ntalk: 2\nissue: HEI-7\nstatus: blocked\nagent: Idun\nupdated: 2026-12-18T11:00:00.000Z\n")
    assert "\n# HEI-7 Bold title (more)\n" in text
    assert "\nWaits for an answer · Idun · " in text
    assert "## Task\n\nDo the thing." in text
    assert text.index("First") < text.index("Built it.") < text.index("Thanks")
    assert "\n##### Done\n" in text  # a heading in a comment sits under the comment's own
    assert "### The board · " in text


def test_the_link_goes_to_the_glass_only_once_the_document_is_there():
    with tempfile.TemporaryDirectory() as d, mock.patch.object(pc, "me", return_value="https://glass.example/"):
        root = Path(d) / "HeimAI-Dev"
        assert pc.glass_link(root, "HEI-7") is None
        (root / pc.TALK_DIR).mkdir(parents=True)
        (root / pc.TALK_DIR / "HEI-7.md").write_text("x", encoding="utf-8")
        assert pc.glass_link(root, "HEI-7") == "https://glass.example/#/HeimAI-Dev/d/paperclip/issues/HEI-7.md"


def test_an_issue_links_to_the_stories_it_names_in_its_threads_project():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        for project, title in (("agents-quarters", "Demo 4: the agents work cleaner"), ("open-glass", "Something else")):
            prd = root / "heimdocs/04-projects" / project / "prd/prd.md"
            prd.parent.mkdir(parents=True)
            prd.write_text(f"# PRD\n\n### Story 5.23 {title}\n\n### Story 8.4 Apps\n", encoding="utf-8")
        index = pc.story_index(root)
        issue = {"title": "Demo steps (story 5.23 AC7)", "description": "**Thread:** `.heimai/tasks/products/agents-quarters.md` and stories 8.4"}
        assert pc.story_links(issue, index) == [
            "[Agents Quarters 5.23](../../../heimdocs/04-projects/agents-quarters/prd/prd.md#story-523-demo-4-the-agents-work-cleaner)",
            "[Agents Quarters 8.4](../../../heimdocs/04-projects/agents-quarters/prd/prd.md#story-84-apps)",
        ]
        assert len(pc.story_links({"title": "story 8.4", "description": ""}, index)) == 2
