"""keys: the keys agents use every day, kept in the device's own store (Agents Quarters story 5.12).

The device store is Windows Credential Manager on Windows (encrypted with the Windows login, DPAPI)
and the login Keychain on a Mac: this computer only, and readable with nobody at the computer once the
person's account is signed in. The original of every key stays in the
person's password manager (Bitwarden), which `store` copies from without the value being shown.

    python keys.py list                                   the keys on this device: names and where they came from, never values
    python keys.py has <key>                              exit 0 if the key is here, 2 if not
    python keys.py run <key>[;<key>…] --env <VAR>[;<VAR>…] -- <command> [args]
    python keys.py store <key> --from "<Bitwarden item>[#field]"
    python keys.py forget <key>
    python keys.py resolve                                an OpenClaw exec secrets provider: JSON in on stdin, values out on stdout

A key is named heim/<name>; "gmail" and "heim/gmail" are the same key. No command prints a value
to a person, takes one as an argument or writes one to a file; `resolve` answers only into the pipe
of the program that called it. Standard library only. Linux (libsecret) is not built yet: there, use
the Bitwarden tool's `run`. On a Mac, `selftest` saves, reads back and removes a test key.

Exit codes: 0 ok · 2 the key is not on this device · 3 refused by the store · 5 wrong arguments
"""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BW = HERE.parent / "bitwarden" / "bw.ps1"
PREFIX = "heim/"
VALUE_ENV = "HEIM_KEYS_VALUE"   # only between bw.ps1 run and `put`, for that one call


def full(name: str) -> str:
    name = name.strip()
    return name if name.startswith(PREFIX) else PREFIX + name


def fail(code: int, msg: str):
    print(msg, file=sys.stderr)
    sys.exit(code)


MAC = sys.platform == "darwin"
SECURITY = "/usr/bin/security"


# ── The Mac's login Keychain, through Apple's own `security` ──
# A key is a generic password with service heim/<name> and account the Bitwarden item it came from. The value is
# stored as the hex of its UTF-8, so reading it back is never ambiguous, and it reaches `security` only on stdin
# (`security -i`), never in argv, where any process could see it. Items are made with `-T /usr/bin/security`, so
# `security` itself reads them without a prompt; a Python that moves with a Homebrew upgrade is never asked about.
def _mac_quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', "'") + '"'


def _mac_read(name: str):
    r = subprocess.run([SECURITY, "find-generic-password", "-s", full(name), "-w"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        return bytes.fromhex(r.stdout.strip()).decode("utf-8")
    except ValueError:
        fail(3, f"{full(name)} in the Keychain was not written by keys; remove it there and store it again.")


def _mac_write(name: str, value: str, source: str):
    line = (f"add-generic-password -U -s {_mac_quote(full(name))} -a {_mac_quote(source[:200] or 'unknown')} "
            f"-l {_mac_quote(full(name))} -j {_mac_quote('Heim keys (story 5.12). The original is in the password manager.')} "
            f"-T {SECURITY} -w {value.encode('utf-8').hex()}\n")
    r = subprocess.run([SECURITY, "-i"], input=line, capture_output=True, text=True)
    if r.returncode != 0 or "error" in (r.stdout + r.stderr).lower():
        fail(3, f"The Keychain refused the write: {(r.stderr or r.stdout).strip()[:200]}")


def _mac_entries():
    r = subprocess.run([SECURITY, "dump-keychain"], capture_output=True, text=True)
    out, svce, acct = [], None, ""

    def text(v: str) -> str:
        v = v.strip()
        if v.startswith("0x"):
            h = v.split()[0][2:]
            try:
                return bytes.fromhex(h).decode("utf-8")
            except ValueError:
                return v
        return v.strip('"')

    for ln in r.stdout.splitlines():
        ln = ln.strip()
        if ln.startswith("keychain:"):
            if svce and svce.startswith(PREFIX):
                out.append((svce, acct))
            svce, acct = None, ""
        elif ln.startswith('"svce"<blob>='):
            svce = text(ln.split("=", 1)[1])
        elif ln.startswith('"acct"<blob>='):
            acct = text(ln.split("=", 1)[1])
    if svce and svce.startswith(PREFIX):
        out.append((svce, acct))
    return sorted(set(out))


def _mac_delete(name: str) -> bool:
    return subprocess.run([SECURITY, "delete-generic-password", "-s", full(name)], capture_output=True).returncode == 0


# ── Windows Credential Manager ──
def _api():
    if os.name != "nt":
        fail(5, "keys needs Windows Credential Manager or a Mac's Keychain. Linux is not built yet: use the Bitwarden tool's run.")
    import ctypes
    from ctypes import wintypes

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
            ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
        ]

    P = ctypes.POINTER(CREDENTIAL)
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    adv.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(P)]
    adv.CredWriteW.argtypes = [P, wintypes.DWORD]
    adv.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    adv.CredEnumerateW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(ctypes.POINTER(P))]
    adv.CredFree.argtypes = [ctypes.c_void_p]
    return ctypes, CREDENTIAL, P, adv


GENERIC = 1               # CRED_TYPE_GENERIC
LOCAL_MACHINE = 2         # CRED_PERSIST_LOCAL_MACHINE: this computer only, never roams


def read(name: str):
    """The value as text, or None. Only for handing it on to a command, never for printing."""
    if MAC:
        return _mac_read(name)
    ctypes, _, P, adv = _api()
    p = P()
    if not adv.CredReadW(full(name), GENERIC, 0, ctypes.byref(p)):
        return None
    try:
        c = p.contents
        return bytes(c.CredentialBlob[: c.CredentialBlobSize]).decode("utf-8")
    finally:
        adv.CredFree(p)


def write(name: str, value: str, source: str):
    if MAC:
        return _mac_write(name, value, source)
    ctypes, CREDENTIAL, _, adv = _api()
    blob = value.encode("utf-8")
    buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    c = CREDENTIAL()
    c.Type, c.TargetName, c.Persist = GENERIC, full(name), LOCAL_MACHINE
    c.Comment = "Heim keys (story 5.12). The original is in the password manager."
    c.UserName = source[:500]   # where it came from: a Bitwarden item's name, never a value
    c.CredentialBlobSize, c.CredentialBlob = len(blob), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
    if not adv.CredWriteW(ctypes.byref(c), 0):
        fail(3, f"Credential Manager refused the write (error {ctypes.get_last_error()}).")


def entries():
    """(name, source) for every heim/ key on this device."""
    if MAC:
        return _mac_entries()
    ctypes, _, P, adv = _api()
    from ctypes import wintypes
    n = wintypes.DWORD()
    arr = ctypes.POINTER(P)()
    if not adv.CredEnumerateW(PREFIX + "*", 0, ctypes.byref(n), ctypes.byref(arr)):
        return []
    try:
        out = []
        for i in range(n.value):
            c = arr[i].contents
            out.append((c.TargetName, c.UserName or ""))
        return sorted(out)
    finally:
        adv.CredFree(arr)


def delete(name: str) -> bool:
    if MAC:
        return _mac_delete(name)
    ctypes, _, _, adv = _api()
    return bool(adv.CredDeleteW(full(name), GENERIC, 0))


def digest(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ── Commands ──
def missing(name: str):
    fail(2, f"{full(name)} is not on this device. Ask the person once: open the password manager and save it here? "
            f"On a yes: keys.py store {full(name)} --from \"<Bitwarden item>[#field]\". On a no: the Bitwarden tool's run, this once.")


def cmd_list(_):
    rows = entries()
    if not rows:
        print("No heim/ keys on this device.")
    for name, source in rows:
        print(f"{name}    from: {source or 'unknown'}")


def cmd_has(args):
    if len(args) != 1:
        fail(5, "has <key>")
    sys.exit(0 if read(args[0]) is not None else 2)


def cmd_run(args):
    if "--" not in args:
        fail(5, "run <key>[;<key>…] --env <VAR>[;<VAR>…] -- <command> [args]")
    i = args.index("--")
    head, command = args[:i], args[i + 1:]
    if len(head) != 3 or head[1] != "--env" or not command:
        fail(5, "run <key>[;<key>…] --env <VAR>[;<VAR>…] -- <command> [args]")
    names = [n for n in head[0].split(";") if n.strip()]
    vars_ = [v.strip() for v in head[2].split(";") if v.strip()]
    if len(names) != len(vars_):
        fail(5, f"run: {len(names)} keys but {len(vars_)} variables.")
    env = dict(os.environ)
    for name, var in zip(names, vars_):
        value = read(name)
        if value is None:
            missing(name)
        env[var] = value
    value = None
    exe = shutil.which(command[0]) or command[0]
    sys.exit(subprocess.run([exe, *command[1:]], env=env).returncode)


def _mac_store(name: str, item: str):
    """store on a Mac: the Bitwarden CLI straight, the master password typed by the person in this Terminal when the
    vault is locked. The session and the value live only in this process."""
    import json
    bw = shutil.which("bw")
    if not bw:
        fail(5, "store needs the Bitwarden CLI (bw): brew install bitwarden-cli, then bw login once.")
    env = dict(os.environ)
    if not env.get("BW_SESSION"):
        r = subprocess.run([bw, "unlock", "--raw"], stdout=subprocess.PIPE, text=True)   # the prompt stays on the terminal
        if r.returncode != 0 or not r.stdout.strip():
            fail(3, "The vault did not open. Nothing saved.")
        env["BW_SESSION"] = r.stdout.strip()
    base, _, field = item.partition("#")
    r = subprocess.run([bw, "get", "item", base], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        fail(2, f"No Bitwarden item named '{base}' (or more than one): {r.stderr.strip()[:200]}")
    data = json.loads(r.stdout)
    if field:
        value = next((f.get("value") for f in data.get("fields") or [] if f.get("name") == field), None)
    else:
        value = (data.get("login") or {}).get("password")
    if not value or not str(value).strip():
        fail(3, "The item gave no value. Nothing saved.")
    value = str(value).strip()
    write(name, value, item)
    same = read(name)
    if same is None or digest(same) != digest(value):
        fail(3, "Saved, but reading it back did not match. Run store again.")
    print(f"{name} is saved on this device, from '{item}'. Checked equal (SHA-256), never shown.")


def cmd_store(args):
    if len(args) != 3 or args[1] != "--from":
        fail(5, 'store <key> --from "<Bitwarden item>[#field]"')
    name, item = full(args[0]), args[2]
    if MAC:
        return _mac_store(name, item)
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if not shell or not BW.exists():
        fail(5, f"store needs PowerShell and the Bitwarden tool at {BW}.")
    q = lambda s: "'" + str(s).replace("'", "''") + "'"
    # bw.ps1 hands the value to `put` as an environment variable for that one run. -Window opens the
    # password window only when the vault is not held. The value never reaches argv, the chat or a file.
    script = (f"& {q(BW)} run -Name {q(item)} -Env {VALUE_ENV} -Window -- "
              f"{q(sys.executable)} {q(Path(__file__).resolve())} put {q(name)} --source {q(item)}; exit $LASTEXITCODE")
    code = subprocess.run([shell, "-NoProfile", "-Command", script]).returncode
    if code == 0:
        print(f"{name} is saved on this device, from '{item}'.")
    sys.exit(code)


def cmd_put(args):
    # Called by bw.ps1 run from `store`, with the value in HEIM_KEYS_VALUE. Not for people or agents.
    if len(args) != 3 or args[1] != "--source":
        fail(5, "put is called by store.")
    value = os.environ.pop(VALUE_ENV, "")
    if not value.strip():
        fail(3, "The item gave no value. Nothing saved.")
    value = value.strip()
    write(args[0], value, args[2])
    same = read(args[0])
    if same is None or digest(same) != digest(value):
        fail(3, "Saved, but reading it back did not match. Run store again.")
    print(f"Checked equal (SHA-256), never shown.")


def cmd_forget(args):
    if len(args) != 1:
        fail(5, "forget <key>")
    if delete(args[0]):
        print(f"{full(args[0])} is removed from this device. The original is still in the password manager.")
    else:
        missing(args[0])


def cmd_resolve(args):
    # An OpenClaw exec secrets provider (protocol 1): a JSON request on stdin, the values on stdout,
    # straight to OpenClaw's process. Not for people or agents: it is the one command that writes values,
    # and only into a pipe the caller opened. A key that is not here answers NOT_FOUND, never a guess.
    import json
    if args:
        fail(5, "resolve takes no arguments; OpenClaw sends the ids on stdin.")
    try:
        req = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        fail(5, "resolve: stdin was not JSON.")
    if req.get("protocolVersion") != 1:
        fail(5, "resolve: only protocolVersion 1 is known.")
    values, errors = {}, {}
    for rid in req.get("ids") or []:
        value = read(rid) if isinstance(rid, str) and rid.startswith(PREFIX) else None
        if value is None:
            errors[rid] = {"code": "NOT_FOUND"}
        else:
            values[rid] = value
    out = {"protocolVersion": 1, "values": values}
    if errors:
        out["errors"] = errors
    sys.stdout.write(json.dumps(out))


def cmd_selftest(args):
    """Saves a made-up key, reads it back, lists it and removes it: proof that this device's store works for keys."""
    import secrets
    name, value = "heim/keys-selftest", "test-" + secrets.token_hex(16) + "-åäö"
    write(name, value, "keys selftest")
    ok_read = digest(read(name) or "") == digest(value)
    ok_list = any(n == name for n, _ in entries())
    ok_gone = delete(name) and read(name) is None
    print(f"store {'ok' if ok_read else 'FAILED'} · list {'ok' if ok_list else 'FAILED'} · remove {'ok' if ok_gone else 'FAILED'}")
    sys.exit(0 if ok_read and ok_list and ok_gone else 3)


COMMANDS = {"selftest": cmd_selftest, "list": cmd_list, "has": cmd_has, "run": cmd_run, "store": cmd_store, "put": cmd_put,
            "forget": cmd_forget, "resolve": cmd_resolve}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(5)
    COMMANDS[sys.argv[1]](sys.argv[2:])
