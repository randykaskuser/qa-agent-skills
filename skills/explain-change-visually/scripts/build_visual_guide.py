#!/usr/bin/env python3
"""Build one self-contained HTML page that explains a change with simulated before/after screens.

    python3 build_visual_guide.py spec.json page.html

Start from spec.example.json (website, mobile app and dashboard in one spec).

TOP LEVEL
  title       two to four words, for the browser tab
  headline    the check as one short question or sentence
  lead        the rule in one or two short sentences
  source      where the facts come from: code version, environment, date
  languages   optional, default ["en"]; the first one is the default. With two or more, the page gets a
              language switch and every text may be {"en": "...", "id": "..."} (a plain string is used for all)
  choices     optional [{"id", "label", "options": [{"id", "label"}]}], one switch per variable (screen, position)
  cases       one per combination of choices: {"when": {choice: option}, "takeaway", "before", "after", "steps"?}
  setup       optional list of lines: what to do before step 1. A line here or in "checklist" may be
              {"text", "when": {choice: [options]}} to show it only there
  steps       [{"title", "do": [lines], "copy"?, "right"?, "wrong"?, "right_note"?, "wrong_note"?, "note"?,
              "plain"?: true when right/wrong are sentences and not code,
              "when"?: {choice: [options]} to show the step only there}]
              "steps" inside a case replaces the top-level steps for that case
  looks_wrong optional [[what it looks like, why it is fine]]
  checklist   optional list of lines, kept ticked in the reader's browser

A SIDE (before / after)
  heading     optional; default "Before the fix" / "After the fix". A state that never shipped needs its own
              heading, such as "Example of a bug"
  version     optional: build, app version or commit, shown next to the heading
  ok          true or false: is this state right?
  frame       "browser" {"type","width","url"}; "phone" or "tablet" {"type","width","title"?,"unit"?: "pt" or "dp",
              "tabs"?: [labels], "tabbar"?: {"height", "mark"}} (a plain bar; when icons
              or labels overlap in it, leave out "tabs" and use a pinned "layers" block); "dashboard" {"type","width","url",
              "menu": [labels],"active": label}; "image" {"type","path","alt"} for a real screenshot.
              width is the real screen width. "width_note"? replaces the word "Screen" above it, for example
              "Example screen" when the real width is unknown
  blocks      what the screen shows, top to bottom (not for "image")
  facts       optional [[name, value]], at most 3, shown large under the screen
  why         one sentence
  data        optional {"title", "lines": [...]}. A line is text, {"hit": text} for what this version uses,
              {"drop": text} for what it ignores by mistake, or {"head": text} to name a second request

BLOCKS: {"type": ..., "mark"?: label}. "mark" draws the outline and its label on the block that changed, in the neutral EXPLAIN colour of annotate-screen (type B), never red or green.
  hero text|height, title text, text text, row title|count|height, button text, toast text,
  box w|h|text: always at true size against the screen width, for anything whose size matters,
  field label|value|error, toggle label|on, select label|value, table columns|rows|mark_cell [row, column],
  list items, columns items [[blocks], [blocks]],
  chart labels|series [{"name", "values"}]|tooltip {"at": index, "lines"}: stacked bars; "mark" goes on the tooltip,
  layers h|items [{"x", "y", "w", "h", "text"?, "size"?, "color"?, "ink"?, "round"?, "stripes"?: true, "mark"?: true}]
              |zoom {"x", "y", "w", "h"}|pin "bottom": for overlap, cut-off and position bugs. Edge to edge, true
              size, later items cover earlier ones. "round" is the corner radius (half the width: a circle).
              "stripes" shows a hidden or lost area. "zoom" adds that region,
              in the same coordinates, enlarged below. "mark": true on an item outlines it; "mark" on the block is
              the label
  html html: your own markup, for anything else. Size it with calc(var(--u)*N) so that text stays readable when the
  screen is scaled down, and put class="mk" on the one part that changed
"""
import base64, html, itertools, json, mimetypes, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "annotate-screen", "scripts"))
import marks  # noqa: E402  type B: marks use the EXPLAIN palette, never red or green

FRAMES = {"browser", "phone", "tablet", "dashboard", "image"}
BLOCKS = {"hero", "title", "text", "row", "box", "button", "field", "toggle", "select", "table", "list", "toast", "columns", "chart", "layers", "html"}


def check(spec, base):
    """Return every reason why the page would mislead or confuse its reader."""
    errs, langs = [], spec.get("languages", ["en"])
    for k in ("title", "headline", "lead", "source", "cases"):
        if not spec.get(k):
            errs.append(f"'{k}' is missing")

    def walk(x, path):
        if isinstance(x, dict):
            if x and set(x) <= set(langs) | {"en"} and all(isinstance(v, str) for v in x.values()) and "when" not in path.split("."):
                lost = [l for l in langs if l not in x]
                if lost:
                    errs.append(f"{path}: no text for {', '.join(lost)}")
                return
            for k, v in x.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{path}[{i}]")
    walk(spec, "")

    def blocks(items, where):
        marks = 0
        for b in items:
            if b.get("type") not in BLOCKS:
                errs.append(f"{where}: unknown block type {b.get('type')!r}; use one of {', '.join(sorted(BLOCKS))}")
            marks += bool(b.get("mark")) or 'class="mk"' in json.dumps(b.get("html", "")).replace('\\"', '"')
            if b.get("type") == "layers":
                marks += any(i.get("mark") for i in b.get("items", []))
                if not b.get("h") or any(k not in i for i in b.get("items", []) for k in "xywh"):
                    errs.append(f"{where}: 'layers' needs 'h', and every item needs x, y, w and h")
            if b.get("type") == "chart" and any(len(s["values"]) != len(b.get("labels", [])) for s in b.get("series", [])):
                errs.append(f"{where}: a chart series has a different number of values than 'labels'")
            if b.get("type") == "table":
                if any(len(r) != len(b.get("columns", [])) for r in b.get("rows", [])):
                    errs.append(f"{where}: a table row has a different number of cells than 'columns'")
                if b.get("mark_cell"):
                    r, c = b["mark_cell"]
                    if not (0 <= r < len(b["rows"]) and 0 <= c < len(b["columns"])):
                        errs.append(f"{where}: mark_cell {b['mark_cell']} is outside the table")
                    marks += 1
            for col in b.get("items", []) if b.get("type") == "columns" else []:
                marks += blocks(col, where)
        return marks

    choices = spec.get("choices", [])
    want = set(itertools.product(*[[o["id"] for o in c["options"]] for c in choices]))
    seen = set()
    for n, c in enumerate(spec.get("cases", [])):
        where = f"cases[{n}]"
        key = tuple(c.get("when", {}).get(ch["id"]) for ch in choices)
        if key not in want:
            errs.append(f"{where}: 'when' {c.get('when')} is not a combination of 'choices'")
        if key in seen:
            errs.append(f"{where}: second case for {c.get('when')}")
        seen.add(key)
        if not c.get("takeaway"):
            errs.append(f"{where}: 'takeaway' is missing: say what is different, or that nothing is")
        widths, marked, hits = [], {}, []
        for s in ("before", "after"):
            d = c.get(s)
            if not d:
                errs.append(f"{where}.{s} is missing"); continue
            if not isinstance(d.get("ok"), bool):
                errs.append(f"{where}.{s}: 'ok' must be true or false")
            if not d.get("why"):
                errs.append(f"{where}.{s}: 'why' is missing")
            if len(d.get("facts", [])) > 3:
                errs.append(f"{where}.{s}: more than 3 facts; keep the ones that decide right or wrong")
            f = d.get("frame", {})
            if f.get("type") not in FRAMES:
                errs.append(f"{where}.{s}: frame type must be one of {', '.join(sorted(FRAMES))}")
            elif f["type"] == "image":
                p = os.path.join(base, f.get("path", ""))
                if not os.path.isfile(p):
                    errs.append(f"{where}.{s}: image {f.get('path')!r} not found")
                marked[s] = 1
            else:
                if not isinstance(f.get("width"), int):
                    errs.append(f"{where}.{s}: frame 'width' must be the real screen width, a whole number")
                widths.append(f.get("width"))
                marked[s] = blocks(d.get("blocks", []), f"{where}.{s}") + bool((f.get("tabbar") or {}).get("mark"))
            if d.get("data"):
                hits.append(sum(isinstance(l, dict) and ("hit" in l or "drop" in l) for l in d["data"].get("lines", [])))
        if len(set(widths)) > 1:
            errs.append(f"{where}: before and after have different widths {widths}; change one thing at a time")
        bad = [s for s in marked if c[s].get("ok") is False and not marked[s]]
        if bad:
            errs.append(f"{where}.{bad[0]}: nothing has a 'mark', so the reader cannot see what is wrong")
        elif not any(marked.values()):
            errs.append(f"{where}: no block has a 'mark', so the reader cannot see what changed")
        b, a = c.get("before") or {}, c.get("after") or {}
        if b.get("ok") != a.get("ok") and (b.get("blocks"), b.get("frame")) == (a.get("blocks"), a.get("frame")):
            errs.append(f"{where}: one side is wrong and one is right, but both pictures are the same")
        if hits and (len(hits) != 2 or 0 in hits):
            errs.append(f"{where}: 'data' needs both sides, each with a 'hit' or 'drop' line")
    for key in want - seen:
        errs.append(f"no case for {dict(zip([c['id'] for c in choices], key))}")
    for k in [spec] + spec.get("cases", []):
        for i, s in enumerate(k.get("steps", [])):
            if not s.get("title") or not s.get("do"):
                errs.append(f"steps[{i}]: needs 'title' and 'do'")
            if s.get("wrong") and not s.get("right"):
                errs.append(f"steps[{i}]: 'wrong' without 'right'")
            for ch, opts in s.get("when", {}).items():
                known = [o["id"] for c in choices if c["id"] == ch for o in c["options"]]
                if not isinstance(opts, list) or not set(opts) <= set(known):
                    errs.append(f"steps[{i}]: 'when' {ch}: {opts} must be a list out of {known}")
    return errs


def embed(spec, base):
    for c in spec["cases"]:
        for s in ("before", "after"):
            f = c[s]["frame"]
            if f["type"] == "image":
                p = os.path.join(base, f.pop("path"))
                mime = mimetypes.guess_type(p)[0] or "image/png"
                f["src"] = f"data:{mime};base64," + base64.b64encode(open(p, "rb").read()).decode()


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>@@TITLE@@</title>
<style>
:root,:root[data-theme]{color-scheme:light;--ink:#14171f;--mut:#535b6b;--soft:#f1f3f7;--line:#cfd5df;--blue:#1d4ed8;--ok:#0a6b3d;--okbg:#ddf5e7;--bad:#b3122b;--badbg:#ffe1e5;--pin:@@PIN@@;--pinbg:@@PINBG@@}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:#fff;color:var(--ink);font:17px/1.55 "IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;overflow-x:clip}
.in{max-width:1080px;margin:auto;padding:clamp(20px,3vw,40px) max(16px,2vw)}
h1{font-size:clamp(32px,4.4vw,46px);line-height:1.08;letter-spacing:-.02em;margin:0 0 12px;text-wrap:balance}
h2{font-size:26px;line-height:1.15;margin:0 0 10px;text-wrap:balance}
p{margin:0 0 12px;max-width:62ch}ol{margin:0 0 16px;padding-left:24px}li{margin:0 0 8px}
code{font:14px ui-monospace,Menlo,Consolas,monospace;background:var(--soft);padding:2px 6px;border-radius:4px;overflow-wrap:anywhere}
a{color:var(--blue)}:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
.btn code{overflow-wrap:anywhere}.btn{font:500 16px inherit;max-width:100%;font-family:inherit;min-height:44px;padding:0 16px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink);cursor:pointer}
.btn:hover{background:var(--soft)}.btn[aria-pressed=true]{background:var(--blue);border-color:var(--blue);color:#fff}
.seg{display:flex;gap:6px;flex-wrap:wrap}.top{display:flex;justify-content:flex-end;margin-bottom:12px}
.ctl{display:flex;flex-wrap:wrap;gap:14px 32px;margin:20px 0}.ctl b{display:block;font-size:15px;margin-bottom:6px}
.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:24px;row-gap:0}
.side{--c:var(--ok);--b:var(--okbg);border:2px solid var(--c);border-radius:12px;overflow:hidden;display:grid;grid-row:span 5;grid-template-rows:subgrid}
.side.bad{--c:var(--bad);--b:var(--badbg)}.steps .side{grid-row:span 3}
.tag{display:flex;align-items:center;gap:8px;font-weight:700;padding:8px 14px;background:var(--b);color:var(--c)}.tag small{margin-left:auto;font-size:15px}.tag svg{flex:none}
.why{padding:12px 14px;margin:0;border-top:1px solid var(--line)}
.facts{display:flex;flex-wrap:wrap;margin:0;border-top:1px solid var(--line)}.facts div{flex:1 1 0;min-width:6em;padding:10px 14px}.facts div+div{border-left:1px solid var(--line)}.facts dt{font-size:14px;color:var(--mut)}.facts dd{margin:0;font-weight:700;font-size:19px}
.data{border-top:1px solid var(--line)}.data b{display:block;padding:10px 14px 0;font-size:15px}
.code{margin:0;padding:12px 14px;font:14px/1.7 ui-monospace,Menlo,Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}.data .code{padding-top:6px;color:var(--mut)}
.hit{display:block;margin:2px -14px;padding:2px 14px;background:var(--b);color:var(--ink)}
.good-t,.bad-t{font-weight:600}
section{padding:36px 0 0;margin-top:36px;border-top:1px solid var(--line)}
.copy{font-size:14px;margin-bottom:18px}.note{font-size:15px;color:var(--mut);margin-top:8px}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:40px}.two>:only-child{grid-column:1/-1}
dl{margin:0}dt{font-weight:600}.fine dd{margin:0 0 14px}.facts dt{font-weight:400}
.chk{display:flex;gap:12px;padding:11px 0;cursor:pointer;border-bottom:1px solid var(--line)}.chk input{flex:none;width:22px;height:22px;margin:2px 0;accent-color:var(--blue)}
/* simulated screens: drawn at the real width, then scaled to the column */
.scr{background:var(--soft);overflow:hidden;position:relative}
.ruler{display:flex;align-items:center;gap:8px;margin:6px auto;font-size:13px;font-weight:700;white-space:nowrap}.ruler::before,.ruler::after{content:"";flex:1;height:9px;border:solid var(--ink);border-width:0 0 0 2px;background:linear-gradient(var(--ink),var(--ink)) center/100% 1px no-repeat}.ruler::after{border-width:0 2px 0 0}
.url{display:flex;gap:6px;align-items:center;padding:8px 12px;font-size:13px;color:var(--mut)}.url i{width:10px;height:10px;border-radius:50%;background:#b4bccb;flex:none}.url span{background:#fff;border-radius:6px;padding:2px 10px;margin-left:6px;flex:1;overflow-wrap:anywhere}
.fit{position:relative;margin:auto;overflow:hidden}.stage{transform-origin:0 0;position:absolute;left:0;top:0;background:#fff;color:#1c2230;--u:1px;font-size:calc(var(--u)*15);line-height:1.4}
.stage.phone{background:#f7f8fa}
.bl{padding:calc(var(--u)*12) calc(var(--u)*16);display:flex;flex-direction:column;gap:calc(var(--u)*12)}
.s-hero{background:linear-gradient(110deg,#5fdc80 64%,#15803d 64%);color:#0c2a17;border-radius:calc(var(--u)*8);display:flex;align-items:center;padding:0 calc(var(--u)*24);font-weight:700;font-size:1.5em}
.s-title{font-weight:700;font-size:1.35em}.s-row b{display:block;margin-bottom:calc(var(--u)*8)}.s-row div{display:flex;gap:calc(var(--u)*12);overflow:hidden}.s-row i{flex:1;border-radius:calc(var(--u)*8)}
.s-btn{align-self:flex-start;background:#1d4ed8;color:#fff;font-weight:600;border-radius:calc(var(--u)*8);padding:calc(var(--u)*9) calc(var(--u)*18)}
.s-field label{display:block;font-weight:600;margin-bottom:calc(var(--u)*4)}.s-field div{border:calc(var(--u)*1.5) solid #b4bccb;border-radius:calc(var(--u)*6);padding:calc(var(--u)*8) calc(var(--u)*12);background:#fff;min-height:2.6em;display:flex;justify-content:space-between}.s-field em{color:#b3122b;font-style:normal;font-size:.9em}
.s-tog{display:flex;align-items:center;gap:calc(var(--u)*10);font-weight:600}.s-tog i{width:calc(var(--u)*44);height:calc(var(--u)*24);border-radius:99px;background:#aab2c0;position:relative;flex:none}.s-tog i::after{content:"";position:absolute;width:calc(var(--u)*18);height:calc(var(--u)*18);top:calc(var(--u)*3);left:calc(var(--u)*3);border-radius:50%;background:#fff}.s-tog.on i{background:#0a6b3d}.s-tog.on i::after{left:auto;right:calc(var(--u)*3)}
.s-table{border-collapse:collapse;width:100%;background:#fff}.s-table th,.s-table td{text-align:left;border-bottom:calc(var(--u)*1) solid #d5dae3;padding:calc(var(--u)*9) calc(var(--u)*10)}.s-table th{background:#eef1f6}
.s-list{display:flex;flex-direction:column;background:#fff;border-radius:calc(var(--u)*8)}.s-list span{padding:calc(var(--u)*11) calc(var(--u)*12);border-bottom:calc(var(--u)*1) solid #d5dae3}
.s-toast{align-self:center;background:#14171f;color:#fff;border-radius:calc(var(--u)*8);padding:calc(var(--u)*10) calc(var(--u)*18);font-weight:600}
.s-cols{display:flex;gap:calc(var(--u)*16)}.s-cols>div{flex:1;display:flex;flex-direction:column;gap:calc(var(--u)*12)}
.s-lay{margin:calc(var(--u)*-12) calc(var(--u)*-16)}.s-lay svg{display:block;width:100%;height:auto}.s-lay.pin{position:absolute;left:0;right:0;bottom:0;margin:0}.zoom{border:calc(var(--u)*3) solid var(--c);border-radius:calc(var(--u)*8);overflow:hidden;background:#fff}.zoom svg{display:block;width:100%;height:auto}
.s-box{align-self:center;display:grid;place-items:center;text-align:center;background:#e3e7ee;font-weight:700;flex:none;max-width:none}
.mk{position:relative;border-radius:calc(var(--u)*4)}.mk::after{content:"";position:absolute;inset:calc(var(--u)*-6);border:calc(var(--u)*3.5) solid var(--pin);border-radius:inherit;pointer-events:none;z-index:2}.s-box.mk{background:var(--b);color:var(--c)}.s-box.mk::after,.tabs.mk::after,.s-table td.mk::after{inset:0;border-radius:0}
.s-table td.mk{background:var(--pinbg);color:var(--pin);font-weight:700}
.mkl{align-self:flex-start;background:var(--pin);color:#fff;font-weight:700;border-radius:calc(var(--u)*4);padding:calc(var(--u)*2) calc(var(--u)*8);margin-top:calc(var(--u)*-2)}
.dash{display:flex;min-height:inherit}.dash nav{width:min(calc(var(--u)*190),27%);overflow-wrap:anywhere;flex:none;background:#1b2130;color:#c6cddb;padding:calc(var(--u)*14) 0}.dash nav span{display:block;padding:calc(var(--u)*9) calc(var(--u)*16)}.dash nav .on{background:#33405c;color:#fff;font-weight:600}.dash>.bl{flex:1}
.bar{display:flex;justify-content:space-between;padding:calc(var(--u)*12) calc(var(--u)*16);background:#fff;font-weight:700;border-bottom:calc(var(--u)*1) solid #d5dae3}.barl{position:absolute;left:calc(var(--u)*8)}.tabs.mk{position:absolute;border-radius:0}.tabs span::before{content:"";display:block;width:calc(var(--u)*18);height:calc(var(--u)*18);margin:0 auto calc(var(--u)*3);border:calc(var(--u)*2) solid;border-radius:calc(var(--u)*5)}
.s-chart .bars{display:flex;align-items:flex-end;gap:4%;height:calc(var(--u)*190);border-bottom:calc(var(--u)*1.5) solid #8a93a5;position:relative}.s-chart .bars>div{flex:1;display:flex;flex-direction:column-reverse;height:100%;position:relative}.s-chart .x{display:flex;gap:4%;margin-top:calc(var(--u)*5)}.s-chart .x span{flex:1;text-align:center;font-size:.85em}.s-chart .key{display:flex;gap:calc(var(--u)*14);margin-bottom:calc(var(--u)*10)}.s-chart .key i,.tip i{display:inline-block;width:.75em;height:.75em;border-radius:2px;margin-right:.4em}.tip{position:absolute;top:calc(var(--u)*8);left:70%;z-index:3;background:#fff;border:calc(var(--u)*1) solid #8a93a5;border-radius:calc(var(--u)*6);padding:calc(var(--u)*8) calc(var(--u)*12);white-space:nowrap;box-shadow:0 2px 8px #0003}.tip.l{left:auto;right:70%}.tip span{display:block}.tip span:first-child{font-weight:700}
.drop{text-decoration:line-through;background:var(--b);color:var(--c);display:block;margin:2px -14px;padding:2px 14px}.head{display:block;margin-top:8px;color:var(--ink);font-weight:600}.code.plain{font:inherit;padding:12px 14px}.tag em{font-style:normal;font-weight:500;font-size:14px}
.tabs{position:absolute;left:0;right:0;bottom:0;display:flex;background:#fff;border-top:calc(var(--u)*1) solid #d5dae3}.tabs span{flex:1;text-align:center;padding:calc(var(--u)*12) 2px;font-size:.85em}.tabs span:first-child{font-weight:700}
.phonebox{border:7px solid #3a3f4a;border-radius:26px;overflow:hidden;margin:4px auto 14px;background:#f7f8fa}
.scr img{display:block;width:100%;height:auto}
@media(max-width:640px){.pair,.two{grid-template-columns:minmax(0,1fr)}.pair{row-gap:0}.side+.side{margin-top:20px}}
</style></head><body><div class="in" id="app"></div>
<script>
{
const S=@@SPEC@@,KEY='guide:'+@@KEY@@,L=S.languages||['en'],app=document.getElementById('app');
const NAMES={en:'English',id:'Indonesia',de:'Deutsch',fr:'Français',es:'Español',it:'Italiano',pt:'Português',nl:'Nederlands',ms:'Melayu'};
const UI={en:{right:'Right',wrong:'Wrong',before:'Before the fix',after:'After the fix',copy:'Copy',copied:'Copied',start:'Before you start',fine:'Looks wrong, but is fine',check:'Checklist',sim:'The screens are simulated, not recorded.',src:'Source: ',screen:'Screen'},
id:{right:'Benar',wrong:'Salah',before:'Sebelum fix',after:'Sesudah fix',copy:'Salin',copied:'Tersalin',start:'Sebelum mulai',fine:'Terlihat salah, tapi benar',check:'Daftar cek',sim:'Layarnya simulasi, bukan rekaman.',src:'Sumber: ',screen:'Layar'}};
let sv={};try{sv=JSON.parse(localStorage.getItem(KEY)||'{}')||{}}catch{}
sv.c=sv.c||{};let lang=L.includes(sv.l)?sv.l:L[0];const st={};
for(const c of S.choices||[])st[c.id]=(S.cases[0].when||{})[c.id]??c.options[0].id;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const raw=x=>x==null?'':typeof x==='object'?(x[lang]??x[L[0]]??''):x;
const t=x=>esc(raw(x));
// light markup in prose: **bold**, `code`, [text](https://...)
const md=x=>t(x).replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>').replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g,'<a href="$2">$1</a>');
const u=k=>S.ui?.[k]?raw(S.ui[k]):(UI[lang]||UI.en)[k];
const px=n=>`calc(var(--u)*${+n||0})`;
const ic=ok=>`<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="${ok?'m7.5 12.5 3 3 6-7':'m8.5 8.5 7 7m0-7-7 7'}"/></svg>`;
const COL=['#15803d','#1d4ed8','#0e7490','#7c3aed','#b45309'];
const B={
 hero:b=>`<div class="s-hero" style="height:${px(b.height||160)}">${t(b.text)}</div>`,
 title:b=>`<div class="s-title">${t(b.text)}</div>`,
 text:b=>`<div>${t(b.text)}</div>`,
 row:b=>`<div class="s-row"><b>${t(b.title)}</b><div>${Array.from({length:b.count||4},(_,i)=>`<i style="height:${px(b.height||90)};background:${COL[i%5]}"></i>`).join('')}</div></div>`,
 box:b=>`<div class="s-box" style="width:${+b.w||0}px;height:${+b.h||0}px">${t(b.text)}</div>`,
 button:b=>`<div class="s-btn">${t(b.text)}</div>`,
 field:b=>`<div class="s-field"><label>${t(b.label)}</label><div>${t(b.value)}</div>${b.error?`<em>${t(b.error)}</em>`:''}</div>`,
 select:b=>`<div class="s-field"><label>${t(b.label)}</label><div><span>${t(b.value)}</span><span>▾</span></div></div>`,
 toggle:b=>`<div class="s-tog${b.on?' on':''}"><i></i>${t(b.label)}</div>`,
 table:b=>`<table class="s-table"><tr>${b.columns.map(c=>`<th>${t(c)}</th>`).join('')}</tr>${b.rows.map((r,i)=>`<tr>${r.map((c,j)=>`<td${b.mark_cell&&b.mark_cell[0]===i&&b.mark_cell[1]===j?' class="mk"':''}>${t(c)}</td>`).join('')}</tr>`).join('')}</table>`,
 list:b=>`<div class="s-list">${b.items.map(i=>`<span>${t(i)}</span>`).join('')}</div>`,
 toast:b=>`<div class="s-toast">${t(b.text)}</div>`,
 chart:b=>{const sum=b.labels.map((_,i)=>b.series.reduce((a,s)=>a+s.values[i],0)),max=Math.max(1,...sum),T=b.tooltip;
  return `<div class="s-chart"><div class="key">${b.series.map((s,i)=>`<span><i style="background:${COL[i%5]}"></i>${t(s.name)}</span>`).join('')}</div><div class="bars">${b.labels.map((_,i)=>`<div>${b.series.map((s,j)=>`<i style="height:${s.values[i]/max*92}%;background:${COL[j%5]}"></i>`).join('')}${T&&T.at===i?`<div class="tip${i>=b.labels.length/2?' l':''}${b.mark?' mk':''}" style="position:absolute">${T.lines.map(l=>`<span>${t(l)}</span>`).join('')}</div>`:''}</div>`).join('')}</div><div class="x">${b.labels.map(l=>`<span>${t(l)}</span>`).join('')}</div></div>`},
 layers:b=>{const W=layW,id='h'+(++uid);
  const g=b.items.map(i=>{const c=`x="${+i.x}" y="${+i.y}" width="${+i.w}" height="${+i.h}" rx="${+i.round||0}"`,s=+i.size||14;
   return `<rect ${c} fill="${i.stripes?`url(#${id})`:esc(i.color||'#d5dae3')}"/>${i.text?`<text x="${i.x+i.w/2}" y="${i.y+i.h/2+s*.35}" font-size="${s}" font-weight="600" text-anchor="middle" fill="${esc(i.ink||'#14171f')}">${t(i.text)}</text>`:''}${i.mark?`<rect ${c} fill="none" stroke="var(--c)" stroke-width="3"/>`:''}`}).join('');
  const svg=(x,y,w,h)=>`<svg viewBox="${x} ${y} ${w} ${h}" aria-hidden="true"><defs><pattern id="${id}" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#fff" fill-opacity=".75"/><rect width="4" height="8" fill="var(--c)"/></pattern></defs>${g}</svg>`,z=b.zoom;
  return `<div class="s-lay${b.pin?' pin':''}">${svg(0,0,W,b.h)}</div>${b.mark||z?`<div style="${b.pin?'':'margin-top:calc(var(--u)*14)'}">${b.mark?`<div class="mkl" style="display:inline-block;margin-bottom:calc(var(--u)*8)">${t(b.mark)}</div>`:''}${z?`<div class="zoom">${svg(z.x,z.y,z.w,z.h)}</div>`:''}</div>`:''}`},
 columns:b=>`<div class="s-cols">${b.items.map(c=>`<div>${blocks(c)}</div>`).join('')}</div>`,
 html:b=>`<div>${raw(b.html)}</div>`};
let uid=0,layW=0;
function blocks(l){return (l||[]).map(b=>{const h=B[b.type](b);if(b.type==='layers')return h;return b.mark&&!(b.type==='chart'&&b.tooltip)?h.replace(/class="([^"]*)"|^<div>/,(m,c)=>c!=null?`class="${c} mk"`:'<div class="mk">')+`<div class="mkl"${b.type==='box'?' style="align-self:center"':''}>${t(b.mark)}</div>`:h+(b.mark?`<div class="mkl">${t(b.mark)}</div>`:'')}).join('')}
function frame(d){const f=d.frame;layW=f.width;
 if(f.type==='image')return `<div class="scr"><img src="${f.src}" alt="${t(f.alt)}"></div>`;
 const unit=f.unit||'px',tab=f.type==='tablet',phone=tab||f.type==='phone',K=f.tabbar||{};
 const url=phone?'':`<div class="url"><i></i><i></i><i></i><span>${t(f.url)}</span></div>`;
 const body=phone?`${f.title?`<div class="bar"><span>${t(f.title)}</span></div>`:''}<div class="bl">${blocks(d.blocks)}</div>${f.tabs?`${K.mark?`<div class="mkl barl" style="bottom:calc(${K.height||60}px + var(--u)*8)">${t(K.mark)}</div>`:''}<div class="tabs${K.mark?' mk':''}" style="${K.height?`height:${+K.height}px;overflow:hidden;--u:1px;font-size:13px`:''}">${f.tabs.map(x=>`<span>${t(x)}</span>`).join('')}</div>`:''}`
  :f.type==='dashboard'?`<div class="dash"><nav>${(f.menu||[]).map(m=>`<span class="${raw(m)===raw(f.active)?'on':''}">${t(m)}</span>`).join('')}</nav><div class="bl">${blocks(d.blocks)}</div></div>`
  :`<div class="bl">${blocks(d.blocks)}</div>`;
 const stage=`<div class="fit"><div class="stage ${phone?'phone':f.type}" data-w="${f.width}" style="width:${f.width}px">${body}</div></div>`;
 return `<div class="scr" data-phone="${tab?2:phone?1:''}">${url}<div class="ruler">${f.width_note?t(f.width_note):esc(u('screen'))} ${f.width} ${unit}</div>${phone?`<div class="phonebox">${stage}</div>`:stage}</div>`}
function tag(ok,h,v){return `<div class="tag">${ic(ok)}<span>${h?t(h):esc(u(ok?'right':'wrong'))}${v?` <em>${t(v)}</em>`:''}</span>${h?`<small>${esc(u(ok?'right':'wrong'))}</small>`:''}</div>`}
function side(d,def){const ok=d.ok;
 return `<div class="side${ok?'':' bad'}">${tag(ok,d.heading||def,d.version)}${frame(d)}<div>${d.facts?.length?`<dl class="facts">${d.facts.map(([a,b])=>`<div><dt>${t(a)}</dt><dd>${t(b)}</dd></div>`).join('')}</dl>`:''}</div><p class="why">${md(d.why)}</p><div>${d.data?`<div class="data"><b>${t(d.data.title)}</b><pre class="code">${d.data.lines.map((l,i,a)=>l.hit!=null?`<span class="hit">${t(l.hit)}</span>`:l.drop!=null?`<span class="drop">${t(l.drop)}</span>`:l.head!=null?`<span class="head">${t(l.head)}</span>`:t(l)+(i<a.length-1&&['hit','drop','head'].every(k=>a[i+1][k]==null)?'\n':'')).join('')}</pre></div>`:''}</div></div>`}
const here=w=>Object.entries(w||{}).every(([k,v])=>v.includes(st[k]));
const has=l=>(l||[]).map((x,i)=>[x?.text??x,i,x?.when]).filter(x=>here(x[2]));
function step(s,i){const one=(ok,code,note)=>`<div class="side${ok?'':' bad'}">${tag(ok)}<pre class="code${s.plain?' plain':''}">${t(code)}</pre>${note?`<p class="why">${md(note)}</p>`:'<span></span>'}</div>`;
 return `<section><h2>${i+1}. ${t(s.title)}</h2><ol>${s.do.map(x=>`<li>${md(x)}</li>`).join('')}</ol>${s.copy?`<button class="btn copy" data-c="${t(s.copy)}">${esc(u('copy'))} <code>${t(s.copy)}</code></button>`:''}${s.right?`<div class="pair steps">${s.wrong?one(false,s.wrong,s.wrong_note):''}${one(true,s.right,s.right_note)}</div>`:''}${s.note?`<p class="note">${md(s.note)}</p>`:''}</section>`}
function fit(){for(const sc of document.querySelectorAll('.scr')){const g=sc.querySelector('.stage');if(!g)continue;const W=+g.dataset.w,ph=sc.dataset.phone,room=sc.clientWidth,w=ph?Math.min(ph==='2'?400:270,room-40):room,k=w/W;
 // keep drawn text readable: never smaller than 12px on screen
 g.style.setProperty('--u',Math.max(1,(ph?12:11.5)/(15*k))+'px');
 g.style.minHeight='';const box=g.parentElement,h=Math.max(g.firstElementChild?[...g.children].reduce((a,e)=>a+(e.classList.contains('barl')?0:e.offsetHeight+(e.querySelector('.s-lay.pin')?.offsetHeight||0)),0):0,ph==='2'?W*1.25:ph?W*1.5:W*.42);
 g.style.minHeight=h+'px';g.style.transform=`scale(${k})`;box.style.width=w+'px';box.style.height=h*k+'px';if(ph){sc.querySelector('.phonebox').style.width=w+14+'px';sc.querySelector('.ruler').style.width=w+'px'}else sc.querySelector('.ruler').style.width='100%'}}
function draw(focus){
 const c=S.cases.find(c=>(S.choices||[]).every(x=>c.when[x.id]===st[x.id])),steps=(c.steps||S.steps||[]).filter(s=>here(s.when));
 document.documentElement.lang=lang;
 app.innerHTML=`${L.length>1?`<div class="top"><div class="seg" role="group" aria-label="Language">${L.map(l=>`<button class="btn" data-l="${l}" lang="${l}" aria-pressed="${l===lang}">${NAMES[l]||l}</button>`).join('')}</div></div>`:''}
<h1>${t(S.headline)}</h1><p>${md(S.lead)}</p>
${S.choices?.length?`<div class="ctl">${S.choices.map(x=>`<div><b>${t(x.label)}</b><div class="seg" role="group" aria-label="${t(x.label)}">${x.options.map(o=>`<button class="btn" data-k="${esc(x.id)}" data-v="${esc(o.id)}" aria-pressed="${st[x.id]===o.id}">${t(o.label)}</button>`).join('')}</div></div>`).join('')}</div>`:''}
<p style="font-weight:600" role="status">${md(c.takeaway)}</p>
<div class="pair">${side(c.before,u('before'))}${side(c.after,u('after'))}</div>
<p class="note">${[c.before,c.after].every(d=>d.frame.type==='image')?'':esc(u('sim'))+' '}${esc(u('src'))}${md(S.source)}</p>
${has(S.setup).length?`<section><h2>${esc(u('start'))}</h2><ol>${has(S.setup).map(([x])=>`<li>${md(x)}</li>`).join('')}</ol></section>`:''}
${steps.map(step).join('')}
${S.checklist||S.looks_wrong?`<section class="two">${S.checklist?`<div><h2>${esc(u('check'))}</h2>${has(S.checklist).map(([x,i])=>`<label class="chk"><input type="checkbox" data-i="${i}"${sv.c[i]?' checked':''}><span>${md(x)}</span></label>`).join('')}</div>`:''}${S.looks_wrong?`<div class="fine"><h2>${esc(u('fine'))}</h2><dl>${S.looks_wrong.map(([a,b])=>`<dt>${md(a)}</dt><dd>${md(b)}</dd>`).join('')}</dl></div>`:''}</section>`:''}`;
 fit();if(focus)app.querySelector(focus)?.focus({preventScroll:true})}
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(sv))}catch{}};
app.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
 if(b.dataset.l){lang=sv.l=b.dataset.l;save();draw(`[data-l="${lang}"]`)}
 else if(b.dataset.k){st[b.dataset.k]=b.dataset.v;draw(`[data-k="${b.dataset.k}"][data-v="${b.dataset.v}"]`)}
 else if(b.dataset.c){const h=b.innerHTML;try{await navigator.clipboard.writeText(b.dataset.c);b.textContent=u('copied')}catch{b.textContent=b.dataset.c}setTimeout(()=>b.innerHTML=h,1400)}});
app.addEventListener('change',e=>{if(e.target.dataset.i){sv.c[e.target.dataset.i]=e.target.checked;save()}});
draw();addEventListener('resize',fit);
}
</script></body></html>
"""


def main():
    if len(sys.argv) != 3 or sys.argv[1] in ("-h", "--help"):
        print(__doc__); sys.exit(0 if "-h" in sys.argv or "--help" in sys.argv else 2)
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    errs = check(spec, base)
    if errs:
        print("Nothing written. Fix the spec:"); print("\n".join("- " + e for e in errs)); sys.exit(1)
    embed(spec, base)
    title = spec["title"] if isinstance(spec["title"], str) else spec["title"][spec.get("languages", ["en"])[0]]
    js = lambda x: json.dumps(x, ensure_ascii=False).replace("<", "\\u003c")
    out = PAGE.replace("@@PIN@@", marks.hexc(marks.EXPLAIN["pin"])).replace("@@PINBG@@", "#e8effd").replace("@@TITLE@@", html.escape(title)).replace("@@KEY@@", js(title)).replace("@@SPEC@@", js(spec))
    open(sys.argv[2], "w", encoding="utf-8").write(out)
    print(f"Wrote {sys.argv[2]}: {len(spec['cases'])} cases, {len(out) // 1024} KB")


if __name__ == "__main__":
    main()
