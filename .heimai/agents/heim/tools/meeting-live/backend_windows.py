"""
backend_windows.py: meeting-live's recording on Windows. The computer's sound by WASAPI loopback and the screen by
ffmpeg (gdigrab), both in local.py; this file finds the screens and microphones, starts local.py in the background and
sees whether it still runs. meeting_live.py picks it on Windows.
"""

import os
import shutil
import subprocess
import sys
import winreg
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "Windows"

_CAPTURE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture"
_P_NAME = "{a45c254e-df1c-4efd-8020-67d146a850e0},2"     # the endpoint's name, "Microphone"
_P_DEVICE = "{b3f8fa53-0004-438e-9003-51a46e139bfc},6"   # the device's name, "Jabra Evolve2 65"
_P_FORM = "{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},0"     # EndpointFormFactor
_P_BUS = "{a45c254e-df1c-4efd-8020-67d146a850e0},24"     # the enumerator: USB, BTHENUM, INTELAUDIO …


def screens():
    """The connected screens in Windows' order, as local.py --list-screens numbers them."""
    sys.path.insert(0, str(HERE))
    import local
    return local.screens()


def screen_names():
    """Every screen's own name from its EDID (a screen's microphone often carries it), connected or not."""
    names = set()
    try:
        top = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\DISPLAY")
    except OSError:
        return names
    for model in _subkeys(top):
        for inst in _subkeys(winreg.OpenKey(top, model)):
            try:
                k = winreg.OpenKey(top, rf"{model}\{inst}\Device Parameters")
                edid = winreg.QueryValueEx(k, "EDID")[0]
            except OSError:
                continue
            for off in (54, 72, 90, 108):
                b = edid[off:off + 18]
                if len(b) == 18 and b[:3] == b"\0\0\0" and b[3] == 0xFC:
                    names.add(b[5:].split(b"\n")[0].decode("ascii", "ignore").strip())
    return {n for n in names if n}


def _subkeys(k):
    i = 0
    while True:
        try:
            yield winreg.EnumKey(k, i)
        except OSError:
            return
        i += 1


def _endpoint_props():
    """Form factor and bus per microphone name ("Microphone (Jabra Evolve2 65)"), from the registry: fast, no COM."""
    out = {}
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _CAPTURE)
    except OSError:
        return out
    for guid in _subkeys(root):
        try:
            k = winreg.OpenKey(root, guid)
            if winreg.QueryValueEx(k, "DeviceState")[0] != 1:
                continue
            p = winreg.OpenKey(k, "Properties")
        except OSError:
            continue
        v = {}
        for name in (_P_NAME, _P_DEVICE, _P_FORM, _P_BUS):
            try:
                v[name] = winreg.QueryValueEx(p, name)[0]
            except OSError:
                v[name] = None
        if v[_P_NAME]:
            full = f"{v[_P_NAME]} ({v[_P_DEVICE]})" if v[_P_DEVICE] else v[_P_NAME]
            out[full] = {"form_factor": v[_P_FORM], "enumerator": v[_P_BUS]}
    return out


def microphones():
    """The plugged-in microphones as WASAPI lists them, which is how local.py opens them."""
    import pyaudiowpatch as pyaudio
    pa = pyaudio.PyAudio()
    try:
        wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)["index"]
        devs = [pa.get_device_info_by_index(i) for i in range(pa.get_device_count())]
    finally:
        pa.terminate()
    props = _endpoint_props()
    out = []
    for d in devs:
        if d["hostApi"] == wasapi and d["maxInputChannels"] > 0 and not d.get("isLoopbackDevice"):
            # PortAudio may cut a long name; match it to the registry's full name by its start.
            p = props.get(d["name"]) or next((v for k, v in props.items() if k.startswith(d["name"])), {})
            out.append({"name": d["name"], **p})
    return out


def missing():
    """What the recording needs that this computer lacks, in one line, or None."""
    try:
        import pyaudiowpatch  # noqa: F401
        import faster_whisper  # noqa: F401
    except ImportError:
        return "packages missing: python -m pip install pyaudiowpatch faster-whisper numpy pillow (or run setup.ps1)"
    return None


def has_ffmpeg():
    return shutil.which("ffmpeg") is not None


def launch(args, folder):
    """local.py in the background, detached from the agent's shell so it outlives the call; its output in recorder.log."""
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW)
    cmd = [sys.executable, str(HERE / "local.py"), *args]
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    with open(folder / "recorder.log", "ab") as log:
        for extra in (subprocess.CREATE_BREAKAWAY_FROM_JOB, 0):  # out of the agent's job when the job allows it
            try:
                return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                        creationflags=flags | extra, close_fds=True, env=env, cwd=str(folder))
            except OSError:
                if not extra:
                    raise


def alive(pid):
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x00100000 | 0x1000, False, int(pid))  # SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        return k.WaitForSingleObject(h, 0) == 0x102  # WAIT_TIMEOUT: still running
    finally:
        k.CloseHandle(h)
