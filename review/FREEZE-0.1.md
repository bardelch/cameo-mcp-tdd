# What stands between 0.1 and its freeze

State of 2026-12-31, brought up to date on 2027-01-01. The 42 clauses of 0.1 were checked one by one against the contract's own rule (section 2): DRAFT, PROBED (nothing
ASSUMED or OBSERVED left), READY (only LIVE or DECISION, and every statement tested), FROZEN (a blind build with no new defect).

## Result

- **All but four clauses have nothing open in their text.** The four are CL-DSP-001, CL-DSP-002, CL-VAL-002 and CL-PRJ-002 (next table). G-023, the rule that
  every clause shares and that held up all of them, is settled: P-SPC-004 ran again on 2027-01-01.
- **Three statements had no test.** They have now: whether a time trigger is relative (CL-STM-001 B7), no session when there is nothing to do
  (CL-STR-001 B7), and the order of stereotypes (CL-ELM-002 B7). The plugin was right about all three.
- Many other statements are tested although no test names them. Two need no test: how to build a diagram (CL-DGM-001 B6) and when the version
  number goes up (CL-HSK-002 B5).

## What is still assumed

| Where | What | What settles it |
| --- | --- | --- |
| CL-DSP-001 B1 (and CL-DSP-002) | The 18 display property IDs that SysML adds do not depend on the user's language. For all others P-DGM-049 showed it | A Cameo in another language, or accepting it as it is |
| CL-VAL-002 B2 | `isIgnored` tells what the user marked as ignored | Somebody must ignore a finding by hand in Cameo; then a probe |
| CL-VAL-002 B3 | Validation skips read-only elements, and leaves a saved project saved | A probe on a saved project, next to P-PRJ-002 |
| CL-PRJ-002 B3 | How a save behaves | P-PRJ-002, which saves the project and needs its own permission |
| A-006 | What Cameo's plugin folder expects, and that `init()` runs once | An installation, which comes with 1.0. It is no clause, so it need not hold up 0.1 |

## Decisions of 0.1 that are still Proposed

Four, all about security: **D-083**, **D-093** and, since 2027-01-01, **D-133** (no web pages) and **D-134** (no hidden text); the last
two stay Proposed while their effects are watched. The other twelve were accepted on 2026-12-31. The first two keep text that Cameo might run
switched off. The owner first tries how much that limits the work. Accepting one changes nothing; changing one costs a clause, its tests and a new live run.

## Live runs that are missing

Done on 2026-12-31, with the build of `88b5142`: version 8, with the corrections of CD-070 and CD-071; version 5, in both projects, with the
deletes and with no project open; slow connections (T-GLB-001-09), through a tunnel. The commit that gets the first final tag must pass these again.
Since then every request needs a token (G-029), the bridge can be loaded read only (G-030), and some texts are refused (G-031, G-032). The token and the refused texts passed live on 2027-01-01 at version 10; loading the bridge read only has not run live.

1. The 6 tests that need Cameo started with `-Dcameo.mcp.allow.runnable_text=true`. Where Cameo's folder cannot be changed, they must wait.
2. The 4 tests that need a validation suite made by hand. They need no switch.
3. The 2 tests that save, after P-PRJ-002, with their own permission and the switch for saving.

## Blind builds that are missing

| Side | Built blind so far | Missing |
| --- | --- | --- |
| Python server | Versions 1 and 5 (2026-12-25, 2026-12-26) | A build of today's text with no new defect |
| Java plugin | Version 1 (2026-12-28) | Versions 2 to 5, then a build with no new defect |

## Order

1. Settle the last two decisions, so that a blind build does not have to be repeated.
2. One live session: runs 1, 2 and 4, and 3 if saving is allowed.
3. Blind builds of both sides. New defects are corrected, and only the clauses they touch are built again.
4. Freeze. A final tag goes on exactly the commit that passed live; it may cover later releases too (`RELEASE-ROADMAP.md`, Tags).
