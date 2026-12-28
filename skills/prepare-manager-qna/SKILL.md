---
name: prepare-manager-qna
description: Use when a tester must explain finished or running test work to a manager, client or meeting and wants to be ready for the questions - "my manager will ask how I tested this", "make a Q&A page for ABC-12", "prepare me for the review meeting", "what will they ask?", "quiz me on this ticket", interview-style practice on a ticket. Not for the results page itself (use report-test-results), a ticket comment (use write-ticket-comment), or explaining what a fix does (use explain-change-visually).
license: "MIT"
---

# Prepare Manager Q&A

One page the tester studies in ten minutes: how to do the test by hand, then the questions a manager will probably ask, each with a short answer to say aloud. It is private: it prepares the tester, it does not report to the manager.

**Core rule:** every answer is something the tester can prove or honestly does not know. A guess that sounds good is the answer that fails in the meeting.

## Steps

1. **Collect the facts:** the ticket and its comments, the results page, the test data, the build and device, what was not tested, who owns each open item. Note for each fact who saw it: the tester, or someone else. A fact nobody has goes in `gaps`, with the person who can give it. Do not fill it with a likely answer.
2. **Write `spec.json`** in the output folder, from `scripts/spec.example.json`. All fields: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/prepare-manager-qna/scripts/build_manager_qna.py --help`. If that path does not resolve, use the `scripts` folder beside this file.
3. **Build:** `python3 .../build_manager_qna.py spec.json out/index.html`. It lists every missing part and writes nothing until the spec is complete. Fix the spec, not the script.
4. **Look at the page** at desktop and phone width, and press "Hide answers". Do the hand test yourself once if you can: each link opens and each result in the table is what the screen shows.
5. **Publish it private**, or send the file. Give the tester the link and the one question to learn first.

"Quiz me": build the page, then ask its questions in chat, one at a time. After each reply, say what was right, what was missing and what was not proven.

## The page, top to bottom

| Part | What it is |
|---|---|
| Header | What to do now in three short steps, the ticket links, the status with its date, the facts to find before the meeting, and one real screenshot of a correct result |
| Test by hand | One sentence to say, then numbered steps from opening the app to comparing the result. Each page is a link. Then what must not be touched, if anything. Two tickets: one hand test each |
| What is correct | A table: each account, role or state, and what the screen must show. An expected result that no ticket confirms says "Not confirmed" |
| Questions | 8 to 14, in groups. The builder names the topics that must be there |
| When I do not know | One honest sentence to say |

## Writing the answers

- **Answer first**, then one reason. 45 words at most, in words the tester can say aloud.
- **`note`** is in the tester's own language: a hint, a warning or a word explained. It is not a translation of the answer.
- **Scope is part of the answer:** "fixed on testing", "on one phone and one emulator".
- **Said by someone else:** name them. "The backend developer says it is live. I did not check it."
- **Not known:** "I do not know that yet", then who does or when it will be known.
- **Not a pass and not a fail:** say so, and give the ticket that decides it.
- **Steps that the tester did in another way** (through the API, or with changed browser data): the note says so, because a manager can ask to see it.
- **Login:** say where the password is stored. Never write a password, token or client email on the page.

## Common mistakes

| Mistake | Fix |
|---|---|
| "How did you test it?" is answered with a summary | The hand test has steps the tester can do again in front of the manager |
| 20 questions | Keep the ones a manager asks. Put the other facts in the table or a note |
| "All checks passed" while some were not run | "17 of 20 passed, 3 were not run" |
| The picture shows a different build or account than the steps | Take the screenshot during the hand test |
