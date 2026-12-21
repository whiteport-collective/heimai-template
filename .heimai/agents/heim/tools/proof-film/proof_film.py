#!/usr/bin/env python3
"""proof-film: record a step as a person would try it, let another agent watch and narrate it, keep it in Drive.

  proof_film.py start <dir> [--region x,y,w,h]                    begin recording the screen (ffmpeg), clock at 0
  proof_film.py step <dir> "<claimed step>"      note a step on the clock and take a screenshot of it
  proof_film.py stop <dir>                       end the recording, write film.mp4
  proof_film.py watch <dir> [--after 1.0]        reviewer: one frame per claimed step, and watch.md
  proof_film.py narrate <dir> <lines.txt>        reviewer: speak "<seconds> | <words>" lines onto narrated.mp4
  proof_film.py upload <dir> [--drive <folder>]  copy the film to the Heim's Drive folder
  proof_film.py send <dir> --from <agent> --text "<words>" [--link <url>]   Telegram: the file if <= 50 MB, else the link

Python 3.10+, standard library; needs ffmpeg and ffprobe in PATH. Narration needs Windows (System.Speech).
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

MAX_TELEGRAM = 50 * 1024 * 1024
ME = Path.home() / ".heimai" / "me.md"


def me(key):
    if ME.exists():
        for line in ME.read_text(encoding="utf-8").splitlines():
            if line.startswith(key + ":"):
                return line.split(":", 1)[1].strip()
    return None


HIDE = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0  # a console window popping up would cover the film


def grab_args(d=None):
    if sys.platform == "win32":
        region = (load(d).get("region") if d and state(d).exists() else None) or (os.environ.get("PROOF_FILM_REGION"))
        if region:
            x, y, w, h = [int(v) for v in region.split(",")]
            return ["-f", "gdigrab", "-framerate", "10", "-offset_x", str(x), "-offset_y", str(y),
                    "-video_size", f"{w}x{h}", "-i", "desktop"]
        return ["-f", "gdigrab", "-framerate", "10", "-i", "desktop"]
    if sys.platform == "darwin":
        return ["-f", "avfoundation", "-framerate", "10", "-i", "1:none"]
    return ["-f", "x11grab", "-framerate", "10", "-i", os.environ.get("DISPLAY", ":0")]


def state(d):
    return d / "state.json"


def load(d):
    return json.loads(state(d).read_text(encoding="utf-8"))


def save(d, s):
    state(d).write_text(json.dumps(s, indent=1), encoding="utf-8")


def cmd_start(a):
    d = Path(a.dir); d.mkdir(parents=True, exist_ok=True); (d / "shots").mkdir(exist_ok=True)
    for old in ("stop.flag", "state.json"):
        (d / old).unlink(missing_ok=True)
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | HIDE if sys.platform == "win32" else 0
    cmd = [sys.executable, __file__, "_record", str(d), "--max-seconds", str(a.max_seconds)]
    if a.region:
        cmd += ["--region", a.region]
    subprocess.Popen(cmd,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=flags, start_new_session=sys.platform != "win32")
    for _ in range(100):
        if state(d).exists():
            break
        time.sleep(0.1)
    else:
        sys.exit("ffmpeg did not start; see " + str(d / "ffmpeg.log"))
    print(f"recording to {d / 'raw.mkv'}; max {a.max_seconds}s")


def cmd_record(a):
    # Holds ffmpeg's stdin so that `stop` can end it with q, which finishes the file; mkv, then film.mp4 at stop
    d = Path(a.dir); log = open(d / "ffmpeg.log", "wb")
    os.environ["PROOF_FILM_REGION"] = a.region or ""
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-y", *grab_args(), "-t", str(a.max_seconds),
                          "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(d / "raw.mkv")],
                         stdin=subprocess.PIPE, stdout=log, stderr=log, creationflags=HIDE)
    t0 = time.time(); time.sleep(1.0)
    if p.poll() is not None:
        return
    save(d, {"t0": t0, "steps": [], "region": a.region or ""})
    while p.poll() is None and not (d / "stop.flag").exists():
        time.sleep(0.2)
    if p.poll() is None:
        p.stdin.write(b"q"); p.stdin.flush(); p.wait(timeout=30)


def cmd_step(a):
    d = Path(a.dir); s = load(d); t = round(time.time() - s["t0"], 1); n = len(s["steps"]) + 1
    shot = d / "shots" / f"{n:02d}.png"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *grab_args(d), "-frames:v", "1", str(shot)], check=True, creationflags=HIDE)
    s["steps"].append({"n": n, "t": t, "text": a.text, "shot": shot.name})
    save(d, s)
    print(f"step {n} at {t}s: {a.text}")


def cmd_stop(a):
    d = Path(a.dir); s = load(d); (d / "stop.flag").write_text("stop")
    for _ in range(150):
        time.sleep(0.2)
        if not (d / "raw.mkv").exists() or subprocess.run(["ffprobe", "-v", "error", str(d / "raw.mkv")], creationflags=HIDE).returncode == 0:
            time.sleep(0.5); break
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(d / "raw.mkv"), "-c:v", "copy",
                    "-movflags", "+faststart", str(d / "film.mp4")], check=True, creationflags=HIDE)
    (d / "steps.json").write_text(json.dumps(s["steps"], indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{d / 'film.mp4'}: {duration(d / 'film.mp4'):.1f}s, {len(s['steps'])} claimed steps")


def duration(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True, check=True, creationflags=HIDE)
    return float(r.stdout.strip())


def cmd_watch(a):
    d = Path(a.dir); steps = json.loads((d / "steps.json").read_text(encoding="utf-8"))
    (d / "frames").mkdir(exist_ok=True); total = duration(d / "film.mp4")
    out = ["# Watch: claimed steps and the frame at each\n",
           "Look at each frame (the Read tool shows an image) and say whether it shows what the step claims. "
           "Judge against the story's acceptance criteria in the person's words, not against the claim.\n"]
    for st in steps:
        at = min(st["t"] + a.after, max(total - 0.2, 0))
        fr = d / "frames" / f"{st['n']:02d}.jpg"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(at), "-i", str(d / "film.mp4"),
                        "-frames:v", "1", "-q:v", "3", str(fr)], check=True, creationflags=HIDE)
        out.append(f"- **Step {st['n']}** at {st['t']}s: {st['text']}  \n  frame `{fr}`, screenshot `{d / 'shots' / st['shot']}`")
    (d / "watch.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


def speak(text, wav, voice):
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          + (f"$s.SelectVoice('{voice}'); " if voice else "")
          + "$s.SetOutputToWaveFile($env:PF_WAV); $s.Speak($env:PF_TEXT); $s.Dispose()")
    env = {**os.environ, "PF_WAV": str(wav), "PF_TEXT": text}
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, check=True, creationflags=HIDE)


def cmd_narrate(a):
    if sys.platform != "win32":
        sys.exit("narrate speaks with Windows' System.Speech; William Multilingual (story 4.11) is for the glass")
    d = Path(a.dir); lines = []
    for raw in Path(a.lines).read_text(encoding="utf-8").splitlines():
        if "|" in raw and raw.split("|", 1)[0].strip().replace(".", "", 1).isdigit():
            t, text = raw.split("|", 1); lines.append((float(t), text.strip()))
    if not lines:
        sys.exit("no lines like '12.5 | The reviewer says what happens here'")
    lines.sort()
    work = Path(tempfile.mkdtemp(prefix="pf-")); inputs = []; filt = []
    # One voice, one line at a time (Mårten, 2026-12-07: two voices on top of each other). A line never starts before
    # the one before it has ended; when the voice needs more time than the film gives, the picture holds on the moment
    # the line is about (a frozen frame), so words and picture stay together.
    length = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                   str(d / "film.mp4")], capture_output=True, text=True, creationflags=HIDE).stdout.strip())
    held, end, holds = 0.0, 0.0, []
    for i, (t, text) in enumerate(lines):
        w = work / f"{i}.wav"; speak(text, w, a.voice); inputs += ["-i", str(w)]
        spoken = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                       str(w)], capture_output=True, text=True, creationflags=HIDE).stdout.strip())
        hold = max(0.0, end + 0.3 - (t + held))
        held += hold; holds.append(hold)
        start = t + held; end = start + spoken
        filt.append(f"[{i + 1}:a]adelay={int(start * 1000)}|{int(start * 1000)}[a{i}]")
    tail = max(0.0, end + 0.5 - (length + held))
    cuts = [0.0] + [t for t, _ in lines] + [length]
    for k in range(len(cuts) - 1):
        pad = f"tpad=start_mode=clone:start_duration={holds[k - 1]:.3f}," if k and holds[k - 1] else ""
        pad += f"tpad=stop_mode=clone:stop_duration={tail:.3f}," if k == len(cuts) - 2 and tail else ""
        filt.append(f"[0:v]trim=start={cuts[k]:.3f}:end={cuts[k + 1]:.3f},setpts=PTS-STARTPTS,{pad}null[v{k}]")
    filt.append("".join(f"[v{k}]" for k in range(len(cuts) - 1)) + f"concat=n={len(cuts) - 1}:v=1:a=0[vout]")
    mix = "".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0[aout]"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(d / "film.mp4"), *inputs,
                    "-filter_complex", ";".join(filt + [mix]), "-map", "[vout]", "-map", "[aout]",
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                    str(d / "narrated.mp4")], check=True, creationflags=HIDE)
    shutil.rmtree(work, ignore_errors=True)
    print(d / "narrated.mp4")


def pick(d):
    return d / "narrated.mp4" if (d / "narrated.mp4").exists() else d / "film.mp4"


def cmd_upload(a):
    d = Path(a.dir); drive = a.drive or me("proof_films")
    if not drive:
        sys.exit("no Drive folder: pass --drive <folder inside Drive for desktop> or set proof_films: in ~/.heimai/me.md")
    dest = Path(drive) / d.name; dest.mkdir(parents=True, exist_ok=True)
    f = pick(d); shutil.copy2(f, dest / f.name)
    print(f"{dest / f.name} ({f.stat().st_size / 1e6:.1f} MB); Drive for desktop uploads it; the link comes from Drive (Share, or get_file_metadata)")


def cmd_send(a):
    f = pick(Path(a.dir)); notify = Path(__file__).resolve().parents[1] / "lighthouse" / "notify.py"
    cmd = [sys.executable, str(notify), "--from", a.sender, "--text", a.text]
    if a.link: cmd += ["--link", a.link]
    if f.stat().st_size <= MAX_TELEGRAM: cmd += ["--file", str(f)]
    elif not a.link: sys.exit(f"{f.name} is over 50 MB; upload it and pass --link")
    if a.dry_run: cmd.append("--dry-run")
    sys.exit(subprocess.run(cmd).returncode)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start"); s.add_argument("dir"); s.add_argument("--max-seconds", type=int, default=900); s.add_argument("--region", help="x,y,w,h of the screen to film, e.g. 0,0,1280,800"); s.set_defaults(f=cmd_start)
    s = sub.add_parser("_record"); s.add_argument("dir"); s.add_argument("--max-seconds", type=int, default=900); s.add_argument("--region", default=""); s.set_defaults(f=cmd_record)
    s = sub.add_parser("step"); s.add_argument("dir"); s.add_argument("text"); s.set_defaults(f=cmd_step)
    s = sub.add_parser("stop"); s.add_argument("dir"); s.set_defaults(f=cmd_stop)
    s = sub.add_parser("watch"); s.add_argument("dir"); s.add_argument("--after", type=float, default=1.0); s.set_defaults(f=cmd_watch)
    s = sub.add_parser("narrate"); s.add_argument("dir"); s.add_argument("lines"); s.add_argument("--voice"); s.set_defaults(f=cmd_narrate)
    s = sub.add_parser("upload"); s.add_argument("dir"); s.add_argument("--drive"); s.set_defaults(f=cmd_upload)
    s = sub.add_parser("send"); s.add_argument("dir"); s.add_argument("--from", dest="sender", required=True)
    s.add_argument("--text", required=True); s.add_argument("--link"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(f=cmd_send)
    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
