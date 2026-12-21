import re, sys, pathlib
# Every bullet starts with a capital letter and ends with a full stop (Mårten, 2026-12-05).
BUL = re.compile(r"^(\s*(?:[-*]|\d+\.)\s+)(.*)$")
LEAD = re.compile(r"^((?:<mark>|\*\*|\[|`)*)(\S)")
changed = 0
for path in sys.argv[1:]:
    p = pathlib.Path(path)
    lines = p.read_text(encoding="utf-8").split("\n")
    out = []
    for line in lines:
        m = BUL.match(line)
        if not m or line.lstrip().startswith("|"):
            out.append(line); continue
        pre, body = m.groups()
        new = body
        lm = LEAD.match(new)
        if lm and lm.group(2).islower():
            new = new[:lm.end(1)] + lm.group(2).upper() + new[lm.end():]
        tail = ""
        t = re.search(r"((?:</mark>)?)\s*$", new)
        core = new[:t.start()].rstrip() if t else new.rstrip()
        tail = t.group(1) if t else ""
        if core and core[-1] not in ".:!?" and not core.endswith(".**") and not core.endswith(":**"):
            core += "."
        new = core + tail
        if new != body:
            changed += 1
        out.append(pre + new)
    p.write_text("\n".join(out), encoding="utf-8", newline="\n")
print("changed", changed)
