# What stands between 0.1 and its freeze

State of 2026-12-31. The 42 clauses of 0.1 were checked one by one against the contract's own rule (section 2): DRAFT, PROBED (nothing
ASSUMED or OBSERVED left), READY (only LIVE or DECISION, and every statement tested), FROZEN (a blind build with no new defect).

## Result

- **36 clauses are PROBED, 6 are DRAFT, none is READY.** READY waits for G-021, a rule that every clause shares and that still rests on an assumption.
- **Three statements had no test.** They have now: whether a time trigger is relative (CL-STM-001 B7), no session when there is nothing to do
  (CL-STR-001 B7), and the order of stereotypes (CL-ELM-002 B7). The plugin was right about all three.
- Many other statements are tested although no test names them. Two need no test: how to build a diagram (CL-DGM-001 B6) and when the version
  number goes up (CL-HSK-002 B5).

## What is still assumed

| Where | What | What settles it |
| --- | --- | --- |
| G-021 (all clauses) | Cameo gives the same Project object while a project is open | P-SPC-004, and the live run on two projects |
| CL-SPC-001 B2 | No new classifier is abstract | P-SPC-004 |
| CL-DGM-009 B5 | A layout moves only what is selected | P-DGM-049 |
| CL-DSP-001 B1 (and CL-DSP-002) | Display property IDs do not depend on the user's language | P-DGM-049 |
| CL-VAL-002 B2 | `isIgnored` tells what the user marked as ignored | Somebody must ignore a finding by hand in Cameo; then a probe |
| CL-VAL-002 B3 | Validation skips read-only elements, and leaves a saved project saved | A probe on a saved project, next to P-PRJ-002 |
| CL-PRJ-002 B3 | How a save behaves | P-PRJ-002, which saves the project and needs its own permission |
| A-006 | What Cameo's plugin folder expects, and that `init()` runs once | An installation, which comes with 1.0. It is no clause, so it need not hold up 0.1 |

## Decisions of 0.1 that are still Proposed

Fourteen: D-071, D-073, D-080, **D-083**, D-084, D-085, D-086, D-088 (only the number 500), D-089, D-090, D-091, D-092, **D-093**, D-115.
D-083 and D-093 are about security. Each is written and tested as proposed, so accepting one changes nothing; changing one costs a clause, its
tests and a new live run.

## Live runs that are missing

1. The corrected build at version 7 (CD-070 to CD-072), and again at version 5.
2. The 14 tests with no project open.
3. The 6 tests that need Cameo started with `-Dcameo.mcp.allow.runnable_text=true`, and 4 that need a validation suite made by hand.
4. Slow connections (T-GLB-001-09): `live_session.ps1 -Limits` on the computer that runs Cameo.
5. The 2 tests that save, after P-PRJ-002, with their own permission.

## Blind builds that are missing

| Side | Built blind so far | Missing |
| --- | --- | --- |
| Python server | Versions 1 and 5 (2026-12-25, 2026-12-26) | A build of today's text with no new defect |
| Java plugin | Version 1 (2026-12-28) | Versions 2 to 5, then a build with no new defect |

## Order

1. Settle the decisions, so that a blind build does not have to be repeated.
2. One live session: the two probes, runs 1 to 4, and 5 if saving is allowed.
3. Blind builds of both sides. New defects are corrected, and only the clauses they touch are built again.
4. Freeze, and tag `v0.1.0` on exactly the commit that passed live.
