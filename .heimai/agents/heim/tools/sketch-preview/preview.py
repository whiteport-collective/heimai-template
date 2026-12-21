#!/usr/bin/env python3
"""Draw a page's sketches, or walk a scenario, in the six device views, every language and both themes.

    page     <07-design/pages/…/page.md>          [--out FILE]
    scenario <07-design/scenarios/NN-slug.md>      [--out FILE] [--force]

A page's sketches are the HTML blocks at the end of its file (`::: {#id .block .sketch}`), each
placed by a state's show mark (decision 53, templates/page.md). They are drawn with the sketch kit
(templates/sketch/kit.css), the state's marker set on its object. `page` writes to the system's temp
folder unless --out is given; `scenario` writes the walk beside the scenario, NN-slug.html, and
refuses to overwrite one it did not write. Standard library only. See tool.md.
"""
from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent.parent / "templates" / "sketch" / "kit.css"
MARK = "<!-- Written by tools/sketch-preview (preview.py scenario). Change the scenario and its pages, not this file. -->"

_spec = importlib.util.spec_from_file_location("scenario_index", HERE.parent / "scenario-index" / "index.py")
si = importlib.util.module_from_spec(_spec)
sys.modules["scenario_index"] = si
_spec.loader.exec_module(si)  # type: ignore[union-attr]

VIEWS = [
    {"id": "desktop", "label": "Desktop", "w": 1920, "h": 1080, "frame": "window"},
    {"id": "desktop-turned", "label": "Desktop, turned", "w": 1080, "h": 1920, "frame": "window"},
    {"id": "laptop", "label": "Laptop", "w": 1280, "h": 800, "frame": "window"},
    {"id": "tablet", "label": "Tablet", "w": 768, "h": 1024, "frame": "tablet"},
    {"id": "tablet-turned", "label": "Tablet, turned", "w": 1024, "h": 768, "frame": "tablet"},
    {"id": "phone", "label": "Phone", "w": 390, "h": 844, "frame": "phone"},
]

BLOCK_OPEN = re.compile(r"^:{3,}\s*\{([^}]*)\}\s*$")
FENCE = re.compile(r"^```")


def blocks(text: str) -> dict[str, str]:
    """The `.block` divs' raw HTML, by id."""
    out: dict[str, str] = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = BLOCK_OPEN.match(lines[i])
        attrs = m.group(1) if m else ""
        ident = re.search(r"(?<!=)#([^\s}.]+)", attrs)
        if m and ident and ".block" in attrs:
            i += 1
            body: list[str] = []
            in_html = False
            while i < len(lines) and not (not in_html and re.match(r"^:{3,}\s*$", lines[i])):
                if FENCE.match(lines[i]):
                    in_html = not in_html
                elif in_html:
                    body.append(lines[i])
                i += 1
            out[ident.group(1)] = "\n".join(body)
        i += 1
    return out


def page_data(path: Path, root: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    fm, _, _ = si.front_matter(text)
    rel = path.relative_to(root).with_suffix("").as_posix() if root in path.parents else path.stem
    pg = si.read_page(path, rel)
    langs = fm.get("languages") or []
    if isinstance(langs, str):
        langs = [x.strip() for x in langs.strip("[]").split(",") if x.strip()]
    return {"page": pg, "blocks": blocks(text), "langs": [str(x) for x in langs], "lang": str(fm.get("lang") or "")}


def state_frame(pd: dict, state_id: str) -> dict:
    pg = pd["page"]
    st = pg.states.get(state_id)
    if not st:
        return {"html": "", "missing": f"pages/{pg.path}.md has no state #{state_id}"}
    shown = next((b for b in st.shows if b in pd["blocks"]), None)
    if not shown:
        return {"html": "", "missing": f"#{state_id} in pages/{pg.path}.md has no sketch yet"}
    return {"html": pd["blocks"][shown], "marker": st.marker, "letter": st.letter or "A", "missing": ""}


def render(data: dict) -> str:
    kit = KIT.read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    kit_js = json.dumps(kit, ensure_ascii=False).replace("</", "<\\/")
    return (TEMPLATE.replace("{{TITLE}}", html.escape(data["title"]))
            .replace("{{MARK}}", MARK if data["kind"] == "scenario" else "")
            .replace("{{DATA}}", payload).replace("{{KIT}}", kit_js))


def cmd_page(path: Path, out: Path | None) -> Path:
    root = next((p for p in path.parents if p.name == "pages"), path.parent)
    pd = page_data(path, root)
    pg = pd["page"]
    stops = []
    for st in pg.states.values():
        fr = state_frame(pd, st.id)
        stops.append({"head": st.name, "line": st.when, **fr})
    data = {"kind": "page", "title": pg.title or pg.path, "langs": pd["langs"] or ["en"], "views": VIEWS,
            "intro": None, "stops": stops}
    target = out or Path(tempfile.gettempdir()) / f"sketch-{pg.path.replace('/', '-')}.html"
    target.write_text(render(data), encoding="utf-8")
    return target


def cmd_scenario(path: Path, out: Path | None, force: bool) -> Path:
    sc = si.read_scenario(path)
    pages_root = path.parent.parent / "pages"
    text = path.read_text(encoding="utf-8")
    fm, body, _ = si.front_matter(text)

    def field(name: str) -> str:
        m = re.search(rf"^\*\*{name}:\*\*\s*(.+)$", body, re.MULTILINE)
        return m.group(1).strip() if m else ""

    cache: dict[str, dict] = {}
    langs: list[str] = []
    stops = []
    for s in sc.screens:
        f = pages_root / f"{s.page}.md"
        if s.page not in cache and f.is_file():
            cache[s.page] = page_data(f, pages_root)
            langs += [x for x in cache[s.page]["langs"] if x not in langs]
        pd = cache.get(s.page)
        fr = state_frame(pd, s.state) if pd else {"html": "", "missing": f"pages/{s.page}.md is not designed yet"}
        title = pd["page"].title if pd else s.name
        stops.append({"head": f"{s.n}. {title}", "line": s.does, "tags": s.tags,
                      "page": f"../pages/{s.page}.md", **fr})
    intro = {"persona": sc.persona, "entry": field("Entry"), "goal": field("Goal"), "success": field("Success"),
             "status": sc.status, "steps": [{"n": s.n, "page": st["head"], "line": s.does} for s, st in zip(sc.screens, stops)]}
    data = {"kind": "scenario", "title": sc.title, "langs": langs or [str(fm.get("lang") or "en")], "views": VIEWS,
            "intro": intro, "stops": stops}
    target = out or path.with_suffix(".html")
    if target.exists() and not force and MARK not in target.read_text(encoding="utf-8", errors="replace"):
        raise SystemExit(f"Refused: {target} exists and was not written by this tool (--force to replace it, or --out)")
    target.write_text(render(data), encoding="utf-8")
    return target


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Draw sketches in the six device views (see tool.md).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("page", "scenario"):
        s = sub.add_parser(name)
        s.add_argument("file")
        s.add_argument("--out")
        if name == "scenario":
            s.add_argument("--force", action="store_true")
    a = ap.parse_args()
    path = Path(a.file).resolve()
    if not path.is_file():
        print(f"Error: no file {a.file}", file=sys.stderr)
        return 2
    out = Path(a.out).resolve() if a.out else None
    target = cmd_page(path, out) if a.cmd == "page" else cmd_scenario(path, out, a.force)
    print(f"wrote {target}")
    return 0


TEMPLATE = r"""<!doctype html>
{{MARK}}
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<style>
:root{--bg:#ececea;--card:#fff;--ink:#1d1d1d;--soft:#6c6c6c;--chip:#f4f4f2;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink)}
@media (prefers-color-scheme:dark){:root{--bg:#121212;--card:#1d1d1d;--ink:#ececec;--soft:#9b9b9b;--chip:#262626}}
*{box-sizing:border-box}html,body{margin:0;height:100%;background:var(--bg)}
body{display:flex;flex-direction:column;overflow:hidden}
.top{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:10px 16px;font-size:13px}
.top h1{font-size:15px;margin:0 8px 0 0;font-weight:650}
.seg{display:flex;background:var(--card);border-radius:999px;padding:3px;gap:2px;flex-wrap:wrap}
.seg button{border:0;background:none;color:var(--soft);font:inherit;font-size:12px;padding:4px 10px;border-radius:999px;cursor:pointer}
.seg button.on{background:var(--ink);color:var(--card)}
.stage{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;padding:12px 16px 16px;position:relative}
.dev{position:relative;transform-origin:top left}
.dev .scr{position:absolute;display:flex;flex-direction:column;overflow:hidden;background:#fff}
.dev.window .scr{border-radius:10px;box-shadow:0 0 0 1px rgb(0 0 0/.12)}
.dev.tablet,.dev.phone{background:#1b1b1b}
.dev.tablet{border-radius:34px}.dev.phone{border-radius:46px}
.dev.tablet .scr{border-radius:10px}.dev.phone .scr{border-radius:30px}
.chrome{flex:none;display:flex;align-items:center;gap:7px;padding:0 12px;background:#e9e9e7;color:#777;font-size:13px}
.chrome i{width:11px;height:11px;border-radius:50%;background:#cfcfcc;display:inline-block}
.chrome span{flex:1;max-width:480px;margin-left:10px;background:#fff;border-radius:7px;padding:3px 12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.phone .chrome{order:2;justify-content:center}.phone .chrome i{display:none}.phone .chrome span{margin:0;text-align:center}
.cam{position:absolute;width:8px;height:8px;border-radius:50%;background:#3a3a3a}
iframe{border:0;flex:1;width:100%;background:#fff}
.missing{flex:1;display:flex;align-items:center;justify-content:center;color:#888;font-size:14px;padding:24px;text-align:center}
.bar{position:fixed;left:50%;transform:translateX(-50%);z-index:20;display:flex;align-items:center;gap:12px;
  background:var(--card);color:var(--ink);border-radius:16px;padding:8px 10px;box-shadow:0 6px 24px rgb(0 0 0/.18);
  width:min(760px,calc(100vw - 24px))}
@media (pointer:fine){.bar{top:58px}body.walk .stage{padding-top:84px}}
@media (pointer:coarse){.bar{bottom:12px}body.walk .stage{padding-bottom:90px}}
.bar button{border:0;background:var(--chip);color:var(--ink);width:38px;height:38px;border-radius:12px;font-size:16px;cursor:pointer;flex:none}
.bar button:disabled{opacity:.3;cursor:default}
.bar .txt{flex:1;min-width:0}
.bar .n{font-size:11px;color:var(--soft)}
.bar .line{font-size:14px;line-height:1.35}
.bar a{color:var(--soft);font-size:11px}
.intro{max-width:760px;width:100%;background:var(--card);border-radius:18px;padding:28px 32px;overflow:auto;max-height:100%}
.intro h2{margin:0 0 4px;font-size:26px;letter-spacing:-.01em}
.intro .meta{color:var(--soft);font-size:13px;margin-bottom:18px}
.intro dl{display:grid;grid-template-columns:auto 1fr;gap:8px 16px;margin:0 0 20px;font-size:14px}
.intro dt{color:var(--soft)}.intro dd{margin:0}
.intro ol{margin:0;padding-left:22px;font-size:14px;display:flex;flex-direction:column;gap:6px}
.intro ol a{cursor:pointer;text-decoration:underline;text-underline-offset:3px}
.intro ol span{color:var(--soft)}
</style>
</head>
<body>
<div class="top">
  <h1 id="title"></h1>
  <div class="seg" id="views"></div>
  <div class="seg" id="langs"></div>
  <div class="seg" id="theme"><button data-t="light">Light</button><button data-t="dark">Dark</button></div>
</div>
<div class="stage" id="stage"></div>
<div class="bar" id="bar"></div>
<script>const DATA={{DATA}};const KIT={{KIT}};</script>
<script>
const S={view:'laptop',lang:DATA.langs[0],theme:'light',i:DATA.intro?-1:0};
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
$('title').textContent=DATA.title;document.body.classList.add('walk');
function seg(el,items,key,label){el.innerHTML=items.map(x=>`<button data-k="${esc(x.id??x)}">${esc(label(x))}</button>`).join('');
  el.onclick=e=>{const b=e.target.closest('button');if(!b)return;S[key]=b.dataset.k;draw()}}
seg($('views'),DATA.views,'view',v=>v.label);
seg($('langs'),DATA.langs,'lang',l=>l.toUpperCase());
$('theme').onclick=e=>{const b=e.target.closest('button');if(b){S.theme=b.dataset.t;draw()}};
function mark(){document.querySelectorAll('.seg button').forEach(b=>{
  const k=b.dataset.k??b.dataset.t;b.classList.toggle('on',k===S.view||k===S.lang||k===S.theme)})}
function doc(stop){
  const m=stop.marker?`<script>const e=document.querySelector('[data-object="${stop.marker}"]');if(e)e.setAttribute('data-marker','${stop.letter}');<\/script>`:'';
  return `<!doctype html><html lang="${S.lang}" data-theme="${S.theme}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><style>${KIT}</style></head><body>${stop.html}${m}</body></html>`}
function device(stop){
  const v=DATA.views.find(x=>x.id===S.view);
  const bez=v.frame==='tablet'?16:v.frame==='phone'?12:0, bar=v.frame==='phone'?44:v.frame==='tablet'?30:36;
  const W=v.w+2*bez,H=v.h+2*bez;
  const st=$('stage'),cs=getComputedStyle(st);
  const aw=st.clientWidth-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight);
  const ah=st.clientHeight-parseFloat(cs.paddingTop)-parseFloat(cs.paddingBottom);
  const k=Math.min(1,aw/W,ah/H);
  const chrome=`<div class="chrome"><i></i><i></i><i></i><span>${esc(stop.page||DATA.title)}</span></div>`;
  const body=stop.html?`<iframe sandbox="allow-scripts" title="sketch"></iframe>`:`<div class="missing">${esc(stop.missing||'No sketch')}</div>`;
  const cam=v.frame==='window'?'':(v.w<v.h?`<b class="cam" style="left:${W/2-4}px;top:${bez/2-4}px"></b>`:`<b class="cam" style="top:${H/2-4}px;left:${bez/2-4}px"></b>`);
  st.innerHTML=`<div style="width:${W*k}px;height:${H*k}px"><div class="dev ${v.frame}" style="width:${W}px;height:${H}px;transform:scale(${k})">${cam}<div class="scr" style="left:${bez}px;top:${bez}px;width:${v.w}px;height:${v.h}px">${chrome}${body}</div></div></div>`;
  const f=st.querySelector('iframe');if(f)f.srcdoc=doc(stop);
}
function intro(){
  const it=DATA.intro;
  $('stage').innerHTML=`<div class="intro"><h2>${esc(DATA.title)}</h2><div class="meta">${esc(it.persona)} · ${esc(it.status)}</div>
  <dl><dt>Entry</dt><dd>${esc(it.entry)}</dd><dt>Goal</dt><dd>${esc(it.goal)}</dd><dt>Success</dt><dd>${esc(it.success)}</dd></dl>
  <ol>${it.steps.map((s,i)=>`<li><a data-i="${i}">${esc(s.page.replace(/^\d+\.\s*/,''))}</a> <span>${esc(s.line)}</span></li>`).join('')}</ol></div>`;
  $('stage').querySelectorAll('a[data-i]').forEach(a=>a.onclick=()=>go(+a.dataset.i));
}
function drawBar(){
  const n=DATA.stops.length,first=DATA.intro?-1:0;
  const stop=DATA.stops[S.i];
  const txt=S.i<0?`<div class="n">${DATA.kind==='scenario'?'The scenario':''}</div><div class="line">${esc(DATA.intro.goal||DATA.title)}</div>`
    :`<div class="n">${S.i+1} / ${n} · ${esc(stop.head)}${stop.page?` · <a href="${esc(stop.page)}">page</a>`:''}</div><div class="line">${esc(stop.line)}</div>`;
  $('bar').innerHTML=`<button id="prev" aria-label="Back" ${S.i<=first?'disabled':''}>◀</button><div class="txt">${txt}</div><button id="next" aria-label="Forward" ${S.i>=n-1?'disabled':''}>▶</button>`;
  $('prev').onclick=()=>go(S.i-1);$('next').onclick=()=>go(S.i+1);
}
function go(i){const first=DATA.intro?-1:0;S.i=Math.max(first,Math.min(DATA.stops.length-1,i));
  history.replaceState(null,'',S.i<0?'#':`#s${S.i+1}`);draw()}
function draw(){mark();drawBar();if(S.i<0)intro();else device(DATA.stops[S.i])}
addEventListener('keydown',e=>{if(e.key==='ArrowRight')go(S.i+1);if(e.key==='ArrowLeft')go(S.i-1)});
addEventListener('resize',()=>{if(S.i>=0)device(DATA.stops[S.i])});
const h=location.hash.match(/^#s(\d+)$/);if(h)S.i=Math.min(DATA.stops.length,+h[1])-1;
draw();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    sys.exit(main())
