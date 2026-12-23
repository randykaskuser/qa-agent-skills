---
name: report-test-results
description: Use when a test run, platform comparison or exploration is finished and its results must be read or trusted by someone who was not there (PM, developers, another tester), or when another QA skill (test-a-ticket, consistency-check, explore-app-without-spec, verify-bug-fix) calls for a results page or before/after image. Not for running a bug retest itself (use verify-bug-fix). Not for test cases, coverage pages, code review or CI reports that already have their own format.
license: "MIT"
---

# Report Test Results

One light-theme page that answers, in this order: is it good, what was judged against, what happened to every item, what proves it, what was tested, what is still open.

## Steps

1. Read `python3 ${CLAUDE_PLUGIN_ROOT}/skills/report-test-results/scripts/report_test_results.py --help` and `scripts/spec.example.json`. If that path does not resolve, use the `scripts` folder beside this file.
2. Fill `spec.json` next to the screenshots, using the row for your run type:

| Run (`run`) | columns | one row per | figure per | table |
|---|---|---|---|---|
| Ticket test (`ticket`) | `Seen on <env>`, and `expected`, `kind` and `links` on every row | checklist item | failed item, with its repro card | test data and how it was left, with `links` |
| Platform comparison (`comparison`) | the platforms | compared item | differing item, panels side by side | records tested |
| Permission test (`permission`) | menu, route, API, after re-login | case | failed case | actors and restored state |
| Exploration (`exploration`) | `Observed` | behaviour, question, anomaly | anomaly | areas explored |
| Fix retest (before/after) | `retest`: Check, Before, After | check, per ticket | — (each check carries its own crops) | — |

   For a ticket test, every row and every `retest` check carries:
   - **`kind`:** `change` for what the ticket changes, `regression` for what must keep working. The page colours them apart. `kind_label` renames the tag, e.g. the ticket id or a translation.
   - **`links`:** where the reader checks it by hand, one per surface the check looked at: `[["Dashboard", url], ["Web", url]]`. The record's own page, not a list the reader has to search.
   A ticket test also tells the reader how to set up its test data again, so someone can repeat the run: a `sections` entry with `collapsed: true` and `parts`, one part per step (the page and its link, a table of each field and the value picked, publish or push steps with who they affect, where to submit as a visitor). Write dates relative to the day of the run ("yesterday", "one year from today"), since fixed dates go stale. A run that only read existing records says so in `no_setup` instead.

   **A ticket test page must have this format** (`scripts/spec.example.json` is a full example). The script refuses a `run: ticket` spec without the parts marked *(checked)*:
   - **Lead:** short. Sentence one is the verdict with the count ("Not ready yet: 3 of 5 checks pass, 1 failed, 1 not run."), sentence two what the reader decides, then environment and date.
   - **Stats:** 4 or 5: passed, differ or failed, not run, then checks per ticket ("SHOP-28 checks: 3"). With three or more tickets, one stat per ticket may take it past 5.
   - **`tickets`:** one card per ticket tested, first on the page *(checked)*.
   - **`kind_label`:** the ticket id on every `change` row and check, so the tag reads "SHOP-28", not "Change" *(checked)*. A change from two tickets reads "SHOP-28 + SHOP-31". `regression` rows keep the plain tag.
   - **Headings and column:** "All checks" and "Before and after" (the script's defaults for a ticket run), the column "Seen on <env>" ("Seen on staging"). In a second-language spec, set `headings` and the column in that language.
   - **`retest`:** a Before/After block for the checks that passed *(checked)*, one entry per ticket, titled "<ticket title>: the checks that passed". Crop each image tight to the part that changed: the button, the field, the picker, never the full page. Before comes from the developer's screenshots of the old build in the ticket comments; with no screenshot, Before says in words what happened ("Save stayed clickable and saved without the edit"). `regression` checks show the record before the action (Pending, then Published). The header pill reads "<n> checks passed" by default, because the block shows only the passed checks, not the whole ticket; set `pill` to word it differently, and translate it in a second-language spec.
   - **No screen at all:** when no passed check has a screen (an API-only run) or no change check passed, leave `retest` out and say why in `no_retest`.
   - **Second language** (`--alt`, step 4): required when the team reads another language than the tracker. Take it from the project's notes (`CLAUDE.md`, `AGENTS.md` or the README: a line such as `report_language: Bahasa Indonesia`); without that line, use the language the user writes to you in when it differs from the tracker's; otherwise one language. Name the language and how you chose it in the hand-over.

   For a fix retest, fill `retest` (one entry per ticket; `rows` may be left out):
   - **Header:** ticket id and `title` copied word for word from the tracker ticket, then the "QA passed" pill. Passed retests only; verify-bug-fix handles a fix that still fails.
   - **`sub`:** environment, date, and the viewer and event timezones when they matter.
   - **Rows:** in the order the user does them.
   - **Before:** the bug in red: what the user saw at that step before the fix, from the bug report or what the bug caused there. When the bug stopped the user reaching the step, say so ("Couldn't get here: the code came back"); "No … before" for something new. Reuse the earlier bug-report proof image as `before_image` when one exists, keeping its marks.
   - **After:** the retest in green, with a crop of the retest screenshot as `after_image`. A check the user sees on screen needs a sharp screenshot; text only is for evidence with no screen, such as an API response.
   - Crop the same region from both screenshots, only the part that changed: no full-page shots, no sidebars or personal data. Before and After render at the same width, so equal crops line up. Mark the after crop with a `GRN` box (type C, step 3) when the change is small.
   - `comment`: one line, the verdict that goes with the PNG. It is the first line of the ticket comment (qa-agent-skills:write-ticket-comment).
3. **REQUIRED SUB-SKILL:** mark every screenshot with qa-agent-skills:annotate-screen, which owns the colours and shapes. Two of its types apply here:
   - **Type C (before-after)** for the Before/After crops and the comparison panels: `panel`, `compose`, `RED`, `GRN`, `AMB` from `compare_panels.py` (this folder re-exports annotate-screen's).
   - **Type D (bug)** for the figure of every failed or differing row: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/annotate-screen/scripts/annotate_bug.py marks.json`, the same marks the bug ticket gets from write-bug-report. When that ticket's marked image exists, reuse it as the figure's `image`.

   No personal data or tokens in an image or in `evidence`.
4. Build; add `--png` for a fix retest. When the team reads another language than the tracker (see the ticket-test format above for how to tell), write the tracker's language first and the user's in a second spec, and build with `--alt <second spec>`: one page with a language switch, the first spec as default. Each spec needs `language` ("English"). It also writes `<id>-before-after.png` (light theme, plus its HTML) per ticket next to the page, rendered with headless Chrome. Post each PNG on its ticket: **REQUIRED SUB-SKILL:** use qa-agent-skills:write-ticket-comment (type: bug retest). The script writes nothing until every red cell names its source and every figure has a date and proof; fix the spec, not the script.
5. **Review before handing over, every run type.** Give a fresh subagent only the page text (or, for a fix retest, the PNG) and the ticket text, not your reasoning; with no subagent, read it yourself as the reader would. It writes down its answers to the five questions in "The page contract" below, from the page alone, and quotes every word it does not understand. Any "can't tell" or unexplained number is a fix. For a fix retest it also checks each PNG:
   - the title is the ticket's title, word for word;
   - rows are in the order the user does them;
   - each image shows exactly what its cell says, on the right record;
   - every image is sharp at full size and has no personal data;
   - every Before says what happened before.

   Fix the spec or retake the screenshot, rebuild, and review again until every answer is on the page. When a shot cannot be retaken, tell the user before posting: weak proof does not change the verdict, it holds the post until a retake or the user's go-ahead. The PNGs and their comments are what you hand over; publish the page only when asked.
6. Otherwise, open the page once, then hand it over:
   - **Artifact tool available:** publish it private; the link goes in the `Details` line of the ticket comment (qa-agent-skills:write-ticket-comment). On a rerun, republish to the same URL. A private page does not open for the tracker's readers: tell the user to share it before they rely on the link.
   - **No Artifact tool:** build again with `--pdf` and attach the PDF to the tracker comment. Trackers preview a PDF inline; an HTML file has to be downloaded.

## The page contract

A reader who was not there answers five questions from the page alone. Fill the spec so each answer is on it:

1. **What happened, and what do I do?** `lead`: sentence one is the verdict (ready or not, the count); sentence two is what the reader must do or decide ("approve 2 tickets, answer 2 questions", or "nothing"). Then build or environment and date.
2. **What do the numbers count?** Each stat counts a real thing that its label names: "Bugs filed", "Need a decision", "Contests run", not table rows. Numbers that should add up do; when two rows share one bug, the stat's note says so.
3. **Which ticket covers what?** Once tickets exist, their cards come first, and every row and figure a ticket covers names it as "TICKET #n" (n = the bug's number in that ticket; the ticket id alone when its bugs are not numbered). A row no ticket covers says why, for example "none: needs a decision".
4. **Are the words mine?** Name rows and figures by what the user sees, in plain words. Internal codes (B1, W9, "lead 3"), record IDs and environment codenames stay off the page, or are explained once where they first appear. `rule` names the criteria, not the person who asked for a check.
5. **What is still open?** `open` lists every action or decision someone other than the tester must take, each with who: questions for developers, the proposed standard for each observed difference, checks not run. The tester's own follow-ups (cleaning up test data, moving the ticket) go in the chat reply, not on the page. With nothing left for the readers, leave `open` out.

Blocked and not-run items are rows too, so the totals match the checklist. A check that no environment can produce and that the developer's automated tests cover is not on the checklist (test-a-ticket), so it is not on the page: no row, no section. A question for developers is a `b` row, reworded with `legend` ({"b": "question or not checked"}); an item that does not exist on one platform gets an `n` cell, "Not on this platform". Anything else the reader needs goes in `sections`; never edit the built HTML, because the next build loses it. Reference the reader opens on demand, such as how to set up the test data from scratch (where to create it, what to pick in each field, with links), goes in a section with `collapsed: true` and `parts`.
