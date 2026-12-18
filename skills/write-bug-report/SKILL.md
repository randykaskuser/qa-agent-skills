---
name: write-bug-report
description: Use when a confirmed bug must become a ticket in Linear, Jira, GitHub or GitLab — "file a bug for this", "draft a bug report", "write this up as a bug" — or when an existing bug ticket is too long, hard to follow, has plain screenshots, or is missing the page and API links. Not for retesting a fixed bug (use verify-bug-fix), a whole run's results (use report-test-results), or testing a ticket (use test-a-ticket).
license: "MIT"
---

# Write Bug Report

A bug ticket is five short sections and marked screenshots. The developer sees the fault, opens the exact page or API call, and starts work.

## Before writing

1. Reproduce it now, on the stated environment. Save the page URL, the API calls behind it, and a screenshot.
2. Find the reference: the spec line or an environment where it works, with a record in the same state. Screenshot that too.
3. Search the tracker for a duplicate.

## The ticket

Title: `[BUG] <where>: <what the user sees> (<cause, if proven>)`. The body is exactly this:

```markdown
**Steps**
1. Open [<section › page › record name>](<full page URL>) (ID <id>). Record deleted after the test: link its list page
2. <click or type: one action per step, with the record name and ID>

**Expected** (<source: ticket or spec ID, screenshot 2>)
- <what the screen shows, literal values>

**Actual** (screenshot 1)
- <what the screen shows, literal text>
- <scope: how many records or tries>

**Cause** <add "(not confirmed)" if you did not prove it>
<1–4 sentences, with the ticket, branch or commit that proves it>
| API | <broken env> sends | <client> needs |

**Evidence**
**1. <env> (bug)**
<image>
Where:
- Page: <full URL>
- API: `GET <full URL with query>` <one line for each call named in Cause>

**2. <env> (reference, works)**
<image>
Where: <same two kinds of line>

**Found by:** <test case ID>
```

- Cause unknown: the section is one line, `Unknown. <what was not checked>.`
- API calls not captured: `API: not captured`.
- No working environment: leave out screenshot 2. The spec line is the reference.
- Cause is not about an API: leave out the table.
- No test case found it: leave out Found by.

Fix ideas, release risk and impact go in your chat reply, and the user decides what to pass on. Priority, team and related tickets go in the tracker's own fields.

## Sentences

Simplified Technical English, after [asd-ste100-skill](https://github.com/danyuchn/asd-ste100-skill):

- One idea per sentence: 20 words at most in steps, 25 elsewhere.
- Active voice, simple tenses, no semicolons.
- One name per thing, the name on the screen.
- Keep every "not checked" and "may". They are facts.

## Screenshots

Mark every screenshot before it goes in the ticket. Each mark is a numbered box with a caption beside it:

| Colour | Caption | Use |
|---|---|---|
| Blue | `Total refunds: 1` | A second spot on the screen that proves the fault. No such spot: no blue mark |
| Red | `BUG: the refund is not listed` | The fault |
| Green | `OK: the refund is listed` | The same spot on the reference |

Under each red caption add two smaller lines: `Expected: <literal value>` and `Why: <cause in one line>`. Leave out `Why` when the cause is unknown. The same spot has the same number on both screenshots.

**REQUIRED SUB-SKILL:** mark them with qa-agent-skills:annotate-screen, type D (bug): `python3 ${CLAUDE_PLUGIN_ROOT}/skills/annotate-screen/scripts/annotate_bug.py marks.json` (`--help` shows the format). That skill owns the colours and shapes, so the same bug looks the same here and on a results page. Open each result. Check that every caption is true for the pixels in its box and that no mark hides a value.

## Filing

1. Show the user the draft and the marked screenshots. File it when they say so.
2. Upload the images, create the ticket, then read it back: images load, links open, related tickets are linked.
3. Reply with the ticket link, then the fix idea and the release risk in one line each.

## Common mistakes

| Mistake | Fix |
|---|---|
| The reference record is in another state, such as a skipped job | Use one in the same state as the broken record |
| Two bugs in one ticket | One ticket per bug |
| Step 1 names the page in words, and its URL is only under Evidence | Link the page in step 1: `Open [Imports › RSS feeds › Feed 03](<page URL>) (ID 6)` |
