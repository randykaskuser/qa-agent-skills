---
name: explain-change-visually
description: Use when someone does not understand a fix or change on a website, mobile app or dashboard, or must check it by hand and asks what to look for - "what does this fix do?", "explain it simply", "how do I test this manually?", "what does wrong look like?", "I still don't get it". Not for running the retest (use verify-bug-fix), results of a finished run (use report-test-results), filing a bug (use write-bug-report), or a tour of an existing screen (use annotate-screen).
license: "MIT"
---

# Explain a Change Visually

One page with the same screen twice, wrong beside right, and under each the data that the screen used. The reader knows what wrong looks like before reading a step.

## Steps

1. **Read the code and the ticket.** Old and new code give the two rules and the inputs that make them differ (screen size, role, setting, data). The ticket and its comments give screenshots, setup and open questions. "After" is what the test build shows today; later commits may have changed it.
2. **Get real values.** Call the API or measure the element in the test environment. For a layout fix the data is the position, size or style that moved. Nothing to run? Use the values in the code and say so in `source`.
3. **List the situations.** One switch option per situation, including those where the fix changes nothing. At most two switches.
4. **Write `spec.json`** from `scripts/spec.example.json` (website, app and dashboard). All fields: `python3 scripts/build_visual_guide.py --help`.
5. **Build:** `python3 scripts/build_visual_guide.py spec.json page.html`. It lists what is missing and writes nothing until that is fixed.
6. **Look at every switch option**, at desktop and phone width. Publish privately, or send the file.

## The page, top to bottom

| Part | What it is |
|---|---|
| Headline, lead | The check as one question, then the rule in two short sentences, in words from the screen |
| Takeaway | What differs in this situation, or "The fix changes nothing here" |
| The pair | Before left, after right. The whole screen, with one marked element and its real value or size |
| Facts | Up to three values that decide right or wrong |
| Data | What each version reads, with that line highlighted. One API response: the same on both sides |
| Steps | The data, then the screen. One action per line; right and wrong output side by side |
| Looks wrong, but is fine | What a tester would report by mistake |

The marked element uses qa-agent-skills:annotate-screen type B (explain-change): the neutral EXPLAIN colour, never red or green, because a mark here says "this changed", not "this is a bug". The builder reads the colour from that skill. Right and wrong are said by the side headings, not by the mark.

Two screenshots of the same screen in the same app: `image` frame. Otherwise draw it, with `layers` and its `zoom` when something overlaps, is cut off or moved. A wrong state that never shipped is headed "Example of a bug".

## Per platform

| | Frame | Where to check the data | Easy to miss |
|---|---|---|---|
| Website | `browser`, `phone` | DevTools: Network, then Elements | Reload after a width change; docked DevTools narrows the window |
| Mobile app | `phone`, `tablet` | Proxy (Proxyman, Charles), device log, Appium Inspector | Which build has the fix (`version`); what a simulator cannot show |
| Dashboard | `dashboard` | Form: the request on Save, then the response after a reload. List or chart: its response | A saved setting shows elsewhere: add that site or app as a situation |

## Still not clear to the reader?

Cut: fewer numbers, one example, a larger marked element, their language (`languages`).
