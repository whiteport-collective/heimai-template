"""The development bot's listener (Idun's channel, @your_idun_bot), on the Lighthouse.

  python devbot.py serve        listen until stopped (the Lighthouse starts it at sign-in, the round keeps it alive)
  python devbot.py once         read what has come once, answer it, and stop (for a test)
  python devbot.py summary      print the status summary the bot sends on "progress"
  python devbot.py ensure       start `serve` in the background when it is not running (the round calls it)

Mårten, 2026-12-18: "I should be able to ask, progress, and Idun should give a status summary", and: "now I can film or
photograph the screen and send bugs from the phone". Only the person's own chat (`telegram_chat:` in ~/.heimai/me.md) is
heard; anything from another chat is ignored. What it does with a message:

  - "progress" (or status, läge, "?"): the status summary: the queue, the agents' health, the computer, what runs, what
    was delivered last, and what Idun works on in her dialogue sessions.
  - A reply to a question asked through this bot (its header carries `(#id)`): saved as the answer in the Heim repo, as
    `notify.py answer` does, so `notify.py wait` gets it.
  - Anything else, a photo, a video or words: a message to Idun, read for what it means, never taken for a bug
    unasked (Mårten, 2026-12-19, translated: "Why do Idun and Viska now only answer with what happens in the
    development queue and nothing else", "this renders the agent in my Telegram unusable"). A file is kept on this
    computer only (%LOCALAPPDATA%/heim/idun-inbox/, never in git: a screen may show something private) and copied to
    the Drive folder the bug fixes' proof films lie in, and a handover to Idun, from `devbot`, is pushed to the Heim
    where Heim is developed (`heim_dev:`), naming the file and the words; the round's doorbell rings it. Idun answers
    on this bot with the answer itself: a question answered, a thing to keep put where it belongs, a bug or a wish
    planned (`.heimai/paperclip/idun-triage.md`, A message from the phone). The bot says in one line that it is with her.

The token is the development bot's key on the device (`dev_bot_key:`), given by the keys tool; it is never printed.
"""
import json, os, re, secrets, subprocess, sys, time, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path

# Under pythonw (started at sign-in, kept alive by the round) there is no console: write to the log instead.
if sys.stdout is None or sys.stderr is None:
    _log = open(Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "heim" / "devbot.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "paperclip"))
import notify  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

ASK = {"progress", "status", "läge", "läget", "?", "hur går det", "hur går det?"}
import paperclip  # noqa: E402

STATE = paperclip.state_dir()
OFFSET, PIDFILE, INBOX = STATE / "devbot-offset.json", STATE / "devbot.pid", STATE / "idun-inbox"


def api(token, method, params=None, timeout=60):
    data = urllib.parse.urlencode(params or {}).encode() if params else None
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{method}", data, timeout=timeout) as r:
            return json.load(r)
    except Exception as e:   # never echo the URL: it holds the token
        return {"ok": False, "description": type(e).__name__}


def say(token, chat, text, reply_to=None):
    p = {"chat_id": chat, "text": text[:4000]}
    if reply_to:
        p["reply_to_message_id"] = reply_to
    api(token, "sendMessage", p)


# ---------- the status summary ----------

def run(args, timeout=120):
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    return (r.stdout or r.stderr).strip()


def plain(s, n):
    """A title or line without markdown's stars and backticks, cut at n characters."""
    s = re.sub(r"[*`]", "", s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def summary():
    """A few short lines: is the queue going, does it need him, and what is happening."""
    pc = HERE.parent / "paperclip" / "paperclip.py"
    lines = []
    watch = run([str(pc), "watch"]).splitlines()
    lines.append("Queue: " + (plain(watch[-1], 200) if watch else "unknown"))
    health = [l.replace("health: ", "") for l in run([str(pc), "health", "--dry-run"]).splitlines() if l.startswith("health:")]
    down = [l for l in health if "DOWN" in l]
    lines.append("Health: " + ("; ".join(down) if down else (health[-1] if health else "unknown")))
    try:
        lines.append("Computer: " + paperclip.describe(paperclip.environment()))
        c = paperclip.company(os.environ.get("PAPERCLIP_COMPANY", "HeimAI-Dev"))
        issues = paperclip.items(paperclip.call("GET", f"/companies/{c['id']}/issues?limit=200"))
        moving = [i for i in issues if i["status"] in ("todo", "in_progress", "in_review")]
        done = sorted((i for i in issues if i["status"] == "done"), key=lambda i: i.get("updatedAt") or "", reverse=True)[:3]
        if moving:
            lines.append("Running: " + "; ".join(f"{i['identifier']} {plain(i['title'], 60)}" for i in moving[:4]))
        if done:
            lines.append("Delivered last: " + "; ".join(f"{i['identifier']} {plain(i['title'], 60)}" for i in done))
    except (SystemExit, Exception) as e:
        lines.append(f"Paperclip: not reachable ({type(e).__name__})")
    dev = notify.me("heim_dev")
    if dev:
        for f in sorted(Path(dev).glob("heimdocs/06-sessions/*/idun/*-active.md"))[-3:]:
            if time.time() - f.stat().st_mtime > 24 * 3600:
                continue   # a session not touched for a day is not what she works on now
            text = f.read_text(encoding="utf-8", errors="replace")
            if "\nstatus: active" not in text:
                continue
            m = re.search(r"## In progress\n- (.+)", text)
            if m:
                lines.append("Idun in dialogue: " + plain(m.group(1), 180))
    stopped = any(w in lines[0].lower() for w in ("stood still", "held", "stopped"))
    tail = ("✋ You: see Health above." if down else "⚠️ The queue is not moving: see above." if stopped else "▶ Goes on by itself, nothing for you.")
    return "📊 Progress\n" + "\n".join(f"• {l}" for l in lines) + "\n" + tail


# ---------- a bug or a wish from the phone ----------

def keep_file(token, msg):
    """The message's photo, video or document, downloaded to the inbox on this computer; its path, or None."""
    f = (msg.get("photo") or [None])[-1] or msg.get("video") or msg.get("document") or msg.get("video_note")
    if not f:
        return None
    info = api(token, "getFile", {"file_id": f["file_id"]}).get("result") or {}
    if not info.get("file_path"):
        return "too large for a bot (over 20 MB): put it on the Drive and send the path"
    INBOX.mkdir(parents=True, exist_ok=True)
    ext = Path(info["file_path"]).suffix or ".bin"
    dest = INBOX / f"{datetime.now():%Y-%m-%d_%H-%M-%S}-{secrets.token_hex(2)}{ext}"
    with urllib.request.urlopen(f"https://api.telegram.org/file/bot{token}/{info['file_path']}", timeout=120) as r:
        dest.write_bytes(r.read())
    return str(dest)


def to_drive(kept, name):
    """A copy of the file in the Drive folder the bug fixes' proof films lie in (`proof_films:` in ~/.heimai/me.md), in a
    folder of its own that Idun renames for the issue once it is planned (Mårten, 2026-12-18, translated: "Every film is
    also to go to Google Drive, in the same folders where the bug fixes lie"). Drive for desktop uploads it; None when
    this computer has no such folder."""
    root = notify.me("proof_films")
    if not root or not Path(root).is_dir():
        return None
    dest = Path(root) / f"phone-{name}"
    dest.mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copy2(kept, dest / Path(kept).name)
    return str(dest)


def handover(words, kept):
    """A development handover to Idun in the Heim where Heim is developed, pushed without touching a working copy."""
    dev = notify.me("heim_dev")
    url = subprocess.run(["git", "-C", dev, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip() if dev else ""
    if not url:
        return None
    os.environ["LIGHTHOUSE_REPO"] = url
    store = notify.Store()
    user = notify.me("user") or "person"
    stamp = datetime.now()
    slug = re.sub(r"[^a-z0-9]+", "-", (words or "from the phone").lower())[:40].strip("-") or "from-the-phone"
    name = f"{stamp:%Y-%m-%d_%H-%M}-{user}-idun-{slug}.md"
    where = notify.me("computer") or os.environ.get("COMPUTERNAME", "the Lighthouse")
    drive = to_drive(kept, f"{stamp:%Y-%m-%d_%H-%M}-{slug}") if kept else None
    file_line = (f"\n- The file, never in git (a screen may show something private): on {where} `{kept}`"
                 + (f", and on the Drive beside the bug fixes' proof films `{drive}`" if drive else "") if kept else "")
    doc = f"""---
session: {stamp:%Y-%m-%d_%H-%M}-{user}
code: {secrets.token_hex(2).upper()}
start: {stamp.astimezone().isoformat(timespec='minutes')}
end: {stamp.astimezone().isoformat(timespec='minutes')}
user: {user}
from: devbot
to: idun
type: development
tool: devbot
projects: []
repos: [{Path(dev).name}]
status: open
taken_by:
continues:
---

## Done
- Sent by the person from the phone to the development bot, {stamp:%Y-%m-%d %H:%M}.

## Left
- In the person's words: "{(words or '(no words, only the file)').strip()}"{file_line}

## Next
1. Read what the person means, then answer them on the development bot with the answer itself, in their language (`notify.py --from Idun --text …`), as `.heimai/paperclip/idun-triage.md` says under A message from the phone: a question is answered; a thing to keep (a link, a tip, a note) is put where it belongs, in whichever Heim, and the answer says where; a thanks or a word gets a short word back; only a bug or a wish for Heim is planned (an issue, the Drive folder above renamed to `<ISSUE>-<slug>`, bugreport-anything on a bug). Never answer with the queue unless they asked for it.

## Files
-{f" `{kept}`" if kept else ""}
"""
    store.put(f"heimdocs/06-sessions/{user}/idun/{name}", doc, f"devbot: a handover to Idun from the phone, {slug}")
    return name


# ---------- the loop ----------

def handle(token, chat, msg):
    if str(msg.get("chat", {}).get("id")) != str(chat):
        return   # only the person's own chat is heard
    text = (msg.get("text") or msg.get("caption") or "").strip()
    quoted = (msg.get("reply_to_message") or {}).get("text", "")
    q = re.search(r"\(#([0-9a-f]{4})\)", quoted)
    if q and text:
        qid = q.group(1)
        os.environ.pop("LIGHTHOUSE_REPO", None)
        store = notify.Store()
        qmeta, qbody = notify.front(store.get(f"{notify.QDIR}/{qid}.md") or "")
        doc = (f"---\nid: {qid}\nto: {qmeta.get('from', '')}\nanswered: {notify.now()}\nrouted_by: the development bot\n---\n\n{text}\n"
               + (f"\n## The question\n\n{qbody}\n" if qbody else ""))
        store.put(f"{notify.ADIR}/{qid}.md", doc, f"lighthouse: answer to #{qid}")
        return say(token, chat, f"✅ Answer to #{qid} saved for {qmeta.get('from', 'the agent')}.\n▶ Goes on by itself.", msg.get("message_id"))
    if text.lower() in ASK:
        return say(token, chat, summary())
    if text.lower() in ("/start", "/help", "help"):
        return say(token, chat, "Idun's channel. Write to her as to a person: a question, a link to keep, a bug or a wish, a photo or a video; she answers here. \"progress\" gives where things stand; reply to a question to answer it.")
    kept = keep_file(token, msg)
    if kept and not Path(kept).exists():
        return say(token, chat, f"❌ Failed: the file is {kept}.\n✋ You: send it as a smaller clip, or its path on the Drive.")
    name = handover(text, kept)
    if name:
        # One plain line, read aloud too: no file name or code (Mårten, 2026-12-19, the line with the handover's stamp read as nonsense).
        say(token, chat, "Idun has it and answers here in a few minutes.", msg.get("message_id"))
    else:
        say(token, chat, "❌ Failed: no heim_dev on this computer to write the handover to.\n✋ You: tell Idun in a session.")


def loop(token, chat, once=False):
    STATE.mkdir(parents=True, exist_ok=True)
    try:
        offset = json.loads(OFFSET.read_text(encoding="utf-8")).get("offset", 0)
    except (OSError, ValueError):
        offset = 0
    while True:
        r = api(token, "getUpdates", {"offset": offset, "timeout": 0 if once else 50, "allowed_updates": '["message"]'}, timeout=70)
        for u in r.get("result", []) if r.get("ok") else []:
            try:
                handle(token, chat, u.get("message") or {})
            except Exception as e:   # one bad message never stops the listener
                print(f"{datetime.now():%Y-%m-%d %H:%M} {type(e).__name__}: {e}", file=sys.stderr)
                say(token, chat, f"❌ Failed: {type(e).__name__} while handling that message.\n✋ You: send it again, or tell Idun in a session.")
            # Marked read only once handled, so a listener stopped halfway takes the message again.
            offset = u["update_id"] + 1
            OFFSET.write_text(json.dumps({"offset": offset}), encoding="utf-8")
        if once:
            return
        if not r.get("ok"):
            time.sleep(15)


def alive():
    try:
        pid = int(PIDFILE.read_text())
    except (OSError, ValueError):
        return False
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "serve"
    if cmd == "summary":
        return print(summary())
    if cmd == "ensure":
        if alive():
            return print("devbot: running")
        exe = Path(sys.executable).with_name("pythonw.exe") if os.name == "nt" else Path(sys.executable)
        flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0   # detached, its own process group
        subprocess.Popen([str(exe if exe.exists() else sys.executable), str(Path(__file__).resolve()), "serve"],
                         creationflags=flags, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        return print("devbot: started")
    key = notify.me("dev_bot_key")
    if not key:
        sys.exit("No development bot on this computer: add `dev_bot_key:` to ~/.heimai/me.md.")
    token = notify.with_key(key)
    chat = os.environ.get("TELEGRAM_CHAT") or notify.me("telegram_chat")
    if cmd == "serve":
        STATE.mkdir(parents=True, exist_ok=True)
        PIDFILE.write_text(str(os.getpid()))
    loop(token, chat, once=(cmd == "once"))


if __name__ == "__main__":
    main()
