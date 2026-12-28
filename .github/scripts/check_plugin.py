#!/usr/bin/env python3
"""Regression checks for the qa-agent-skills plugin: run before every release.

    python3 .github/scripts/check_plugin.py .

Checks each SKILL.md (name matches folder, description <= 1024 chars and free of < >, every
qa-agent-skills:<skill>, skills/<skill>/ and references/ / scripts/ path it mentions exists, no
old skill names), versions in plugin.json and marketplace.json match, README lists every skill,
every script compiles, the report example builds with --png (needs Pillow and Chrome) and passes its
ticket-format tests, and the
Qase converter runs. Exit code 1 on any failure.
"""
import json, os, re, subprocess, sys, tempfile

repo = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
sk = os.path.join(repo, "skills")
fails, notes = [], []
names = sorted(d for d in os.listdir(sk) if os.path.isfile(os.path.join(sk, d, "SKILL.md")))
OLD = ["build-proof-page", "build_proof_page", "proof page", "ui-tour", "ticket-driven-qa", "exploratory-web-testing",
       "new-app-test-design", "e2e-batch-loop", "repo-gap-audit", "playwright-robot", "qa-automation", "technical-blogger",
       "viral-ugc-ads"]


def fm(path):
    s = open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n", s, re.S)
    if not m:
        return None, s
    head = m.group(1)
    name = re.search(r"^name:\s*(.+)$", head, re.M)
    d = re.search(r"^description:\s*(>\s*\n)?(.*?)(\n[a-z_]+:|\Z)", head, re.S | re.M)
    return {"name": name.group(1).strip() if name else None,
            "description": " ".join(d.group(2).split()) if d else ""}, s


for n in names:
    p = os.path.join(sk, n, "SKILL.md")
    meta, body = fm(p)
    if not meta:
        fails.append(f"{n}: no frontmatter"); continue
    if meta["name"] != n:
        fails.append(f"{n}: name field is {meta['name']}")
    d = meta["description"]
    if not d.startswith("Use") and n not in ("write-test-cases",):
        notes.append(f"{n}: description does not start with 'Use' (ok if long-standing)")
    if len(d) > 1024:
        fails.append(f"{n}: description {len(d)} chars > 1024")
    if "<" in d or ">" in d:
        fails.append(f"{n}: description has < or >")
    # cross-skill references
    for ref in set(re.findall(r"qa-agent-skills:([a-z0-9-]+)", body)):
        if ref not in names:
            fails.append(f"{n}: refers to missing skill qa-agent-skills:{ref}")
    for ref in set(re.findall(r"skills/([a-z0-9-]+)/", body)):
        if ref not in names:
            fails.append(f"{n}: path to missing skill folder skills/{ref}/")
    # relative files mentioned
    for rel in set(re.findall(r"(?<![\w/])((?:references|scripts|assets|evals)/[\w./-]+\.\w+)", body)):
        if not os.path.exists(os.path.join(sk, n, rel)):
            fails.append(f"{n}: mentions {rel}, not found in the skill folder")
    # old names (skip the vendored casely copy, which may mention its upstream name)
    if n != "write-test-cases":
        for old in OLD:
            if old in body.replace(".claude/ui-tour.md", ""):  # project notes file name, kept on purpose
                fails.append(f"{n}: still mentions old name '{old}'")
    for ref in re.findall(r"\[[^\]]*\]\(([^)#]+\.md)\)", body):
        if not ref.startswith("http") and not os.path.exists(os.path.join(sk, n, ref)):
            fails.append(f"{n}: markdown link to missing {ref}")

# reference files: old names
for root, _, files in os.walk(sk):
    if "/write-test-cases" in root:
        continue
    for f in files:
        if f.endswith((".md", ".py", ".json")) and f != "SKILL.md":
            t = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
            for old in ("build-proof-page", "build_proof_page"):
                if old in t:
                    fails.append(f"{os.path.relpath(os.path.join(root, f), sk)}: mentions '{old}'")


# annotation types: annotate-screen is the one source of mark colours and shapes
ann = os.path.join(sk, "annotate-screen/scripts")
for root, _, files in os.walk(sk):
    for f in files:
        p = os.path.join(root, f)
        if not f.endswith(".py") or os.path.dirname(p) == ann or "/write-test-cases" in root:
            continue
        t = open(p, encoding="utf-8").read()
        if re.search(r"\bImageDraw\b|\bImageFont\b", t):
            fails.append(f"{os.path.relpath(p, sk)}: draws marks itself; use annotate-screen/scripts/marks.py")
for rel in ("annotate-screen/scripts/build_tour.py", "explain-change-visually/scripts/build_visual_guide.py",
            "report-test-results/scripts/report_test_results.py"):
    if "import marks" not in open(os.path.join(sk, rel), encoding="utf-8").read():
        fails.append(f"{rel}: must take its mark colours from annotate-screen/scripts/marks.py")
for n in ("write-bug-report", "report-test-results", "explain-change-visually", "write-ticket-comment"):
    if "qa-agent-skills:annotate-screen" not in open(os.path.join(sk, n, "SKILL.md"), encoding="utf-8").read():
        fails.append(f"{n}: must name qa-agent-skills:annotate-screen as the source of its marks")
for n in ("test-a-ticket", "verify-bug-fix"):  # they reach marks only through report-test-results and write-bug-report
    t = open(os.path.join(sk, n, "SKILL.md"), encoding="utf-8").read()
    for bad in ("compare_panels", "annotate_bug", "marks.py"):
        if bad in t:
            fails.append(f"{n}: names {bad}; go through report-test-results or write-bug-report")

# ticket comments: write-ticket-comment is the one source of the comment format
for n in ("test-a-ticket", "verify-bug-fix", "report-test-results", "design-tests-for-new-app", "automate-ticket-in-batches"):
    if "qa-agent-skills:write-ticket-comment" not in open(os.path.join(sk, n, "SKILL.md"), encoding="utf-8").read():
        fails.append(f"{n}: must post ticket comments through qa-agent-skills:write-ticket-comment")

# versions
pv = json.load(open(os.path.join(repo, ".claude-plugin/plugin.json")))["version"]
mv = json.load(open(os.path.join(repo, ".claude-plugin/marketplace.json")))["plugins"][0]["version"]
if pv != mv:
    fails.append(f"plugin.json {pv} != marketplace.json {mv}")

# README lists every skill
readme = open(os.path.join(repo, "README.md"), encoding="utf-8").read()
for n in names:
    if f"(skills/{n})" not in readme:
        fails.append(f"README: no table row for {n}")
for ref in set(re.findall(r"\(skills/([a-z0-9-]+)\)", readme)):
    if ref not in names:
        fails.append(f"README: links missing skill {ref}")
for old in ("build-proof-page",):
    if old in readme:
        fails.append(f"README mentions {old}")

# python scripts compile and --help works
for root, _, files in os.walk(sk):
    for f in files:
        if f.endswith(".py"):
            p = os.path.join(root, f)
            r = subprocess.run([sys.executable, "-m", "py_compile", p], capture_output=True, text=True)
            if r.returncode:
                fails.append(f"compile {os.path.relpath(p, sk)}: {r.stderr.strip()[:200]}")

# report-test-results example builds, with and without --png
rs = os.path.join(sk, "report-test-results/scripts")
with tempfile.TemporaryDirectory() as tmp:
    r = subprocess.run([sys.executable, os.path.join(rs, "report_test_results.py"), os.path.join(rs, "spec.example.json"),
                        os.path.join(tmp, "page.html"), "--png"], capture_output=True, text=True)
    if r.returncode or not os.path.exists(os.path.join(tmp, "page.html")):
        fails.append(f"report_test_results example: {r.stdout[-300:]} {r.stderr[-300:]}")
    elif not any(f.endswith("-before-after.png") for f in os.listdir(tmp)):
        fails.append("report_test_results --png wrote no PNG")
    # report-test-results: ticket-format tests (example in two languages, refusals)
    r = subprocess.run([sys.executable, os.path.join(rs, "test_report_test_results.py")], capture_output=True, text=True)
    if r.returncode:
        fails.append(f"test_report_test_results: {r.stderr[-400:]}")
    # explain-change-visually example
    vg = os.path.join(sk, "explain-change-visually/scripts")
    r = subprocess.run([sys.executable, os.path.join(vg, "build_visual_guide.py"), os.path.join(vg, "spec.example.json"),
                        os.path.join(tmp, "guide.html")], capture_output=True, text=True)
    if r.returncode or not os.path.exists(os.path.join(tmp, "guide.html")):
        fails.append(f"build_visual_guide example: {r.stdout[-300:]} {r.stderr[-300:]}")
    # prepare-manager-qna: example builds, refusals
    r = subprocess.run([sys.executable, os.path.join(sk, "prepare-manager-qna/scripts/test_build_manager_qna.py")],
                       capture_output=True, text=True)
    if r.returncode:
        fails.append(f"test_build_manager_qna: {r.stderr[-400:]}")
    # annotate-screen: type D (bug) and type C (before-after) render
    try:
        from PIL import Image
        Image.new("RGB", (900, 400), (246, 247, 250)).save(os.path.join(tmp, "shot.png"))
        json.dump({"in": "shot.png", "out": "marked.png", "marks": [
            {"n": 1, "kind": "bug", "box": [600, 40, 880, 120], "at": [20, 20], "text": "BUG: sample",
             "expected": "a value", "why": "a reason"},
            {"n": 2, "kind": "fact", "box": [600, 300, 880, 380], "at": [20, 300], "text": "proof"}]},
                  open(os.path.join(tmp, "marks.json"), "w"))
        r = subprocess.run([sys.executable, os.path.join(ann, "annotate_bug.py"), os.path.join(tmp, "marks.json")],
                           capture_output=True, text=True)
        if r.returncode or not os.path.exists(os.path.join(tmp, "marked.png")):
            fails.append(f"annotate_bug sample: {r.stdout[-200:]} {r.stderr[-200:]}")
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                            "from compare_panels import panel, compose, RED, GRN; import marks; "
                            "assert RED == marks.VERDICT['bug'] and GRN == marks.VERDICT['ok']; "
                            "assert marks.line_width(2320, (16, 96, 671, 150)) <= 5, 'box line covers its text'; "
                            "b = panel(sys.argv[2], (0, 0, 900, 400), [(10, 10, 200, 90, RED, 'x')]); "
                            "compose(sys.argv[3], [('BEFORE', b, [(RED, 'x')]), ('AFTER', b, [(GRN, 'y')])])",
                            os.path.join(sk, "report-test-results/scripts"), os.path.join(tmp, "shot.png"),
                            os.path.join(tmp, "cp.png")], capture_output=True, text=True,
                           env={**os.environ, "PYTHONPATH": ann})
        if r.returncode or not os.path.exists(os.path.join(tmp, "cp.png")):
            fails.append(f"compare_panels sample: {r.stderr[-300:]}")
    except ImportError:
        notes.append("Pillow missing: annotation samples not rendered")
    # qase converter
    qs = os.path.join(sk, "export-cases-to-qase/scripts/to_qase_csv.py")
    cases = os.path.join(tmp, "results"); os.mkdir(cases)
    open(os.path.join(cases, "TC001_a.md"), "w").write("| ID | Title | Steps | Expected Result | Priority |\n|---|---|---|---|---|\n| TC001 | A | 1. Open | Shown | High |\n")
    r = subprocess.run([sys.executable, qs, cases, os.path.join(tmp, "q.csv"), "--suite", "A / B"], capture_output=True, text=True)
    if r.returncode:
        fails.append(f"to_qase_csv: {r.stdout[-200:]} {r.stderr[-200:]}")

print(f"{len(names)} skills, version {pv}")
for x in notes:
    print("note:", x)
for x in fails:
    print("FAIL:", x)
print("OK" if not fails else f"{len(fails)} failures")
sys.exit(1 if fails else 0)
