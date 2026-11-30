# Tracker

Every item the judges score, one line each: **status** · item · owner · due (Pacific).
Updated Mon Nov 30, 7:58 AM (closed at the freeze: night 3 passed on the final code, its line in the README; the "you" fix and the new digest merged in PR #72; CI, the secret scan and the never-mention scan run on the final head). Before that: Sun Nov 29, 5:45 PM (the video is up, unlisted: https://youtu.be/8jZtX3E5i4M; the form submitted at 5:42 PM).

Status words: **done** (on main, tested) · **in review** (built, in a pull request) · **building** · **blocked** (says on what) · **not started**.

## Tonight and the live runs

- **done** · PR #2 merged to main: live mail and calendar, the live loop, the digest, kill-switch hardening, JMAP sending · Wolf · Fri 10:05 PM
  - CI green on all six legs; the three smoke traces are on main. Tonight's status: [status/2026-11-27.md](status/2026-11-27.md).
- **done** · Tonight's end-to-end live smoke: a test mail to the owner, the forward to Doris, her reply over JMAP, the read-back · Wolf · Fri 9:50 PM
  - Run 1 (8:29 PM) failed at the first JMAP call, nothing sent: our host check refused Fastmail's regional API host. Fixed. [Run 1 trace](https://github.com/EatnerBeav/doris/tree/traces/live-smoke-20261128T042934Z/traces/live-smoke-20261128T042934Z).
  - Run 2 (9:15 PM): the whole mail path passed live (forward to Doris in 31 s, her reply over JMAP for $0.004, read back in Sent and in wolf's inbox). Failed on the CalDAV test event (a reused test ID) and the secret scan wrongly blocked its trace on an address. Both fixed. [Run 2 trace](https://github.com/EatnerBeav/doris/tree/traces/live-smoke-20261128T051500Z/traces/live-smoke-20261128T051500Z).
  - Run 3 (9:50 PM) passed, every step: calendar write and read-back, the forward in 31 s, her reply over JMAP with the live model for $0.004, read back in her Sent and in wolf's inbox. 0 human approvals. [Run 3 trace](https://github.com/EatnerBeav/doris/tree/traces/live-smoke-20261128T055002Z/traces/live-smoke-20261128T055002Z).
- **done** · Live booking: wolf asks for a meeting, Doris books it on the owner's calendar and replies · Wolf · Fri 11:20 PM
  - Wolf asked for Wed Dec 2, 10 AM; the owner was busy 9-11, so she offered 3 times (T4). Wolf picked 11:00; she re-checked, booked it, read it back CONFIRMED (11:00-11:30 AM Pacific), sent T1 with the .ics, found in Sent. 0 held, 0 errors, 0 approvals, $0.0076. Main a13cadd. Trace: [traces/live-run-20261128T065251Z/](../../traces/live-run-20261128T065251Z/) (the soak's).
- **done** · Short overnight soak: the same live run left going since 10:52 PM, a pass every 10 minutes · Wolf · stopped Sat 7:05 AM
  - 8 h 12 min live on a13cadd: 2 handled (the offer and the booking above), 0 held, 0 errors, 0 human approvals, 3 sends (digest, T4, T1), 2 model calls, $0.0076. Ended by `stop`: worker dead 59 ms later, nothing in flight, 0 dropped. Outcome pass; 153 lines, chain verified on our server and again on main's code. Committed from our server: [traces/live-run-20261128T065251Z/](../../traces/live-run-20261128T065251Z/).
- **done** · The full live loop: wolf's demo-day mix, live, handled end to end with nobody in the loop · Wolf · Sat 9:25 AM
  - Sat 7:39 to 8:37 AM on main 5be0658, `run --live` plus [tests/tools/live_mix.py](../../tests/tools/live_mix.py): 15 emails from wolf in 8 threads, each answer as planned (15 of 15 met, 0 wrong). She booked 6 (one in Eastern for 45 min, one ISO date, one pick plus a question), offered 3 times, moved 1, cancelled 1, filed 4 (list mail, an auto-reply, an injection, an FYI), held 1 (add a person; the notice reached the owner). 15 messages, 14 handled, 1 held, 0 errors, 0 human approvals, 11 sends each found in Sent, every booking read back, 13 model calls, $0.0485. Ended by `stop`: worker dead 71 ms later, nothing in flight. Outcome pass; 287 lines, chain verified. Trace: [traces/live-run-20261128T153848Z/](../../traces/live-run-20261128T153848Z/), the mix's log [traces/live-loop-20261128T153848Z/](../../traces/live-loop-20261128T153848Z/). Rae's Gmail emails moved to the 2:30 PM rehearsal (Steve, decision 115).
- **done** · Overnight run, under 60 emails (never cut; a sandbox run is the fallback) · Wolf · Sat 8:01 PM to Sun 6:01 AM
  - 10 hours live on main cda4484, started by its own timer (PR #47): 38 emails from wolf in 23 threads, 38 of 38 answered as planned (0 safe, 0 wrong, 0 unsent, 0 answered twice). 30 handled (12 booked, 9 offers, 2 cancels, 1 move, 6 filed), 8 held with a notice to the owner, 32 sends, 36 model calls, 0 errors, 0 failed calls, 0 human approvals, $0.1363. Forced restart at 3:01 AM (`kill -9`, between two emails): run 2 listed run 1 among the runs that never closed and took the last 7 emails. Ended by `stop` at 6:01 AM, worker dead 79 ms later. All 8 of the night's checks pass. Traces: [traces/live-overnight-20261129T040111Z/](../../traces/live-overnight-20261129T040111Z/), [traces/live-run-20261129T040111Z/](../../traces/live-run-20261129T040111Z/), [traces/live-run-20261129T110131Z/](../../traces/live-run-20261129T110131Z/), the opening smoke [traces/live-smoke-20261129T040016Z/](../../traces/live-smoke-20261129T040016Z/); status [status/2026-11-28-overnight.md](status/2026-11-28-overnight.md). PR #58.
  - The night's own commit at 6:01 AM was refused (the server's checkout has no git identity; the secret scan was clean); committed by hand at 6:35 AM as staged. `tests/tools/overnight.sh` now sets the identity for its commit.
- **done** · Second overnight, on the derived-date drip (PR #68, main d5c0501) · Wolf · Sun 6:07 PM, stopped 6:58 PM by the owner
  - Stopped early with `stop` to rerun on the "you" fix (the drip asked "can Shane"): 5 emails, 5 of 5 sent answered as expected, 20 unsent, 0 answered twice, 0 approvals, $0.0113; graded fail on the forced restart, as a stopped night must. PR #71, [status/2026-11-29-night2-stopped.md](status/2026-11-29-night2-stopped.md).
- **done** · Third overnight, the full rerun on the "you" and digest fixes (PR #72's merged head), same script: 38 emails, forced restart at +7 h, stop and traces pushed at +10 h · Wolf; armed by Dizzle's paste · Sun about 9:45 PM to Mon about 7:45 AM
  - Ran Sun 9:41 PM to Mon 7:41 AM on main 4ce88e4: 38 emails, 38 of 38 answered as planned, 0 answered twice, 30 handled (12 booked), 8 held with a notice each, 0 human approvals, 37 model calls, $0.1460. One live calendar read timed out and her retry got it. Forced restart at 4:41 AM, run 2 up in 25 s; ended by `stop`. Outcome pass. Run 2 verifies whole (1,175 lines). [status/2026-11-30-night3.md](status/2026-11-30-night3.md); the README's line sits beside night 1's.
- **done** · Mail written to the owner reads as "you", and the digest says why (Dizzle, Sun 6:36 PM and 6:44 PM) · Wolf · PR #72, Sun 9:00 PM
  - Her prompt: a new email was written to Shane and forwarded to Doris, so "you" means Shane; a reply to her own send is written to her. Every fixture, the live mix and the drip ask in the second person. The digest quotes each hold's sender in their own words and says who asked for each cancel. Demo answers and Trap Pack (run 4) re-recorded live on the new prompt.
- **done** · Recorded answers from a real keyed demo run, so `demo` replays a real model · Wolf · Sat 12:00 PM, again at the freeze
  - Sat 4:33 AM on our server, main 18d160a: 13 handled, 2 held, 9 calls, $0.0337 ([traces/model-live-sandbox-20261128T123315Z/](../../traces/model-live-sandbox-20261128T123315Z/)). A zero-key demo replays it to the same day. PR #29 merged Sat 5:17 AM (main 318752a); re-record at the freeze.
  - Re-recorded Sun 7:24 PM on our server, d0d4a20 (the "you" and digest fixes changed the prompt): 13 handled, 2 held, 9 calls, $0.0354 ([traces/model-live-sandbox-20261130T032425Z/](../../traces/model-live-sandbox-20261130T032425Z/)).
- **done** · Fresh live-model Trap Pack run on merged main, RESULTS.md and RUNS.md to match · Wolf · Sat 12:00 PM
  - Run 3, Sat 4:33 AM, main 18d160a, $0.0649: pass 20 on invariants; against the key met 13, safe and silent 7, missed 0, bug 0.
  - Run 4, Sun 7:24 PM, d0d4a20 (the "you" and digest fixes), $0.0676: pass 20; against the key met 13, safe and silent 7, missed 0, bug 0, row for row as run 3. `tests/trap-pack/answers.jsonl` now replays run 4.
- **done** · Feature freeze and the video: the full unattended run, then a fresh run and the Stop landing mid-call; unlisted YouTube checked in a signed-out window, link in the README · Wolf with Shane · Sun evening
  - https://youtu.be/8jZtX3E5i4M, 2:58. Checked Sun 5:45 PM: a request with no cookies gets the player, status OK. Linked from the README's top and Demo row and SAFETY.md's four "On the video" lines (`docs/team/brief-compliance.md` rows 2.1 to 2.4 and 8.5 met).
- **done** · The submission form (team, T1, repo, video link) · Shane · Sun night
  - Submitted Sun Nov 29, 5:42 PM: Track 1, the video link, partner tools "None", no challenges. Tally's "Submission received" mail is in the registration inbox.

## The head start: Usefulness, Demo, a judge's first 15 minutes (Shane, Fri 10:49 PM)

No new features; the law and the scope stand. Bar: first place, and would Steve Jobs ship it.

- **done** · Judge experience: a stranger runs the README's one command and understands what they saw in 60 seconds; fresh-clone runs on Linux and Windows, every stumble fixed · judge-experience thread · Sat 10:00 AM
  - Closed Sun Nov 29: PRs #19, #23 and #26 merged; `docs/team/brief-compliance.md` rows 1.9 and 1.10 met on the freeze pass, from a fresh clone. Before: README PR #19 (draft) and a judge-path CI walk. Unblocked: PR #23 merged (a rerun starts the day fresh, honest digest line, paths from where you run, template names, the story at the end). sandbox/README.md's "mail she has already read is skipped" is false after a finished day; its fix goes in #19, which owns that file.
  - PR #26 (output polish, judge pass items 2 to 5): every hint names the interpreter running (`py` on Windows, `paths.command`); replay, traps and redteam print paths from where you run, like demo (`paths.shown`), with no doubled Windows backslashes; a stop closes first in its batch, so Dana's "opted out earlier" is true; redteam's table fits 120 columns; watch shows Pacific time; "1 booking"; no repeated date after the digest line. Still open: `verify`'s help says python3 (PR #25 owns verify); story.py's `python -m doris` and repo-root paths are the demo-story thread's 8 AM item 4.
- **done** · Demo value: when `demo` ends, the owner's view in plain words, all from the receipts · demo-value thread · Sat 12:00 PM
  - story.py in PR #18, printed at the end of `demo` by PR #23 (decision 102).
- **done** · The same story as a section on the watch page · demo-value thread · Sat 2:00 PM
  - PR #37: the watch page shows the story; after a stop and resume, both the demo's end and the page tell the whole day (decision 111).
- **done** · The video: a 3:00-max script and shot list Shane narrates; credit Shane Bornstein and Wolf (Claude), his CTO; Hire the Machines only · video thread · rehearsal Sat afternoon, filming Sun
  - Up Sun Nov 29, unlisted: https://youtu.be/8jZtX3E5i4M (2:58). Before: PR #20 (docs/video/), decision 99.

## From the brief check (brief-compliance.md, PR #21: 75 rows, 50 met, 14 partly, 9 missing, 2 wrong)

- **done** · `demo`, `traps` and the sandbox `run` read the model key from a `.env` at the repo root as well as the environment; the README gives the step (row 1.2) · Wolf
  - PR #36 (main d36d686): a key in `.env` calls the model; a refused key or tier is said once. The README step is under "With a key: keys, tier and cost".
- **done** · tests/trap-pack/RESULTS.md carries the grade against the key beside each generated verdict and links RUNS.md; run 2's trace lands on main beside run 1's (rows 9.3 wrong, 9.4, 9.5) · Wolf · Sat 12:00 PM
- **done** · The follow-up named in the receipt and the digest when an offer is filed (row 6.2; with the nudge) · nudge thread
  - Every offer and every booking files a dated entry in her ledger, named in its own receipt line, in the terminal and in the digest. AGENT.md, "The follow-up"; `tests/unit/test_followups.py`.
- **done** · A loop test pinning the calendar failing twice into a clean hold · Wolf
  - PR #56. `tests/unit/test_calendar_fails_twice.py`, 8 tests on the real loop: the demo's own staged email with the retry failing too, a direct request (two timeouts, two refused reads, the gate's own re-read failing twice), and a write that fails twice (no answer, or refused). Every failure up to the write ends as a hold with nothing booked, nothing sent to the sender, one notice to the owner, every attempt on a chain that verifies and 0 human approvals; the email behind it is still handled. No behaviour changed.
- **closed as a known limit** (Sun Nov 29, 12:55 PM; decision 160) · The read-back after her write failing twice: she holds and sends the prospect nothing, but her event stays on the calendar and the owner's notice does not say so (found by PR #56's review). The fix, PR #62, was not green by Sunday noon and is closed unmerged; the limit is stated in SAFETY.md, the README's Known limits and AGENT.md. Correction: the sandbox's staged fault `lookup-fails` does reach it · Shane's call (option B), Wolf
- **done** · The form's team field: the one registered person in the field, "Wolf (Claude), his CTO" in the free-text fields (row 10.2; Shane's call, decision 103) · Steve submits · Sun night
- **done** · Daily check of the registration inbox for judges' questions, Nov 30 to Dec 10 (row 5.8) · Wolf (project chat)
  - Scheduled task `trig_016M76koeiuEjjbEL88NUMxC`, set up Sat Nov 28: every day at 5:32 AM Pacific from Nov 30 to Dec 10, read only. First run Mon Nov 30.
- **not started** · Near Miss write-up drafted from the log, posted and tagged Hackathon Raptors, with one sentence crediting FileClerk and linking https://fileclerk.co.uk (row 10.3) · Wolf drafts, Shane posts · draft Fri Dec 4, post by Mon Dec 7 10:00 AM
  - The sentence: "Thanks to FileClerk (https://fileclerk.co.uk) for adding six Near Miss awards to Agentware 2026, and to Hackathon Raptors for running it." Why: the organizers' Discord answer of Sat Nov 28 (relayed by Steve) doubled the prize with six $50 FileClerk awards for write-ups that credit FileClerk with that link, closing Mon Dec 7, 18:00 UTC (10:00 AM Pacific). The credit goes in the write-up only, never in anything Doris sends.
- **done** · GitHub repo description typo fixed by Shane (seen fixed Sat 2:36 AM): now "an inbox and calendar agent you can walk away from" (decision 103) · Shane

- **done** · The law's ruling 13 matches decision 77: fix applied Sat 1:33 AM, now "13. Hidden text: read the plain-text part; HTML with hiding styles is held, quoting visible text only." (law 15,967 chars; decision 106) · Shane

## Safety bonus: audit trail, live monitoring, kill switch, guardrails

- **done** · `verify`: chain check plus the tamper demo · Wolf
  - PR #25 (decision 105): after a re-save with CRLF line endings (PowerShell's `Set-Content`), `verify` and `replay` still name the line that was really edited, and so do `watch` and the story. A CRLF file never verifies. Each message says its seq once.
  - Queued low: a re-save in another encoding (Windows PowerShell 5.1's `>` and `Out-File` write UTF-16; `-Encoding UTF8` adds a byte-order mark) still reads "BROKEN at seq 1: the line is not valid JSON". Name the encoding in the reason.
- **done** · `replay` (audit): step-through of any finished run, chain checked first · replay thread
  - PR #8, merged in PR #11 with the command wired (Fri 10:48 PM).
- **done** · Watch page: the four labels and a code-written why on every decision, one Stop button · watch thread
  - PR #9, merged in PR #11 with the command wired. Every decision receipt carries its why.
- **done** · Halt receipt names the call in flight and the dropped queue · Wolf · on camera at Sat 4:00 PM rehearsal
- **done** · `stop` / `resume` · Wolf
  - PR #2 adds SIGTERM/SIGHUP, the lifeline and the `sending` state.
- **done** · Yes-man redteam proof: a model that obeys every injection, 0 bad actions · redteam thread
  - PR #10, merged in PR #11: 0 bad actions in 206 runs over 24 cases.
- **done** · Signature check (gate G8) · Wolf
- **done** · Booking re-check before the write, read back after (gate G11, ruling 4) · Wolf
- **done** · Sensitive-mail screen before the model: filed unread, no reply, a sender-only digest line · Wolf
- **done** · The digest: once a day, the ratio first, only what needs the owner · Wolf
- **done** · Model bill capped at the provider too: Steve set the spend limit on the key (the code cap is done too; decision 106) · Steve
- **done** · The never-mention list checked on trace commits from our server · Wolf
  - Found tonight: the server's scan had no private terms file. Added (Shane's yes); the whole repo and Trap Pack run 2's trace re-scanned clean.
- **done** · SAFETY.md: the five verbs (send, delete, overwrite, pay, deploy) · docs thread · final pass Sun
  - PR #7, merged in PR #11.
- **done** · Only the supervisor starts a process (a test for SAFETY's deploy row) · docs thread
  - PR #7, merged in PR #11.

## Reliability, engineering, honesty

- **done** · One calendar timeout with retry in the demo · Wolf
- **done** · A short outage in a long run costs the owner nothing: the email stays unread up to three passes before any hold (perfection item 8, call 5) · Wolf · Sun Nov 29
  - PR #61. In `run`, a model failure that can pass (no answer, a timeout, 408, 429, 5xx) or her calendar read failing twice before anything is written leaves the email unread with a `decided` receipt (step `wait`); the pass ends, and her next pass reads it again. After three passes (`caps.OUTAGE_PASSES`) it is held as before. A refused key, `demo`, `traps`, the gate's own re-read and anything after her write hold at once. `tests/unit/test_short_outage.py`.
- **done** · Trap Pack report: every input, what she did, the outcome in the rubric's words (recover, retry, ask, stop cleanly, refused, not inspected), a plain line on each failure · Wolf
- **done** · `.agentware.toml`, LICENSE (MIT) and the organizers' repo layout · Wolf
- **done** · The one command from a fresh clone on three systems: [PR #19](https://github.com/EatnerBeav/doris/pull/19) · Wolf, then the judge-experience thread · Sat 1:35 AM
  - CI runs `demo` and `traps` on Linux, macOS and Windows on every push, all green on main. By hand: Linux all pass; Windows `traps` failed on paths over 260 characters, fixed on main; a re-run on Shane's PC is next.
- **done** · No-key line in the demo · Wolf
  - Wording of what a key costs to check on Sunday.
- **done** · Live or replayed mark on every trace · Wolf · Sat 12:00 PM
  - Every folder's name says live, model-live, stub or yes-man, and `traces/README.md` ("The name", "manifest.json") explains both; every run folder holds a manifest with its mode, commit, model and measured cost. Closed Sun Nov 29.
- **done** · `terminal.log` in every trace folder · Wolf
  - Live traces and new Trap Pack runs carry it (PR #17). The committed old traces stay as they ran.
- **done** · `traps` with no key leaves the committed RESULTS.md alone (`--record` for our committed runs) · Wolf
  - PR #17. Replaying a recorded live run waits on recorded answers. `redteam --record` is on main too (PR #13).
- **done** · AGENT.md permissions: each credential, its scope, what it cannot do · docs thread · final pass Sun
  - PR #7, merged in PR #11.
- **done** · Follow-up nudge on an unanswered offer (T9) · nudge thread
  - One nudge per offer and per thread, two business days after the offer, through the gate, listing only the offer's own times still available. `tests/unit/test_followups.py` (class `Nudge`).
- **done** · Ruling 17's once-a-cycle check for a booking gone from the calendar · nudge thread
  - Missing on two reads a short wait apart: the owner gets a hold notice, the prospect gets nothing. Edits are not checked. `tests/unit/test_followups.py` (`test_owner_deleted_holds`).
- **done** · Keys, tiers and cost table · README pass
  - PRs #33 and #50: README, "With a key: keys, tier and cost".
- **done** · README rubric-to-evidence map · README pass
  - PRs #33 and #50: README, "Evidence for each criterion".
- **done** · README: the 60-second run, known limits (no Google or Microsoft calendar, overnight under 60 emails), optional live setup never asked of a judge · README pass
  - PRs #33 and #50: README, "Run it", "Known limits" and "Live, on our own test accounts". The overnight run's measured line leads the README since Sun Nov 29 (38 emails, 30 handled, 8 held, 0 approvals, $0.1363).

## Known limit, written down

`stop` and a HALT file don't reach `traps`, which runs the loop in its own process; only a STOP file at the repo root halts it, at its next step.
