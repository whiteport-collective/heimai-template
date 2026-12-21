"""
mic_rule.py: which microphone a recording uses, by Record Anything's rule (meeting-live tool.md, Start).

The headset when one is plugged in, else an external microphone, else the computer's own. Never Windows' default as
such, and never a screen's, a camera's, a phone's or a virtual one: on 2026-11-11 the default was the screen's
microphone and recorded silence, and on 2026-10-31 the camera microphone in the screen gave no sound.

`microphone:` in ~/.heimai/me.md adds to the rule, in words:
- a name in quotes is used first when it is plugged in: `the "Shure MV7" when plugged in, else the headset`
- what follows "never" ("aldrig") is never used: kinds (screen, camera, phone) or parts of a name
  (`the headphones when plugged in, else the computer's microphone; never a screen's, the iPad's or a Qreator`)

A device is a dict: name (as the system lists it), and when the system knows them, form_factor (Windows'
EndpointFormFactor) and enumerator (the bus: USB, BTHENUM, INTELAUDIO …). The rule itself knows no operating system.
"""

import re

ORDER = ("headset", "external", "builtin")
LABEL = {"headset": "the headset", "external": "an external microphone", "builtin": "the computer's own"}

HEADSET_FORMS = {3, 5, 6}  # Headphones, Headset, Handset
SCREEN_FORMS = {9}         # DigitalAudioDisplayDevice
BUILTIN_BUSES = {"INTELAUDIO", "HDAUDIO", "ACPI"}

_HEADSET = re.compile(r"headset|headphone|hands-free|handsfree|airpods|earbuds|\bbuds\b|earphone", re.I)
_BUILTIN = re.compile(r"\barray\b|internal|built-in|builtin|integrated|stereo microphones", re.I)
_SCREEN = re.compile(r"monitor|display audio|\bscreen\b|\bskärm", re.I)
_CAMERA = re.compile(r"\bcam\b|camera|webcam|\bbrio\b|kamera", re.I)
_PHONE = re.compile(r"\bipad\b|\biphone\b|\bphone\b|continuity|\bcamo\b|telefon", re.I)
_VIRTUAL = re.compile(r"stereo mix|cable output|voicemeeter|vb-audio|virtual", re.I)

_KIND_WORDS = {"screen": "screen", "screens": "screen", "monitor": "screen", "display": "screen", "skärm": "screen",
               "skärmen": "screen", "skärmens": "screen", "camera": "camera", "webcam": "camera",
               "kamera": "camera", "kameran": "camera", "kamerans": "camera", "phone": "phone", "ipad": "phone",
               "iphone": "phone", "telefon": "phone", "telefonen": "phone", "telefonens": "phone"}


def parse_rule(text):
    """(names to use first, kinds or names never to use) from the words in `microphone:`."""
    text = text or ""
    m = re.search(r"\b(never|aldrig)\b", text, re.I)
    positive, negative = (text[:m.start()], text[m.end():]) if m else (text, "")
    prefer = [p.strip() for p in re.findall(r"[\"“”]([^\"“”]{2,})[\"“”]", positive) if p.strip()]
    never = []
    for item in re.split(r",|;|\.|\bor\b|\band\b|\beller\b|\boch\b|\bnor\b", negative, flags=re.I):
        w = re.sub(r"[\"“”]", "", item).strip().lower()
        w = re.sub(r"^(use |a |an |the |en |ett )+", "", w)
        w = re.sub(r"(['’]s|s')$", "", w)
        w = re.sub(r"\s*(microphones?|mic|mikrofon(en)?)$", "", w).strip()
        w = re.sub(r"(['’]s|s')$", "", w).strip()
        if len(w) >= 2:
            never.append(_KIND_WORDS.get(w, w))
    return prefer, never


def _is(kind, d, screen_names):
    name = d["name"]
    if kind == "screen":
        return (d.get("form_factor") in SCREEN_FORMS or bool(_SCREEN.search(name))
                or any(s and len(s) >= 4 and s.lower() in name.lower() for s in screen_names))
    if kind == "camera":
        return bool(_CAMERA.search(name))
    if kind == "phone":
        return bool(_PHONE.search(name))
    return False


def classify(d, screen_names=(), never=()):
    """headset, external or builtin, or `never: <why>` for a microphone the rule does not use."""
    name = d["name"]
    for w in never:
        if w in ("screen", "camera", "phone"):
            if _is(w, d, screen_names):
                return f"never: {w}"
        elif w in name.lower():
            return f"never: {w}"
    for w in ("screen", "camera", "phone"):
        if _is(w, d, screen_names):
            return f"never: {w}"
    if _VIRTUAL.search(name):
        return "never: virtual"
    bus = (d.get("enumerator") or "").upper()
    if d.get("form_factor") in HEADSET_FORMS or bus.startswith("BTH") or _HEADSET.search(name):
        return "headset"
    if bus in BUILTIN_BUSES or _BUILTIN.search(name):
        return "builtin"
    return "external"


def pick(devices, rule="", screen_names=()):
    """(the device or None, why in words, [(name, kind)] for every device seen)."""
    prefer, never = parse_rule(rule)
    seen = [(d, classify(d, screen_names, never)) for d in devices]
    for p in prefer:
        for d, kind in seen:
            if p.lower() in d["name"].lower() and not any(w in p.lower() for w in never if w not in _KIND_WORDS.values()):
                return d, f"named in microphone: ({p})", [(x["name"], k) for x, k in seen]
    for want in ORDER:
        for d, kind in seen:
            if kind == want:
                return d, LABEL[want], [(x["name"], k) for x, k in seen]
    return None, "no microphone the rule allows", [(x["name"], k) for x, k in seen]
