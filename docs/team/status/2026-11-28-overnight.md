# Overnight status: the night of Sat Nov 28, 2026 (Pacific)

Outcome: **pass**. Commit cda4484. Measured model cost $0.1363. Human approvals: 0.

## What ran

| Run | Pacific | Outcome | Messages | Handled | Held | Sent | Cost | Trace |
|---|---|---|---|---|---|---|---|---|
| 1 (killed by plan) | Sat 8:01 PM to Sun 3:01 AM | pass | 31 | 23 | 8 | 27 | $0.1080 | [traces/live-run-20261129T040111Z](../../../traces/live-run-20261129T040111Z) |
| 2 (stopped) | Sun 3:01 AM to Sun 6:01 AM | pass | 7 | 7 | 0 | 5 | $0.0283 | [traces/live-run-20261129T110131Z](../../../traces/live-run-20261129T110131Z) |

Opening smoke (a fresh proof her mail reaches Sent, which run 2 needs 7 hours in): [traces/live-smoke-20261129T040016Z](../../../traces/live-smoke-20261129T040016Z).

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

The night's folder: [traces/live-overnight-20261129T040111Z](../../../traces/live-overnight-20261129T040111Z) (overnight.json, the drip log, the night's log).
