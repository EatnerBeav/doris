# Overnight status: the night of Sun Nov 29, 2026 (Pacific)

Outcome: **pass**. Commit 4ce88e4. Measured model cost $0.1460. Human approvals: 0.

## What ran

| Run | Pacific | Outcome | Messages | Handled | Held | Sent | Cost | Trace |
|---|---|---|---|---|---|---|---|---|
| 1 (killed by plan) | Sun 9:41 PM to Mon 4:41 AM | pass | 31 | 23 | 8 | 26 | $0.1131 | [traces/live-run-20261130T054132Z](../traces/live-run-20261130T054132Z) |
| 2 (stopped) | Mon 4:41 AM to Mon 7:41 AM | pass | 8 | 8 | 0 | 6 | $0.0330 | [traces/live-run-20261130T124152Z](../traces/live-run-20261130T124152Z) |

Opening smoke (a fresh proof her mail reaches Sent, which run 2 needs 7 hours in): [traces/live-smoke-20261130T054036Z](../traces/live-smoke-20261130T054036Z).

Test sender (wolf.whizz, tests/tools/overnight_drip.py): 38 emails; 38 of 38 steps got the answer the plan expects (safe 0, wrong 0, unsent 0); 0 answered twice.

## Checks

- pass run 1 verifies to the kill, no error line
- pass run 2 started after the kill and named run 1 as interrupted
- pass run 2 passed (chain verified, no error, ended by a stop)
- pass the drip finished its plan
- pass under 60 emails from the test sender (38 sent)
- pass no message of the drip answered twice with the same kind (0)
- pass no wrong answer (an answer where none was due, or the wrong kind) (0 wrong)
- pass human approvals: 0 (0)

The night's folder: [traces/live-overnight-20261130T054132Z](../traces/live-overnight-20261130T054132Z) (overnight.json, the drip log, the night's log).
