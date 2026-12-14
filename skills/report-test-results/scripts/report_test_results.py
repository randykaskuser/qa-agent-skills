#!/usr/bin/env python3
"""Build a QA results page: one light-theme HTML file, images embedded.

  python3 report_test_results.py spec.json out.html [--png] [--pdf] [--alt other-language-spec.json]

--pdf also writes out.pdf (A4) next to out.html, for attaching to a tracker comment when the page
cannot be published. Needs Chrome or Chromium.
--png also writes <id>-before-after.png (and .html) per retest ticket next to out.html, for
pasting into a tracker comment. Needs Pillow and Chrome or Chromium (set CHROME to its path if not found).

--alt adds a second language: the same report in another language, shown behind a language switch.
The first spec is the default; each spec's `language` ("English", "Bahasa Indonesia") labels its button.

Image paths are relative to spec.json. A working spec: spec.example.json next to this script.

Spec (* = required):
  title*, lead* (verdict first), eyebrow
  run           ticket | comparison | permission | exploration: sets the legend wording
                (ticket: passed / failed / blocked or not run). Default: comparison.
                A ticket run must have the ticket-test format or nothing is written:
                tickets, kind_label (the ticket id) on every change row and check,
                and retest for the checks that passed (or no_retest: "<why>"). Its headings default to
                "All checks" and "Before and after"; name the column "Seen on <env>".
  columns*      what is compared: platforms, environments, users, layers, or ["Result"]
                ("platforms" also works)
  rows*         [{item*, cells*: [[cls, text], ...] one per column, expected, source, ticket, kind, links}]
                  kind: change (what the ticket changes) | regression (what must keep working); a ticket run needs it on every row;
                  kind_label renames the tag (a ticket id, a translation)
                  links: [[label, url], ...] where the reader checks it by hand, e.g. [["Dashboard", url], ["Web", url]];
                  a ticket run needs at least one on every row
                  expected: what should happen; any row with it adds an Expected column before the cells
                  ok matches / passed      d differs from the source    x failed
                  o  odd one out, no source  b blocked, partial, not run  n observed without a source, or not applicable
                  a row with a d or x cell needs source (the mock, criterion or code it breaks)
  stats         [{label, value, note}] or [{label, count: cls, note}]; count is the number of rows
                whose worst cell is cls (x, d, b, o, ok, n), so totals cannot disagree with the table. "3 / 4" or "3 of 4" draws a bar.
  rule          {title, items[]}: what was judged against
  tickets       [{id, title, note, url}]; url only when you know it
  figures       [{title*, why*, date* (with build or environment), image or evidence* (literal text),
                  evidence may be text or a list of lines; subtitle, tested[] (records used), severity, steps[], expected, actual, tickets,
                  kind, links}]
                a failed or differing row needs at least one figure in the page
  table         {heading, columns[], rows[[...]], links[[[label, url], ...] per row]}: everything that was tested
  language      label of this spec's language for the --alt switch, e.g. "English"
  no_setup      on a ticket run without a setup guide: why there is none, e.g. "read-only: existing records only"
  no_retest     on a ticket run without retest: why, e.g. "API only: no check has a screen" or "no change check passed"
  open          [text]: every action or decision, each with who: dev questions, proposed standards, blocked items, test data left behind
  sections      [{heading*, text, items[], table: {columns[], rows[[...]]}, parts, collapsed}]: anything else the reader needs, before open;
                parts: [{heading, text, table, steps[], note}] sub-blocks with their own h3 (a how-to, a setup guide);
                collapsed: true shows the section closed behind its heading, for reference the reader opens on demand
                use these instead of editing the built HTML
  headings      {tickets, rows, retest, figures, open, expected}: rename a section or the Expected column
  Once tickets are listed, every row with a d or x cell names its ticket ("DAS-530 #2").
  legend        {cls: wording}: reword a class, e.g. {"ok": "confirmed", "b": "question", "x": "anomaly"}

Fix retest (before/after) — add retest; title, lead, columns and rows may then be left out:
  retest        [{id*, title* (one line), sub* (environment, date, viewer/event timezones when they matter),
                  comment (the one-line tracker comment that goes with the PNG),
                  pill (header pill text; default "QA passed", or "<n> checks passed" on a ticket run, which shows only the passed checks),
                  checks*: [{check*, before*, after*, before_image, after_image, kind, links}]}]
                before_image: crop of the original bug-report proof (red border); after_image: crop of the retest (green border)
                for passed retests only; a fix that still fails gets a repro card (see verify-bug-fix)

Text is escaped; <strong>, <em>, <code>, <br> and <a href="http..."> are kept.
"""
import base64, html, json, mimetypes, os, re, shutil, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "annotate-screen", "scripts"))
import marks  # noqa: E402  types C and D: the VERDICT palette

CSS = '''
:root{--bg:#f3f4f8;--surface:#ffffff;--surface2:#f8f9fc;--fg:#12161d;--muted:#566070;--line:#dfe3ea;--accent:#2155d6;--accent-bg:#e8eefc;
--ok:@@OK@@;--ok-bg:#e3f5ea;--bad:@@BAD@@;--bad-bg:#fdeceb;--warn:#8a5a00;--warn-bg:#fff3d3;--shadow:0 1px 2px rgba(16,24,40,.06),0 4px 14px rgba(16,24,40,.05);
color-scheme:light;--display:"Space Grotesk",system-ui,sans-serif;--body:"Inter",system-ui,sans-serif}
html{scroll-behavior:smooth;scroll-padding-top:72px}
body{background:var(--bg);color:var(--fg);font-family:var(--body);font-size:15px;line-height:1.6}
h1,h2,h3{font-family:var(--display);margin:0;text-wrap:balance;letter-spacing:-.01em}
h1{font-size:34px;line-height:1.15;font-weight:600}
h2{font-size:22px;font-weight:600}
h3{font-size:16px;font-weight:600}
p{margin:0}a{color:var(--accent)}
.muted{color:var(--muted)}
.nav{position:sticky;top:env(safe-area-inset-top,0px);z-index:20;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
body::before{content:"";position:fixed;inset:0 0 auto;height:env(safe-area-inset-top,0px);z-index:30;background:var(--bg)}
.nav-in{max-width:1080px;margin:0 auto;display:flex;gap:4px;overflow-x:auto;padding:8px max(16px,env(safe-area-inset-right,0px)) 8px max(16px,env(safe-area-inset-left,0px));scrollbar-width:none}
.nav a{white-space:nowrap;text-decoration:none;color:var(--muted);font-weight:500;font-size:14px;padding:6px 12px;border-radius:999px}
.nav a:hover{background:var(--accent-bg);color:var(--accent)}
.wrap{max-width:1080px;margin:0 auto;padding-block:28px 72px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:grid;gap:44px}
section{display:grid;gap:16px;min-width:0}
.eyebrow{font-size:12px;letter-spacing:.09em;text-transform:uppercase;color:var(--accent);font-weight:600;margin-bottom:8px}
.hero{display:grid;gap:18px}
.hero p.lead{max-width:62ch;color:var(--muted);font-size:16px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.stat{padding:16px;display:grid;gap:8px;align-content:start}
.stat b{font-family:var(--display);font-size:26px;font-weight:600}
.bar{height:8px;border-radius:99px;background:var(--line);overflow:hidden}.bar i{display:block;height:100%;background:var(--ok);border-radius:99px}.bar i.part{background:var(--warn)}
.rule{padding:16px 18px;display:grid;gap:6px;border-left:4px solid var(--accent)}
.rule ul{margin:0;padding-left:18px;display:grid;gap:4px}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.tkt{padding:16px;display:grid;gap:6px;text-decoration:none;color:inherit}
.tkt:hover{border-color:var(--accent)}
.tkt .id{font-family:var(--display);font-weight:600;color:var(--accent)}
.tkt .cnt{font-size:13px;color:var(--muted)}
.tbl{border:1px solid var(--line);border-radius:14px;background:var(--surface);box-shadow:var(--shadow)}
table{width:100%;border-collapse:separate;border-spacing:0;font-size:14px;min-width:760px}
th,td{text-align:left;padding:11px 14px;border-bottom:1px solid var(--line);vertical-align:top}
thead th{position:sticky;top:calc(env(safe-area-inset-top,0px) + 53px);z-index:5;background:var(--surface2);font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:600;white-space:nowrap}
tbody th{font-weight:600;background:var(--surface);min-width:150px}
tbody tr:last-child>*{border-bottom:0}
tbody tr:hover>*{background:var(--surface2)}
td.ok{background:var(--ok-bg)}td.d,td.x{background:var(--bad-bg)}td.o,td.b{background:var(--warn-bg)}td.n{background:transparent}
td.ok::before,td.d::before,td.x::before,td.o::before,td.b::before{display:inline-block;margin-right:6px;font-weight:700}
td.ok::before{content:"✓";color:var(--ok)}td.d::before{content:"≠";color:var(--bad)}td.x::before{content:"✗";color:var(--bad)}td.o::before{content:"~";color:var(--warn)}td.b::before{content:"!";color:var(--warn)}
.src{display:block;font-weight:400;font-size:12.5px;color:var(--muted)}
td.ex{color:var(--fg);background:var(--surface)}
td.tk{color:var(--muted);font-size:13px;white-space:nowrap}
td.num{color:var(--muted);font-variant-numeric:tabular-nums}
.legend{display:flex;flex-wrap:wrap;gap:8px 16px;font-size:14px;color:var(--muted)}
.sw{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.pill{display:inline-block;font-size:12px;font-weight:600;padding:2px 10px;border-radius:999px}
.pill.ok{background:var(--ok-bg);color:var(--ok)}
.chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:8px}
.chip{font-size:12.5px;font-weight:500;background:var(--accent-bg);color:var(--accent);padding:3px 10px;border-radius:999px}
.lbl{font-size:12px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);font-weight:600;margin-right:2px}
.figs{display:grid;gap:18px}
.fig{margin:0;padding:18px;display:grid;gap:14px}
.fig figcaption{display:flex;gap:14px;align-items:flex-start}
.fig .num{flex:none;width:30px;height:30px;border-radius:50%;background:var(--accent);color:#fff;display:grid;place-items:center;font-weight:600;font-size:14px}
.fig .why{margin-top:10px;max-width:75ch}
.fig dl{margin:10px 0 0;display:grid;grid-template-columns:max-content 1fr;gap:4px 12px;max-width:80ch}.fig dt{color:var(--muted);font-size:13px}.fig dd{margin:0;overflow-wrap:anywhere}.fig dd ol{margin:0;padding-left:18px}.fig pre{margin:0;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--surface2);font-size:13px;white-space:pre-wrap;overflow-wrap:anywhere}
.fig .tk{margin-top:4px;font-size:13px;color:var(--muted)}
.zoom{all:unset;display:block;cursor:zoom-in;border-radius:10px;overflow-x:auto}
.zoom:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
.zoom img{display:block;width:100%;min-width:620px;border:1px solid var(--line);border-radius:10px}
.lb{position:fixed;inset:0;z-index:100;background:rgba(10,12,16,.86);display:none;overflow:auto;padding:24px;cursor:zoom-out}
.lb.on{display:block}.lb img{display:block;margin:auto;max-width:none;width:min(1500px,200vw);border-radius:8px}
.filter{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.filter input{font:inherit;padding:9px 12px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--fg);min-width:min(260px,100%)}
.notes{padding:18px 20px;display:grid;gap:10px}
.notes ul{margin:0;padding-left:20px;display:grid;gap:6px}
.blk{background:var(--warn-bg);color:var(--warn);border-radius:10px;padding:10px 14px;font-weight:500}
@media (max-width:900px){.tbl{overflow-x:auto;-webkit-overflow-scrolling:touch}thead th{position:static}}
@media (max-width:640px){h1{font-size:27px}.fig{padding:14px}}
'''
CSS = CSS.replace("@@OK@@", marks.hexc(marks.VERDICT["ok"])).replace("@@BAD@@", marks.hexc(marks.VERDICT["bug"]))

CLS = {"ok": "matches", "d": "differs from the source", "x": "failed", "o": "differs from the others, no source",
       "b": "blocked, partial or not run", "n": "observed without a source, or not applicable"}
RUN_LEGEND = {
    "ticket": {"ok": "passed", "x": "failed", "d": "differs from the source", "b": "blocked or not run", "n": "not applicable"},
    "permission": {"ok": "passed", "x": "failed", "d": "differs from the matrix", "b": "blocked or not run", "n": "layer not touched"},
    "exploration": {"ok": "confirmed", "x": "anomaly", "b": "question or not checked", "n": "observed"},
}
WORST = ("x", "d", "b", "o", "ok", "n")  # a row counts as its worst cell
SW = {"ok": ("ok-bg", "ok"), "d": ("bad-bg", "bad"), "x": ("bad-bg", "bad"), "o": ("warn-bg", "warn"), "b": ("warn-bg", "warn"), "n": ("surface", "line")}


def b64(path):
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    with open(path, "rb") as fh:
        return f"data:{mime};base64," + base64.b64encode(fh.read()).decode()


def rich(text):
    if isinstance(text, (list, tuple)):
        text = " · ".join(map(str, text))
    t = html.escape(str(text))
    t = re.sub(r"&lt;(/?(?:strong|em|code))&gt;", r"<\1>", t).replace("&lt;br&gt;", "<br>")
    return re.sub(r"&lt;a href=&quot;(https?://[^&\s]*(?:&amp;[^&\s]*)*)&quot;&gt;(.*?)&lt;/a&gt;", r'<a href="\1" target="_blank" rel="noopener">\2</a>', t)


def plain(text):
    """Text for alt and aria-label: tags and links dropped, entities kept as characters."""
    if isinstance(text, (list, tuple)):
        text = " · ".join(map(str, text))
    t = re.sub(r"<br\s*/?>", " ", str(text))
    return html.escape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", t)).strip(), quote=True)


def check(spec, base):
    errs = check_retest(spec, base)
    if spec.get("retest") and not spec.get("rows") and spec.get("run") != "ticket":
        return errs
    errs += [f"missing: {k}" for k in ("title", "lead", "columns", "rows") if not spec.get(k)]
    cols = spec.get("columns") or []
    red = False
    for i, r in enumerate(spec.get("rows") or [], 1):
        name = f"row {i} ({r.get('item', 'no item')})"
        cells = r.get("cells") or []
        if not r.get("item"):
            errs.append(f"{name}: item is missing")
        if len(cells) != len(cols):
            errs.append(f"{name}: {len(cells)} cells for {len(cols)} columns")
        bad = [c[0] for c in cells if c[0] not in CLS]
        if bad:
            errs.append(f"{name}: unknown cls {bad}, use {'/'.join(CLS)}")
        if any(c[0] in ("d", "x") for c in cells):
            red = True
            if not r.get("source"):
                errs.append(f"{name}: a d or x cell needs source; without one use o or n")
    figs = spec.get("figures") or []
    if red and not figs:
        errs.append("a row failed or differs but there is no figure to prove it")
    for i, f in enumerate(figs, 1):
        name = f"figure {i} ({f.get('title', 'no title')})"
        errs += [f"{name}: {k} is missing" for k in ("title", "why", "date") if not f.get(k)]
        if not f.get("image") and not f.get("evidence"):
            errs.append(f"{name}: needs image or evidence")
        if f.get("image") and not os.path.exists(os.path.join(base, f["image"])):
            errs.append(f"{name}: image not found: {f['image']}")
    for i, t in enumerate(spec.get("tickets") or [], 1):
        errs += [f"ticket {i}: {k} is missing" for k in ("id", "title") if not t.get(k)]
    if spec.get("rule"):
        errs += [f"rule: {k} is missing" for k in ("title", "items") if not spec["rule"].get(k)]
    if spec.get("table"):
        errs += [f"table: {k} is missing" for k in ("heading", "columns", "rows") if not spec["table"].get(k)]
    for i, sec in enumerate(spec.get("sections") or [], 1):
        if not sec.get("heading"):
            errs.append(f"section {i}: heading is missing")
        if not (sec.get("text") or sec.get("items") or sec.get("table") or sec.get("parts")):
            errs.append(f"section {i} ({sec.get('heading', '')}): needs text, items, table or parts")
        if sec.get("table"):
            errs += [f"section {i} table: {k} is missing" for k in ("columns", "rows") if not sec["table"].get(k)]
    if spec.get("tickets"):
        for i, r in enumerate(spec.get("rows") or [], 1):
            if any(c[0] in ("d", "x") for c in r.get("cells") or []) and not r.get("ticket"):
                errs.append(f"row {i} ({r.get('item', '')}): tickets exist, so a d or x row names its ticket, e.g. \"ABC-12 #2\", or \"proposed\"")
    ticket_run = spec.get("run") == "ticket"
    items = [(f"row {i} ({r.get('item', '')})", r) for i, r in enumerate(spec.get("rows") or [], 1)]
    items += [(f"retest check {j} ({c.get('check', '')})", c) for t in spec.get("retest") or [] for j, c in enumerate(t.get("checks") or [], 1)]
    for name, o in items + [(f"figure {i} ({f.get('title', '')})", f) for i, f in enumerate(spec.get("figures") or [], 1)]:
        if o.get("kind") and o["kind"] not in KINDS:
            errs.append(f"{name}: kind is {o['kind']!r}, use change or regression")
        for l in o.get("links") or []:
            if len(l) != 2 or not re.match(r"https?://", str(l[1])):
                errs.append(f"{name}: links entries are [label, http(s) url]")
    if ticket_run:
        guide = any(sec.get("collapsed") and sec.get("parts") for sec in spec.get("sections") or [])
        if not guide and not str(spec.get("no_setup", "")).strip():
            errs.append("a ticket run tells the reader how to set up its test data again: a section with collapsed: true and parts "
                        "(page and link, each field's value, publish steps), or no_setup: \"<why>\" when the run only read existing data")
        errs += ticket_format(spec, items)
        for name, o in items:
            if o.get("kind") not in KINDS:
                errs.append(f"{name}: a ticket run says on every row and check whether it is the ticket's change or a regression: kind change|regression")
            if not o.get("links"):
                errs.append(f"{name}: a ticket run gives every row and check the page where the reader can check it by hand: links [[label, url]]")
    for s in spec.get("stats") or []:
        if "count" in s and s["count"] not in CLS:
            errs.append(f"stat {s.get('label')}: unknown count {s['count']}")
        elif "count" not in s and "value" not in s:
            errs.append(f"stat {s.get('label')}: needs value or count")
    return errs


def ticket_format(spec, items):
    """The ticket-test page format: ticket cards, ticket-id tags, a before/after block of the passed checks."""
    errs = []
    if not spec.get("tickets"):
        errs.append("a ticket run starts with the ticket cards: tickets [{id, title, note, url}], one per ticket tested")
    for name, o in items:
        if o.get("kind") == "change" and not str(o.get("kind_label", "")).strip():
            errs.append(f"{name}: a change item names its ticket in the tag: kind_label \"<ticket id>\", e.g. \"ABC-12\"")
    if not spec.get("retest") and not str(spec.get("no_retest", "")).strip():
        errs.append("a ticket run shows the checks that passed as Before and After: retest [{id, title, sub, checks}] with tight crops, "
                    "or no_retest: \"<why>\" when no passed check has a screen (an API-only run) or no change check passed")
    return errs


KIND_CSS = '''
.kind{display:inline-block;font:600 12px var(--body,Inter,sans-serif);letter-spacing:.04em;text-transform:uppercase;padding:2px 8px;border-radius:999px;margin-right:6px;vertical-align:1px;white-space:nowrap}
.kind.change{background:#e8eefc;color:#2155d6;box-shadow:inset 0 0 0 1px #b9cbf5}
.kind.regression{background:#f4ecfd;color:#6b3fb3;box-shadow:inset 0 0 0 1px #d8c6f2}
.links{display:block;font-weight:400;font-size:14px;margin-top:2px}
.links a{display:inline-block;padding:3px 0;min-height:24px}
.lang{display:flex;justify-content:flex-end;max-width:1080px;margin:0 auto;padding:10px max(16px,env(safe-area-inset-right,0px)) 0 max(16px,env(safe-area-inset-left,0px))}
.lang div{display:inline-flex;background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:3px;gap:2px}
.lang button{font:500 13px var(--body);border:0;background:transparent;color:var(--muted);padding:5px 12px;border-radius:999px;cursor:pointer}
.lang button[aria-pressed="true"]{background:var(--accent);color:#fff}
.ba .zoom{all:unset;display:block;cursor:zoom-in;margin-top:8px;border-radius:6px}
.ba .zoom:focus-visible{outline:3px solid var(--accent,#2155d6);outline-offset:3px}
.ba .zoom img{margin-top:0;width:auto;min-width:0;max-width:100%}
.links a{white-space:nowrap}
.ba td.before.neutral,.ba tbody tr:hover>td.before.neutral{background:#f6f8fa}
.ba .before.neutral .lbl{color:#59636e}.ba .before.neutral img{border-color:#8c959f}
.seq{padding:0;overflow:hidden}
.seq>summary{cursor:pointer;padding:14px 18px;font-weight:600;font-size:16px;list-style:none;display:flex;align-items:center;gap:8px;min-height:24px}
.seq>summary::-webkit-details-marker{display:none}
.seq>summary::before{content:"▸";color:var(--accent);transition:transform .15s}
.seq[open]>summary::before{transform:rotate(90deg)}
.seq>summary:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.seq-in{display:grid;gap:12px;padding:14px 18px 18px;border-top:1px solid var(--line)}
.seq-in h3{font-size:15px}
@media (prefers-reduced-motion:reduce){.seq>summary::before{transition:none}}
.lb-x{position:fixed;top:max(12px,env(safe-area-inset-top,0px));right:max(12px,env(safe-area-inset-right,0px));z-index:101;font:600 15px var(--body,sans-serif);background:#fff;color:#12161d;border:0;border-radius:999px;padding:8px 14px;min-height:40px;cursor:pointer}
.lb-x:focus-visible{outline:3px solid #fff;outline-offset:2px}
'''
KINDS = {"change": "Change", "regression": "Regression"}


def kind_tag(o):
    k = o.get("kind")
    return f'<span class="kind {k}">{html.escape(o.get("kind_label") or KINDS[k])}</span>' if k in KINDS else ""


def links_html(links):
    return ('<span class="links">' + " · ".join(f'<a href="{html.escape(u)}" target="_blank" rel="noopener">{html.escape(l)}</a>' for l, u in links)
            + "</span>") if links else ""


BA_CSS = '''
.ba{background:#fff;font-family:-apple-system,"Inter","Helvetica Neue",Arial,sans-serif;color:#1f2328;padding:28px;border-radius:14px}
.ba .ba-h{font-family:inherit;font-size:22px;line-height:1.3;font-weight:700;margin:0 0 4px;letter-spacing:0}
.ba .sub{color:#59636e;font-size:14px;margin-bottom:18px}
.ba .pass{display:inline-block;background:#dafbe1;color:@@OK@@;border:1px solid #aceebb;border-radius:999px;padding:2px 10px;font-size:13px;font-weight:600;margin-left:8px;vertical-align:3px}
.ba table{width:100%;min-width:0;border-collapse:separate;border-spacing:0;border:1px solid #d1d9e0;border-radius:10px;overflow:hidden;font-size:15px}
.ba thead th{position:static;background:#f6f8fa;text-align:left;font-size:12px;letter-spacing:.04em;text-transform:uppercase;color:#59636e;font-weight:600;padding:10px 14px;border-bottom:1px solid #d1d9e0}
.ba tbody td{padding:14px;vertical-align:top;border-bottom:1px solid #eaeef2;line-height:1.4;background:none}
.ba tbody tr:last-child td{border-bottom:0}
.ba tbody tr:hover>*{background:none}
.ba td.check{width:210px;font-weight:600}
.ba td.before,.ba tbody tr:hover>td.before{width:40%;background:#fff8f7}
.ba td.after,.ba tbody tr:hover>td.after{background:#f6fef8}
.ba .lbl{font-size:12px;font-weight:700;margin-bottom:4px;text-transform:none;letter-spacing:0}
.ba .before .lbl{color:@@BAD@@}.ba .after .lbl{color:@@OK@@}
.ba img{display:block;max-width:100%;max-height:230px;margin-top:8px;border-radius:6px}
.ba .before img{border:2px solid @@BAD@@}.ba .after img{border:2px solid @@OK@@}
.ba .scroll{overflow-x:auto}.ba .scroll table{min-width:720px}
.ba .note{color:#59636e;font-size:13px;margin-top:12px}
'''
KIND_CSS, BA_CSS = [c.replace("@@OK@@", marks.hexc(marks.VERDICT["ok"])).replace("@@BAD@@", marks.hexc(marks.VERDICT["bug"])) for c in (KIND_CSS, BA_CSS)]
PNG_CSS = "*{box-sizing:border-box}body{margin:0;background:#fff}.ba{width:1100px;border-radius:0}"


PLACEHOLDER = re.compile(r"^\W*(n/?a|none|tbd|todo|unknown|-|—|not captured\b.*|no screenshot\b.*)\W*$", re.I)
WEAK = re.compile(r"too small|blurry|blurred|no usable (screenshot|image)|screenshot (missing|not available)", re.I)
CELL_W = {"before_image": 300, "after_image": 470}  # css px of the image in its cell in the PNG; max height 230


def too_small(path, side):
    """An image narrower than its cell gets enlarged and looks blurry."""
    try:
        from PIL import Image
    except ImportError:
        return None
    w, h = Image.open(path).size
    shown = min(CELL_W[side], 230 * w / h)
    return f"{w}x{h} px is enlarged {shown / w:.1f}x and will look blurry; retake it at full resolution" if w < shown else None


def check_retest(spec, base):
    errs = []
    for i, t in enumerate(spec.get("retest") or [], 1):
        name = f"retest {i} ({t.get('id', 'no id')})"
        errs += [f"{name}: {k} is missing" for k in ("id", "title", "sub", "checks") if not t.get(k)]
        for j, c in enumerate(t.get("checks") or [], 1):
            errs += [f"{name} check {j}: {k} is missing" for k in ("check", "before", "after") if not c.get(k)]
            if c.get("before") and PLACEHOLDER.match(str(c["before"])):
                errs.append(f"{name} check {j}: before says nothing; write what the user saw before the fix, or 'No ... before' for something new")
            if c.get("after") and WEAK.search(str(c["after"])):
                errs.append(f"{name} check {j}: after admits weak proof; retake the screenshot, or tell the user instead of posting")
            for k in ("before_image", "after_image"):
                if not c.get(k):
                    continue
                path = os.path.join(base, c[k])
                if not os.path.exists(path):
                    errs.append(f"{name} check {j}: image not found: {c[k]}")
                elif too_small(path, k):
                    errs.append(f"{name} check {j}: {c[k]} {too_small(path, k)}")
    return errs


def pill_text(t, ticket_run=False):
    """The header pill: what passed. A ticket run shows only its passed checks, so the pill counts them, not the ticket."""
    if t.get("pill"):
        return t["pill"]
    n = len(t.get("checks") or [])
    return f"{n} check{'s' if n != 1 else ''} passed" if ticket_run else "QA passed"


def before_after(t, base, level=1, lazy=False, ticket_run=False):
    def cell(side, label, c):
        img = c.get(f"{side}_image")
        alt = f'{label.title().rstrip(" ✓")}: {plain(c["check"])}. {plain(c[side])}'
        ld = ' loading="lazy"' if lazy else ""
        img = (f'<button class="zoom" type="button" aria-label="Enlarge image: {alt}"><img{ld} src="{b64(os.path.join(base, img))}" alt="{alt}"></button>'
               if img else "")
        neutral = " neutral" if side == "before" and c.get("kind") == "regression" else ""
        return f'<td class="{side}{neutral}"><div class="lbl">{label}</div>{rich(c[side])}{img}</td>'
    trs = "".join(f'<tr><td class="check">{kind_tag(c)}{rich(c["check"])}{links_html(c.get("links"))}</td>{cell("before", "BEFORE", c)}{cell("after", "AFTER ✓", c)}</tr>'
                  for c in t["checks"])
    note = f'<p class="note">Comment: {rich(t["comment"])}</p>' if t.get("comment") else ""
    return (f'<div class="ba" id="{html.escape(t["id"])}"><h{level} class="ba-h">{rich(t["id"])}: {rich(t["title"])}<span class="pass">{rich(pill_text(t, ticket_run))}</span></h{level}>'
            f'<div class="sub">{rich(t["sub"])}</div><div class="scroll"><table><thead><tr><th>Check</th><th>Before</th><th>After</th></tr></thead>'
            f'<tbody>{trs}</tbody></table></div>{note}</div>')


def chrome():
    found = [os.environ.get("CHROME", ""), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    found += [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")]
    return next((p for p in found if p and os.path.exists(p)), None)


def export_png(t, base, out_dir, ticket_run=False):
    """One light-theme PNG per ticket for a tracker comment; the HTML it was rendered from is kept beside it."""
    from PIL import Image, ImageChops
    exe = chrome()
    if not exe:
        sys.exit("--png needs Chrome or Chromium; set CHROME to its path")
    stem = os.path.join(out_dir, re.sub(r"[^\w.-]+", "-", t["id"]) + "-before-after")
    doc = (f'<!doctype html><meta charset="utf-8"><title>{html.escape(t["id"])}</title>'
           f'<style>{KIND_CSS}{BA_CSS}{PNG_CSS}</style>{before_after({**t, "comment": ""}, base, ticket_run=ticket_run)}')
    with open(stem + ".html", "w", encoding="utf-8") as fh:
        fh.write(doc)
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    "--window-size=1160,3000", f"--screenshot={stem}.png", "file://" + os.path.abspath(stem + ".html")],
                   check=True, capture_output=True)
    im = Image.open(stem + ".png").convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
    if box:
        im = im.crop((0, 0, im.width, min(im.height, box[3] + 56)))
    im.save(stem + ".png")
    return stem + ".png"


def stat(s, rows):
    if "count" in s:
        worst = [next(k for k in WORST if k in {c[0] for c in r["cells"]}) for r in rows]
        value = f"{worst.count(s['count'])} / {len(worst)}"
    else:
        value = str(s["value"])
    m = re.match(r"\s*(\d+)\s*(?:/|of)\s*(\d+)", value)
    bar = ""
    if m and int(m.group(2)):
        pct = min(100, round(100 * int(m.group(1)) / int(m.group(2))))
        good = s.get("count", "ok") == "ok" and pct == 100
        bar = f'<div class="bar"><i{"" if good else " class=" + chr(34) + "part" + chr(34)} style="width:{pct}%"></i></div>'
    return f'<div class="card stat"><span class="muted">{rich(s.get("label", ""))}</span><b>{rich(value)}</b>{bar}<span class="muted">{rich(s.get("note", ""))}</span></div>'


def figure(n, f, cols, base):
    e = html.escape
    tested = f.get("tested") or f.get("contests") or []
    chips = "".join(f'<span class="chip">{rich(c)}</span>' for c in tested)
    chips = f'<div class="chips"><span class="lbl">Tested on</span>{chips}</div>' if chips else ""
    steps = "<ol>" + "".join(f"<li>{rich(x)}</li>" for x in f["steps"]) + "</ol>" if f.get("steps") else ""
    facts = [("Severity", rich(f.get("severity", ""))), ("Steps", steps), ("Expected", rich(f.get("expected", ""))),
             ("Actual", rich(f.get("actual", ""))), ("Captured", rich(f["date"]))]
    dl = "<dl>" + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts if v) + "</dl>"
    tk = f'<p class="tk">Tickets: {rich(f["tickets"])}</p>' if f.get("tickets") else ""
    media = ""
    if f.get("image"):
        media += (f'<button class="zoom" type="button" aria-label="Enlarge image: {plain(f["title"])}"><img loading="lazy" '
                  f'src="{b64(os.path.join(base, f["image"]))}" alt="{plain(" vs ".join(cols))}: {plain(f["title"])}"></button>')
    if f.get("evidence"):
        ev = f["evidence"]
        media += f'<pre>{e(chr(10).join(map(str, ev)) if isinstance(ev, list) else str(ev))}</pre>'
    return (f'<figure class="card fig" id="fig{n}"><figcaption><span class="num">{n}</span><div><h3>{kind_tag(f)}{rich(f["title"])}</h3>'
            f'<p class="muted">{rich(f.get("subtitle", ""))}</p>{chips}<p class="why">{rich(f["why"])}{links_html(f.get("links"))}</p>{dl}{tk}</div></figcaption>{media}</figure>')


def ticket(t):
    url = t.get("url", "")
    link = bool(re.match(r"https?://", url))
    tag = f'a class="card tkt" href="{html.escape(url)}" target="_blank" rel="noopener"' if link else 'div class="card tkt"'
    return (f'<{tag}><span class="id">{rich(t["id"])}</span><h3>{rich(t["title"])}</h3>'
            f'<span class="cnt">{rich(t.get("note", ""))}</span></{"a" if link else "div"}>')


def build(spec, base):
    cols, rows, retest = spec.get("columns") or [], spec.get("rows") or [], spec.get("retest") or []
    if retest and not rows:  # fix-retest only: a verdict line is all the header needs
        spec.setdefault("title", "Fix retest: " + ", ".join(t["id"] for t in retest))
        spec.setdefault("lead", f"<strong>{len(retest)} fix{'es' if len(retest) > 1 else ''} retested.</strong> "
                        + " · ".join(f'{t["id"]}: QA passed' for t in retest))
    ticket_run = spec.get("run") == "ticket"
    h = {"tickets": "Tickets", "rows": "All checks" if ticket_run else "Results",
         "retest": "Before and after" if ticket_run else "Before / after", "figures": "Proof", "open": "Open items",
         **(spec.get("headings") or {})}
    parts, nav = [], [("summary", "Summary")]

    def add(anchor, title, inner):
        nav.append((anchor, title))
        parts.append(f'<section id="{anchor}"><h2>{rich(title)}</h2>{inner}</section>')

    stats = "".join(stat(s, rows) for s in spec.get("stats") or [])
    rule = spec.get("rule")
    rule_html = (f'<div class="card rule"><h3>{rich(rule["title"])}</h3><ul>' + "".join(f"<li>{rich(x)}</li>" for x in rule["items"]) + "</ul></div>") if rule else ""
    if spec.get("tickets"):
        add("tickets", h["tickets"], '<div class="grid3">' + "".join(ticket(t) for t in spec["tickets"]) + "</div>")
    used = {c[0] for r in rows for c in r["cells"]}
    names = {**CLS, **RUN_LEGEND.get(spec.get("run", ""), {}), **(spec.get("legend") or {})}
    legend = "".join(f'<span><i class="sw" style="background:var(--{SW[k][0]});outline:1px solid var(--{SW[k][1]})"></i>{rich(v)}</span>' for k, v in names.items() if k in used)
    narrow = ' style="min-width:0"' if len(cols) + (1 if any(r.get("expected") for r in rows) else 0) < 3 else ""
    has_tk = any(r.get("ticket") for r in rows)
    has_ex = any(r.get("expected") for r in rows)
    head = (f'<th>{rich(h.get("expected", "Expected"))}</th>' if has_ex else "") + "".join(f"<th>{rich(c)}</th>" for c in cols) + ("<th>Ticket</th>" if has_tk else "")
    trs = "".join(
        f'<tr><th scope="row">{kind_tag(r)}{rich(r["item"])}{links_html(r.get("links"))}' + (f'<span class="src">Source: {rich(r["source"])}</span>' if r.get("source") else "") + "</th>"
        + (f'<td class="ex">{rich(r.get("expected", ""))}</td>' if has_ex else "")
        + "".join(f'<td class="{c[0]}">{rich(c[1])}</td>' for c in r["cells"])
        + (f'<td class="tk">{rich(r.get("ticket", ""))}</td>' if has_tk else "") + "</tr>" for r in rows)
    if rows:
        add("results", h["rows"], f'<div class="legend">{legend}</div><div class="tbl"><table{narrow}><thead><tr><th>Item</th>{head}</tr></thead><tbody>{trs}</tbody></table></div>')
    if retest:
        add("retest", h["retest"], '<p class="muted">Click an image to enlarge it.</p><div class="figs">' + "".join(f'<div class="card">{before_after(t, base, 3, True, spec.get("run") == "ticket")}</div>' for t in retest) + "</div>")
    if spec.get("figures"):
        add("proof", h["figures"], '<p class="muted">Click an image to enlarge it.</p><div class="figs">'
            + "".join(figure(n, f, cols, base) for n, f in enumerate(spec["figures"], 1)) + "</div>")
    tb = spec.get("table")
    if tb:
        th = "".join(f"<th>{rich(c)}</th>" for c in tb["columns"])
        tl = tb.get("links") or []
        body = "".join("<tr>" + "".join(f"<td>{rich(x)}{links_html(tl[n]) if k == 0 and n < len(tl) else ''}</td>" for k, x in enumerate(r)) + "</tr>"
                       for n, r in enumerate(tb["rows"]))
        add("tested", tb["heading"], f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')
    for i, sec in enumerate(spec.get("sections") or [], 1):
        inner = f'<p class="muted">{rich(sec["text"])}</p>' if sec.get("text") else ""
        if sec.get("items"):
            inner += '<div class="card notes"><ul>' + "".join(f"<li>{rich(x)}</li>" for x in sec["items"]) + "</ul></div>"
        if sec.get("table"):
            th = "".join(f"<th>{rich(c)}</th>" for c in sec["table"]["columns"])
            body = "".join("<tr>" + "".join(f"<td>{rich(x)}</td>" for x in r) + "</tr>" for r in sec["table"]["rows"])
            inner += f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'
        for part in sec.get("parts") or []:
            inner += f'<h3>{rich(part.get("heading", ""))}</h3>' if part.get("heading") else ""
            inner += f'<p>{rich(part["text"])}</p>' if part.get("text") else ""
            if part.get("table"):
                th = "".join(f"<th>{rich(c)}</th>" for c in part["table"]["columns"])
                body = "".join("<tr>" + "".join(f"<td>{rich(x)}</td>" for x in r) + "</tr>" for r in part["table"]["rows"])
                inner += f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'
            if part.get("steps"):
                inner += "<ol>" + "".join(f"<li>{rich(x)}</li>" for x in part["steps"]) + "</ol>"
            inner += f'<p class="muted">{rich(part["note"])}</p>' if part.get("note") else ""
        if sec.get("collapsed"):
            nav.append((f"sec{i}", sec["heading"]))
            parts.append(f'<section id="sec{i}"><details class="card seq"><summary>{rich(sec["heading"])}</summary><div class="seq-in">{inner}</div></details></section>')
            continue
        add(f"sec{i}", sec["heading"], inner)
    if spec.get("open"):
        add("open", h["open"], '<div class="card notes"><ul>' + "".join(f"<li>{rich(x)}</li>" for x in spec["open"]) + "</ul></div>")
    navh = "".join(f'<a href="#{a}">{rich(t)}</a>' for a, t in nav)
    return f'''<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(spec["title"])}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600&display=swap">
<style>body{{margin:0}}{CSS}{KIND_CSS}{BA_CSS if retest else ""}</style>
<nav class="nav" aria-label="Sections"><div class="nav-in">{navh}</div></nav>
<div class="wrap">
<header class="hero" id="summary"><div><p class="eyebrow">{rich(spec.get("eyebrow", ""))}</p><h1>{rich(spec["title"])}</h1></div>
<p class="lead">{rich(spec["lead"])}</p><div class="stats">{stats}</div>{rule_html}</header>
{"".join(parts)}
</div>
<div class="lb" id="lb" role="dialog" aria-modal="true" aria-label="Enlarged image" tabindex="-1"><button class="lb-x" type="button">Close ✕</button><img alt=""></div>
<script>
(function(){{var lb=document.getElementById('lb'),im=lb.querySelector('img'),x=lb.querySelector('.lb-x'),from=null;
function open(b){{var i=b.querySelector('img');im.src=i.currentSrc||i.src;im.alt=i.alt;from=b;lb.classList.add('on');x.focus();}}
function close(){{if(!lb.classList.contains('on'))return;lb.classList.remove('on');if(from)from.focus();}}
document.addEventListener('click',function(e){{var b=e.target.closest&&e.target.closest('.zoom');if(b){{open(b);}}}});
lb.addEventListener('click',function(e){{if(e.target!==im)close();}});
document.addEventListener('keydown',function(e){{if(!lb.classList.contains('on'))return;if(e.key==='Escape'){{close();}}else if(e.key==='Tab'){{e.preventDefault();x.focus();}}}});}})();
</script>'''


def two_languages(page, alt_page, labels, titles):
    """Put two built pages behind one language switch; the first is the default."""
    def body(p, prefix):
        part = p[p.index('<nav class="nav"'):p.index('<div class="lb"')]
        if prefix:
            part = re.sub(r'id="([^"]+)"', lambda m: f'id="{prefix}{m.group(1)}"', part)
            part = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{prefix}{m.group(1)}"', part)
        return part
    head, tail = page[:page.index('<nav class="nav"')], page[page.index('<div class="lb"'):]
    pool, seen = [], {}

    def share(part):
        def one(m):
            uri = m.group(1)
            if uri not in seen:
                seen[uri] = len(pool)
                pool.append(uri)
            return f'src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" data-img="{seen[uri]}"'
        return re.sub(r'src="(data:image/[^"]+)"', one, part)
    buttons = "".join(f'<button type="button" data-set="{i}" aria-pressed="{str(i == 0).lower()}">{html.escape(l)}</button>' for i, l in enumerate(labels))
    js = ("<script>(function(){var t=" + json.dumps(titles) + ";function show(i){document.querySelectorAll('[data-lang]').forEach(function(d){d.hidden=d.getAttribute('data-lang')!==String(i);});"
          "document.querySelectorAll('.lang button').forEach(function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-set')===String(i)));});document.title=t[i];"
          "try{localStorage.setItem('qa-report-lang',String(i));}catch(e){}}"
          "document.querySelectorAll('.lang button').forEach(function(b){b.addEventListener('click',function(){show(+b.getAttribute('data-set'));});});"
          "var s=0;try{s=+(localStorage.getItem('qa-report-lang')||0);}catch(e){}show(s===1?1:0);})();</script>")
    first, second = share(body(page, "")), share(body(alt_page, "l2-"))
    imgs = ("<script>(function(){var p=" + json.dumps(pool) + ";document.querySelectorAll('img[data-img]').forEach(function(i){i.src=p[+i.getAttribute('data-img')];});})();</script>")
    return (head + f'<div class="lang"><div role="group" aria-label="Language">{buttons}</div></div>'
            + f'<div data-lang="0">{first}</div><div data-lang="1" hidden>{second}</div>' + tail + imgs + js)


def export_pdf(out_html):
    exe = chrome()
    if not exe:
        sys.exit("--pdf needs Chrome or Chromium; set CHROME to its path")
    pdf = os.path.splitext(out_html)[0] + ".pdf"
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={os.path.abspath(pdf)}",
                    "file://" + os.path.abspath(out_html)], check=True, capture_output=True)
    return pdf


def main():
    png, pdf = "--png" in sys.argv, "--pdf" in sys.argv
    alt = None
    if "--alt" in sys.argv:
        i = sys.argv.index("--alt")
        alt = sys.argv[i + 1] if i + 1 < len(sys.argv) else sys.exit("--alt needs a spec file")
        del sys.argv[i:i + 2]
    args = [a for a in sys.argv[1:] if a not in ("--png", "--pdf")]
    if len(args) != 2 or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if "-h" in sys.argv or "--help" in sys.argv else 2)
    sys.argv[1:] = args
    with open(sys.argv[1], encoding="utf-8") as fh:
        spec = json.load(fh)
    spec.setdefault("columns", spec.get("platforms"))
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    errs = check(spec, base)
    if errs:
        sys.exit("spec not complete, no page written:\n  - " + "\n  - ".join(errs))
    page = build(spec, base)
    if alt:
        with open(alt, encoding="utf-8") as fh:
            spec2 = json.load(fh)
        spec2.setdefault("columns", spec2.get("platforms"))
        base2 = os.path.dirname(os.path.abspath(alt))
        errs = check(spec2, base2)
        if errs:
            sys.exit("--alt spec not complete, no page written:\n  - " + "\n  - ".join(errs))
        missing = [n for n, sp in (("spec", spec), ("--alt spec", spec2)) if not sp.get("language")]
        if missing:
            sys.exit(f"{' and '.join(missing)}: needs language, the label of its button, e.g. \"English\"")
        page = two_languages(page, build(spec2, base2), [spec["language"], spec2["language"]], [spec["title"], spec2["title"]])
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        fh.write(page)
    print("wrote", sys.argv[2])
    if pdf:
        print("wrote", export_pdf(sys.argv[2]))
    if png:
        if not spec.get("retest"):
            sys.exit("--png exports retest tickets; this spec has none")
        for t in spec["retest"]:
            print("wrote", export_png(t, base, os.path.dirname(os.path.abspath(sys.argv[2])), spec.get("run") == "ticket"), "| comment:", t.get("comment", ""))


if __name__ == "__main__":
    main()
