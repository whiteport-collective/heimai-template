#!/usr/bin/env python3
"""
meeting_live.py: `meeting-live start` and `stop`, one command on every system, a backend per operating system
(tool.md beside this file, the section Start and stop).

    python meeting_live.py start [--title <title>] [--screen <name> | <n> | all | none] [--mic <part of a name> | --no-mic]
    python meeting_live.py check <folder>            # a number for the person to type and say aloud
    python meeting_live.py check <folder> --wait     # when the typed number has arrived: is it heard?
    python meeting_live.py pause <folder>            # nothing is heard or seen until resume
    python meeting_live.py resume <folder>
    python meeting_live.py stop <folder>

start reads `screens:`, `microphone:` and `recordings:` from ~/.heimai/me.md, picks the screen by the person's name for
it and the microphone by Record Anything's rule (mic_rule.py), makes the airlock folder <date>_<time>-<title>/ (airlock
`new`), starts the recorder in the background and prints the folder and the sources in one line. A missing key falls
back to detection, and the line says what was used. check proves the person's sound with a number they type and say
(Record Anything, Start step 5), and on no sound switches to the next microphone by the rule in the running recording
(a file named MIC). stop puts STOP in the folder, waits until the recorder has closed
audio and video, and checks that they and the transcript are whole.

Windows: backend_windows.py (WASAPI loopback and ffmpeg, through local.py). Any other system: one line saying it is
not built yet.
"""

import argparse
import datetime
import importlib.util
import json
import re
import subprocess
import sys
import time
import unicodedata
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOT_BUILT = 2  # exit code on a system with no backend
SOUND_WAIT = 20.0  # seconds start waits for the first sound before it says the recording does not run


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


airlock = _load("airlock", HERE.parent / "airlock" / "airlock.py")
mic_rule = _load("mic_rule", HERE / "mic_rule.py")

SYSTEMS = {"win32": "Windows", "darwin": "macOS", "linux": "Linux"}


def backend(platform=None):
    """The backend module for this system, or None when it is not built."""
    platform = platform or sys.platform
    if platform == "win32":
        return _load("backend_windows", HERE / "backend_windows.py")
    return None


def not_built(platform=None):
    platform = platform or sys.platform
    system = SYSTEMS.get(platform, platform)
    return f"meeting-live: recording on {system} is not built yet; only Windows is (the macOS point in agents-quarters)."


# ---- the screens: the person's names in me.md against what the system calls them

def screen_pairs(value):
    """`screens:` from me.md as (a, b) pairs, a mapping, `- a: b` items or `a: b; c: d` on one line."""
    if isinstance(value, dict):
        return [(str(k), str(v)) for k, v in value.items()]
    items = value if isinstance(value, list) else re.split(r";", value or "")
    out = []
    for i in items:
        for sep in (":", "="):
            if sep in i:
                a, b = i.split(sep, 1)
                if a.strip() and b.strip():
                    out.append((a.strip().strip("\"'"), b.strip().strip("\"'")))
                break
    return out


def spec_score(spec, s):
    """How well a text ("Surface Panel 2736x1824", "DISPLAY2") describes a connected screen; 0 is not at all."""
    t = spec.lower().replace("×", "x")
    compact = t.replace(" ", "")
    score = 0
    name = s["name"].lower()
    if len(name) >= 3 and (name in t or (len(t) >= 3 and t in name)):
        score += 2
    if f"{s['width']}x{s['height']}" in compact:
        score += 1
    dev = s.get("device", "").lower().replace("\\\\.\\", "")
    if dev and re.search(rf"\b{re.escape(dev)}\b", t.replace("\\\\.\\", "")):
        score += 3
    return score


def argv_text(text):
    """A name from the command line as the person wrote it: UTF-8 bytes a shell handed over under a legacy code
    page ("DatorskÃ¤rmen", "DatorskÃ¤rmen") are put back, and the letters are composed (NFC)."""
    if any(ord(c) > 127 for c in text):
        for enc in ("cp1252", "cp850", "cp437", "latin-1"):
            try:
                text = text.encode(enc).decode("utf-8")
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    return unicodedata.normalize("NFC", text)


def _norm(text):
    return re.sub(r"^(the|a|en|ett)\s+", "", unicodedata.normalize("NFC", text.strip()).casefold())


def _describe(s):
    return f"{s['name']} {s['width']}x{s['height']}"


def person_name(s, pairs, all_screens):
    """The person's name for a connected screen, from the pairs, or None."""
    for a, b in pairs:
        sa, sb = spec_score(a, s), spec_score(b, s)
        if max(sa, sb) == 0:
            continue
        spec, name = (a, b) if sa >= sb else (b, a)
        if max(all_screens, key=lambda x: spec_score(spec, x)) is s:
            return name
    return None


def resolve_screen(request, me_screens, screens):
    """(the screen dict, "all" or None, label in words). Raises ValueError with one line when it cannot.

    request: the person's name for the screen, a number from the system's list, all, none, or None for the main one."""
    request = argv_text(request) if request else request
    pairs = screen_pairs(me_screens)
    note = "" if pairs else "; no screens: in ~/.heimai/me.md"
    if request and _norm(request) in ("none", "no", "no screen", "ingen", "ingen skärm"):
        return None, "none"
    if request and _norm(request) in ("all", "all screens", "alla", "alla skärmar"):
        return "all", "all screens"
    if not screens:
        raise ValueError("no screen found; start with --screen none")

    def label(s, how):
        name = person_name(s, pairs, screens)
        shown = f'"{name}" ({_describe(s)})' if name else _describe(s)
        return f"{s['n']} {shown}{how}"

    if not request:
        main = next((s for s in screens if s.get("primary")), screens[0])
        return main, label(main, f" (the main screen, none named in the order{note})")
    if request.strip().isdigit():
        s = next((s for s in screens if s["n"] == int(request)), None)
        if not s:
            raise ValueError(f"screen {request} does not exist; connected: " + ", ".join(f"{x['n']} {_describe(x)}" for x in screens))
        return s, label(s, "")
    want = _norm(request)
    absent = None
    for exact in (True, False):
        for a, b in pairs:
            for name, spec in ((a, b), (b, a)):
                n = _norm(name)
                if (n == want) if exact else (len(want) >= 3 and (want in n or n in want)):
                    best = max(screens, key=lambda x: spec_score(spec, x))
                    if spec_score(spec, best) == 0:
                        absent = absent or (name, spec)  # not connected, or this side is the system's name
                        continue
                    return best, f'{best["n"]} "{name}" ({_describe(best)})'
    best = max(screens, key=lambda x: spec_score(request, x))
    if spec_score(request, best):
        return best, label(best, f" (by the system's name{note})")
    if absent:
        raise ValueError(f'"{absent[0]}" ({absent[1]} in ~/.heimai/me.md) is not connected; connected: '
                         + ", ".join(f"{x['n']} {_describe(x)}" for x in screens))
    if not pairs and len(screens) == 1:
        return screens[0], label(screens[0], f' (the only screen; no screens: in ~/.heimai/me.md to match "{request}")')
    named = [n for n in (person_name(s, pairs, screens) for s in screens) if n]
    raise ValueError(f'no screen is called "{request}"; '
                     + (f"named in ~/.heimai/me.md: {', '.join(named)}; " if named else "name them in screens: in ~/.heimai/me.md; ")
                     + "connected: " + ", ".join(f"{x['n']} {_describe(x)}" for x in screens))


# ---- start

def choose_mic(be, me, request=None, no_mic=False, screens=(), exclude=()):
    """(device or None, label in words). Raises ValueError with one line when no microphone may be used.
    exclude: names already tried (check's switch: the next microphone by the rule)."""
    if no_mic:
        return None, "none (--no-mic)"
    devices = [d for d in be.microphones() if d["name"] not in exclude]
    if request:
        d = next((d for d in devices if request.lower() in d["name"].lower()), None)
        if not d:
            raise ValueError(f'no microphone has "{request}" in its name; plugged in: ' + ", ".join(d["name"] for d in devices))
        return d, f"{d['name']} (named in the order)"
    rule = me.get("microphone") or ""
    if isinstance(rule, (list, dict)):
        rule = "; ".join(rule if isinstance(rule, list) else (f"{k}: {v}" for k, v in rule.items()))
    names = set(be.screen_names()) | {s["name"] for s in screens}
    d, why, seen = mic_rule.pick(devices, rule, names)
    others = [f"{n} ({k})" for n, k in seen if not d or n != d["name"]]
    tail = (f"; also seen: {', '.join(others)}" if others else "") + ("" if rule else "; no microphone: in ~/.heimai/me.md")
    if not d:
        raise ValueError(f"no microphone the rule allows (seen: {', '.join(others) or 'none'}); "
                         "give --mic <part of a name> or --no-mic")
    return d, f"{d['name']} ({why}, by the rule{tail})"


def recorder_args(folder, screen, region, mic, them, me_name, lang):
    args = ["--dir", str(folder)]
    if screen == "all":
        args.append("--screen")
    elif screen:
        args += ["--monitor", str(screen["n"])]
        if region:
            args += ["--region", region]
    if mic:
        args += ["--mic", mic["name"]]
    else:
        args.append("--no-mic")
    for flag, v in (("--them", them), ("--me", me_name), ("--lang", lang)):
        if v:
            args += [flag, v]
    return args


def start(a, be, me, wait=None):
    """Returns (exit code, the one line)."""
    lack = be.missing()
    if lack:
        return 1, f"meeting-live: {lack}"
    folder, source, why = airlock.checked_folder(me)
    if why:
        return 1, (f"Refused: {folder} ({source}): {why}. No recording started. "
                   f"Use {Path.home() / airlock.NAME} instead (recordings: in ~/.heimai/me.md).")
    try:
        connected = be.screens() if not (a.screen and _norm(a.screen) in ("none", "no", "ingen")) else []
        screen, screen_label = resolve_screen(a.screen, me.get("screens"), connected)
        if screen and not be.has_ffmpeg():
            return 1, "meeting-live: ffmpeg is missing for the screen (winget install Gyan.FFmpeg), or start with --screen none"
        mic, mic_label = choose_mic(be, me, a.mic, a.no_mic, connected)
    except ValueError as e:
        return 1, f"meeting-live: {e}"
    where = "" if source.startswith("recordings:") else f" ({source})"
    title = a.title or "recording"
    if a.dry_run:
        args = recorder_args(folder / f"<{airlock.slug(title)}>", screen, a.region, mic, a.them, a.me, a.lang)
        return 0, (f"Dry run, nothing started: would record into {folder}{where} · screen {screen_label} · "
                   f"microphone {mic_label} · local.py {' '.join(args)}")
    d = airlock.new(title, folder)
    args = recorder_args(d, screen, a.region, mic, a.them, a.me, a.lang)
    p = be.launch(args, d)
    (d / "recorder.json").write_text(json.dumps({
        "pid": p.pid, "started": datetime.datetime.now().isoformat(timespec="seconds"), "backend": be.NAME,
        "screen": screen_label, "microphone": mic["name"] if mic else None, "args": args}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    wait = SOUND_WAIT if wait is None else wait
    state = wait_for_sound(p, d, mic is not None, wait)
    stop_cmd = f'stop: python "{HERE / "meeting_live.py"}" stop "{d}"'
    if state == "exited":
        return 1, f"Not recording: the recorder stopped ({p.returncode}) in {d}: {last_line(d)}"
    if state == "silent":
        return 1, (f"Not confirmed: the recorder runs but has written no sound in {int(wait)} s, in {d}: "
                   f"{last_line(d)} · {stop_cmd}")
    model = next((l for l in log_lines(d) if l.startswith("no live transcript")), None)
    live = model if model else "the live transcript follows once the speech model has loaded"
    sound = "the sound is being written" if mic else "listening (the computer's sound is written when something plays)"
    return 0, (f"Recording into {d}{where} · screen {screen_label} · microphone {mic_label} · {sound}; {live} · {stop_cmd}")


def wait_for_sound(p, d, mic, limit=None):
    """"sound" once a wav file grows past its header (with no microphone: once the recorder listens, since Windows
    delivers the computer's sound only while something plays), "exited" when the recorder ended, else "silent"."""
    limit = SOUND_WAIT if limit is None else limit
    t = time.time()
    while True:
        if p.poll() is not None:
            return "exited"
        if mic and any((d / n).exists() and (d / n).stat().st_size > 44 for n in ("them.wav", "me.wav")):
            return "sound"
        if not mic and any(l.startswith("Listening:") for l in log_lines(d)):
            return "sound"
        if time.time() - t >= limit:
            return "silent"
        time.sleep(0.2)


def log_lines(d):
    try:
        return [l.strip() for l in (d / "recorder.log").read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
    except OSError:
        return []


def last_line(d):
    """The recorder's last word: the error that ended it, as the last line of a traceback."""
    lines = log_lines(d)
    return lines[-1] if lines else "recorder.log is empty"


# ---- the recording's clock: `start` in transcript.jsonl, the time in me.wav and them.wav, and t in steps.jsonl

def transcript_rows(d):
    """The transcript's rows; a row being written is skipped."""
    rows = []
    try:
        text = (Path(d) / "transcript.jsonl").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return rows
    for line in text.splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    return rows


def clock_start(d, rows=None):
    """The recording's start in seconds since the epoch: `t0` in the transcript's joined row (local.py from 2026-12-13),
    else its `at`, to the second. None before the recorder has written it."""
    rows = transcript_rows(d) if rows is None else rows
    head = next((r for r in rows if r.get("event") == "joined"), None)
    if not head:
        return None
    if head.get("t0") is not None:
        return float(head["t0"])
    try:
        return datetime.datetime.fromisoformat(head["at"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return None


def clock(d, rows=None):
    """Seconds on the recording's clock now, or None before it has started."""
    t0 = clock_start(d, rows)
    return None if t0 is None else time.time() - t0


# ---- check: the number test (Record Anything, Start step 5)

CHECK_WAIT = 20.0   # seconds the typed number may take to be heard
SWITCH_WAIT = 10.0  # seconds the recorder may take to open the next microphone
SPEECH_DB = -44     # a 100 ms frame this loud is sound in the person's channel (local.py's --threshold 0.006)
SWITCHED = 3        # exit code of check --wait: not heard, the microphone switched and a new number given
WAV_HEADER = 44     # local.py's wav files: 16 kHz, 16-bit mono after a 44-byte header

_TEENS = {10: ("tio", "ten"), 11: ("elva", "eleven"), 12: ("tolv", "twelve"), 13: ("tretton", "thirteen"),
          14: ("fjorton", "fourteen"), 15: ("femton", "fifteen"), 16: ("sexton", "sixteen"), 17: ("sjutton", "seventeen"),
          18: ("arton", "eighteen"), 19: ("nitton", "nineteen")}
_TENS_SV = {2: ("tjugo", "tjugi", "tju"), 3: ("trettio", "tretti"), 4: ("fyrtio", "fyrti", "förtio", "förti"),
            5: ("femtio", "femti"), 6: ("sextio", "sexti"), 7: ("sjuttio", "sjutti"), 8: ("åttio", "åtti"),
            9: ("nittio", "nitti")}
_UNITS_SV = ("", ("ett", "en"), ("två",), ("tre",), ("fyra",), ("fem",), ("sex",), ("sju",), ("åtta",), ("nio",))
_TENS_EN = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty", 6: "sixty", 7: "seventy", 8: "eighty", 9: "ninety"}
_UNITS_EN = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")


def number_words(n):
    """How a speech model may write a two-digit number in words, Swedish or English, run together."""
    if n in _TEENS:
        return set(_TEENS[n])
    t, u = divmod(n, 10)
    words = {tens + unit for tens in _TENS_SV[t] for unit in (_UNITS_SV[u] if u else ("",))}
    return words | {_TENS_EN[t] + _UNITS_EN[u]}


def said(n, text):
    """Whether a transcript line holds the number: its digits, or its words ("fyrtiosju", "forty-seven")."""
    if re.search(rf"(?<!\d){n}(?!\d)", text):
        return True
    flat = re.sub(r"[\s\-–,.!?]+", "", text.casefold())
    return any(w in flat for w in number_words(n))


def new_number(previous=None):
    """A random two-digit number that is easy to hear: 21 to 99, no round tens, never the one before."""
    import random
    return random.choice([n for n in range(21, 100) if n % 10 and n != previous])


def _read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_json(p, data):
    Path(p).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def wav_written(p):
    """Seconds of sound in a wav file that is still being written, by its size."""
    try:
        return max(0, Path(p).stat().st_size - WAV_HEADER) / 2 / 16000
    except OSError:
        return 0.0


def channel_levels(p, t_from, t_to, frame=0.1):
    """[(t, dB)] per 100 ms of a channel's wav between two times on the recording's clock, read past the header while
    the recorder writes it; -90 is silence."""
    import array
    import math
    rate, step = 16000, int(frame * 16000)
    first = max(0, int(t_from * rate))
    count = int(t_to * rate) - first
    if count < step:
        return []
    try:
        with open(p, "rb") as f:
            f.seek(WAV_HEADER + 2 * first)
            data = f.read(2 * count)
    except OSError:
        return []
    x = array.array("h")
    x.frombytes(data[:len(data) // 2 * 2])
    out = []
    for i in range(0, len(x) - step + 1, step):
        rms = math.sqrt(sum(v * v for v in x[i:i + step]) / step) / 32768
        out.append(((first + i) / rate, max(-90, round(20 * math.log10(rms))) if rms > 0 else -90))
    return out


def level_proof(d, t_from, t_to):
    """(the loudest 100 ms in dB, when, the quiet level in dB) in the person's channel, or None with nothing to read."""
    lv = channel_levels(Path(d) / "me.wav", t_from, t_to)
    if not lv:
        return None
    at, peak = max(lv, key=lambda x: x[1])
    return peak, at, sorted(db for _, db in lv)[len(lv) // 5]


def running(d, be):
    """(recorder.json, None) when the recorder in the folder runs with a microphone, else (…, the one line why not)."""
    info = _read_json(Path(d) / "recorder.json")
    if not info:
        return info, f"meeting-live: no recording started by start in {d}"
    if not (info.get("pid") and be.alive(info["pid"])):
        return info, f"Not recording: the recorder in {d} has stopped: {last_line(Path(d))}"
    if not info.get("microphone"):
        return info, "meeting-live: this recording has no microphone (--no-mic), so there is no sound of the person's to check"
    return info, None


def give_number(folder, be):
    """The first call of check: a new number in check.json, timed on the recording's clock. Returns (exit code, line)."""
    d = Path(folder)
    info, why = running(d, be)
    if why:
        return 1, why
    now = clock(d)
    if now is None:
        return 1, f"meeting-live: the recorder has not started its clock in {d} yet; run check again in a second"
    n = new_number(_read_json(d / "check.json").get("number"))
    _write_json(d / "check.json", {"number": n, "given": round(now, 1), "microphone": info["microphone"]})
    return 0, (f'Number {n}: show the person one line, "Type {n} in the chat and say it aloud at the same time." '
               f'When the typed {n} arrives: python "{HERE / "meeting_live.py"}" check "{d}" --wait'
               f" · microphone {info['microphone']}")


def wait_for_number(folder, be, me, limit=None):
    """The second call of check, when the typed number has arrived: is the number heard in the person's channel?

    In the live transcript, said in digits or words, from when it was given: heard, with how far the text is behind the
    speech. Without a live transcript (the model failed or still loads), or when it has not come in `limit` seconds, the
    person's channel's sound level since the number was given is the proof, and the line says so. Neither: the next
    microphone by the rule, in the same recording, and a new number. Returns (exit code, the one line)."""
    limit = CHECK_WAIT if limit is None else limit
    d = Path(folder)
    info, why = running(d, be)
    if why:
        return 1, why
    chk = _read_json(d / "check.json")
    if not chk.get("number"):
        return 1, f'meeting-live: no number given yet: python "{HERE / "meeting_live.py"}" check "{d}"'
    n, given, mic = chk["number"], chk.get("given", 0.0), info["microphone"]
    began, first, proof = time.time(), True, None
    while True:
        rows = transcript_rows(d)
        now = clock(d, rows) or 0.0
        head = next((r for r in rows if r.get("event") == "joined"), {})
        me_name = (head.get("channels") or {}).get("me")
        hit = next((r for r in rows if "text" in r and r.get("speaker") == me_name
                    and r.get("start", -1) >= given - 2 and said(n, r["text"])), None)
        if hit:
            lag = max(0, round(now - hit["start"]))
            return 0, (f'Heard: {n} in your channel at {mmss(hit["start"])} ("{hit["text"]}") · the text '
                       f"{'at most ' if first else ''}{lag} s behind the speech · microphone {mic}")
        no_live = next((r["message"] for r in rows if r.get("event") == "error"
                        and str(r.get("message", "")).startswith("no live transcript")), None)
        out_of_time = time.time() - began >= limit
        if no_live or out_of_time:
            proof = level_proof(d, max(0.0, given - 1), now)
            if proof and proof[0] >= SPEECH_DB:
                peak, at, quiet = proof
                loaded = any(l.startswith("The live transcript runs") for l in log_lines(d))
                reason = no_live or ("the speech model is still loading" if not loaded
                                     else f"{n} was not in the live transcript within {limit:g} s")
                behind = max(0.0, round(now - wav_written(d / "me.wav"), 1))
                return 0, (f"Heard by the sound level, not the transcript ({reason}): your channel rose to {peak} dB "
                           f"at {mmss(at)}, quiet {quiet} dB · the sound is written {behind} s behind · microphone {mic}")
            if out_of_time:
                break
        if not be.alive(info["pid"]):
            return 1, f"Not recording: the recorder stopped in {d}: {last_line(d)}"
        first = False
        time.sleep(0.3)
    return switch_microphone(d, be, me, info, limit, proof)


def switch_microphone(d, be, me, info, limit, proof):
    """Not heard: the next microphone by the rule, opened by the running recorder (a file named MIC), so the folder,
    the clock and what was recorded stay; then a new number. Returns (exit code, the one line)."""
    old = info["microphone"]
    heard = f"your channel peaked at {proof[0]} dB" if proof else "no sound read from your channel"
    lead = f"Not heard in {limit:g} s on {old} ({heard})"
    tried = info.get("tried") or [old]
    try:
        new, label = choose_mic(be, me, screens=be.screens(), exclude=tried)
    except ValueError:
        return 1, (f"{lead}, and no other microphone the rule allows (tried: {', '.join(tried)}). Check that it is not "
                   "muted and run check again, or stop and start again with --mic <part of a name>")
    micfile = d / "MIC"
    micfile.write_text(new["name"], encoding="utf-8")
    t = time.time()
    while micfile.exists():
        if not be.alive(info["pid"]):
            return 1, f"Not recording: the recorder stopped in {d}: {last_line(d)}"
        if time.time() - t > SWITCH_WAIT:
            micfile.unlink(missing_ok=True)
            return 1, (f"{lead}; the recorder did not take the switch to {new['name']} in {int(SWITCH_WAIT)} s: "
                       "stop and start again with --mic <part of a name>")
        time.sleep(0.2)
    info["tried"] = tried + [new["name"]]
    answer = next((r for r in reversed(transcript_rows(d)) if r.get("event") == "microphone"
                   or str(r.get("message", "")).startswith("microphone switch")), None)
    if not answer or answer.get("event") != "microphone":
        _write_json(d / "recorder.json", info)
        why = answer["message"] if answer else "no answer from the recorder"
        return 1, f"{lead}; switching to {new['name']} failed: {why}. Run check --wait again to try the next one"
    info["microphone"] = new["name"]
    _write_json(d / "recorder.json", info)
    code, line = give_number(d, be)
    if code:
        return code, line
    return SWITCHED, (f"{lead}: switched to {label} at {mmss(answer['start'])}, in the same folder; what was recorded "
                      f"stays and the recording goes on. {line}")


# ---- stop

def wav_seconds(p):
    try:
        with wave.open(str(p), "rb") as w:
            return w.getnframes() / w.getframerate()
    except (OSError, EOFError, wave.Error):
        return None


def video_seconds(p):
    """The length of an mp4 by ffprobe; None when it cannot be read (a video killed hard has no index)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                           capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def mmss(sec):
    return f"{int(sec) // 60}:{int(sec) % 60:02d}"


def check(d, screen_expected):
    """(whole, words): the transcript ended, the audio files readable, the video readable."""
    problems, parts = [], []
    rows = []
    try:
        for line in (d / "transcript.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                problems.append("a broken transcript row")
    except OSError:
        problems.append("no transcript.jsonl")
    ended = next((r for r in reversed(rows) if r.get("event") == "ended"), None)
    if rows and not ended:
        problems.append("the transcript has no end row")
    utterances = sum(1 for r in rows if "text" in r)
    for name in ("them.wav", "me.wav"):
        if (d / name).exists():
            sec = wav_seconds(d / name)
            parts.append(f"{name} {mmss(sec)}" if sec is not None else f"{name} broken")
            if sec is None:
                problems.append(f"{name} cannot be read")
        elif name == "them.wav":
            problems.append("no them.wav")
    if screen_expected:
        v = d / "screen.mp4"
        if not v.exists():
            problems.append("no screen.mp4")
        else:
            sec = video_seconds(v)
            size = v.stat().st_size / 1e6
            parts.append(f"screen.mp4 {mmss(sec)} ({size:.0f} MB)" if sec is not None else f"screen.mp4 ({size:.0f} MB, length unread)")
            if sec is None and size == 0:
                problems.append("screen.mp4 is empty")
        for v in sorted(d.glob("screen-*.mp4")):  # the video after each pause
            sec = video_seconds(v)
            parts.append(f"{v.name} {mmss(sec)}" if sec is not None else f"{v.name} ({v.stat().st_size / 1e6:.0f} MB)")
    if ended and ended.get("paused"):
        parts.append(f"paused {mmss(ended['paused'])}")
    no_live = next((r["message"] for r in rows if r.get("event") == "error"
                    and str(r.get("message", "")).startswith("no live transcript")), None)
    # The sound is what counts: a recording without its live transcript is whole, and refine.py writes the text.
    parts.append(no_live if no_live else f"transcript {utterances} utterances")
    length = f"{mmss(ended['duration'])} · " if ended and ended.get("duration") is not None else ""
    return not problems, length + ", ".join(parts) + (f" · NOT WHOLE: {'; '.join(problems)}" if problems else "")


def stop(folder, be, timeout=150.0):
    """Returns (exit code, the one line)."""
    d = Path(folder)
    info_file = d / "recorder.json"
    if not d.is_dir() or not (info_file.exists() or (d / "transcript.jsonl").exists()):
        return 1, f"meeting-live: no recording in {d}"
    try:
        info = json.loads(info_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info = {}
    pid = info.get("pid")
    screen_expected = any(f in info.get("args", []) for f in ("--monitor", "--screen")) or (d / "screen.mp4").exists()
    if pid and be.alive(pid):
        (d / "STOP").write_text("stop\n", encoding="utf-8")
        t = time.time()
        while be.alive(pid):
            if time.time() - t > timeout:
                return 1, (f"Still closing after {int(timeout)} s: {d}. STOP is in place and the recorder ends by itself; "
                           f"run stop again to check. Never kill it: audio and video would break.")
            time.sleep(0.5)
        how = "Stopped"
    else:
        how = "Was not running"
    whole, words = check(d, screen_expected)
    return (0 if whole else 1), f"{how}: {d} · {words}"


def pause(folder, be, on=True, timeout=10.0):
    """Pause (a file named PAUSE in the folder) or resume (the file removed) a running recording, and wait until the
    recorder has written the row that says so. Returns (exit code, the one line)."""
    d = Path(folder)
    try:
        info = json.loads((d / "recorder.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info = {}
    pid = info.get("pid")
    if not d.is_dir() or not (pid and be.alive(pid)):
        return 1, f"meeting-live: no running recording in {d}"
    flag, want = d / "PAUSE", "paused" if on else "resumed"
    if flag.exists() == on:
        return 0, f"Already {want}: {d}"
    before = len(transcript_rows(d))
    if on:
        flag.write_text("pause\n", encoding="utf-8")
    else:
        flag.unlink()
    t = time.time()
    while time.time() - t < timeout:
        row = next((r for r in transcript_rows(d)[before:] if r.get("event") == want), None)
        if row:
            at = mmss(row.get("start") or 0)
            if on:
                return 0, f"Paused at {at}: nothing is heard or seen until resume. {d}"
            return 0, f"Resumed at {at} after {mmss(row.get('paused') or 0)}. {d}"
        time.sleep(0.3)
    return 1, (f"The recorder has not answered in {int(timeout)} s; PAUSE is {'in place' if on else 'removed'}, "
               f"so it {'pauses' if on else 'goes on'} when it reads it. A recorder from before the pause was built "
               f"does not know PAUSE: stop it instead. {d}")


# ---- the command

def main(argv=None, platform=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="meeting-live", description="Start and stop a recording on this computer.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start", help="start a recording in a new airlock folder, in the background")
    s.add_argument("--title", help="the recording's title, in the folder's name (default: recording)")
    s.add_argument("--screen", help="the person's name for the screen (screens: in ~/.heimai/me.md), a number, all or none; "
                                    "default the main screen")
    s.add_argument("--region", help="part of the screen: left,top,width,height as fractions (local.py --region)")
    s.add_argument("--mic", help="a microphone whose name contains this text, when the person names one; default by the rule")
    s.add_argument("--no-mic", action="store_true", help="only the computer's sound")
    s.add_argument("--them", help="the others' channel name (local.py --them)")
    s.add_argument("--me", help="the person's channel name (local.py --me)")
    s.add_argument("--lang", help="sv, en … or auto (local.py --lang)")
    s.add_argument("--dry-run", action="store_true", help="choose everything and print it; start nothing")
    c = sub.add_parser("check", help="prove the person's sound: a number to type and say aloud, then --wait to hear it")
    c.add_argument("folder", help="the recording's folder, as start printed it")
    c.add_argument("--wait", action="store_true", help="when the typed number has arrived: wait until it is heard, "
                                                       "else switch microphone by the rule and give a new number")
    c.add_argument("--limit", type=float, default=CHECK_WAIT, help="seconds to wait for the number (default 20)")
    t = sub.add_parser("stop", help="end a recording cleanly and check its files")
    t.add_argument("folder", help="the recording's folder, as start printed it")
    t.add_argument("--timeout", type=float, default=150.0, help="seconds to wait for the recorder to close")
    for name, what in (("pause", "pause a running recording: nothing is heard or seen until resume"),
                       ("resume", "go on with a paused recording, on the same clock")):
        p = sub.add_parser(name, help=what)
        p.add_argument("folder", help="the recording's folder, as start printed it")
    a = ap.parse_args(argv)
    be = backend(platform)
    if be is None:
        print(not_built(platform))
        return NOT_BUILT
    if a.cmd == "start":
        code, line = start(a, be, airlock.read_me())
    elif a.cmd == "check":
        code, line = (wait_for_number(a.folder, be, airlock.read_me(), a.limit) if a.wait
                      else give_number(a.folder, be))
    elif a.cmd in ("pause", "resume"):
        code, line = pause(a.folder, be, on=a.cmd == "pause")
    else:
        code, line = stop(a.folder, be, a.timeout)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
