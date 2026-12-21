import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import logins  # noqa: E402

DATA = {
    "people": {
        "robin": {"name": "Robin", "profiles": {"robin": ["facebook", "linkedin", "accounted"]}},
        "alexexample": {"name": "Mårten", "profiles": {"publicera": ["youtube-studio"], "kanaler": ["linkedin"]}},
    },
    "services": {"accounted": {"url": "https://app.accounted.se/", "domain": "accounted.se", "cookie": None,
                               "login": ["/login"]}},
}


class Judge(unittest.TestCase):
    def test_signed_in_by_cookie(self):
        s = logins.SERVICES["linkedin"]
        self.assertEqual(logins.judge(s, "https://www.linkedin.com/feed/", [{"name": "li_at", "domain": ".www.linkedin.com"}]), "signed-in")

    def test_login_page_wins_over_a_cookie(self):
        s = logins.SERVICES["linkedin"]
        url = "https://www.linkedin.com/login/?session_redirect=x"
        self.assertEqual(logins.judge(s, url, [{"name": "li_at", "domain": ".linkedin.com"}]), "signed-out")

    def test_no_cookie_is_signed_out(self):
        s = logins.SERVICES["facebook"]
        self.assertEqual(logins.judge(s, "https://www.facebook.com/", [{"name": "datr", "domain": ".facebook.com"}]), "signed-out")

    def test_cookie_on_another_domain_does_not_count(self):
        s = logins.SERVICES["youtube-studio"]
        self.assertEqual(logins.judge(s, "https://studio.youtube.com/", [{"name": "SAPISID", "domain": ".google.com"}]), "signed-out")

    def test_no_tab_is_unknown(self):
        self.assertEqual(logins.judge(logins.SERVICES["google"], None, None), "unknown")

    def test_service_without_cookie_judged_by_url(self):
        s = DATA["services"]["accounted"]
        self.assertEqual(logins.judge(s, "https://app.accounted.se/home", []), "signed-in")
        self.assertEqual(logins.judge(s, "https://app.accounted.se/login", []), "signed-out")


class Verdict(unittest.TestCase):
    def test_dropped_only_after_signed_in(self):
        self.assertEqual(logins.verdict("signed-out", "signed-in"), "dropped")
        self.assertEqual(logins.verdict("signed-out", None), "signed-out")
        self.assertEqual(logins.verdict("signed-in", "signed-out"), "signed-in")


class People(unittest.TestCase):
    def test_by_key_or_name(self):
        self.assertEqual(logins.person_profiles(DATA, "Robin"), {"robin": ["facebook", "linkedin", "accounted"]})
        self.assertIn("publicera", logins.person_profiles(DATA, "mårten"))

    def test_unknown_person_stops(self):
        with self.assertRaises(SystemExit):
            logins.person_profiles(DATA, "nobody")

    def test_file_services_extend_heims(self):
        known = logins.services_of(DATA)
        self.assertIn("accounted", known)
        self.assertEqual(known["linkedin"]["cookie"], "li_at")


class Show(unittest.TestCase):
    """The flow against a fake OpenClaw: tabs opened by label, judged, the state kept, nothing printed of a value."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name) / "logins.json"
        self.calls = []

        def fake_oc(profile, *args, timeout=60):
            self.calls.append((profile, args))
            if args[0] == "start":
                return {"running": True, "headless": False}
            if args[0] == "tabs":
                return {"tabs": [
                    {"label": "facebook", "url": "https://www.facebook.com/"},
                    {"label": "linkedin", "url": "https://www.linkedin.com/login/"},
                    {"label": "accounted", "url": "https://app.accounted.se/home"},
                ]}
            if args[0] == "cookies":
                return {"cookies": [{"name": "c_user", "domain": ".facebook.com", "value": "SECRET"}]}
            return {}

        self.p = [mock.patch.object(logins, "STATE", self.state), mock.patch.object(logins, "oc", fake_oc),
                  mock.patch.object(logins.time, "sleep", lambda s: None)]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def test_rows_and_state(self):
        rows = logins.show(DATA, "robin", None, True, 0)
        got = {r["service"]: r["status"] for r in rows}
        self.assertEqual(got, {"facebook": "signed-in", "linkedin": "signed-out", "accounted": "signed-in"})
        self.assertNotIn("SECRET", json.dumps(rows))
        self.assertNotIn("SECRET", self.state.read_text(encoding="utf-8"))

    def test_existing_tab_reused_not_opened_again(self):
        logins.show(DATA, "robin", None, True, 0)
        opened = [a for _, a in self.calls if a[0] == "open"]
        self.assertEqual(opened, [])  # every service already had a tab with its label
        self.assertTrue(any(a[0] == "navigate" for _, a in self.calls))

    def test_dropped_on_second_check(self):
        self.state.write_text(json.dumps({"robin/linkedin": {"status": "signed-in"}}), encoding="utf-8")
        rows = logins.show(DATA, "robin", None, False, 0)
        self.assertEqual({r["service"]: r["status"] for r in rows}["linkedin"], "dropped")

    def test_no_open_opens_nothing(self):
        logins.show(DATA, "robin", None, False, 0)
        self.assertFalse(any(a[0] in ("open", "navigate") for _, a in self.calls))


if __name__ == "__main__":
    unittest.main()
