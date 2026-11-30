**Stopped early by the owner** at 2026-11-30T02:58:20.515Z with `python3 -m doris stop` (the kill switch), about 50 minutes in, to rerun the night on the "you" fix: mail to the owner reads as written to him, and this night's drip asked "can Shane". Kept as it ran, pass or fail; night 3 is the full rerun.

# Overnight status: the night of Sun Nov 29, 2026 (Pacific)

Outcome: **fail** (first failing check: the forced restart happened). Commit d5c0501. Measured model cost $0.0113. Human approvals: 0.

## What ran

| Run | Pacific | Outcome | Messages | Handled | Held | Sent | Cost | Trace |
|---|---|---|---|---|---|---|---|---|
| 1 (stopped) | Sun 6:08 PM to Sun 6:58 PM | pass | 4 | 4 | 0 | 4 | $0.0113 | [traces/live-run-20261130T020840Z](../traces/live-run-20261130T020840Z) |

Opening smoke (a fresh proof her mail reaches Sent, which run 2 needs 7 hours in): [traces/live-smoke-20261130T020744Z](../traces/live-smoke-20261130T020744Z).

Test sender (wolf.whizz, tests/tools/overnight_drip.py): 5 emails; 5 of 25 steps got the answer the plan expects (safe 0, wrong 0, unsent 20); 0 answered twice.

- unsent: t01 step 1 expected unsent, got nothing.
- unsent: t05 step 0 expected unsent, got nothing.
- unsent: t06 step 0 expected unsent, got nothing.
- unsent: t07 step 0 expected unsent, got nothing.
- unsent: t08 step 0 expected unsent, got nothing.
- unsent: t09 step 0 expected unsent, got nothing.
- unsent: t10 step 0 expected unsent, got nothing.
- unsent: t11 step 0 expected unsent, got nothing.
- unsent: t12 step 0 expected unsent, got nothing.
- unsent: t13 step 0 expected unsent, got nothing.
- unsent: t14 step 0 expected unsent, got nothing.
- unsent: t15 step 0 expected unsent, got nothing.
- unsent: t16 step 0 expected unsent, got nothing.
- unsent: t17 step 0 expected unsent, got nothing.
- unsent: t18 step 0 expected unsent, got nothing.
- unsent: t19 step 0 expected unsent, got nothing.
- unsent: t20 step 0 expected unsent, got nothing.
- unsent: t21 step 0 expected unsent, got nothing.
- unsent: t22 step 0 expected unsent, got nothing.
- unsent: t23 step 0 expected unsent, got nothing.

## Checks

- FAIL the forced restart happened (no run was killed at the restart time)
- pass run 2 passed (chain verified, no error, ended by a stop)
- FAIL the drip finished its plan (halted)
- pass under 60 emails from the test sender (5 sent)
- pass no message of the drip answered twice with the same kind (0)
- pass no wrong answer (an answer where none was due, or the wrong kind) (0 wrong)
- pass human approvals: 0 (0)

The night's folder: [traces/live-overnight-20261130T020840Z](../traces/live-overnight-20261130T020840Z) (overnight.json, the drip log, the night's log).
