# The video: preflight, filming and the edit

The words and shots are in [script.md](script.md). Times are Pacific. Updated Sun Nov 29, 7 AM, for main 925dd83 (offers-A and the finished move in) and PR 48 (the starter reply), which merges this morning.

Shane narrates, clicks Stop, records and edits. Steve works Rae's Gmail and pastes the server lines. Wolf checks every take against its receipts, fills the numbers from the receipts and logs every stumble in the near-miss log.

Saturday's 2:30 PM rehearsal never sent Rae's mail (her Gmail was not signed in to the browser, decision 115, near-miss Sat 2:28 PM), so **Rae's Gmail path has never run live**. Sunday's preflight is its first run.

## Server commands

Everything on the server runs through one script, [`tests/tools/shoot.sh`](../../tests/tools/shoot.sh), copied out of the repo to `/root/doris_shoot.sh` and run by a person, one line at a time. Nothing in it runs by itself.

| Line | What it does |
|---|---|
| `look` | Look only: her processes, the checkout, halts, the smoke record's age, her live bookings, the calendar at each of Rae's times ("free" or "TAKEN", by her own busy rule), and who listens on the two watch ports. |
| `live preflight\|shoot COMMIT` | `/root/doris` to COMMIT, `resume`, a fresh smoke (one mail to the wolf.whizz test account), `run --live` in tmux `doris-live`, its watch page on 127.0.0.1:**8770**. |
| `status` | What the live run has done so far. |
| `finish preflight\|shoot` | `stop`, verify, and the run's trace plus the smoke's committed from a new clone on branch `traces/<label>-<stamp>` and pushed. The halt stays in force. |
| `stage COMMIT` | The Stop beat's own copy of the repo, `/root/doris-shoot`: Aisha's email and the 8-second calendar staged, the model key alone in its `.env`, its watch page on 127.0.0.1:**8771**. Its state, halt and Stop button are its own: **a Stop take never halts the live run**. |
| `again` | After a Stop take: `resume` in that copy. Its next `demo` starts a fresh day by itself. |
| `unstage` | After the last Stop take: that copy's `.env` removed, its watch page stopped. |

Port 8765 on the server is held by a program that is not ours: leave it alone. The tunnel carries 8770 and 8771 instead.

## The setup

**Recording.** OBS on Shane's PC records the whole desktop, at the highest resolution the screen gives, 30 fps. The Windows clock stays visible in the taskbar: it is the proof the live take is real time. Voice is recorded separately, over the finished picture.

**Windows on screen**

- A terminal connected to the server. Before recording: `export PS1='$ '` and `clear`, font 20 pt or larger. The connect and tunnel commands are never on screen.
- The watch page through the tunnel: `http://127.0.0.1:8770` for the live take, `http://127.0.0.1:8771` for the Stop beat. Browser zoom 125%.
- Rae's Gmail, signed in as Rae alone, in its own browser profile (the runbook in the project files has Steve's steps).
- Shane's Fastmail (whizz@): inbox clean, calendar in week view on Mon Nov 30 to Fri Dec 4.

For the live take, tile them: the watch page on the left half, Rae's Gmail top right, the Fastmail calendar bottom right. Punch in during the edit.

**Off camera**

- The tunnel, in its own PowerShell window, left open: `ssh -N -L 8770:127.0.0.1:8770 -L 8771:127.0.0.1:8771 wide`.
- A live run needs a smoke record under 24 hours old (`caps.SMOKE_RECORD_MAX_AGE`); `live` makes a fresh one each time.
- Passes run on the clock at :00, :10, :20 and so on, and the forward from whizz@ takes about 31 seconds, so Rae sends at minute 8 of a ten.

## The preflight (as soon as the overnight trace is committed; noon at the latest)

It proves Rae's path hours before the take, and OBS records it: a clean preflight is the first fallback take.

| Step | Pass when |
|---|---|
| `look` | No doris process, no `doris-night` tmux, Thu Dec 3 12:00 PM "free". |
| `live preflight origin/main` | Ends "LIVE (preflight) STARTED"; the watch page opens on 8770. |
| OBS on. Rae sends both emails at minute 8, asking for **Thu Dec 3, 12:00 PM**. | Her next pass handles them. |
| Check | Her reply lands in Rae's **Inbox** (if Spam or another tab: "Not spam", move it, and check Doris's address is in Rae's contacts). The .ics opens. The event shows in Fastmail without a refresh. "Held for you: Rae Wolfe" reaches whizz@. Note every place the meeting link shows. Time the forward. |
| `finish preflight` | Ends "FINISHED preflight" with the branch name; the trace is pushed. |

If her reply never comes: look in whizz@'s and doris.htm's Junk folders in Fastmail first, then `status`. Every stumble goes in the near-miss log at once.

## Sunday evening filming (4:30 to 8:30 PM)

The feature freeze comes first. Everything is filmed on the frozen commit.

| Time | What |
|---|---|
| 4:25 | `look`: Thu Dec 3 2:00 PM, 3:00 PM and Fri Dec 4 10:00 AM read "free". |
| 4:30 | `live shoot <frozen commit>`, **before 4:50 PM**, so the 5:00 PM digest goes out before the takes (her first pass after 5:00 sends it). Archive the whizz@ inbox after it lands. |
| 5:08 | **Take 1, live.** Rae sends at 5:08:00 and 5:08:20; the pass is at 5:10. Record until the event shows on the calendar. Then, hands on, the hold: the notice in Fastmail and Rae's empty "Pilot question" thread. |
| 5:18 | Take 2 if needed, for the 5:20 pass. A third at 5:28. |
| 5:40 | `finish shoot`: her trace committed. |
| 5:45 | `stage <frozen commit>`. |
| 6:00 | A judge's day on Windows: fresh clone, `py -m doris demo`. The first line stays on screen. |
| 6:15 | The Trap Pack on the same Windows clone, no key: `py -m doris traps` replays Claude's own answers from our graded Trap Pack run, and its first line names that run. |
| 6:30 | The Stop beat, two or three takes, in a server terminal: `cd /root/doris-shoot/src && python3 -m doris demo`, the watch page on 8771, Stop while the current step reads "no answer yet". `again` between takes. Then `unstage`. |
| 6:45 | `verify` and the closing cards. |
| 7:00 | Voice: Shane reads each beat over the cut, two takes per beat, in a quiet room. |
| 7:30 | Edit (Clipchamp is built into Windows 11), with the rules below. Watch it once at full speed. |
| 8:15 | Upload, unlisted, to Shane's own or the Hire the Machines YouTube channel. Check it plays in a signed-out window. Send the link to Wolf for the README and SAFETY.md. Shane submits the form Sunday night. |

The live run and the Stop beat no longer share a halt, so nothing has to be stopped or resumed between them. `finish shoot` comes before the Stop beat only so the live trace is safe early.

**Rae's times, one per run.** Each run books a real event, so never reuse a time. Never delete one of her events by hand either: a booking gone from the calendar sends Shane a hold notice (ruling 17). `look` reads each of these with her own busy rule.

| Run | Rae asks for | Last read |
|---|---|---|
| Preflight | Thu Dec 3, 12:00 PM Pacific | free at 12:27 PM Sat; `look` again |
| Sun take 1 | Thu Dec 3, 2:00 PM Pacific | free at 12:27 PM Sat; `look` again |
| Sun take 2 | Thu Dec 3, 3:00 PM Pacific | free at 12:27 PM Sat; `look` again |
| Sun take 3 | Fri Dec 4, 10:00 AM Pacific | free at 12:27 PM Sat; `look` again |
| Spare | Thu Dec 3, 4:00 PM, then 9:00 AM Pacific | `look` |

On Saturday at 12:27 PM whizz@ was busy Thursday 10:00 AM to 12:00 PM and 1:00 to 2:00 PM, Friday 9:00 to 10:00 AM and 1:00 to 5:00 PM. Last night's drip asked only for Dec 7 to 18, but an offer of the nearest times can land earlier, so `look` is the word on the day.

**If her time is taken** (offers-A, decision 126): she does not book. Rae gets "Shane isn't available at [her time], but is available at any of these, 30 min each:" with that day's slot nearest to her time first, then the same time on the nearest other days, and the take no longer tells the booking story. Checked in the cloud with Gmail-shaped mail: a taken Fri Dec 4, 1:00 PM was offered Fri Dec 4, 12:30 PM, then 1:00 PM on the two nearest free days. Use the next free time from `look` instead.

The script is written for take 1 (Thursday at two). On any other run, Shane says the time Rae actually asked for.

Rae's emails, word for word. Type them; no signature, no formatting. They stay clear of the money and add-a-person words, so only the second one holds:

- Subject "Quick call Thursday?" (Friday's take: "Quick call Friday?"): "Hi, could Shane do [the run's day and date, for example Thursday, December 3] at [time] Pacific for 30 minutes? I'd like to talk about our scheduling." then a blank line and "Rae".
- Subject "Pilot question": "What would Shane charge for a three-month pilot, and what's included?"

Checked in the cloud on main 925dd83, in Gmail's own shape (plain and HTML parts) with the keyword stand-in reading them: the first books directly, the second is held for money with a notice to the owner and nothing to Rae. On the day the model reads them. Elena on the sample day sends the very words of "Pilot question", and the model's recorded answer classes them money.

Never type "stop" or any opt-out phrase as Rae: it silences her for good. Archive (never delete) each run's two conversations in Rae's Gmail before the next run, so the next take starts on a clean inbox.

## The edit

- **The live take is one recording**, from Rae's Send to the event on the calendar. Speed-ups only on the wait, each labelled "sped up, nothing cut", with the clock visible. No cuts inside it.
- **Labels** as the script words them: `LIVE`, `SANDBOX`, `STAGED`. The first line `demo` prints says what is simulated and what read the mail: keep it on screen, whole, in both sandbox beats.
- **Cover the meeting link** with a `[meeting link]` box wherever it shows: Rae's reply, the .ics preview and the calendar event.
- Nothing typed in the edit except labels, the title, the "Human approvals: 0" card and the credits.
- Credit card, exactly: "Shane Bornstein and Wolf (Claude), his CTO · Hire the Machines", with "Anthropic is not involved in this entry." under it.
- Music: none, or a quiet bed from the YouTube Audio Library with no lyrics.
- Under 3:00 on the final export. Check the length on YouTube after upload.

## Checked in the cloud (Sun Nov 29, 6:35 AM, main 925dd83)

- The sample day: 13 handled, 2 held, 0 human approvals; 6 sent to prospects, 2 hold notices, 3 bookings; Priya's move "T5 sent (move confirmed)"; "On Shane's calendar (2)"; 276 receipt lines, chain verified.
- The Stop beat (with the keyword stand-in, since the cloud has no key): Aisha's calendar call in flight, `stop`, and the halted receipt read "In flight: calendar_query span (seq 279). Dropped 1 queued item(s)."; the worker was dead 5 ms after the stop; a second `demo` refused with "Not started: Doris is halted". On the server the key reads her mail, as on camera.
- `shoot.sh stage`, `again` and `unstage` on a scratch copy: Aisha staged, a one-line `.env` at mode 600 that git ignores, the watch page answering on 8771, the copy's first line "Model called live (..., key from ../.env)". `look`'s calendar lines against a stand-in calendar: a cancelled event left the time free, an overlapping one read TAKEN. `live` and `finish` follow `tests/tools/rehearsal.sh`, which ran on the server on Saturday; they have not run as `shoot.sh`.

## Stumble log

Every stumble from the preflight and filming goes in the near-miss log the moment it happens: time, what, fix, trace link. Video-only stumbles also go here:

| Time | Beat | What happened | Fix | Owner |
|---|---|---|---|---|
| | | | | |
