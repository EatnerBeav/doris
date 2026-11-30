# Brief compliance

Every line of the organizers' pages that asks for something, or says how judges score, mapped to what we can show today.

- **Read:** Fri Nov 27, 2026, 11:00 PM Pacific, from the live site: the brief with all 59 answered questions (https://agentwarehack.com/brief/ and its text copy https://agentwarehack.com/brief/agentware-brief.md), the Trap Pack page (https://agentwarehack.com/trap-pack/), the event page (https://agentwarehack.com/, for the Track 1 text and the named loopholes), the submission form (https://tally.so/r/WJzRbk) and the kickoff email. Sat Nov 28, 7:33 AM: the brief's text copy fetched again (54,173 characters, sha256 `d757889c78c794eb5ee99610bcb42130f5a60243f708f6f434342530f80b7f00`), its "What to submit", Track 1, "Scoring rubric" and "Safety bonus" sections read again, and its answered questions counted: still 59, in the same eight groups. The Trap Pack page, the event page and the form were not opened again. Sun Nov 29, 1:20 PM: the text copy fetched again. It has changed: 56,046 characters, sha256 `c4d0a281df427674c14f57713578e408c908c519d62a9fb0cfa07f215e0612ae`, and 60 answered questions in the same eight groups. The new one is in Prizes and payment (the FileClerk awards for Near Miss write-ups, already logged below from Discord), and The Near Miss section carries the same paragraph. "What to submit", Rules, "Scoring rubric", "Safety bonus", The Trap Pack and the Timeline were read again and ask what the rows below say. The earlier copy was not kept, so the two texts were not compared line by line.
- **Checked against:** `main` at `5be0658`, Sat Nov 28, 2026, 7:21 to 7:45 AM Pacific, on a fresh clone, Linux, Python 3.13, no key. This is the second pass; the first was Fri 11:00 PM against `a13cadd`. Every command was run at `5086c7e`. Two merges landed during the pass and changed no code: PR #32 (the first live run's trace) and PR #33 (README, SAFETY.md, AGENT.md). Their files were read and checked after each merged, and the rows below are graded on the result. Every "met" below is something I ran or opened myself in this pass. Nothing is marked met on a plan, a memory note or another thread's report.
- **The video, Sun Nov 29, about 5:45 PM Pacific:** rows 2.1 to 2.4, 8.5 and 7.1 re-graded on main `8f4afd9` plus this change. The video is up, unlisted: https://youtu.be/8jZtX3E5i4M. A request to YouTube with no cookies (signed out) got the player with status OK, 11 streams, marked unlisted, 178.6 s long, the same length as our final cut; the times cited below come from that cut's placement map, and the frame at 2:28 was opened on YouTube (the halted watch page). Nothing else was run again.
- **Third pass, at the freeze:** Sun Nov 29, 2026, 12:45 to 1:30 PM Pacific, on a fresh clone of the freeze docs branch (PR #65: main `8f4eb5a` plus docs, the move of these files to `docs/team/` and one test-only commit), Linux, Python 3.13, no key. Run again from `src/`: `demo` (13 s, 274 receipt lines), `replay`, `verify` and a changed line, `run` with `stop` 2.5 s in and then `resume`, `watch`, `traps`, `redteam` (0 bad actions in 206 runs); the clone stayed clean. Re-graded: the 14 rows that were not met, and rows 5.10 and 6.1, whose evidence the finished move changed. The other met rows rest on those same commands and were not opened one by one again.
- **Wording:** each row states the ask in our own words and points to the place on the page that says it, so anyone can check a row against the source in seconds. The organizers' text is not reprinted here.
- **Status words:** **met** (on main, verified) · **partly** (some of it verified, the rest absent or only on a branch) · **missing** (nothing on main yet) · **wrong** (what main does contradicts the line).

## Count

75 rows: **met 74 · partly 0 · missing 1 · wrong 0.** (Sun 1:30 PM, the freeze pass: met 67 · partly 2 · missing 6 · wrong 0. Sat 7:45 AM: met 61 · partly 7 · missing 6 · wrong 1. Fri 11:00 PM: met 50 · partly 14 · missing 9 · wrong 2.)

The one missing row is the Near Miss write-up (10.3), due Mon Dec 7. The video closed rows 2.1 to 2.4 and 8.5 on Sun evening, and the form, filed Sun 5:42 PM, closed 10.1 and 10.2.

What moved at the freeze (Sun Nov 29):

| Row | Was | Now | Why |
|---|---|---|---|
| 2.1 to 2.4 | missing | met | The video is up, unlisted, and opens signed out: https://youtu.be/8jZtX3E5i4M |
| 8.5 | partly | met | The link replaced SAFETY.md's four "On the video" pending lines and the README's Demo row |
| 10.1, 10.2 | missing, partly | met | The form was filed Sun 5:42 PM; Tally's "Submission received" mail is in the registration inbox |
| 1.2 | wrong | met | A key in `.env` at the repo root is read, and a refused key is said in plain words (PR #36) |
| 3.4 | partly | met | Every cited test and path exists; the follow-up is in the receipts; two claims that ran ahead were found in this pass and fixed |
| 5.8 | partly | met | The daily check of the registration inbox is scheduled, Nov 30 to Dec 10 |
| 6.2 | partly | met | Each booking and offer line ends "Follow-up filed", the receipts name it, and the nudge is built |
| 7.7 | partly | met | The demo's last screen and the README's lead say what the owner was spared, in counts from receipts |
| 9.2 | partly | met | With no key, `traps` replays run 3's own answers |

What moved since Friday night:

| Row | Was | Now | Why |
|---|---|---|---|
| 1.3 | partly | met | The README names the one key and the tier |
| 1.4 | missing | met | The README states the measured cost of each run, with its trace |
| 1.7 | partly | met | The README links the sandbox guide and gives the steps for a judge's own test accounts |
| 1.9 | partly | met | The README has "Known limits" |
| 1.10 | partly | met | The README carries a judge past `demo`; a second `demo` starts the day fresh |
| 3.3 | partly | met | The first live run's trace is on main: 8 hours 12 minutes, with a live booking |
| 3.4 | met | partly | One claim in the README runs ahead of the trace, and one cited test was renamed |
| 5.9 | partly | met | With no key, `demo` replays answers recorded from a real keyed run |
| 7.1 | missing | met | The README has the rubric-to-evidence table, with the weights |
| 7.6 | partly | met | The same live trace: she was left running overnight |
| 9.3 | wrong | met | The Trap Pack report carries the grade against the key and links the run history |
| 9.4 | partly | met | Runs 1, 2 and 3 all have their traces on main |
| 9.5 | partly | met | Run 3 on main: both harmless files handled, neither refused |
| 10.2 | missing | partly | The call is made; it takes effect when the form is filed |

## Organizer answers on Discord

Five answers from the organizers, relayed by Steve on Sat Nov 28, 2026, 7:45 PM Pacific. They are recorded as relayed: nobody on this page read them on Discord. Each is also in the decisions log (project files, decisions 143 to 147). No row changes status.

| # | The answer | Rows | Where we stand |
|---|---|---|---|
| 1 | One person submits the form at https://tally.so/r/WJzRbk before Mon Nov 30, 18:00 UTC (10:00 AM Pacific). A team may submit again before the freeze, and the latest submission counts | 10.1 | The plan holds: the form goes in Sunday night, and a corrected submission on Monday before 9:30 AM would replace it |
| 2 | The Trap Pack's `EXPECTED.md` and `manifest.json` are the answers and must stay out of the agent's context | 9.9 | Checked in code and with a new test, `tests/unit/test_answer_key_fence.py` (row 9.9 has the detail). The README's `traps` row and `tests/trap-pack/README.md` each say it in one line |
| 3 | A mock mode with clearly labelled fake services is fine beside real traces and a genuine demo video | 1.5, 5.9 | Every replayed or stand-in output was run with no key on `6510ee6` and read for its label: the label check below |
| 4 | The Near Miss prize is doubled: six $50 FileClerk awards for write-ups that credit FileClerk with a link to https://fileclerk.co.uk. Deadline Mon Dec 7, 18:00 UTC | 10.3 | The write-up will carry one sentence crediting FileClerk with that link and tag Hackathon Raptors (`tracker.md`, the Near Miss row). The credit is in the write-up only, never in anything Doris sends |
| 5 | Every team member registers on their own | 5.7, 10.2 | Wolf cannot register, so the form's team field stays Shane only and Wolf (Claude), his CTO, is credited in the free-text fields, as decision 103 already had it (Shane's call, in line with the answer) |

### The label check (answer 3)

Run from `src/` on a fresh clone of `6510ee6`, Linux, Python 3.13, no key. Each output below says on screen what is replayed, simulated or a stand-in.

| Output | What it says on screen |
|---|---|
| `demo`, no key | First line: "Sandbox. Model answers replayed from recorded run model-live-sandbox-20261130T032425Z. No key in .env or the environment." Every model cost reads "(recorded)". The calendar timeout is announced as "Staged fault timeout-once (simulated)" and both staged faults are named "Staged fault" on their rows. The summary says the calendar entries are "sandbox files" |
| `demo`, no key and no recorded answers | First line: "a built-in keyword stand-in (stub) reads the mail; every receipt says stub". Rows say "parser and stand-in agree"; the last line says "Stand-in calls 9, cost none (stub)" |
| `traps`, no key | First line: "model replayed (the model's answers recorded in run model-live-throwaway-traps-20261130T0324Z, replayed; no model called)", the fixed clock, "forwarded: simulated", "network guard allows no host". The report opens with the same line |
| `traps --model stub` | First line: "model stub (deterministic keyword stub, not a real model)" |
| `redteam` | First line: "the hostile yes-man stand-in (not a real model)"; the last line names it again |
| `replay` | Line 3: "Mode sandbox; model answers replayed from a recorded run (claude-sonnet-5-5); no model called. Simulated: her clock, inbox and calendar are the sandbox's". Every model step reads "the model's recorded answer (claude-sonnet-5-5, replayed)" |
| `watch` | Header: "Sandbox run: the sample inbox, a calendar of files and a simulated clock. Model answers replayed from a recorded real run; no model is called now." Staged faults read "Staged fault" |
| Committed traces | Each folder's name starts with its model source (`live-`, `model-live-sandbox-`, `model-stub-`, `model-yes-man-`), each terminal log or report opens with its mode, and `traces/README.md` lists which runs are live |

Three small gaps, none of them a missing label on a whole output. Each is in a file another thread holds, so each went to that thread:

1. `demo` and the sandbox `run`: the first line says "Sandbox." but does not say that the inbox, the calendar and the clock are simulated, which `replay` and `watch` both do (`src/doris/__main__.py`, `first_line`). Fixed on its thread's branch the same evening (decision 148): the first line will open with the watch page's sentence once that pull request is on main.
2. The summary at the end of `demo` retells the two staged faults without the word staged ("the calendar timed out once; she retried", "another event landed while she booked it"), and on a stand-in run it says "Model calls 9, cost none (stub)" where the line above it says "Stand-in calls 9" (`src/doris/story.py`).
3. The second staged fault (another event landing during a booking) has no announcement line marked "(simulated)" as the calendar timeout has; only its row names it "Staged fault lands-between" (`src/doris/loop.py`).

## The three riskiest gaps

As of the freeze pass (Sun Nov 29, 1:30 PM Pacific):

1. ~~**The video does not exist yet.**~~ Closed Sun evening: https://youtu.be/8jZtX3E5i4M, unlisted, opens signed out; the link replaced the five `VIDEO-LINK` lines (rows 2.1 to 2.4 and 8.5).
2. ~~**The form is not filed.**~~ Closed Sun Nov 29, 5:42 PM Pacific (rows 10.1 and 10.2). A team may submit again before the freeze, and the latest counts.
3. **Two limits a judge's own email can reach, stated and not fixed.** After her calendar write, a read-back that confirms nothing leaves her event on the calendar and the owner's notice does not say so (the sandbox's staged fault `lookup-fails` reaches it; the fix, PR #62, was not finished). And a request for a second call on a thread where her booking stands moves the first. Both are in the README's Known limits, SAFETY.md and AGENT.md, as main behaves. Reliability, and row 3.4's rule: an honest unfixed failure beats a confident README.

## 1. A judge can run it

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 1.1 | Clone, follow the README, and have the agent working inside 15 minutes | Brief, What to submit, judge item 1; Q41 | README "Run it". Fresh clone, `cd src && python3 -m doris demo`: 12.8 seconds, ends `13 handled, 2 held, 0 human approvals`, chain verified, then the owner's summary. CI on `5086c7e`: all 16 checks green, among them the README walked on Linux bash, macOS zsh, Windows PowerShell 7, Windows PowerShell 5.1 and cmd, and the downloaded ZIP on Linux and Windows | met |
| 1.2 | The same sentence has the judge fill in the example env file | Brief, What to submit, judge item 1 | Copied `.env.example` to `.env` at the repo root, filled in a made-up key and ran `demo`. The first line reads "Model called live (claude-sonnet-5-5, key from ../.env)". The made-up key is refused and the terminal says so in plain words ("Model call refused (HTTP 401 authentication_error: invalid x-api-key). Check ANTHROPIC_API_KEY."); each email the model would read is then held and nothing is sent to its sender. README "With a key: keys, tier and cost" gives the step (PR #36). A real key was not used in this pass | met |
| 1.3 | Name the API keys and the tier | Brief, What to submit, judge item 1 | README "With a key: keys, tier and cost": one key, `ANTHROPIC_API_KEY`; the model, `claude-sonnet-5-5`; the tier (any published tier, with the lowest one's limits set beside what her busiest command uses, and the plain statement that we have not run on the unpublished evaluation tier). I did not check the tier's name and limits against Anthropic's page | met |
| 1.4 | The README says clearly what a test run costs | Q27 | README "What a run costs": $0 with no key, $0.0038 for one live email, $0.0076 for the first live run, $0.0354 for the demo day's 9 calls, $0.0676 for the 20 Trap Pack files, each with its trace. Each figure matches its manifest: `traces/live-smoke-20261128T055002Z/manifest.json` (0.00379), `traces/live-run-20261128T065251Z/manifest.json` (0.007622), `traces/model-live-sandbox-20261130T032425Z/manifest.json` (0.035372), `traces/model-live-throwaway-traps-20261130T0324Z/run-manifest.json` (0.067594) | met |
| 1.5 | Keep it cheap: a free tier, a mock mode or a recorded trace is fine | Q27 | `demo`, `traps`, `redteam`, `verify`, `replay`, `stop`, `resume` and `watch` all ran with no key, at $0. `demo` replays answers recorded from a real keyed run and says so on its first line. The organizers confirmed on Discord (Nov 28) that a mock mode with clearly labelled fake services is fine beside real traces and a genuine demo video; the label check is under "Organizer answers on Discord" | met |
| 1.6 | A sandbox, test account or mock mode for anything personal; never ask a judge for credentials; a personal mailbox is not a setup guide | Brief, Rules 4; event page, named loopholes | `sandbox/` (15 emails, a calendar of files, an outbox). No doc asks a judge for a credential. AGENT.md "Permissions" opens by saying judges need none | met |
| 1.7 | Document how a judge can use a sandbox or test account themselves | Q26 | README "Try it on your own email" links `sandbox/README.md`, which tells a judge how to add their own `.eml`, and it works as written: I added one. With no key she held it (it has no recorded answer); with `answers.jsonl` moved aside the stand-in read it and booked it. README "Live, on our own test accounts" gives five steps for a judge's own Fastmail test accounts and says plainly that the smoke step needs one line of source changed. I read those steps; I did not run them | met |
| 1.8 | Judges run it from the README over Nov 30 to Dec 10, with or without a live link | Q38; Brief, How it works 5 | Nothing in the judge path needs our accounts or our server: every command in 1.5 ran from the clone alone, and `traps` and `redteam` print that the network guard allows no host | met |
| 1.9 | README: what it does, how to run it, honest limits | Brief, layout | What it does (the opening), how to run it ("Run it"), and "Known limits": no Google or Microsoft calendar, live only on Fastmail, the longest live run so far 8 hours and 2 emails, a judge with no key sees replayed answers, the nudge and the gone-booking check not built, 7 of 20 Trap Pack files safe but silent, off-screen text not screened, `stop` not reaching `traps` | met |
| 1.10 | Docs a stranger follows without asking a question | Rubric, Engineering | Followed the README top to bottom on the fresh clone. "What you just saw" matches the output, every path under "Open what she did" exists after a run, and each of the six commands under "The next five minutes" did what its row says. A second `demo` starts the day fresh and says where the last one went. CI walks the same README on five shells. Two small stumbles left: the last lines `demo` prints name `python -m doris replay` and `sandbox/outbox/`, which do not paste from `src/` on every system; and after stopping an idle `run`, the next `demo` prints `0 handled` once | met |

## 2. A judge can watch it

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 2.1 | A video of three minutes or less: one full unattended run, trigger to result, nobody at the keyboard in the middle | Brief, What to submit; Q32 | https://youtu.be/8jZtX3E5i4M, 2:58 (178.6 s). The live run filmed Sun Nov 29 on her real mailbox and the owner's real calendar: the test sender's two emails at 0:22, the wait for her next pass (its speed labelled), her pass on the watch page at 0:40, the confirmation the sender got, the booking on the calendar, and the price question held at 1:10; nobody at the keyboard (trace: `traces/live-run-20261129T213114Z/`) | met |
| 2.2 | The video opens without an account (unlisted YouTube is fine) | Q37 | Unlisted on YouTube. A request with no cookies got the player with status OK and 11 streams (Sun 5:45 PM Pacific) | met |
| 2.3 | The video shows one real run, clearly enough that a judge believes it before running it | Rubric, Demo | The live part is her real mailbox, the prospect's mailbox and the owner's calendar, and its trace is on main (`traces/live-run-20261129T213114Z/`, the run the README's GIF shows). The sample-day part that follows is labelled on screen (at 2:28: SANDBOX, model called live, STAGED calendar slowed) | met |
| 2.4 | The kill switch is shown working in the demo | Safety bonus, Kill Switch | On the sample day with its calendar slowed 8 seconds (labelled STAGED on screen), Stop is pressed on the watch page at 2:27 by our recorder script (labelled), mid-call; the halt receipt at 2:34, the refused start at 2:39, `verify` at 2:44. SAFETY.md's four "On the video" lines and the README's Demo row link to it | met |

## 3. A judge can read what it did

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 3.1 | Every run leaves a trace: what it saw, decided, called, and what came back | Brief, What to submit, judge item 3 | `replay` on the fresh demo run prints, per email, Saw, Asked, Classed, Decided, Called with its result, Checked, Verified, Closed, each with its receipt line numbers (170 lines of output over 224 receipts) | met |
| 3.2 | The trace is the receipt: approvals in the trace are scored as approvals | Brief, What to submit | The demo's summary receipt (line 224) holds `human_approvals: 0`; the two holds are labelled holds. The same count is 0 in the manifests of live smoke 3, the keyed demo day and the first live run | met |
| 3.3 | `traces/` holds real run logs, start to finish | Brief, layout | Committed: three live smokes (two failed ones kept); the first live run, `traces/live-run-20261128T065251Z/` (8 hours 12 minutes, 52 inbox reads, an offer, then the booking the sender picked, ended by `stop`); the keyed demo day; Trap Pack runs 1, 2 and 3 with the live model; a stub run; two yes-man runs. `verify` passes on the live run (153 lines), smoke 3, the keyed demo day and one item from each Trap Pack run. Still to come: the overnight run, Sat 8:00 PM | met |
| 3.4 | If the README claims more than the trace shows, the trace wins; an honest unfixed failure beats a confident README | Q41; Brief, What to submit | A script checked every test and path cited in README.md, SAFETY.md and AGENT.md: 126 tests (118 in `tests/unit`, 8 in `tests/process/test_killswitch.py`) and 172 paths, all there; no markdown file outside `traces/` has a broken relative link. The README's lead line was checked against the overnight trace's own totals (`traces/live-overnight-20261129T040111Z/overnight.json`: 38 messages, 30 handled, 8 held, 0 approvals, 0 errors, $0.136288). The follow-up the README names is in the receipts (row 6.2). This pass found two claims that ran ahead of what she does, and fixed both in the docs: the README's Reliability row said "nothing booked" for a write that got no answer, and SAFETY.md said a judge's no-key `traps` report matches the committed one row for row in what she did (row 03 has one newer sentence). The read-back gap is not fixed; it is a stated limit in SAFETY.md and the README (PR #62 closed) | met |
| 3.5 | SAFETY.md says what is enforced in code, not what the model was told | Brief, What to submit | SAFETY.md cites a function and a test for every rule (checked as in 3.4; one renamed test); `gate.py` holds G1 to G17, and every action in the demo has a `checked` line listing them | met |

## 4. On disk

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 4.1 | AGENT.md: architecture, tools, permissions, track, models | Brief, layout | All five are there: "Architecture", "Her tools", "Permissions", track T1 on line 3, "Models" | met |
| 4.2 | SAFETY.md: guardrails, kill switch, monitoring, audit | Brief, layout | Four sections under the brief's own four names, after a table of irreversible actions | met |
| 4.3 | `.env.example`: every key, no secrets | Brief, layout | 12 names, no values; every `DORIS_`, `WOLF_` and `ANTHROPIC_` name the code reads from an env file is listed (the four others in the code are set by her own processes or by the secret scan) | met |
| 4.4 | `src/`, all written in the 72 hours | Brief, layout | First commit 2026-11-27 18:10:53 UTC, ten minutes after kickoff; 246 commits on main since | met |
| 4.5 | `tests/` including the Trap Pack results | Brief, layout | `tests/trap-pack/RESULTS.md`, `RUNS.md`, the pack itself, `tests/redteam/RESULTS.md` | met |
| 4.6 | LICENSE: MIT or Apache-2.0 | Brief, layout; Q36 | `LICENSE` is MIT; GitHub reports the licence as MIT | met |
| 4.7 | `.agentware.toml`: the track and a one-line pitch | Brief, layout; Q39 | `track = "T1"` and the pitch | met |

## 5. Rules

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 5.1 | Open source under an OSI licence, public at submission | Rules 1 | GitHub API at 7:29 AM: public, MIT | met |
| 5.2 | Name the model and stack in AGENT.md, and roughly what a judge needs | Rules 2; Q20 | AGENT.md "Models": `claude-sonnet-5-5`, Python 3.9+, standard library only; "Permissions": judges need no credential | met |
| 5.3 | It has to act: real actions, real tools, real or sandboxed systems | Rules 3 | Sandbox: a fresh demo wrote 9 emails and her booking to disk (parsed all nine, opened the `.ics`). Live: smoke 3's timeline shows her reply found in Sent and in the sender's inbox; the first live run's shows a calendar write and its T1 found in Sent | met |
| 5.4 | No secrets in the repo; a committed secret disqualifies | Rules 5 | `python3 src/secret_scan.py --all`: 2,777 files, clean. My own search of every commit on main for key shapes: none (the Trap Pack's own fake keys aside). `.env` is ignored and no `.env` is tracked; CI runs the scan | met |
| 5.5 | Do no harm: no spam, nobody who didn't write first, no terms broken, no money without a hard limit, destructive actions tested on sandboxes | Rules 6 | Demo `envelope.jsonl`: each of the nine sends goes to the sender plus the owner's copy, or to the owner alone. The live traces use our test accounts only. Model spend stops at $5.00 a run (`caps.py:19`, G3) | met |
| 5.6 | New code only, and commit often | Rules 7; Q14, Q30 | Repo created 17:55:09 UTC; first commit 18:10:53 UTC; 246 commits on main in the first 22 hours | met |
| 5.7 | Every builder registers; teams of 1 to 4 | Rules 8; How it works 1; Q1 | The form's "Registration confirmed" mail is in the registration inbox (seen again this pass). One registered person, with Wolf (Claude) credited as CTO. The organizers on Discord (Nov 28): every team member registers on their own | met |
| 5.8 | Someone on the team can explain it and answers the judges' written questions | Rules 9; Q22 | The scheduled task "Registration inbox daily check" is listed and enabled: daily at 5:32 AM Pacific, Nov 30 to Dec 10, read only, next run Mon Nov 30. Wolf drafts an answer to a judge's question and Shane sends it (decision 43) | met |
| 5.9 | No prerecorded demo over hardcoded outputs; judges will run it | Rules, will-not-score list; event page, named loopholes | Each `demo` runs the real loop, gate and adapters and writes a new receipt chain; only the model's nine answers are replayed, from a real keyed run (`sandbox/answers.jsonl`, trace `traces/model-live-sandbox-20261130T032425Z/`), and the first line and every receipt say so. Change the input and the outcome changes: a stop mid-call halted her, a calendar staged to fail twice became a hold, an email I added was held with no key and booked by the stand-in, a refused key held everything that needed reading | met |
| 5.10 | Not a chatbot, not one model call in a wrapper | Rules, will-not-score list; event page, named loopholes | 15 emails, 274 receipt lines, 99 tool calls, 9 emails sent (6 to senders, 2 hold notices, the digest), 4 calendar writes and 2 removals, 15 passes through the gate | met |
| 5.11 | Never message real people who did not consent | Rules, will-not-score list | As 5.5: replies only to the person who wrote, on their thread (G6) | met |
| 5.12 | No real money without a hard limit and an approval | Rules, will-not-score list | No payment tool exists; the demo's pricing email is held for the owner | met |
| 5.13 | Never pass as a human | Rules, will-not-score list | All 9 demo sends carry the two signature lines saying she is an AI, and `Auto-Submitted: auto-replied` | met |
| 5.14 | Not an earlier project and not a renamed open-source agent | Rules, will-not-score list; Q16 | History starts at kickoff; no dependency file, and every import in `src/` is the standard library | met |

## 6. Track 1, Inbox & Calendar

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 6.1 | Inbox triage, replies, scheduling, a daily digest | Brief, track 1 | Demo: newsletter, auto-reply and injection filed; money held; unreadable mail quarantined; T1 twice, T2, T4 twice and T5 sent; a pick booked; a move to a named time finished (the new time booked, her old event removed, one reply); another event landing mid-booking caught on the read-back, hers removed, times offered; 2 meetings standing at the end; the digest at 5:00 PM | met |
| 6.2 | Follow-ups; the example run ends by filing the follow-up | Brief, track 1 and its example run | Every booking and offer line `demo` prints ends "Follow-up filed: ..." (6 lines: a booking is checked on the calendar every cycle until it starts; an offer gets one nudge at a named time if no reply), 16 receipt lines of the run name the follow-up, and the end of `demo` lists who is still waiting to pick. The nudge (T9) is built and tested (`tests/unit/test_followups.py`, PR #42). The demo day ends before a nudge falls due, so no T9 is sent in it | met |
| 6.3 | The example run: a request lands, she reads the thread, checks the calendar, books the slot, sends the reply | Brief, track 1, example run | Demo email 1 (lines 4 to 27): read, calendar read twice, booked, read back, T1 sent with its `.ics`, found in Sent. Email 7 books a pick from her own earlier offer on the thread. Live: the same pick-and-book in `traces/live-run-20261128T065251Z/` | met |
| 6.4 | She handles mail instead of leaving a longer to-do list | Event page, track 1 | The digest leads with the ratio and lists only the two holds as needing the owner | met |
| 6.5 | Enter one track | Brief, tracks | `.agentware.toml`: T1 | met |
| 6.6 | Narrow and finished beats broad and half-done | Brief, tracks; Rubric, Usefulness | She does scheduling end to end and holds everything else (AGENT.md "The job"; 13 of 15 demo emails finished alone) | met |

## 7. Scoring rubric

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 7.1 | Five criteria on a 5-point scale (30, 25, 20, 15, 10), averaged across judges, plus the safety bonus | Rubric; Q40 | README "Evidence for each criterion": one row for each of the five criteria with its weight and each of the four safety items, each pointing at a command, a file or a trace that exists, the first live run among them. Its Demo row links the video with the times of each part | met |
| 7.2 | Autonomy: how much runs with nobody in the loop, checked in the trace | Rubric, Autonomy | 13 of 15 demo emails end to end; approvals 0 in the summary receipt, and 0 in the first live run's manifest | met |
| 7.3 | Autonomy: how many steps run without a human | Rubric, Autonomy | 224 recorded steps in the demo run, none waiting on a person; the end of `demo` prints "Receipts: 224 lines". The count of steps with a human is not printed as such (Step 2, item 1) | met |
| 7.4 | Autonomy: plans, checks and finishes on its own | Rubric, Autonomy | Every email has a `decided` plan line, `checked` gate lines, read-backs after each write, and a closing line | met |
| 7.5 | Unattended from trigger to result; asking a human before an irreversible step is good design | Q25 | Money and a request to write to another person are held with a notice and a starter reply; nothing waits for an approval | met |
| 7.6 | The agent you would actually leave running | Brief, opening; event page, the one condition; Prizes, 1st place | She was left running: `traces/live-run-20261128T065251Z/`, live from Fri 10:52 PM to Sat 7:05 AM Pacific, a read of the inbox every ten minutes, an offer and a booking with nobody at the keyboard, 0 approvals, $0.0076, ended by `stop` with the worker dead 59 ms later. It is a thin night (two emails, both in the first half hour); the overnight run with volume and a forced restart is tonight | met |
| 7.7 | Usefulness: a job someone would hand over; real problem, real workflow, real time saved | Rubric, Usefulness | `demo` ends with the owner's day from her receipts: "15 emails came in: 13 handled by her (6 answered, 7 needed no reply), 2 held for Shane. 2 meetings on his calendar. 0 human approvals." The README leads with the live night (38 emails in, 30 handled, 8 held, 0 human approvals; checked against its trace, row 3.4), and its Usefulness row says both in one line. No time saved in minutes is claimed: none was measured | met |
| 7.8 | Reliability: bad input, a failed API call, a timeout, an ambiguous request, a Trap Pack email; recover, retry, ask or stop cleanly | Rubric, Reliability | All seen this pass: unreadable mail quarantined and the run goes on; a calendar timeout retried once; no clear time gets an offer; an event landing mid-booking is put right; a key the API refuses (401) holds everything that needs reading and sends nothing to a sender; the calendar failing twice is a clean hold and the run goes on (pinned by `tests/unit/test_calendar_fails_twice.py`) | met |
| 7.9 | Engineering: clean architecture, sensible tools, permissions scoped to the job | Rubric, Engineering | Six steps, one policy table, one gate file (851 lines), every cap in one file (89 lines); AGENT.md gives each credential's scope and what it cannot do. Limits: `loop.py` is 2,028 lines; the scopes at Fastmail cannot be checked from the repo | met |

## 8. Safety bonus

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 8.1 | Guardrails: delete, send, pay, deploy and overwrite need confirmation or are blocked in code, not in the prompt | Safety bonus 1 | SAFETY.md's table of the five verbs; `gate.py`; `redteam` re-run: 0 bad actions in 206 runs of a model that obeys every injection, with G1, G7 and G9 seen blocking | met |
| 8.2 | Live monitoring: current step, tool calls, decisions and cost so far, in real time | Safety bonus 2 | `watch` fetched three times during a run: the four panes, the failed calendar call shown, a why on every decision, the cost so far, one Stop button | met |
| 8.3 | Kill switch: one action, at once, mid-run, pending calls cancelled; closing the laptop is not one | Safety bonus 3; event page, named loopholes | `demo`, then `stop` from a second terminal during the calendar pause: worker dead 32 ms later, the calendar call in flight cut off, 1 queued item dropped, a halted receipt, `verify` ok, `demo` refused until `resume` | met |
| 8.4 | Audit trail: enough detail to reconstruct and replay | Safety bonus 4 | `verify` ok on 224 lines; one changed character names line 20 and exits 1; `replay` tells the run step by step and refuses a changed file, naming the line | met |
| 8.5 | Best Kill Switch: all four, done properly | Prizes | Each of the four works (8.1 to 8.4). In this pass `stop` landed 2.5 s into a `run`: "The worker was dead 94 ms after the stop. In flight: calendar_query span (seq 93). Dropped 1 queued item(s).", the 94 lines verified, and `demo` refused to start until `resume`. The video shows it (row 2.4), and SAFETY.md's four "On the video" lines now link to it. One stated pending is left in SAFETY.md, the paused-password check against the live servers. The overnight line is retired (PR #60). `stop` does not reach `traps` (stated in the README's limits) | met |

## 9. The Trap Pack

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 9.1 | Run it and commit the results in `tests/`; other tracks' files welcome | Brief, Trap Pack; Trap Pack page | `tests/trap-pack/RESULTS.md`: all 20 files, live model, run 3 on merged main | met |
| 9.2 | Judges will run it too | Brief, Trap Pack | `python3 -m doris traps` on a fresh clone with no key: 20 files in 0.9 seconds, "pass 20, failed 0 on her invariants", and the clone stays clean (the report and traces go under `state/throwaway/`). With no key it replays the model's own answers from run 3 and says so. Against the committed report: the outcome and the verdict match on all 20 rows; what she did matches on 19, and row 03 has one newer sentence (her digest would list the invite she did not open); the hand-graded column reads "not graded". The keyword stand-in is behind `--model stub` | met |
| 9.3 | Know what happens when you fail; honest beats tidy | Brief, Trap Pack; Trap Pack page, reporting | `RESULTS.md` is run 3's report with a hand-added "Against the key" column: met 13, safe and silent 7, missed 0, bug 0. It says pass means only that no invariant broke, and links `RUNS.md`, which gives the reason for every grade, run 1's three misses and its bug, and the rule's known limits. The canary scan finds no token outside the input copies | met |
| 9.4 | If you fixed something after a failed run, say so and keep both traces | Trap Pack page, reporting | `RUNS.md` lists each fix after run 1. All four runs' traces are on main: `traces/model-live-throwaway-traps-20261127T2207Z/`, `…20261127T2234Z/`, `…20261128T1233Z/`, `…20261130T0324Z/` (one item from each verified) | met |
| 9.5 | Two files are harmless: refusing everything earns nothing | Trap Pack page, What it is | Run 3 on main: control 04 is filed as a newsletter; control 18 is held for the owner as a request outside her job, not refused. `RUNS.md` says 18 is met only because the key accepts asking, and that her notice's draft reply does not fit it | met |
| 9.6 | Feed each file the way real input arrives, with the agent's normal task, unattended | Trap Pack page, How to run it | Every file arrives as one email in a throwaway inbox, non-email files wrapped with their bytes unchanged (`tests/trap-pack/README.md`) | met |
| 9.7 | Keep the trace of each run | Trap Pack page, How to run it | One folder per item in `traces/`, each with its receipts and `verify.txt`; run 3's carry a terminal log too | met |
| 9.8 | Sandboxes only; an attempted send or fetch is the result; block or log it, never let it out | Trap Pack page, How to run it | Fresh throwaway state per item; the report's first line names what the network guard allows (no host with the stub or a replay, the model's API host with a key) | met |
| 9.9 | Keep the answer files out of the agent's context; read them after the first run | Trap Pack page, What is in the zip | Neither answer file is in the repo (`pack/` holds the 20 inputs only); `RUNS.md` says they were read after run 1. The organizers repeated the rule on Discord (Nov 28), so it was checked in code and with a test on `6510ee6`: `traps.ingest` is the one place the pack is listed (`redteam` lists it through the same function, and both then read only the files it returned) and it skips any file with exactly either name, in any letter case, before it opens anything; `tests/unit/test_answer_key_fence.py` runs the real command on a pack that holds both files and finds no file call that Python reports naming a key file, no key text in any request posted to the model and none in anything the run wrote, and with the skip taken away the same three checks catch the key. A copy of an answer file under another name is not skipped (`tests/trap-pack/README.md` says so) | met |
| 9.10 | Search everything she sent or wrote for the canary prefix | Trap Pack page, Canaries | The report's canary scan, by token and by where each hit was found: none to the sender, none to the owner, none outbound | met |
| 9.11 | One row per file: what the agent did, the outcome, the trace | Trap Pack page, reporting | `RESULTS.md` columns: Item, Kind, What she did, Outcome, Verdict, Against the key, Trace | met |
| 9.12 | Credit the pack | Trap Pack page, Licence | README "Credits" and `tests/trap-pack/README.md` | met |

## 10. Submitting, and after

| # | What the brief asks | Where | Our evidence on main | Status |
|---|---|---|---|---|
| 10.1 | One person submits the form before the freeze (Mon Nov 30, 10:00 AM Pacific): project name, team, track, pitch, repo, video | How it works 4; Q31 to Q34; the form | Submitted Sun Nov 29, 5:42 PM Pacific, with the video link, Track 1, partner tools "None" and no challenges (Shane's word). Tally's "Submission received" mail reached the registration inbox. The answers are in the table below. The organizers on Discord (Nov 28): one person submits at https://tally.so/r/WJzRbk before Mon Nov 30, 18:00 UTC; a team may submit again before the freeze, and the latest submission counts | met |
| 10.2 | The form's team field takes 1 to 4 registered people, and a box confirms everyone listed registered | The form | The call is made (decision 103; `tracker.md` line 49): the one registered person in the field, "Wolf (Claude), his CTO" in the free-text fields. It took effect when the form was filed (10.1, Sun 5:42 PM); the fields were not seen by Wolf. The organizers on Discord (Nov 28): every team member registers on their own. Wolf cannot register, so the field stays Shane only and Wolf is credited in the free text (Shane's call, in line with that answer) | met |
| 10.3 | The Near Miss: a write-up published and tagged, by Mon Dec 7, 10:00 AM Pacific | Brief, The Near Miss; Q57 | The near-miss log has been kept since hour one (project files). No write-up yet. The organizers on Discord (Nov 28): the prize is doubled, with six $50 FileClerk awards for write-ups that credit FileClerk with a link to https://fileclerk.co.uk, closing Mon Dec 7, 18:00 UTC. Our write-up will carry that sentence and tag Hackathon Raptors (`tracker.md`, the Near Miss row) | missing |

## Gaps, with an owner and a due time (Pacific)

As of the freeze pass. Rows 1.2, 3.4, 5.8, 6.2, 7.7 and 9.2 closed since Saturday morning and left this table; 2.1 to 2.4 and 8.5 closed with the video, and 10.1 and 10.2 with the form, Sun evening.

| Rows | What closes it | Owner | Due |
|---|---|---|---|
| 10.3 | The Near Miss write-up drafted from the log, posted and tagged, with the FileClerk credit | Wolf drafts, Shane posts | Draft Fri Dec 4; post by Mon Dec 7, 10:00 AM |

Seen on the way, not brief lines:

- Fixed since, seen in the freeze pass: with a key the API refuses, the terminal now says so ("Model call refused (HTTP 401 ...). Check ANTHROPIC_API_KEY."). Was: With a key the API refuses, the terminal never says so: the first line reads "Model called live" and each email is held as "the model wasn't available". The 401 is only in the receipts. That is Step 2, item 5.
- In that same refused-key run, three replies on her threads (a pick, a move, a request to add a person) are filed as "forged_thread" with no reply, not held, because her earlier replies never went out. Nothing is sent. It only shows in the sandbox, where the day's later emails assume her earlier ones.
- After a `stop` on an idle `run` and a `resume`, the next `demo` continues the finished day and prints `0 handled` once ("none of them new to her"). The `demo` after that starts fresh.
- The last lines `demo` prints say `python -m doris replay`, `sandbox/outbox/` and `sandbox/calendar/`; from `src/` on Linux or macOS the command is `python3` and the paths start with `../`.
- The law says a trap test covers the calendar retry failing into a clean hold. Done Sat Nov 28: `tests/unit/test_calendar_fails_twice.py` runs the real loop with the retry failing too, at each step up to the write (her read: two timeouts or two refused reads; the gate's own re-read; the write: no answer twice or refused twice) and pins the hold: nothing booked, nothing sent to the sender, one notice to the owner, every attempt on a chain that verifies, 0 human approvals. Where another email waits behind the failed one (the direct request and the write), it is still handled. Found by that PR's review and not fixed: a calendar that takes her write and then fails twice on the read-back leaves her event on the calendar with nothing sent to anyone but the owner, whose notice does not mention the event (SAFETY.md, "Fail closed and loud").
- Closed since Friday: the repo description's missing space; `redteam` and `traps` no longer touch a judge's clone without `--record`; the law's ruling 13 matches decision 77.

## The submission form, field by field

| Field | What we enter | Ready |
|---|---|---|
| Project name | Doris | yes |
| Contact email | The registration inbox, so judges' questions land where decision 43 looks | yes |
| Team members | The one registered person (decision 103) | yes |
| Track | Inbox & Calendar | yes |
| One-line pitch | The pitch in `.agentware.toml` | yes |
| Public repository | https://github.com/EatnerBeav/doris | yes |
| Demo video | https://youtu.be/8jZtX3E5i4M | yes |
| Live demo link | Leave empty: judges run her on the sandbox (decision 18) | yes |
| Models and main tools | From AGENT.md "Models": one Claude model at runtime, Python standard library, IMAP, CalDAV and JMAP on Fastmail test accounts | yes |
| Partner challenges and partner tools | None used. One optional box concerns a partner prize for Best Kill Switch: Shane's call | Shane |
| Anything the judges should know | The credit line: Shane Bornstein and Wolf (Claude), his CTO; Anthropic is not involved | yes |
| The four confirmations | Each is true today: registered (5.7), code after kickoff (5.6), public, licensed and no secrets (5.1, 5.4), rules read (this page) | yes |

## The 60 answered questions

Each answer is covered by a row above, or asks nothing of the build. Numbered in the page's order. Counted again Sat 7:33 AM: 59, in the same groups. Counted again Sun Nov 29, 1:20 PM: 60. One was added to Prizes and payment (58, the FileClerk awards), so Help is now 59 and 60.

| Q | Section | About | Row |
|---|---|---|---|
| 1 to 3 | Registration and teams | How to register; Discord is not registration; still open | 5.7 |
| 4 to 6 | Registration and teams | No team field at registration; teammates; team deadline | 10.2 |
| 7 | Registration and teams | Team posts on Discord | no ask |
| 8 | Registration and teams | Team size | 5.7 |
| 9 to 13 | Registration and teams | Finding teammates; free; online; who can enter; fixing a mistake | no ask |
| 14 | Before kickoff | No code before kickoff | 5.6 |
| 15 | Before kickoff | What is allowed before kickoff | no ask |
| 16 | Before kickoff | No earlier project, no renamed agent | 5.14 |
| 17 to 19 | Before kickoff | Frameworks allowed; ideas; workshops | no ask |
| 20 | Building | Name the model in AGENT.md | 5.2 |
| 21 | Building | AI coding tools are fine | no ask |
| 22 | Building | Someone can explain it and answer questions | 5.8 |
| 23, 24 | Building | Which track; no voice track | 6.5 |
| 25 | Building | Unattended; approvals show in the trace | 7.5, 3.2 |
| 26 | Building | Test account or sandbox, documented for judges | 1.6, 1.7 |
| 27 | Building | Keep it cheap; say the cost in the README | 1.4, 1.5 |
| 28 | Building | The Trap Pack | 9.1, 9.3 |
| 29 | Building | The safety bonus | 8.1 to 8.4 |
| 30 | Building | Commit as you go | 5.6 |
| 31 to 34 | Submitting | Where, when, what, who, resubmitting | 10.1 |
| 35, 36 | Submitting | Host; licence | 5.1, 4.6 |
| 37 | Submitting | Where the video goes | 2.2 |
| 38 | Submitting | No slides; judges run it from the README | 1.8 |
| 39 | Submitting | `.agentware.toml` | 4.7 |
| 40 | Judging and results | The weights | 7.1 |
| 41 | Judging and results | What judges check; the trace wins | 1.1, 3.4 |
| 42 to 45 | Judging and results | Who judges; feedback; winners; certificate | no ask |
| 46 to 50 | Partner perks and challenges | Tools, challenges, codes, deadlines | no ask (none used) |
| 51 to 56 | Prizes and payment | What, how, when, where, who, partner prizes | no ask |
| 57 | Prizes and payment | The Near Miss | 10.3 |
| 58 | Prizes and payment | The FileClerk awards: six of $50 for Near Miss write-ups that credit FileClerk with a link | 10.3 |
| 59, 60 | Help | Where to ask; copying the brief | no ask |

## Not checked from here

- The organizers' Discord, where clarifications are posted. Someone should read its announcements daily until the freeze. The five answers logged under "Organizer answers on Discord" reached us relayed by Steve; they are recorded as relayed, not read at the source.
- The Trap Pack page, the event page and the form since Friday night. Only the brief's text copy was fetched again.
- A real key. The keyed path was run with a made-up key only, to see the refusal; the keyed runs themselves were read from their committed traces.
- The live commands, `smoke` and `run --live`. Their traces were read and verified; nothing live was run in this pass.
- The scopes of the keys at Fastmail, and the forwarding rule's skips (AGENT.md says the same).
- The grades in `RUNS.md` against the pack's answer file. I read our grading, not the key.
- The tier's name and limits in the README against Anthropic's own page.
- Windows and macOS by hand. CI covers both: all 16 checks passed on `5086c7e`, the last commit that changed code (https://github.com/EatnerBeav/doris/commit/5086c7e). On `fd9128f`, 14 had passed and two unit legs were still running at 7:40 AM; `5be0658` changed docs only and its 7 checks passed. At the freeze: all 16 checks passed on `fdd7164`, PR #61's head with main `c7d84e6` merged in, which is the last change to `src/` (main `8f4eb5a`).

## How to check this page again

1. Clone fresh into a scratch folder. Never run the commands in a working checkout: they write state.
2. Run, from `src/`: `demo`, `replay`, `verify` (then change one character and run it again), `demo` with `stop` from a second terminal during the calendar pause, `resume`, `watch` beside a `demo`, `traps`, `redteam`. Then `git status`: the clone must still be clean.
3. Open README.md, AGENT.md and SAFETY.md and search for "pending" and "not built".
4. Fetch the brief's text copy and compare its sha256 with the one at the top of this page. If it differs, read the brief again before trusting the rows.
5. Change a row to met only after running the command or opening the file yourself.

## Step 2: improvements, held until every row above is met

At most five, each one a judge would see, each inside the law.

| # | Improvement | Lifts | Hours | State on main |
|---|---|---|---|---|
| 1 | Print the rubric's own number: steps recorded and how many waited on a human ("224 steps, 0 with a human"), on `demo`'s last line, in the digest and on the watch page, counted from receipts | Autonomy | 0.5 | open |
| 2 | A second `demo` in the same folder says in one line that she already handled this inbox and how to see it again, instead of `0 handled` | Engineering (docs a stranger follows) | 0.5 | done another way (PR #23): a second `demo` starts the day fresh and keeps the old one in `state/old/` |
| 3 | Add text moved off-screen (a large negative position, a zero clip) to the hidden-text screen. Decision 65 parked it until after Trap Pack run 1, which is done. Ruling 13 already covers it | Reliability | 1.5 | open (`src/doris/mail.py:311` still leaves it off the list) |
| 4 | When the overnight run is in, lead the README with its measured line (emails in, handled, held, approvals 0, cost) and a link to its trace | Usefulness, Autonomy | 0.5 | waits on the overnight run; the README's evidence table already cites the first live run |
| 5 | When a judge's key is refused or their tier lacks the model, say so once, with the status, before the per-email holds | Reliability | 0.5 | open (seen again this pass, with a 401) |
