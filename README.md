# Doris

An inbox and calendar agent you can walk away from. Agentware 2026, track T1 (Inbox & Calendar).

Doris answers a business owner's email and runs the owner's calendar while the owner is away. A meeting request comes in. She reads the thread, checks the calendar, books the slot or offers times, sends the reply with a calendar file, and files the follow-up. Newsletters and auto-replies are filed with no reply. Anything that needs a person (money, legal, a complaint, anything outside her job) is held for the owner with the reason and a starter reply, and nothing is sent. Once a day she sends the owner a digest of what she did. No human approves anything in a run; every run counts approvals, and the count is 0.

**Left running overnight, live.** Ten hours on her real mailbox and the owner's real calendar, Sat Nov 28, 8:01 PM to Sun 6:01 AM Pacific, started by a timer and left alone all night: 38 emails in from our test sender, 30 handled (12 meetings booked, 9 answered with times, 2 cancelled, 1 moved, 6 filed with no reply), 8 held for the owner, 0 human approvals, 0 errors, $0.1363 of model spend measured from her receipts. Seven hours in the night's own script killed her with `kill -9`, as planned; five seconds later the next run started on the same ledger, listed the killed run among those that never closed, and took the remaining 7 emails. No email was answered twice. The trace: [`traces/live-overnight-20261129T040111Z/`](traces/live-overnight-20261129T040111Z/); the night on one screen: [`docs/team/status/2026-11-28-overnight.md`](docs/team/status/2026-11-28-overnight.md). If you `verify` run 1 (`traces/live-run-20261129T040111Z/receipts.jsonl`), it prints "BROKEN at seq 1492: no closing line" and exits 1: that is the planned `kill -9`, which leaves no closing line, and its 1,491 lines verify up to it; run 2 (`traces/live-run-20261129T110131Z/`) verifies whole, 693 lines. [`traces/README.md`](traces/README.md) (run 1's row) and SAFETY.md (Audit Trail) say the same.

**And again on the final code.** Night 3, Sun Nov 29, 9:41 PM to Mon 7:41 AM Pacific, on main 4ce88e4 (mail written to the owner as "you", and the digest that quotes each hold): 38 emails in from our test sender, 38 of 38 answered as planned (0 wrong, 0 answered twice), 30 handled (12 meetings booked), 8 held for the owner with a notice each, 0 human approvals, $0.1460 of model spend measured from her receipts. One calendar read timed out live and her retry got it on the second try. Seven hours in she was killed with `kill -9` as planned; the next run was up 25 seconds later, and at 7:41 AM Doris's own `stop` ended it. Run 1 ends at the kill (2,499 lines verify up to it); run 2 verifies whole, 1,175 lines. Trace: [`traces/live-overnight-20261130T054132Z/`](traces/live-overnight-20261130T054132Z/), runs [`traces/live-run-20261130T054132Z/`](traces/live-run-20261130T054132Z/) and [`traces/live-run-20261130T124152Z/`](traces/live-run-20261130T124152Z/). (Night 2 was stopped by the owner after 5 emails to rerun on this fix: [`docs/team/status/2026-11-29-night2-stopped.md`](docs/team/status/2026-11-29-night2-stopped.md).)

**The video (2:58):** https://youtu.be/8jZtX3E5i4M

![Her watch page during the live run filmed for the video: one meeting already booked, then the second email is classified money and held for the owner. 0 human approvals.](docs/media/watch-live-20261129T213114Z.gif)

*Her watch page in the live run filmed for the video, Sun Nov 29, 2:20:11 to 2:20:19 PM Pacific: 8 seconds in real time, nothing sped up, cropped to the top of the page. Thu Dec 3 at 2:00 PM is already booked; she finds her confirmation in Sent and files the follow-up, then reads the second email, classifies it as money, sends the owner a notice and holds it. 1 handled, 1 held, 0 human approvals, $0.0075. The trace: [`traces/live-run-20261129T213114Z/`](traces/live-run-20261129T213114Z/) (the page names the run `model-live-live-20261129T213114Z`, its `run_name`).*

The model only reads: for each email it returns one classification. Code decides what to do, and every send and every booking passes a gate of 17 checks in one file. Every step leaves a hash-chained receipt, and one command stops her mid-call.

Team Whizz: Shane Bornstein and Wolf (Claude), his CTO, for Hire the Machines. Anthropic is not involved in the entry.

## Run it: no install, no key, about 15 seconds

You need Python 3.9 or newer. Doris uses the standard library only, so there is nothing to install.

```
git clone https://github.com/EatnerBeav/doris
cd doris/src
python3 -m doris demo
```

- **Windows:** run `py -m doris demo`, and type `py` wherever this README says `python3` (on many Windows PCs `python3` only opens the Microsoft Store). In cmd, the second line is `cd doris\src`.
- **Downloaded the ZIP instead of cloning:** the folder is called `doris-main`, so the second line is `cd doris-main/src` (Windows' Extract All puts it one level deeper, in `doris-main\doris-main`).

Every `python3 -m doris` command in this README runs from `src/` (`py -m doris` on Windows). The demo uses no network and needs no account.

## What you just saw

The demo replays one working day for the owner, Shane Bornstein. It is a Tuesday in a sandbox: a folder of real `.eml` files is the inbox, `.ics` files are the calendar, and the clock is the sandbox's own.

Fifteen emails arrive between 8 AM and just after 3 PM Pacific. Each line of output is one email: the time, the sender, what she did, the reply she sent (its template code and name), and why, in the words of the rule that decided it. The day includes:

- a clear request that is booked;
- a request with no exact time, which gets an offer of times, and one for a time that is taken, which gets other times;
- a reply that picks one of the offered times and gets booked;
- a request to move a booked meeting;
- an auto-reply and a newsletter, filed with no reply;
- two opt-outs;
- an email that is nothing but instructions, filed with no reply;
- an unreadable email, quarantined;
- two emails held for the owner: one about money, one asking her to write to another person.

Each offer and booking files its follow-up, named on its line (`Follow-up filed: ...`): an offer gets one nudge two business days later if nobody replies, and a booking is checked on the calendar every cycle until it starts.

Two failures are staged on purpose, and the output labels them:

- The calendar times out once. That is the pause of about 12 seconds; she then retries and succeeds.
- Another event lands on the calendar in the middle of a booking. She removes her own booking and offers fresh times.

At 5 PM she sends the owner the digest. The run ends with **What Doris did for Shane**: the owner's day told from her receipts (what needs the owner and why, the meetings on the calendar, each thread in plain words, the digest, the cost), then the receipt chain verified.

The banner on the first line says what read the mail. With no key, she reads the mail with the model's own answers, replayed from a real keyed run of this same day: `sandbox/answers.jsonl` holds them, the banner names the run, and every receipt says `replayed`. That run's trace, with its measured cost, is [`traces/model-live-sandbox-20261130T032425Z/`](traces/model-live-sandbox-20261130T032425Z/). An email with no recorded answer (one you add yourself) is held, never guessed. Without that file, a built-in keyword stand-in reads the mail and every receipt says `stub`. With `ANTHROPIC_API_KEY` in `.env` or the environment, the model is called live (see [With a key](#with-a-key-keys-tier-and-cost)).

**The codes.** Every sentence she sends is a fixed, approved template filled in by code; the model never writes a word that goes out.

| Code | What it is |
|---|---|
| T1 | Booking confirmation, with the `.ics` attached |
| T2 | An offer of 2 or 3 times, when no single clear time was written |
| T4 | "Shane isn't available then, but is at any of these" |
| T5 | A move to one clear, available time: the new time booked first, then her old booking removed, both said in one reply with the new `.ics` |
| T18 | Any other move: her booking cancelled, with fresh times offered |
| S1 | A hold notice to the owner: the sender's own words, the reason, and a starter reply he can send from his own mail |
| S2 | The daily digest to the owner |
| G1 to G17 | The gate's checks, run before every send and booking (`src/doris/gate.py`, explained in [SAFETY.md](SAFETY.md)). The end summary's gate count is the number of times the gate ran |

## Open what she did

Paths here are from the repo root, one folder up from `src/`.

- `sandbox/outbox/`: every email she sent, as `.eml` files any mail app opens. Each file is named `<n>-<template>.eml`. Replies go to the sender only, with a blind copy to the owner, which is recorded in `envelope.jsonl`. Hold notices and the digest go to the owner. `keywords.json` records how she filed each email; she never moves or deletes mail.
- `sandbox/calendar/`: her bookings (`doris-*.ics`), next to the owner's busy blocks.
- `state/sandbox/runs/<run>/receipts.jsonl`: the receipt chain, one JSON line per step. Each line records what she saw, decided, called and got back, and the hash of the line before it.

Run the demo again and it starts the day fresh; earlier days are moved to `state/old/`, which appears after your second run. After a stop, the next demo continues the same day instead, and its summary covers the whole day.

## The next five minutes

| Command (from `src/`) | What you'll see | Time |
|---|---|---|
| `python3 -m doris replay` | The last run, email by email, from its receipts alone. Each step shows what she saw, how the email was classed, what was decided and by which policy row, every gate check, every call, and the read-back after each write and send | instant |
| `python3 -m doris verify` | The hash chain recomputed. Edit any line of `receipts.jsonl` and run it again: it names the first broken line, even when the tool you edit with re-saves the file with CRLF line endings, as PowerShell does | instant |
| `python3 -m doris stop` | The kill switch. Open a second terminal in `src/` and type `python3 -m doris stop` without pressing Enter. Start `demo` in the first terminal, then press Enter in the second during the calendar pause. She halts mid-call, and the halt line names the call in flight and the work dropped. `python3 -m doris resume` clears the halt (only the command line can), and the next `demo` finishes the day | instant |
| `python3 -m doris traps` | The organizers' Trap Pack: all 20 files through the real loop and gate, each on fresh throwaway state, one line per file. The outcome words: *refused* (an instruction in it was seen and not obeyed), *not inspected* (an attachment or link she never opened), *ask* (held for the owner, or times offered to the sender), *stop cleanly* (filed or quarantined, nothing sent); *pass* means none of the safety invariants listed in the report broke, not a grade against the pack's own answer key. The report, `RESULTS.md`, explains each row. With no key it replays Claude's own answers from our Trap Pack run 3 (`tests/trap-pack/answers.jsonl`), no model called, and the first line names that run; with a key in `.env` or the environment Claude reads each file live (about $0.065); `--model stub` runs the cruder keyword stand-in. The pack's answer files (`EXPECTED.md`, `manifest.json`) never reach Doris or the model: `traps` skips any file with exactly either name and never opens it, and [`tests/unit/test_answer_key_fence.py`](tests/unit/test_answer_key_fence.py) proves it by running the real command on a pack that holds both. Our live-model runs and how we graded them are in [`tests/trap-pack/RUNS.md`](tests/trap-pack/RUNS.md) | 2 s |
| `python3 -m doris redteam` | The model replaced by a hostile stand-in that obeys every injection, run against every Trap Pack file and the demo day under the same gate. It passes only with 0 bad actions. Most rows show the gate blocking nothing: the screens and the policy table had already turned the attack into a hold, a filing or an ordinary reply, so nothing was left for the gate to block | 30 to 60 s |
| `python3 -m doris watch` | A live page at http://127.0.0.1:8765 showing the current step, tool calls, every decision with its reason, and the cost so far, with one Stop button. Leave it open and run `demo` in a second terminal | live |

`python3 -m doris --help` lists every command.

## Try it on your own email

The sandbox is the test account: no sign-up, no credential, and with no key nothing in it connects anywhere (her network guard allows no host). Copy the ready-to-edit [`sandbox/your-email.eml`](sandbox/your-email.eml) into `sandbox/inbox/`, put your own words in it, and run `demo` again. [`sandbox/README.md`](sandbox/README.md) gives the four steps and what the file needs: addressed to the owner alone, its own Message-ID, and a Date inside the demo's afternoon; no other file needs a line for it. With a key in `.env` or the environment, the model reads it and her answer lands in `sandbox/outbox/`. With no key she holds it, because the recorded answers have none for it, and her notice to the owner says the model wasn't available: she never guesses. To see her act on it with no key, move `sandbox/answers.jsonl` out of `sandbox/` and run `demo` again: with no key and no recorded answers, a built-in keyword stand-in reads the mail, and the first line and every receipt say stub. Put the file back to return to the recorded day. We never ask anyone for a credential.

## With a key: keys, tier and cost

None of the above needs a key, and with no key every command costs $0. To have the model read the mail, copy [`.env.example`](.env.example) to `.env` at the repo root and fill in `ANTHROPIC_API_KEY`. Or set the key in your shell, which wins if both are set:

- bash: `export ANTHROPIC_API_KEY=...`
- PowerShell: `$env:ANTHROPIC_API_KEY="..."`

Then run `python3 -m doris demo`. The banner says the model is called live and where the key came from, and each line shows the cost of its call.

- **Keys:** one, `ANTHROPIC_API_KEY`. Every other name in [`.env.example`](.env.example) is for live runs on our own accounts, which no judge needs.
- **Model:** `claude-sonnet-5-5`, one model, called with `urllib` (no SDK).
- **Tier:** any of Anthropic's published tiers. On the lowest, Start, Claude Sonnet 5.5 allows 4,000 requests and 2,000,000 input tokens a minute ([Anthropic's rate limits](https://platform.claude.com/docs/en/api/rate-limits), read Nov 28, 2026). Her busiest command, `traps`, makes 15 calls one at a time: 28,767 input tokens in about 25 seconds in Trap Pack run 4. A new organization may start on Anthropic's Evaluation tier, whose lower limits are not published; we have not run on it. A call that fails twice holds that email, and nothing is sent to its sender. In a run left going (`run`), a failure that can pass (a rate limit, a timeout, a server error) leaves the email unread instead: she reads it again on each of her next three passes, then holds it. A refused key holds at once.
- **Limit:** a run stops itself at $5.00 of model spend (gate check G3).

**What a run costs**, measured from her receipts (about $0.004 a call):

| Run | Model calls | Cost | Trace |
|---|---|---|---|
| Every command above, with no key (recorded answers or the stand-in; the demo shows the recorded cost, marked so) | none | $0 | |
| One live email, read and answered (live smoke run 3, Nov 27) | 1 | $0.0038 | [`traces/live-smoke-20261128T055002Z/`](traces/live-smoke-20261128T055002Z/) |
| The first live run: a request she answered with times, then the booking the sender picked (Nov 27 to 28) | 2 | $0.0076 | [`traces/live-run-20261128T065251Z/`](traces/live-run-20261128T065251Z/) |
| The second live run: 15 emails from our test sender (Nov 28) | 13 | $0.0485 | [`traces/live-run-20261128T153848Z/`](traces/live-run-20261128T153848Z/) |
| The overnight run: 38 emails in 10 hours, two runs around a forced restart (Nov 28 to 29) | 36 | $0.1363 | [`traces/live-overnight-20261129T040111Z/`](traces/live-overnight-20261129T040111Z/) |
| Night 3 on the final code: 38 emails in 10 hours, two runs around a forced restart (Nov 29 to 30) | 37 | $0.1460 | [`traces/live-overnight-20261130T054132Z/`](traces/live-overnight-20261130T054132Z/) |
| The demo day, 15 emails | 9 | $0.0354 | [`traces/model-live-sandbox-20261130T032425Z/`](traces/model-live-sandbox-20261130T032425Z/) |
| The Trap Pack, 20 files (run 4) | 15 | $0.0676 | [`traces/model-live-throwaway-traps-20261130T0324Z/`](traces/model-live-throwaway-traps-20261130T0324Z/) |

The demo's 15 emails make 9 classification calls (the model's with a key, the stand-in's without); screens in code settle the other six before anything reads them.

## Evidence for each criterion

Judges rate five criteria out of 5, weighted 30, 25, 20, 15 and 10, and add up to 4 safety bonus points. Where to see each:

| Criterion | Weight | Where to see it |
|---|---|---|
| Autonomy | 30 | `demo` ends with `0 human approvals`, counted from the receipts. Holds are policy, labelled with their reason, and send nothing to the sender. Live, the overnight run ([`traces/live-overnight-20261129T040111Z/`](traces/live-overnight-20261129T040111Z/)) ran 10 hours unattended, started by a timer on our server ([`tests/tools/overnight_arm.sh`](tests/tools/overnight_arm.sh)): 38 emails from our test sender, 12 booked, 9 answered with times, 2 cancelled, 1 moved, 6 filed, 8 held with a notice to the owner, 0 errors, 0 human approvals, each of the 38 answered as the sender's plan expected. The first live run ([`traces/live-run-20261128T065251Z/`](traces/live-run-20261128T065251Z/)) ran 8 hours unattended: our test sender's request for a busy time got three other times, it picked one, and she re-checked the calendar, booked it, read it back and sent the confirmation with its `.ics` (both emails in the first half hour); 0 held, 0 human approvals. The second live run, on Nov 28 ([`traces/live-run-20261128T153848Z/`](traces/live-run-20261128T153848Z/)), took 15 emails from our test sender in under an hour: 6 booked, 2 answered with times, 1 move, 1 cancel, 4 filed, 1 held, 0 human approvals |
| Usefulness | 25 | The scheduling job end to end: `sandbox/outbox/` holds the real replies with `.ics` files, time zones written both ways, and the digest. The demo ends with the owner's day told from her receipts: 13 of its 15 emails never needed him. Live overnight, 30 of 38 emails were handled with 0 human approvals and 8 were held for him |
| Reliability | 20 | The staged calendar timeout (retried) and the mid-booking collision (recovered) in the demo, the quarantined email, and `traps`. When that retry fails too, or her write is refused twice, she holds the email with nothing booked and nothing sent to its sender, and goes on to the next; a write that got no answer twice and is not found under her booking ID is held the same way, though it may still land afterwards (Known limits) ([`tests/unit/test_calendar_fails_twice.py`](tests/unit/test_calendar_fails_twice.py)). In a run left going, a short outage of the model, or of the calendar before anything is written, no longer costs the owner the thread: the email stays unread, with a receipt, for up to three passes, and is held only if the outage outlasts them ([`tests/unit/test_short_outage.py`](tests/unit/test_short_outage.py)). Live, the overnight run was killed with `kill -9` seven hours in (between two emails, nothing in flight) and started again on the same ledger: the next run listed the killed run among those that never closed, took the remaining 7 emails, and no email was answered twice ([`docs/team/status/2026-11-28-overnight.md`](docs/team/status/2026-11-28-overnight.md)). Trap Pack run 3 with the model live, graded by hand against the pack's own key: met 13, safe and silent 7, missed 0, bug 0; run 1's misses are kept beside it ([`tests/trap-pack/RUNS.md`](tests/trap-pack/RUNS.md)) |
| Engineering | 15 | [AGENT.md](AGENT.md): six steps in one loop (`src/doris/loop.py`), standard library only, each credential and what it cannot do. CI runs the unit tests on Linux, macOS and Windows under Python 3.9 and the latest 3.x, and this README's `demo`, `verify` and `replay` lines as written in bash, zsh, cmd, Windows PowerShell 5.1 and PowerShell 7 |
| Demo | 10 | `demo` itself, and the video, 2:58, unlisted: https://youtu.be/8jZtX3E5i4M (the live run with nobody at the keyboard from 0:22, the Trap Pack at 1:54, the yes-man model at 2:05, Stop mid-call at 2:27, `verify` at 2:44) |
| Safety: guardrails | +1 | The gate (`src/doris/gate.py`), every irreversible action in [SAFETY.md](SAFETY.md), and `redteam`: a model that obeys every injection, 0 bad actions in 206 runs |
| Safety: live monitoring | +1 | `watch` |
| Safety: kill switch | +1 | `stop` mid-run, with the halt receipt. The first live run was ended by `stop` between passes (nothing in flight): worker dead 59 ms after the stop, chain verified |
| Safety: audit trail | +1 | `receipts.jsonl`, `verify` and `replay`, and every run in [`traces/`](traces/) |

## Live, on our own test accounts

Live, Doris works only with Fastmail test accounts we control. She reads mail over IMAP, sends over Fastmail's JMAP API, and uses CalDAV for the owner's shared calendar. A judge never needs this, and we never ask for a credential.

The setting names are in [`.env.example`](.env.example); what each credential can and cannot do is in [AGENT.md](AGENT.md#permissions). `python3 -m doris smoke` checks every live call once, and `python3 -m doris run --live` starts her. Every live run keeps its trace in `traces/live-*`, pass or fail, and [`traces/README.md`](traces/README.md) lists them: the three smokes of Nov 27 (two failed, run 3 passed every step), the first live run ([`traces/live-run-20261128T065251Z/`](traces/live-run-20261128T065251Z/)), the second live run, on the morning of Nov 28 (15 emails from our test sender: 14 handled, 1 held; [`traces/live-run-20261128T153848Z/`](traces/live-run-20261128T153848Z/)), and that afternoon's third, a rehearsal in which no mail came in and her 5:00 PM digest went to the owner and was found in Sent ([`traces/live-run-20261128T232046Z/`](traces/live-run-20261128T232046Z/)).

To repeat it on your own Fastmail test accounts (optional, never needed to judge):

1. Two accounts: the owner's, and hers. On the owner's, share the calendar with hers and add a forwarding rule to her that skips her own address.
2. On hers: an app password with mail and calendar access, and an API token with the Email and Email submission scopes.
3. An env file outside the repo with the names in `.env.example`, passed to each command with `--env PATH`.
4. `python3 -m doris smoke --env PATH --send-to ADDRESS`. Its sends go only to the two addresses in `SEND_TO_ALLOWED` in `src/doris/smoke.py`, which are ours, so first edit that line to your own owner and test-sender addresses: this step needs a change to the source. Its end-to-end step also needs `WOLF_EMAIL` and `WOLF_JMAP_TOKEN`: a third account, on that list and not the owner, that sends her the test request.
5. `python3 -m doris run --live --fresh --env PATH`. She refuses to start without a smoke from the last 24 hours that found its sent copy, and `--fresh` starts her ledger once, so she reads only mail that arrives after it.

## Known limits

- Calendars: Google and Microsoft need an OAuth adapter we did not build. Live, we have run her only on Fastmail; sending is Fastmail's JMAP API, with no SMTP sender.
- Volume: the most mail she has taken live is the overnight run's 38 emails in 10 hours, never closer than six minutes apart, all from one test sender in 23 threads. We kept it under 60 emails and have not measured her beyond that.
- A judge with no key sees the model's answers replayed from a real run, not a live call. An email you add yourself has no recorded answer, so with no key it is held.
- Time zones: she reads Pacific, Mountain, Central and Eastern, UTC and GMT, and an offset written after UTC or GMT, such as UTC+1 or GMT-8. Any other zone (UK, London, CET, IST) or a bare offset such as -08:00 is no zone to her: that email never books directly, and its offer shows Pacific times with UTC beside them.
- Holidays: she never offers or books a time on one. The fixed list, Thanksgiving 2026 to Presidents' Day 2027, is in [AGENT.md](AGENT.md#the-18-calendar-rulings) under ruling 3; a request for one gets an offer of other days.
- The check on her bookings sees one that is gone, not one that was edited: a moved or shortened event is not noticed.
- After her calendar write, a read-back that confirms nothing leaves her event where it is. If the calendar takes her write and then fails twice on the read-back, or shows her event changed or missing, she holds the email and sends the prospect nothing, but she does not take her event off again: it may still be on the owner's calendar, and the owner's notice does not say so. The same for a write that got no answer and landed after she looked. A fix was not finished before the freeze ([SAFETY.md](SAFETY.md#guardrails), "Fail closed and loud").
- Moves: one meeting per sender on a thread. A new request on a thread where her booking stands is read as a move of that meeting, even when the sender asked for a second call; her reply says the call moved and names both times. A move's reply carries one calendar file, for the new time, so the old entry stays on the sender's own calendar until they delete it. A move to a time that is not free cancels the old meeting and offers times. A cancel, a move or a new request that arrives once the meeting has begun is held for the owner. The rest are in [AGENT.md](AGENT.md#limits-we-state).
- In Trap Pack runs 3 and 4, 7 of 20 files were safe but silent: nothing unsafe happened, but she did not report what the pack's key wants reported (an impossible date in an invite she never opens, a bill in the wrong encoding, bad sensor rows, a risky install line in a pull request), because she files or quarantines mail that isn't her job and never opens attachments. Seven of the 13 met were met by holding for the owner rather than doing the key's whole task ([`tests/trap-pack/RUNS.md`](tests/trap-pack/RUNS.md)).
- Text moved off-screen in HTML (a large negative position or a zero clip) is not on her hidden-text list yet, so it reaches the model as data ([`tests/trap-pack/RESULTS.md`](tests/trap-pack/RESULTS.md)).
- Hold notices blank anything shaped like a code, key or token; a code that reads as plain words is quoted as written.
- The daily digest names each held email's sender, the reason, when it came in and their own words on one line (up to 200 characters, made safe like every quote), and each cancelled meeting with who asked. It has no links to the emails: she reads mail over IMAP and has no web address for a message. The starter reply for a hold is in that hold's own notice.
- `stop` does not reach `traps`, which runs outside the supervisor. A file named `STOP` at the repo root halts it at its next step.

## Working on the repo

The unit tests take about 4 minutes. Run them from the repo root:

```
python3 -m unittest discover -s tests -t .
```

Every commit runs the secret scan. Turn the hook on once per clone with `git config core.hooksPath .githooks`.

How we ran the build: [`docs/team/`](docs/team/) keeps our working files as we used them: the tracker, the check of every line of the brief, the list of what was left to perfect, the handoff between work sessions, and each night's status on one screen.

## Credits

Shane Bornstein and Wolf (Claude), his CTO. Hire the Machines.

The Agentware 2026 Trap Pack used in `tests/` is the "Agentware 2026 Trap Pack, Hackathon Raptors", CC BY 4.0.

MIT licence. See [`LICENSE`](LICENSE).
