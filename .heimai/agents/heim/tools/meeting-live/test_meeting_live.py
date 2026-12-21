"""Tests for meeting-live start and stop: the microphone rule, reading me.md, the screen by name, and a start and stop
with a stand-in recorder (no device is opened). Run: python -m unittest discover -s <this folder>"""
import argparse
import json
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import meeting_live as ml  # noqa: E402
import mic_rule  # noqa: E402

JABRA = {"name": "Microphone (Jabra Evolve2 65)", "form_factor": 5, "enumerator": "USB"}
BT = {"name": "Headset (WH-1000XM4 Hands-Free AG Audio)", "form_factor": 5, "enumerator": "BTHHFENUM"}
SHURE = {"name": "Microphone (Shure MV7)", "form_factor": 4, "enumerator": "USB"}
ARRAY = {"name": "Microphone Array (Realtek High Definition Audio(SST))", "form_factor": 4, "enumerator": "INTELAUDIO"}
SURFACE = {"name": "Microphone (Surface Stereo Microphones)", "form_factor": 4, "enumerator": "INTELAUDIO"}
SCREEN_MIC = {"name": "Microphone (Qreator 27 Audio)", "form_factor": 4, "enumerator": "USB"}
CAMERA = {"name": "Microphone (Logitech BRIO)", "form_factor": 4, "enumerator": "USB"}
IPAD = {"name": "Microphone (Nora's iPad)", "form_factor": 4, "enumerator": "SWD"}
STEREO_MIX = {"name": "Stereo Mix (Realtek High Definition Audio(SST))", "form_factor": 2, "enumerator": "INTELAUDIO"}
NAMELESS_HEADSET = {"name": "Headset Microphone (USB Audio Device)"}

SURFACE_PANEL = {"n": 1, "name": "Surface Panel", "device": "\\\\.\\DISPLAY1", "width": 2736, "height": 1824, "primary": True}
QREATOR = {"n": 2, "name": "Qreator 27", "device": "\\\\.\\DISPLAY2", "width": 2560, "height": 1440, "primary": False}


class MicrophoneRule(unittest.TestCase):
    def name(self, devices, rule="", screens=()):
        d, why, seen = mic_rule.pick(devices, rule, screens)
        return d and d["name"], why

    def test_the_headset_when_plugged_in_whatever_the_order(self):
        self.assertEqual(self.name([SCREEN_MIC, ARRAY, SHURE, JABRA])[0], JABRA["name"])
        self.assertEqual(self.name([ARRAY, BT])[0], BT["name"])
        self.assertEqual(self.name([ARRAY, NAMELESS_HEADSET])[0], NAMELESS_HEADSET["name"])

    def test_else_an_external_microphone_else_the_computers_own(self):
        self.assertEqual(self.name([ARRAY, SHURE]), (SHURE["name"], "an external microphone"))
        self.assertEqual(self.name([SURFACE]), (SURFACE["name"], "the computer's own"))

    def test_never_a_screen_camera_phone_or_virtual_one_even_when_it_is_the_only_external(self):
        # The screen's microphone is found by its screen's own name (EDID), as on 2026-11-11.
        self.assertEqual(self.name([SCREEN_MIC, CAMERA, IPAD, STEREO_MIX, ARRAY], screens={"Qreator 27"})[0], ARRAY["name"])
        d, why, seen = mic_rule.pick([SCREEN_MIC, CAMERA, IPAD, STEREO_MIX], "", {"Qreator 27"})
        self.assertIsNone(d)
        self.assertEqual([k for _, k in seen], ["never: screen", "never: camera", "never: phone", "never: virtual"])

    def test_the_words_in_microphone_name_one_first_and_exclude_others(self):
        rule = 'the "Shure MV7" when plugged in, else the headset; never a screen\'s, the iPad\'s or a Jabra'
        self.assertEqual(self.name([JABRA, SHURE, ARRAY], rule), (SHURE["name"], "named in microphone: (Shure MV7)"))
        self.assertEqual(self.name([JABRA, ARRAY], rule)[0], ARRAY["name"])  # Jabra is never; the headset rule yields

    def test_the_rule_in_words_as_written_in_me_md(self):
        rule = "the headphones when plugged in, else the computer's microphone; never a screen's, the iPad's or a camera's"
        prefer, never = mic_rule.parse_rule(rule)
        self.assertEqual(prefer, [])
        self.assertEqual(never, ["screen", "phone", "camera"])
        # "Qreator 27 Audio" has no screen word: only the screen's own name (its EDID, which the backend reads) gives it away.
        self.assertEqual(self.name([SCREEN_MIC, SURFACE], rule)[0], SCREEN_MIC["name"])
        self.assertEqual(self.name([SCREEN_MIC, SURFACE], rule, {"Qreator 27"})[0], SURFACE["name"])

    def test_swedish_never(self):
        self.assertEqual(mic_rule.parse_rule("hörlurarna, annars datorns; aldrig skärmens eller kamerans")[1], ["screen", "camera"])

    def test_windows_default_counts_for_nothing(self):
        # The default flag is not even read: the screen's microphone as default is still passed over.
        default_screen = dict(SCREEN_MIC, default=True)
        self.assertEqual(self.name([default_screen, ARRAY], screens={"Qreator 27"})[0], ARRAY["name"])


class ReadingMe(unittest.TestCase):
    ME = textwrap.dedent("""\
        ---
        name: Nora Example
        recordings: C:/Users/nora/Videos/Heim Recordings
        screens:
          Datorskärmen: Surface Panel 2736x1824
          Stora skärmen: "Qreator 27"
        microphone: the headphones when plugged in, else the computer's microphone; never a screen's
        list:
          - one
          - two
        ---

        # Who sits here
        recordings: not this one
        """)

    def test_keys_mappings_and_lists(self):
        me = ml.airlock.front_matter(self.ME)
        self.assertEqual(me["recordings"], "C:/Users/nora/Videos/Heim Recordings")
        self.assertEqual(me["screens"], {"Datorskärmen": "Surface Panel 2736x1824", "Stora skärmen": "Qreator 27"})
        self.assertTrue(me["microphone"].startswith("the headphones"))
        self.assertEqual(me["list"], ["one", "two"])

    def test_no_front_matter_is_no_keys(self):
        self.assertEqual(ml.airlock.front_matter("# Just text\nrecordings: x\n"), {})

    def test_a_missing_file_is_no_keys(self):
        self.assertEqual(ml.airlock.read_me(Path(tempfile.gettempdir()) / "no-such-me.md"), {})

    def test_recordings_falls_back_to_videos_and_says_so(self):
        folder, source = ml.airlock.recordings_folder({})
        self.assertEqual(folder.name, "Heim Recordings")
        self.assertIn("no recordings:", source)
        folder, source = ml.airlock.recordings_folder({"recordings": "D:/Rec"})
        self.assertEqual((str(folder).replace("\\", "/"), source), ("D:/Rec", "recordings: in ~/.heimai/me.md"))


    def test_a_comment_after_a_value_is_not_part_of_it(self):
        me = ml.airlock.front_matter(textwrap.dedent("""            ---
            recordings: C:/Users/nora/Videos/Heim Recordings   # always local, never a synced folder
            quoted: "C:/Rec #1"  # kept: the hash is inside the quotes
            screens:
              Datorskärmen: Surface Panel 2736x1824   # the laptop
              Stora skärmen: "Qreator 27"  # the big one
            ---
            """))
        self.assertEqual(me["recordings"], "C:/Users/nora/Videos/Heim Recordings")
        self.assertEqual(me["quoted"], "C:/Rec #1")
        self.assertEqual(me["screens"], {"Datorskärmen": "Surface Panel 2736x1824", "Stora skärmen": "Qreator 27"})
        folder, _ = ml.airlock.recordings_folder(me)
        self.assertEqual(folder.name, "Heim Recordings")

    def test_a_commented_non_ascii_screens_name_is_found_as_the_shell_hands_it_over(self):
        me = ml.airlock.front_matter("---\nscreens: Datorskärmen: Surface Panel   # the laptop\n---\n")
        name = "Datorskärmen"
        for argv in (name, name.encode("utf-8").decode("cp1252"), name.encode("utf-8").decode("cp850"),
                     "Datorskärmen"):
            s, label = ml.resolve_screen(argv, me["screens"], [SURFACE_PANEL, QREATOR])
            self.assertEqual(s["n"], 1, argv)
            self.assertIn('"Datorskärmen"', label)


class ScreenByName(unittest.TestCase):
    SCREENS = [SURFACE_PANEL, QREATOR]

    def test_the_persons_name_either_way_round(self):
        for me in ({"Datorskärmen": "Surface Panel 2736x1824", "Stora skärmen": "Qreator 27"},
                   {"Surface Panel": "Datorskärmen", "Qreator 27": "Stora skärmen"},
                   ["Datorskärmen: Surface Panel", "Stora skärmen: DISPLAY2"],
                   "Datorskärmen: Surface Panel; Stora skärmen: Qreator 27"):
            s, label = ml.resolve_screen("stora skärmen", me, self.SCREENS)
            self.assertEqual(s["n"], 2, me)
            self.assertIn('"Stora skärmen"', label)

    def test_no_screen_named_is_the_main_one_with_its_name(self):
        s, label = ml.resolve_screen(None, {"Datorskärmen": "Surface Panel"}, self.SCREENS)
        self.assertEqual(s["n"], 1)
        self.assertIn('"Datorskärmen"', label)
        self.assertIn("the main screen", label)

    def test_without_screens_in_me_the_systems_name_and_it_says_so(self):
        s, label = ml.resolve_screen("Qreator", None, self.SCREENS)
        self.assertEqual(s["n"], 2)
        self.assertIn("no screens: in ~/.heimai/me.md", label)
        s, label = ml.resolve_screen("Datorskärmen", None, [SURFACE_PANEL])  # the only screen
        self.assertEqual(s["n"], 1)
        self.assertIn("the only screen", label)

    def test_a_number_all_and_none(self):
        self.assertEqual(ml.resolve_screen("2", None, self.SCREENS)[0]["n"], 2)
        self.assertEqual(ml.resolve_screen("all", None, self.SCREENS)[0], "all")
        self.assertIsNone(ml.resolve_screen("none", None, self.SCREENS)[0])

    def test_an_unknown_or_unplugged_name_stops_with_the_choices(self):
        with self.assertRaises(ValueError) as e:
            ml.resolve_screen("the TV", {"Datorskärmen": "Surface Panel"}, self.SCREENS)
        self.assertIn("Datorskärmen", str(e.exception))
        self.assertIn("2 Qreator 27 2560x1440", str(e.exception))
        with self.assertRaises(ValueError) as e:
            ml.resolve_screen("Projektorn", {"Projektorn": "Epson EB-W49"}, self.SCREENS)
        self.assertIn("is not connected", str(e.exception))


FAKE_RECORDER = textwrap.dedent("""\
    import json, sys, time, wave
    from pathlib import Path
    d = Path(sys.argv[sys.argv.index("--dir") + 1])
    print("Listening: Me <- fake", flush=True)
    def row(r):
        with open(d / "transcript.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\\n")
    row({"event": "joined", "title": "fake"})
    waves = []
    for name in ("them.wav", "me.wav"):
        w = wave.open(str(d / name), "wb")
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        waves.append(w)
    time.sleep(0.3)  # the sound card's first block
    for w in waves:
        w.writeframes(bytes(2 * 16000))
    row({"n": 1, "start": 0.4, "speaker": "Me", "text": "Hallå, åtta"})
    while not (d / "STOP").exists():
        time.sleep(0.1)
    time.sleep(0.5)  # closing audio and video takes a moment
    for w in waves:
        w.writeframes(bytes(2 * 16000))
        w.close()
    (d / "STOP").unlink()
    row({"event": "ended", "reason": "stopped", "duration": 2.0})
    """)

# What Idun saw on 2026-12-13: the speech model's cache was on a disk that was not connected.
DIES_AT_ONCE = textwrap.dedent("""\
    import sys, time
    time.sleep(0.5)
    print("Loading the speech recognition (KBLab/kb-whisper-small) …", flush=True)
    print("Traceback (most recent call last):", file=sys.stderr)
    print("FileNotFoundError: [WinError 3] The system cannot find the path specified: 'E:'", file=sys.stderr)
    sys.exit(1)
    """)

SILENT = "import time\ntime.sleep(30)\n"

# A stand-in recorder that knows PAUSE the way local.py does: a paused row when the file appears, a resumed row with the
# pause's length when it goes, and the pauses' sum in the end row.
PAUSING_RECORDER = textwrap.dedent("""\
    import json, sys, time, wave
    from pathlib import Path
    d = Path(sys.argv[sys.argv.index("--dir") + 1])
    t0 = time.time()
    def row(r):
        with open(d / "transcript.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\\n")
    row({"event": "joined", "title": "fake", "t0": t0})
    for name in ("them.wav", "me.wav"):
        w = wave.open(str(d / name), "wb")
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(bytes(2 * 16000))
        w.close()
    since, total = None, 0.0
    while not (d / "STOP").exists():
        time.sleep(0.1)
        now = time.time() - t0
        if (d / "PAUSE").exists() and since is None:
            since = now
            row({"event": "paused", "start": round(now, 1)})
        elif not (d / "PAUSE").exists() and since is not None:
            total += now - since
            row({"event": "resumed", "start": round(now, 1), "paused": round(now - since, 1)})
            since = None
    (d / "STOP").unlink()
    row({"event": "ended", "reason": "stopped", "duration": 1.0, "paused": round(total, 1)})
    """)


class FakeWindows:
    """The backend's surface, with a stand-in recorder instead of local.py."""
    NAME = "fake"

    def __init__(self, folder, devices, screens, recorder=FAKE_RECORDER):
        self.devices, self.connected, self.procs = devices, screens, {}
        self.script = folder / "fake_recorder.py"
        self.script.write_text(recorder, encoding="utf-8")

    def missing(self):
        return None

    def has_ffmpeg(self):
        return True

    def screens(self):
        return self.connected

    def screen_names(self):
        return {"Qreator 27"}

    def microphones(self):
        return self.devices

    def launch(self, args, folder):
        self.args = args
        with open(folder / "recorder.log", "ab") as log:
            p = subprocess.Popen([sys.executable, str(self.script), *args], stdout=log, stderr=subprocess.STDOUT)
        self.procs[p.pid] = p
        return p

    def alive(self, pid):
        return self.procs[pid].poll() is None


def start_args(**kw):
    a = dict(title=None, screen=None, region=None, mic=None, no_mic=False, them=None, me=None, lang=None, dry_run=False)
    a.update(kw)
    return argparse.Namespace(**a)


class StartAndStop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.rec = self.root / "Heim Recordings"
        self.me = {"recordings": str(self.rec), "screens": {"Datorskärmen": "Surface Panel 2736x1824"}}

    def tearDown(self):
        for p in getattr(self, "be", FakeWindows(self.root, [], [])).procs.values():
            if p.poll() is None:
                p.kill()
            p.wait()
        self.tmp.cleanup()

    def test_start_picks_everything_records_in_the_background_and_stop_closes_it_whole(self):
        self.be = FakeWindows(self.root, [SCREEN_MIC, ARRAY, JABRA], [SURFACE_PANEL, QREATOR])
        code, line = ml.start(start_args(title="Demo x", screen="Datorskärmen"), self.be, self.me, wait=0.5)
        self.assertEqual(code, 0, line)
        folders = list(self.rec.iterdir())
        self.assertEqual(len(folders), 1)
        d = folders[0]
        self.assertRegex(d.name, r"^\d{4}-\d\d-\d\d_\d\d-\d\d-demo-x$")
        self.assertEqual(line.count("\n"), 0)
        self.assertIn(str(d), line)
        self.assertIn('screen 1 "Datorskärmen" (Surface Panel 2736x1824)', line)
        self.assertIn("microphone Microphone (Jabra Evolve2 65) (the headset, by the rule", line)
        self.assertIn("no microphone: in ~/.heimai/me.md", line)
        self.assertIn("the sound is being written", line)
        self.assertEqual(self.be.args[self.be.args.index("--mic") + 1], JABRA["name"])
        self.assertEqual(self.be.args[self.be.args.index("--monitor") + 1], "1")
        info = json.loads((d / "recorder.json").read_text(encoding="utf-8"))
        self.assertTrue(self.be.alive(info["pid"]))

        code, line = ml.stop(d, self.be, timeout=20)
        self.assertFalse(self.be.alive(info["pid"]))
        self.assertFalse((d / "STOP").exists())
        # screen.mp4 is missing in the stand-in: stop says so instead of calling it whole.
        self.assertEqual(code, 1, line)
        self.assertIn("Stopped:", line)
        self.assertIn("them.wav 0:02, me.wav 0:02", line)
        self.assertIn("transcript 1 utterances", line)
        self.assertIn("NOT WHOLE: no screen.mp4", line)

    def test_without_a_screen_a_clean_stop_is_whole(self):
        self.be = FakeWindows(self.root, [ARRAY], [SURFACE_PANEL])
        code, line = ml.start(start_args(screen="none"), self.be, self.me, wait=0.5)
        self.assertEqual(code, 0, line)
        d = next(self.rec.iterdir())
        self.assertTrue(d.name.endswith("-recording"))
        self.assertNotIn("--monitor", self.be.args)
        code, line = ml.stop(d, self.be, timeout=20)
        self.assertEqual(code, 0, line)
        self.assertIn("0:02 · them.wav 0:02, me.wav 0:02, transcript 1 utterances", line)
        code, line = ml.stop(d, self.be, timeout=20)
        self.assertTrue(line.startswith("Was not running:"), line)

    def test_a_recorder_that_dies_at_once_is_not_called_recording(self):
        self.be = FakeWindows(self.root, [ARRAY], [SURFACE_PANEL], DIES_AT_ONCE)
        code, line = ml.start(start_args(title="idun provinspelning", screen="none"), self.be, self.me, wait=10)
        self.assertEqual(code, 1, line)
        self.assertTrue(line.startswith("Not recording: the recorder stopped (1)"), line)
        self.assertTrue(line.endswith("FileNotFoundError: [WinError 3] The system cannot find the path specified: 'E:'"), line)
        self.assertNotIn("Recording into", line)

    def test_a_recorder_that_writes_no_sound_is_not_confirmed(self):
        self.be = FakeWindows(self.root, [ARRAY], [SURFACE_PANEL], SILENT)
        code, line = ml.start(start_args(screen="none"), self.be, self.me, wait=1)
        self.assertEqual(code, 1, line)
        self.assertTrue(line.startswith("Not confirmed: the recorder runs but has written no sound in 1 s"), line)
        self.assertIn("stop:", line)

    def test_start_waits_twenty_seconds_by_default(self):
        self.assertEqual(ml.SOUND_WAIT, 20.0)

    def test_a_refused_folder_starts_nothing(self):
        (self.root / ".git").mkdir()
        self.be = FakeWindows(self.root, [ARRAY], [SURFACE_PANEL])
        code, line = ml.start(start_args(), self.be, self.me)
        self.assertEqual(code, 1)
        self.assertIn("inside a git repo", line)
        self.assertFalse(self.rec.exists())
        self.assertEqual(self.be.procs, {})

    def test_dry_run_creates_nothing(self):
        self.be = FakeWindows(self.root, [ARRAY], [SURFACE_PANEL])
        code, line = ml.start(start_args(dry_run=True), self.be, self.me)
        self.assertEqual(code, 0, line)
        self.assertFalse(self.rec.exists())
        self.assertIn("the computer's own", line)

    def test_no_allowed_microphone_stops_with_what_was_seen(self):
        self.be = FakeWindows(self.root, [SCREEN_MIC], [SURFACE_PANEL])
        code, line = ml.start(start_args(), self.be, self.me)
        self.assertEqual(code, 1)
        self.assertIn("Microphone (Qreator 27 Audio) (never: screen)", line)
        self.assertIn("--no-mic", line)


STUB_PYAUDIO = textwrap.dedent("""\
    # A stand-in sound card: the microphone delivers quiet noise every 0.1 s, the loopback nothing (nothing plays).
    import threading, time
    import numpy as np
    paInt16, paInputOverflow, paContinue, paWASAPI = 8, 2, 0, 13
    _DEVS = [{"index": 0, "name": "Speakers (Stand-in) [Loopback]", "defaultSampleRate": 16000.0, "maxInputChannels": 2,
              "hostApi": 0, "isLoopbackDevice": True},
             {"index": 1, "name": "Microphone (Stand-in Headset)", "defaultSampleRate": 16000.0, "maxInputChannels": 1,
              "hostApi": 0, "isLoopbackDevice": False}]

    class _Stream:
        def __init__(self, channels, cb, loopback):
            self.go = True
            def run():
                while self.go:
                    if not loopback:
                        cb((np.random.randn(1600 * channels) * 30).astype(np.int16).tobytes(), 1600, None, 0)
                    time.sleep(0.1)
            self.t = threading.Thread(target=run, daemon=True)
            self.t.start()
        def stop_stream(self):
            self.go = False
            self.t.join()
        def close(self):
            pass

    class PyAudio:
        def get_default_wasapi_loopback(self): return _DEVS[0]
        def get_default_input_device_info(self): return _DEVS[1]
        def get_host_api_info_by_type(self, t): return {"index": 0}
        def get_device_count(self): return len(_DEVS)
        def get_device_info_by_index(self, i): return _DEVS[i]
        def open(self, format, channels, rate, input, input_device_index, frames_per_buffer, stream_callback):
            return _Stream(channels, stream_callback, _DEVS[input_device_index]["isLoopbackDevice"])
        def terminate(self): pass
    """)

STUB_WHISPER = textwrap.dedent("""\
    # A stand-in speech model: slow to load (FAKE_WHISPER_LOAD seconds), or failing as with a missing cache disk.
    import os, time
    class WhisperModel:
        def __init__(self, *a, **k):
            if os.environ.get("FAKE_WHISPER") == "fail":
                raise FileNotFoundError(3, "The system cannot find the path specified", "E:\\\\")
            time.sleep(float(os.environ.get("FAKE_WHISPER_LOAD", "0")))
        def transcribe(self, x, **k):
            class Seg: text, no_speech_prob, avg_logprob = "Hallå", 0.0, -0.1
            class Info: language = "sv"
            return [Seg()], Info()
    """)


class LocalSoundBeforeTheModel(unittest.TestCase):
    """local.py with a stand-in sound card and model: the sound is written before the model has loaded, and a model
    that cannot load leaves the recording running and whole."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.stubs, self.d = root / "stubs", root / "rec"
        self.stubs.mkdir()
        (self.stubs / "pyaudiowpatch.py").write_text(STUB_PYAUDIO, encoding="utf-8")
        (self.stubs / "faster_whisper.py").write_text(STUB_WHISPER, encoding="utf-8")
        (self.stubs / "ctranslate2.py").write_text("def get_cuda_device_count():\n    return 0\n", encoding="utf-8")
        self.p = None

    def tearDown(self):
        if self.p and self.p.poll() is None:
            self.p.kill()
            self.p.wait()
        if self.p:
            self.log.close()
        self.tmp.cleanup()

    def record(self, **env):
        import os
        e = dict(os.environ, PYTHONPATH=str(self.stubs), **env)
        self.log = open(Path(self.tmp.name) / "recorder.log", "wb")
        self.p = subprocess.Popen([sys.executable, str(HERE / "local.py"), "--dir", str(self.d)], env=e,
                                  stdout=self.log, stderr=subprocess.STDOUT)

    def log_text(self):
        return (Path(self.tmp.name) / "recorder.log").read_text(encoding="utf-8", errors="replace")

    def wait_for(self, cond, limit=20):
        import time
        t = time.time()
        while not cond():
            self.assertIsNone(self.p.poll(), self.log_text())
            self.assertLess(time.time() - t, limit, self.log_text())
            time.sleep(0.1)

    def stop(self):
        (self.d / "STOP").write_text("stop\n", encoding="utf-8")
        self.assertEqual(self.p.wait(timeout=90), 0, self.log_text())

    def test_the_sound_is_written_while_the_model_still_loads(self):
        self.record(FAKE_WHISPER_LOAD="8")
        me = self.d / "me.wav"
        self.wait_for(lambda: me.exists() and me.stat().st_size > 44 + 16000)
        self.assertNotIn("The live transcript runs.", self.log_text())
        self.wait_for(lambda: "The live transcript runs." in self.log_text())
        self.stop()
        whole, words = ml.check(self.d, False)
        self.assertTrue(whole, words)

    def test_a_model_that_cannot_load_leaves_the_recording_running_and_whole(self):
        self.record(FAKE_WHISPER="fail")
        self.wait_for(lambda: "no live transcript" in self.log_text())
        line = next(l for l in self.log_text().splitlines() if l.startswith("no live transcript"))
        self.assertEqual(line, "no live transcript: FileNotFoundError: [Errno 3] The system cannot find the path specified: "
                               "'E:\\\\'; the thorough transcript afterwards with refine.py")
        me = self.d / "me.wav"
        size = me.stat().st_size
        self.wait_for(lambda: me.stat().st_size > size)  # still recording after the failure
        self.stop()
        whole, words = ml.check(self.d, False)
        self.assertTrue(whole, words)
        self.assertNotIn("NOT WHOLE", words)
        self.assertIn("no live transcript: FileNotFoundError", words)
        self.assertRegex(words, r"them\.wav \d+:\d\d, me\.wav \d+:\d\d")


class TheNumber(unittest.TestCase):
    def test_digits_and_words_in_swedish_and_english(self):
        for text in ("47", "47.", "Fyrtiosju.", "fyrtio sju", "Förti-sju", "forty-seven", "Forty seven!", "Nummer 47 nu"):
            self.assertTrue(ml.said(47, text), text)
        for text in ("147", "4 7", "fyrtiosex", "Hallå", "forty-six", "470"):
            self.assertFalse(ml.said(47, text), text)
        self.assertTrue(ml.said(21, "tjugoett"))
        self.assertTrue(ml.said(21, "Tjugoen."))
        self.assertTrue(ml.said(15, "femton"))

    def test_two_digits_easy_to_hear_never_the_one_before(self):
        seen = {ml.new_number(55) for _ in range(500)}
        self.assertTrue(all(21 <= n <= 99 and n % 10 for n in seen))
        self.assertNotIn(55, seen)

    def test_the_live_transcript_keeps_a_number_said_alone(self):
        import local

        class Seg:
            no_speech_prob, avg_logprob = 0.0, -0.1

            def __init__(self, text):
                self.text = text
        self.assertTrue(local.is_speech(Seg(" 47.")))
        self.assertFalse(local.is_speech(Seg("000")))
        self.assertFalse(local.is_speech(Seg(".")))


class Alive:
    """A backend for check on a folder made by the test: the recorder runs while `running` is true."""
    NAME = "fake"

    def __init__(self, devices=(), running=True):
        self.devices, self.running = list(devices), running

    def alive(self, pid):
        return self.running

    def microphones(self):
        return self.devices

    def screens(self):
        return []

    def screen_names(self):
        return set()


class CheckOnAFolder(unittest.TestCase):
    """check against a recording folder written by the test: the transcript's clock, me.wav and recorder.json."""

    def setUp(self):
        import time
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.t0 = time.time() - 10
        self.row({"event": "joined", "title": "t", "channels": {"them": "Others", "me": "Nora"}, "at": "x", "t0": self.t0})
        ml._write_json(self.d / "recorder.json", {"pid": 1, "microphone": JABRA["name"], "args": []})
        self.wav(loud_from=None)

    def tearDown(self):
        self.tmp.cleanup()

    def row(self, r):
        with open(self.d / "transcript.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    def wav(self, loud_from=None, seconds=10.0):
        """me.wav on the clock: silence, and from `loud_from` one second of loud sound."""
        import array
        import random
        x = array.array("h", bytes(2 * int(seconds * 16000)))
        if loud_from is not None:
            for i in range(int(loud_from * 16000), int((loud_from + 1) * 16000)):
                x[i] = random.randint(-8000, 8000)
        with wave.open(str(self.d / "me.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(x.tobytes())

    def given(self, n=47, at=8.0):
        ml._write_json(self.d / "check.json", {"number": n, "given": at, "microphone": JABRA["name"]})

    def test_the_first_call_gives_a_number_on_the_recordings_clock(self):
        code, line = ml.give_number(self.d, Alive())
        self.assertEqual(code, 0, line)
        chk = json.loads((self.d / "check.json").read_text(encoding="utf-8"))
        n = chk["number"]
        self.assertTrue(line.startswith(f'Number {n}: show the person one line, "Type {n} in the chat and say it aloud'), line)
        self.assertIn("--wait", line)
        self.assertAlmostEqual(chk["given"], 10, delta=1)
        code, line = ml.give_number(self.d, Alive())
        self.assertNotEqual(json.loads((self.d / "check.json").read_text(encoding="utf-8"))["number"], n)

    def test_heard_in_the_transcript_with_how_far_the_text_is_behind(self):
        self.given(47, 8.0)
        self.row({"n": 1, "start": 5.0, "speaker": "Nora", "text": "47"})       # before the number was given
        self.row({"n": 2, "start": 8.4, "speaker": "Others", "text": "47"})     # the speakers, not the person
        self.row({"n": 3, "start": 8.5, "speaker": "Nora", "text": "Fyrtiosju."})
        code, line = ml.wait_for_number(self.d, Alive(), {}, limit=1)
        self.assertEqual(code, 0, line)
        self.assertTrue(line.startswith('Heard: 47 in your channel at 0:08 ("Fyrtiosju.") · the text at most 2 s behind'), line)

    def test_no_live_transcript_the_level_is_the_proof_and_it_says_so(self):
        self.given(47, 7.0)
        self.wav(loud_from=8.0)
        self.row({"event": "error", "message": "no live transcript: FileNotFoundError: E:; the thorough transcript afterwards with refine.py"})
        code, line = ml.wait_for_number(self.d, Alive(), {}, limit=5)
        self.assertEqual(code, 0, line)
        self.assertTrue(line.startswith("Heard by the sound level, not the transcript (no live transcript: FileNotFoundError"), line)
        self.assertRegex(line, r"your channel rose to -\d+ dB at 0:08, quiet -90 dB · the sound is written [\d.]+ s behind")

    def test_a_transcript_that_never_says_it_but_sound_came_is_not_a_microphone_problem(self):
        self.given(47, 7.0)
        self.wav(loud_from=8.0)
        (self.d / "recorder.log").write_text("The live transcript runs.\n", encoding="utf-8")
        code, line = ml.wait_for_number(self.d, Alive([JABRA, ARRAY]), {}, limit=0.5)
        self.assertEqual(code, 0, line)
        self.assertIn("(47 was not in the live transcript within 0.5 s)", line)
        self.assertFalse((self.d / "MIC").exists())

    def test_no_sound_and_no_other_microphone_says_so_without_switching(self):
        self.given(47, 7.0)
        code, line = ml.wait_for_number(self.d, Alive([JABRA, CAMERA]), {}, limit=0.5)
        self.assertEqual(code, 1, line)
        self.assertTrue(line.startswith(f"Not heard in 0.5 s on {JABRA['name']} (your channel peaked at -90 dB), "
                                        "and no other microphone the rule allows"), line)
        self.assertFalse((self.d / "MIC").exists())

    def test_a_stopped_recorder_or_one_without_a_microphone(self):
        self.given()
        code, line = ml.wait_for_number(self.d, Alive(running=False), {})
        self.assertEqual(code, 1)
        self.assertTrue(line.startswith("Not recording:"), line)
        ml._write_json(self.d / "recorder.json", {"pid": 1, "microphone": None})
        code, line = ml.give_number(self.d, Alive())
        self.assertEqual(code, 1)
        self.assertIn("--no-mic", line)

    def test_no_number_given_yet(self):
        code, line = ml.wait_for_number(self.d, Alive(), {})
        self.assertEqual(code, 1)
        self.assertIn("no number given yet", line)


STUB_TWO_MICS = textwrap.dedent("""\
    # A stand-in sound card with two microphones: the headset gives digital silence (a muted or dead microphone, as the
    # screen's did on 2026-11-11), the computer's array a voice: loud for a second, quiet for a second.
    import threading, time
    import numpy as np
    paInt16, paInputOverflow, paContinue, paWASAPI = 8, 2, 0, 13
    _DEVS = [{"index": 0, "name": "Speakers (Stand-in) [Loopback]", "defaultSampleRate": 16000.0, "maxInputChannels": 2,
              "hostApi": 0, "isLoopbackDevice": True},
             {"index": 1, "name": "Microphone (Stand-in Headset)", "defaultSampleRate": 16000.0, "maxInputChannels": 1,
              "hostApi": 0, "isLoopbackDevice": False},
             {"index": 2, "name": "Microphone Array (Stand-in)", "defaultSampleRate": 48000.0, "maxInputChannels": 2,
              "hostApi": 0, "isLoopbackDevice": False}]

    class _Stream:
        def __init__(self, dev, channels, rate, cb):
            self.go = True
            n = rate // 10
            def run():
                while self.go:
                    if dev == 1:
                        cb(bytes(2 * n * channels), n, None, 0)
                    elif dev == 2:
                        loud = 6000 if int(time.time()) % 2 == 0 else 20
                        cb((np.random.randn(n * channels) * loud).astype(np.int16).tobytes(), n, None, 0)
                    time.sleep(0.1)
            self.t = threading.Thread(target=run, daemon=True)
            self.t.start()
        def stop_stream(self):
            self.go = False
            self.t.join()
        def close(self):
            pass

    class PyAudio:
        def get_default_wasapi_loopback(self): return _DEVS[0]
        def get_default_input_device_info(self): return _DEVS[1]
        def get_host_api_info_by_type(self, t): return {"index": 0}
        def get_device_count(self): return len(_DEVS)
        def get_device_info_by_index(self, i): return _DEVS[i]
        def open(self, format, channels, rate, input, input_device_index, frames_per_buffer, stream_callback):
            return _Stream(input_device_index, channels, rate, stream_callback)
        def terminate(self): pass
    """)

STUB_WHISPER_HEARS = textwrap.dedent("""\
    # A stand-in speech model that hears the number check gave once it is given (check.json in the recorder's folder),
    # written as the real one may write it: the digits alone. FAKE_WHISPER=fail: it cannot load.
    import json, os
    from pathlib import Path
    class WhisperModel:
        def __init__(self, *a, **k):
            if os.environ.get("FAKE_WHISPER") == "fail":
                raise FileNotFoundError(3, "The system cannot find the path specified", "E:\\\\")
        def transcribe(self, x, **k):
            try:
                text = f"{json.loads(Path('check.json').read_text(encoding='utf-8'))['number']}."
            except (OSError, ValueError):
                text = "Hallå"
            class Seg: no_speech_prob, avg_logprob = 0.0, -0.1
            s = Seg()
            s.text = text
            class Info: language = "sv"
            return [s], Info()
    """)

HEADSET_STANDIN = {"name": "Microphone (Stand-in Headset)", "form_factor": 5, "enumerator": "USB"}
ARRAY_STANDIN = {"name": "Microphone Array (Stand-in)", "form_factor": 4, "enumerator": "INTELAUDIO"}


class StandInWindows(FakeWindows):
    """The backend's surface with local.py itself as the recorder, on the stand-in sound card and speech model."""

    def __init__(self, stubs, devices, env):
        self.devices, self.connected, self.procs, self.stubs, self.env = devices, [], {}, stubs, env

    def launch(self, args, folder):
        import os
        self.args = args
        e = dict(os.environ, PYTHONPATH=str(self.stubs), PYTHONIOENCODING="utf-8", **self.env)
        with open(folder / "recorder.log", "ab") as log:
            p = subprocess.Popen([sys.executable, str(HERE / "local.py"), *args], stdout=log, stderr=subprocess.STDOUT,
                                 env=e, cwd=str(folder))
        self.procs[p.pid] = p
        return p


def load_steps():
    import importlib.util
    spec = importlib.util.spec_from_file_location("steps", HERE.parent / "screen-steps" / "steps.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CheckOnARunningRecording(unittest.TestCase):
    """start, check and stop with local.py on a stand-in sound card: the number, the switch and the mark, end to end."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.stubs, self.rec = root / "stubs", root / "Heim Recordings"
        self.stubs.mkdir()
        (self.stubs / "pyaudiowpatch.py").write_text(STUB_TWO_MICS, encoding="utf-8")
        (self.stubs / "faster_whisper.py").write_text(STUB_WHISPER_HEARS, encoding="utf-8")
        (self.stubs / "ctranslate2.py").write_text("def get_cuda_device_count():\n    return 0\n", encoding="utf-8")
        self.me = {"recordings": str(self.rec)}
        self.be = None

    def tearDown(self):
        for p in (self.be.procs.values() if self.be else []):
            if p.poll() is None:
                p.kill()
            p.wait()
        self.tmp.cleanup()

    def begin(self, **env):
        self.be = StandInWindows(self.stubs, [HEADSET_STANDIN, ARRAY_STANDIN], env)
        code, line = ml.start(start_args(title="check", screen="none"), self.be, self.me, wait=15)
        self.assertEqual(code, 0, line)
        self.assertIn("microphone Microphone (Stand-in Headset) (the headset, by the rule", line)
        return next(self.rec.iterdir())

    def test_a_dead_microphone_is_switched_in_the_same_folder_and_the_level_proves_the_next(self):
        d = self.begin(FAKE_WHISPER="fail")
        code, line = ml.give_number(d, self.be)
        self.assertEqual(code, 0, line)
        first = json.loads((d / "check.json").read_text(encoding="utf-8"))["number"]
        me_wav = d / "me.wav"
        before = me_wav.read_bytes()[ml.WAV_HEADER:]

        code, line = ml.wait_for_number(d, self.be, self.me, limit=2)
        self.assertEqual(code, ml.SWITCHED, line)
        self.assertTrue(line.startswith("Not heard in 2 s on Microphone (Stand-in Headset) (your channel peaked at -90 dB): "
                                        "switched to Microphone Array (Stand-in) (the computer's own, by the rule"), line)
        self.assertIn("in the same folder; what was recorded stays", line)
        second = json.loads((d / "check.json").read_text(encoding="utf-8"))["number"]
        self.assertNotEqual(first, second)
        self.assertIn(f"Number {second}:", line)
        info = json.loads((d / "recorder.json").read_text(encoding="utf-8"))
        self.assertEqual(info["microphone"], ARRAY_STANDIN["name"])
        self.assertEqual(info["tried"], [HEADSET_STANDIN["name"], ARRAY_STANDIN["name"]])
        self.assertTrue(any(r.get("event") == "microphone" and r["device"] == ARRAY_STANDIN["name"]
                            for r in ml.transcript_rows(d)))
        self.assertTrue(me_wav.read_bytes()[ml.WAV_HEADER:].startswith(before))  # nothing recorded was lost

        code, line = ml.wait_for_number(d, self.be, self.me, limit=10)
        self.assertEqual(code, 0, line)
        self.assertTrue(line.startswith("Heard by the sound level, not the transcript (no live transcript: FileNotFoundError"), line)
        self.assertIn("microphone Microphone Array (Stand-in)", line)

        # screen-steps mark on the same recording: t is the transcript's clock, which me.wav keeps
        steps = load_steps()
        code, line = steps.mark(d, "start", "Checking the sound")
        self.assertEqual(code, 0, line)
        t = json.loads((d / "steps.jsonl").read_text(encoding="utf-8").splitlines()[-1])["t"]
        self.assertAlmostEqual(t, ml.wav_written(me_wav), delta=0.7)

        code, line = ml.stop(d, self.be, timeout=30)
        self.assertEqual(code, 0, line)
        self.assertRegex(line, r"them\.wav 0:(\d\d), me\.wav 0:\1")  # one clock: both channels as long as the recording

    def test_heard_in_the_live_transcript_with_the_delay(self):
        self.be = StandInWindows(self.stubs, [HEADSET_STANDIN, ARRAY_STANDIN], {})
        code, line = ml.start(start_args(screen="none", mic="Array"), self.be, self.me, wait=15)
        self.assertEqual(code, 0, line)
        d = next(self.rec.iterdir())
        code, line = ml.give_number(d, self.be)
        self.assertEqual(code, 0, line)
        n = json.loads((d / "check.json").read_text(encoding="utf-8"))["number"]
        code, line = ml.wait_for_number(d, self.be, self.me, limit=20)
        self.assertEqual(code, 0, line)
        self.assertRegex(line, rf'^Heard: {n} in your channel at \d+:\d\d \("{n}\."\) · the text (at most )?\d+ s behind the speech')
        code, line = ml.stop(d, self.be, timeout=30)
        self.assertEqual(code, 0, line)


class PauseAndResume(unittest.TestCase):
    """Mårten, 2026-12-14, in a meeting: "[Kan du pausa inspelningen utan att behöva stoppa den helt?]{lang=sv}" """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.me = {"recordings": str(self.root / "Heim Recordings")}
        self.be = FakeWindows(self.root, [ARRAY], [SURFACE_PANEL], recorder=PAUSING_RECORDER)

    def tearDown(self):
        for p in self.be.procs.values():
            if p.poll() is None:
                p.kill()
            p.wait()
        self.tmp.cleanup()

    def test_pause_and_resume_answer_from_the_recorder_and_stop_counts_the_pause(self):
        code, line = ml.start(start_args(screen="none"), self.be, self.me, wait=0.5)
        self.assertEqual(code, 0, line)
        d = next((self.root / "Heim Recordings").iterdir())
        code, line = ml.pause(d, self.be, on=True)
        self.assertEqual(code, 0, line)
        self.assertRegex(line, r"^Paused at \d+:\d\d: nothing is heard or seen until resume\.")
        self.assertTrue((d / "PAUSE").exists())
        code, line = ml.pause(d, self.be, on=True)
        self.assertEqual((code, line.split(":")[0]), (0, "Already paused"))
        time.sleep(1.2)
        code, line = ml.pause(d, self.be, on=False)
        self.assertEqual(code, 0, line)
        self.assertRegex(line, r"^Resumed at \d+:\d\d after 0:0[1-9]\.")
        self.assertFalse((d / "PAUSE").exists())
        code, line = ml.stop(d, self.be, timeout=20)
        self.assertEqual(code, 0, line)
        self.assertRegex(line, r"paused 0:0[1-9]")

    def test_no_running_recording_says_so(self):
        d = self.root / "nothing"
        d.mkdir()
        code, line = ml.pause(d, self.be, on=True)
        self.assertEqual(code, 1)
        self.assertIn("no running recording", line)
        self.assertFalse((d / "PAUSE").exists())


class OtherSystems(unittest.TestCase):
    def test_one_line_saying_it_is_not_built(self):
        for platform, system in (("darwin", "macOS"), ("linux", "Linux")):
            r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(HERE)!r}); import meeting_live as m; "
                                f"sys.exit(m.main(['start', '--title', 'x'], platform={platform!r}))"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, ml.NOT_BUILT)
            self.assertEqual(r.stdout.strip().count("\n"), 0)
            self.assertIn(f"recording on {system} is not built yet", r.stdout)


if __name__ == "__main__":
    unittest.main()
