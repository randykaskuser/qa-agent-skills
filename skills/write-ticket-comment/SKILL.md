---
name: write-ticket-comment
description: Use when QA is about to post, draft or edit a comment on a Linear, Jira, GitHub or GitLab ticket - "comment on the ticket", "post the result on ABC-12", "update the ticket", "make the comment simpler", "add the screenshot to the comment" - or when another QA skill reaches its ticket comment step (test result, bug retest, test cases written, automation progress). Not for creating a bug ticket (use write-bug-report) or a full results page (use report-test-results).
license: "MIT"
---

# Write Ticket Comment

The one source of the comment format for every QA skill. A reader sees in ten seconds: is it good, where, and who must do what. Other skills decide **when** to comment and collect the facts. This skill decides how the comment looks.

## The shape

```markdown
**<Verdict in plain words. What is needed now, if anything.>**

<What it was tested with, in one line: record or account name, environment and build.>

- ✅ **[<App or site, page>](<page URL>): pass <for the condition it was seen in>.** <What the screen shows, literal text.>
- ❌ **[<App or site, page>](<page URL>): fail.** <What the screen shows.> <Why, with a link to the proof.>
- ⚠️ **[<App or site, page>](<page URL>): not tested.** <The reason.>

<marked screenshot>

**Question:** <mention> <one question or request>

**Next:** <what happens after each answer, or the next step>
```

1. **One bullet per place with its own result.** Name the app and the page, so a new reader knows which one it is ("New app, Events page"). A list and its detail page with the same result share one bullet, with a link to each. A place with no URL keeps its name without a link.
2. **A pass names its condition when another one can give another result:** the content size, platform, browser, width, theme or role it was seen in, for example "pass for a two-line title" or "pass as owner". An important condition that nobody checked gets its own ⚠️ bullet.
3. **Every link sits behind the words it proves.** The bullet's name links the page. "The change" links the merge request. "This line" links the code. "Design spec" links the spec.
4. **The question goes to the person who can decide it**: the product owner for wanted behaviour, the developer for code. Use the tracker's own mention (table below), so the person gets a notification. Plain `@Name` text notifies nobody.
5. **A line with nothing to say is left out:** no question, no `Question` line. Nothing pending, no `Next` line. No named record, or the first line already gives the build: no "tested with" line.
6. **❌ says what differs from the ticket.** When the ticket and the design disagree, link both and ask. Do not call it a bug until someone decides.
7. Sentences: one idea each, 25 words at most, active voice. Keep every "not checked", "may" and "not in production yet".

Unit test counts, build hashes and per-check detail go on the results page or in the chat reply. When a results page exists, add `**Details:** [results page](<url>)` as the last line.

## Example: test result

```markdown
**Not ready to leave QA. One decision is necessary.**

Test event: "[QA] Event 09 Priced Concert".

- ✅ **[Old app](https://old.example/events): pass.** The card and the [event page](https://old.example/events/901) show "From CHF 25.50". [The change](https://git.example/old/mr/797) is not in production yet.
- ✅ **[New app, old events list](https://new.example/app-events): pass.** The card shows "From CHF 25.50". The [event page](https://new.example/app-events/e1) shows "CHF 25.50" without "From", as noted on 10 Dec.
- ❌ **[New app, new Events page](https://new.example/events): fail.** The card shows no price. [This line](https://git.example/new/Card.astro#L96) from SHOP-41 removes it. The [design spec](https://git.example/design/events.md) does not mention a price.

![New app, new Events page: the card shows no price](new-events-marked.png)

**Question:** <user id="u-77" notify /> must the cards on the new Events page show the price?

**Next:** If no, we move the ticket to Ready for Release. If yes, we file a bug.
```

## The other comment types

Same shape, with a bold first line. Only these parts differ:

| Type | First line | Bullets | Image |
|---|---|---|---|
| **Test result** | `Ready to leave QA.` / `Not ready to leave QA. <what is needed>` | one per place | each ❌ marked |
| **Bug retest** | `Fixed on <env> <build>.` / `Not fixed on <env> <build>.` | one per place the bug was checked. Not fixed: then `Steps`, `Expected`, `Actual` | fixed: before/after. Not fixed: marked bug |
| **Test cases** | `**Test cases (QA, updated <19 Nov 2026>)**` exactly, with no verdict: reruns search for these words | `**[<case id>](<case url>): AC1.** <title> (P1)` with no ✅, because the case has not run yet. Gaps: `⚠️ **AC3: not tested.** <reason, or the conflict ticket that holds it>`, `❌ **AC4: no criterion.** <what is missing>` | none |
| **Automation progress** | `<Section> automated: <N> cases (<n> read-only, <n> write).` | one per environment: ✅ **testing: 6 of 6 pass.** One failure or more is ❌, with the case id and the bug link | none |

Automation progress puts the case ids, the linked merge request and the leftover count in the second line, where a test result names its record.

If this ticket already has a QA test-cases comment in another format, keep that format when you edit it and add only what it lacks.

## Screenshots

A ❌ the reader can see on screen gets a marked screenshot. So does a fixed bug.

1. **Already marked** for the bug ticket or the results page: use that same file.
2. **Not marked yet:** **REQUIRED SUB-SKILL:** use qa-agent-skills:annotate-screen. It owns every colour and shape.
   - ❌ fail or not fixed: type D (bug), `annotate_bug.py`: a red box with `BUG: <what is wrong>`, `Expected` and `Why`. Not decided yet: the caption says what the screen shows, without the word BUG, and `Expected` names the ticket's criterion.
   - ✅ fixed: type C (before-after), `compare_panels.py`: red Before, green After, the same crop from both screenshots.
3. Open the result. Each caption is true for the pixels in its box, and the image shows no personal data or tokens.
4. Upload it only when you post. In a draft, the image line holds the local file name. Put it under the bullets, with alt text that says what it shows. If you cannot upload, say so in the chat reply and give the file path.

✅ rows of a test result need no image: the link shows the page.

## Post

1. Read the ticket's comments first. Someone may have answered already, or changed the expected result.
2. **New or edit?**
   - New result (a new build, a new run, another section): a new comment. The earlier result stays as history.
   - Same result with a wrong fact, a clearer wording or a missing image: edit your comment.
   - Test cases: always edit the one that starts `Test cases (QA, updated`. Two or more: edit the oldest, list the others, and ask before you delete one. Nothing changed except the date: leave it.
3. **Permission.** The user asked to post, or gave the calling skill permission to: post it. Otherwise show the draft in chat and wait for a yes.
4. Read the posted comment back: no stray `**`, links open, images load, the mention is a real one. Fix it with an edit.
5. Give the user the ticket link. Say who was mentioned, and whether you added a comment or edited one.

| Tracker | Mention that notifies |
|---|---|
| Linear | `<user id="<user uuid>" notify />` in the comment body. Find the id with a user search |
| Jira | the mention node with the account id. In wiki markup `[~accountid:<id>]` |
| GitHub, GitLab | `@login`, the real login |

Two people match the name, or none: ask the user who it is. In Linear, write `**Question:** <user …/>`: close the bold before the mention. Bold that opens again right after a mention shows as stray stars.

## Common mistakes

| Mistake | Fix |
|---|---|
| One "Checked" bullet that lists every page | One bullet per place, each with ✅ ❌ or ⚠️ |
| "Pass on staging" with no app name | Name the app and page, and link it |
| Full URLs in the text, or a separate references list | Put each link behind the words it proves |
| A ❌ in the list, but the first line of a test result or retest sounds positive | The first line states the worst result and what it needs |
