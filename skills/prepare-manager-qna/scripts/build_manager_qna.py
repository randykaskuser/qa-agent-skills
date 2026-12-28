#!/usr/bin/env python3
"""Build a manager Q&A study page: one HTML file, picture embedded.

  python3 build_manager_qna.py spec.json out.html

Nothing is written until the spec is complete; every missing part is listed.
Image paths are relative to spec.json. A working spec: spec.example.json next to this script.

Spec (* = required):
  title*        page title, e.g. "SHOP-28: questions and answers"
  status*       one line with a date: "Ready to leave QA on 19 November 2026."
  tickets*      [[id, url], ...]
  start*        [text]: 2 to 4 things to do now (do the hand test, read the answers aloud, what to learn first)
  gaps*         [text]: facts to find before the meeting, each with who can give it. [] when nothing is missing
  image         {src*, alt*, caption*}: one real screenshot of a correct result; or
  no_image      why there is none, e.g. "API only" (a reason for the author, not shown on the page)
  hand*         {say*, note*, steps*[], warn, image}: how to do the test by hand. At least 3 steps and one link.
                With two or more tickets, a list of these, each with its own heading* (the ticket id and what it is)
  correct*      {columns*[], rows*[[...]], note}: account, role or state, and what the screen must show
  groups*       [{heading*, questions*: [{topic*, q*, a*, note*}]}]: 8 to 14 questions in all, answers up to 45 words
  skip_topics   {topic: why} for a required topic that does not apply
  unknown*      {say*, note*}: what to say without an answer
  note_lang     language code of every note, e.g. "id". Default "en"
  accent        header colour, e.g. "#2cf598". Default "#ffd84d"

Required topics: result, release, method, data, correct, environment, not_tested, automation, owner
Any other topic name is allowed too.

title, status, start, steps, table and answers are in the language of the meeting. Only notes are in note_lang.
Text is escaped; <b>, <code>, <br> and <a href="http..."> are kept.
"""
import base64, html, json, mimetypes, os, re, sys

TOPICS = {
    "result": "What is the result?",
    "release": "Can we release it?",
    "method": "How did you test it?",
    "data": "Where does the test data come from?",
    "correct": "How do you know that the result is correct?",
    "environment": "Which build, environment and device?",
    "not_tested": "What did you not test, and why?",
    "automation": "Is this test automated?",
    "owner": "What is open, and who is the owner?",
}
MIN_Q, MAX_Q, MAX_WORDS = 8, 14, 45


def rich(text):
    """Escape text, keep the few allowed tags."""
    t = html.escape(str(text), quote=True)
    t = re.sub(r"&lt;(/?(?:b|code)|br)&gt;", r"<\1>", t)
    return re.sub(r"&lt;a href=&quot;(https?://.*?)&quot;&gt;(.*?)&lt;/a&gt;", r'<a href="\1">\2</a>', t)


def words(text):
    return len(re.sub(r"<[^>]+>", " ", str(text)).split())


def hands(spec):
    """The hand tests as a list: one for each ticket."""
    hand = spec.get("hand")
    return hand if isinstance(hand, list) else [hand]


def problems(spec, folder="."):
    """Every reason the spec is not complete, as a list of sentences."""
    out = []

    def need(obj, keys, where):
        obj = obj if isinstance(obj, dict) else {}
        for k in keys:
            if not obj.get(k):
                out.append(f"{where}: {k} is missing")
        return obj

    known = {"title", "status", "tickets", "start", "image", "no_image", "hand", "correct", "groups", "skip_topics",
             "unknown", "note_lang", "accent", "gaps"}
    out += [f"unknown field: {k}" for k in spec if k not in known]
    need(spec, ["title", "status", "tickets", "start", "hand", "correct", "groups", "unknown"], "spec")
    if not isinstance(spec.get("gaps"), list):
        out.append("gaps: list the facts to find before the meeting, or [] when nothing is missing")
    if spec.get("status") and not re.search(r"\b20\d\d\b", spec["status"]):
        out.append("status: give the full date, with the year")
    for t in spec.get("tickets") or []:
        if len(t) != 2 or not str(t[1]).startswith("http"):
            out.append(f"tickets: {t} needs an id and a link")
    if spec.get("start") and not 2 <= len(spec["start"]) <= 4:
        out.append("start: give 2 to 4 lines")

    def check_image(image, where):
        im = need(image, ["src", "alt", "caption"], where)
        if im.get("src") and not os.path.isfile(os.path.join(folder, im["src"])):
            out.append(f"{where}: {im['src']} not found")

    if spec.get("image"):
        check_image(spec["image"], "image")
    elif not spec.get("no_image"):
        out.append("image: add a screenshot of a correct result, or say why there is none in no_image")
    many = isinstance(spec.get("hand"), list)
    for n, part in enumerate(hands(spec), 1):
        where = f"hand {n}" if many else "hand"
        hand = need(part, ["say", "note", "steps"] + (["heading"] if many else []), where)
        steps = hand.get("steps") or []
        if steps and len(steps) < 3:
            out.append(f"{where}: give at least 3 steps")
        if steps and not any('<a href="http' in s for s in steps):
            out.append(f"{where}: no step has a link to the page or build")
        if hand.get("image"):
            check_image(hand["image"], f"{where} image")
    cor = need(spec.get("correct"), ["columns", "rows"], "correct")
    for r in cor.get("rows") or []:
        if len(r) != len(cor.get("columns") or []):
            out.append(f"correct: row '{r[0] if r else ''}' does not have one cell for each column")
    seen, count = set(), 0
    for g in spec.get("groups") or []:
        need(g, ["heading", "questions"], "group")
        for q in g.get("questions") or []:
            count += 1
            need(q, ["topic", "q", "a", "note"], f"question '{q.get('q', count)}'")
            seen.add(q.get("topic"))
            if words(q.get("a", "")) > MAX_WORDS:
                out.append(f"question '{q.get('q')}': answer has {words(q['a'])} words, the limit is {MAX_WORDS}")
    skip = spec.get("skip_topics") or {}
    out += [f"no question for topic {t} ({ask})" for t, ask in TOPICS.items() if t not in seen and not skip.get(t)]
    if spec.get("groups") and not MIN_Q <= count <= MAX_Q:
        out.append(f"{count} questions; give {MIN_Q} to {MAX_Q}")
    need(spec.get("unknown"), ["say", "note"], "unknown")
    if spec.get("accent") and not re.fullmatch(r"#[0-9a-fA-F]{6}", spec["accent"]):
        out.append("accent: use a colour like #2cf598")
    return out


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#141414);--ink:light-dark(#141414,#f3f3f3);--mut:light-dark(#555,#b8b8b8);--line:light-dark(#d9d9d9,#3a3a3a);--soft:light-dark(#f3f3f3,#1f1f1f)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}html{scroll-padding-top:16px}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.5 Figtree,system-ui,sans-serif;overflow-x:clip}
header,section{padding:clamp(26px,4vw,52px) max(5vw,16px)}header>div,section>div{max-width:1040px;margin-inline:auto}
header{background:var(--accent);color:var(--on)}.hero.pic{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:clamp(22px,4vw,52px);align-items:center}
h1{font-size:clamp(32px,4.6vw,48px);line-height:1.05;margin:0 0 14px;text-wrap:balance}h2{font-size:clamp(26px,3vw,34px);line-height:1.1;margin-block:0 14px}
p{margin-block:0 10px}ol{padding-left:24px;margin-block:0 14px}li{margin:7px 0;max-width:66ch;overflow-wrap:anywhere}
img{max-width:100%;max-height:460px;height:auto;border-radius:12px;display:block}figure{margin:0}figcaption{font-size:14px;margin-top:8px}
nav{display:flex;gap:18px;overflow-x:auto;font-weight:600;margin-bottom:12px}nav a{flex:none;padding:11px 0}a{color:inherit;text-underline-offset:3px}
a:focus-visible,button:focus-visible,summary:focus-visible{outline:3px solid currentColor;outline-offset:2px}
section{border-top:1px solid var(--line)}section:nth-of-type(even){background:var(--soft)}
table{width:100%;border-collapse:collapse;font-size:16px}th,td{text-align:left;vertical-align:top;padding:12px 14px 12px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}td:first-child{font-weight:700}
code{overflow-wrap:anywhere;font-size:15px}
details{border-top:1px solid var(--line);padding:14px 0}summary{cursor:pointer;font-size:22px;font-weight:700;line-height:1.2;padding:4px 0;margin-bottom:6px}
.say{font-size:19px;max-width:66ch}.note{color:var(--mut);font-size:16px;max-width:66ch}.warn{font-weight:700}
.gaps{border:2px solid currentColor;border-radius:12px;padding:12px 16px;margin-top:18px}.gaps ul{margin:4px 0 0;padding-left:20px}h3{font-size:22px;line-height:1.2;margin:26px 0 8px}section figure{margin:18px 0}
button{font:600 16px Figtree,system-ui,sans-serif;min-height:44px;padding:8px 18px;border:2px solid currentColor;border-radius:999px;background:transparent;color:inherit;cursor:pointer}
@media(max-width:700px){.hero.pic{grid-template-columns:minmax(0,1fr)}thead{display:none}tr{display:block;padding-block:12px;border-bottom:1px solid var(--line)}td{display:block;border:0;padding:3px 0}td::before{content:attr(data-l) ": ";color:var(--mut);font-weight:400}}
"""

JS = """{const b=document.getElementById('hide');b.addEventListener('click',()=>{const hide=b.getAttribute('aria-pressed')!=='true';
document.querySelectorAll('details').forEach(d=>{d.open=!hide});b.setAttribute('aria-pressed',hide);b.textContent=hide?'Show answers':'Hide answers'})}"""


def build(spec, folder="."):
    lang = html.escape(spec.get("note_lang", "en"), quote=True)
    accent = spec.get("accent", "#ffd84d")
    r, g, b = (int(accent[i:i + 2], 16) for i in (1, 3, 5))
    on = "#101010" if (r * 299 + g * 587 + b * 114) / 1000 > 140 else "#ffffff"
    say = lambda t: f'<p class="say">"{rich(t)}"</p>'
    note = lambda t: f'<p class="note" lang="{lang}">{rich(t)}</p>'
    ol = lambda items: "<ol>" + "".join(f"<li>{rich(i)}</li>" for i in items) + "</ol>"

    def figure(im):
        if not im:
            return ""
        path = os.path.join(folder, im["src"])
        mime = mimetypes.guess_type(path)[0] or "image/png"
        with open(path, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        return (f'<figure><img src="data:{mime};base64,{data}" alt="{html.escape(im["alt"], quote=True)}">'
                f'<figcaption>{rich(im["caption"])}</figcaption></figure>')

    pic = figure(spec.get("image"))
    gaps = ""
    if spec["gaps"]:
        gaps = "<div class=\"gaps\"><b>Find this before the meeting</b><ul>" + "".join(
            f"<li>{rich(t)}</li>" for t in spec["gaps"]) + "</ul></div>"
    hand = "".join(
        (f'<h3>{rich(h["heading"])}</h3>' if h.get("heading") else "") + say(h["say"]) + note(h["note"]) + ol(h["steps"])
        + (f'<p class="warn">{rich(h["warn"])}</p>' if h.get("warn") else "") + figure(h.get("image")) for h in hands(spec))
    links = ", ".join(f'<a href="{html.escape(u, quote=True)}">{html.escape(i)}</a>' for i, u in spec["tickets"])
    nav = [("hand", "Test by hand"), ("correct", "What is correct")]
    nav += [(f"q{n}", gr["heading"]) for n, gr in enumerate(spec["groups"], 1)] + [("unknown", "When I do not know")]
    cor = spec["correct"]
    cols = cor["columns"]
    table = ("<table><thead><tr>" + "".join(f"<th>{rich(c)}</th>" for c in cols) + "</tr></thead><tbody>" + "".join(
        "<tr>" + "".join(f'<td data-l="{html.escape(c, quote=True)}">{rich(v)}</td>' for c, v in zip(cols, row)) + "</tr>"
        for row in cor["rows"]) + "</tbody></table>")
    qs = "".join(
        f'<section id="q{n}"><div><h2>{rich(gr["heading"])}</h2>' + "".join(
            f'<details open><summary>{rich(q["q"])}</summary>{say(q["a"])}{note(q["note"])}</details>'
            for q in gr["questions"]) + "</div></section>" for n, gr in enumerate(spec["groups"], 1))
    title = html.escape(spec["title"])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="claude:search" content="Study page with questions and answers about a software test. It opens with the manual test steps and a table of correct results, then short answers to say aloud, with a button that hides them for practice. Like an interview preparation sheet.">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;600;700;800&display=swap">
<style>:root{{--accent:{accent};--on:{on}}}{CSS}</style></head><body>
<header><div><nav aria-label="Sections">{"".join(f'<a href="#{i}">{rich(t)}</a>' for i, t in nav)}</nav>
<div class="hero{' pic' if pic else ''}"><div><h1>{title}</h1>{ol(spec["start"])}<p>{links}. {rich(spec["status"])} These questions are predictions.</p>
<button id="hide" type="button" aria-pressed="false">Hide answers</button>{gaps}</div>{pic}</div></div></header>
<section id="hand"><div><h2>How do I test it by hand?</h2>{hand}</div></section>
<section id="correct"><div><h2>What is correct?</h2>{table}{f'<p style="margin-top:14px">{rich(cor["note"])}</p>' if cor.get("note") else ""}</div></section>
{qs}
<section id="unknown"><div><h2>What do I say when I do not know?</h2>{say(spec["unknown"]["say"])}{note(spec["unknown"]["note"])}</div></section>
<script>{JS}</script></body></html>
"""


def main(argv):
    if len(argv) != 3 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) > 1 and argv[1] in ("-h", "--help") else 2
    folder = os.path.dirname(os.path.abspath(argv[1]))
    with open(argv[1], encoding="utf-8") as f:
        spec = json.load(f)
    bad = problems(spec, folder)
    if bad:
        print("Nothing written. Fix the spec:\n- " + "\n- ".join(bad), file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(argv[2])), exist_ok=True)
    with open(argv[2], "w", encoding="utf-8", newline="\n") as f:
        f.write(build(spec, folder))
    print("wrote", argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
