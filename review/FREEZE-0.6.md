# What stands between 0.2 to 0.6 and their freeze

State of 2027-01-01, by the same rule as `FREEZE-0.1.md`: DRAFT, PROBED (nothing ASSUMED or OBSERVED left), READY (only LIVE or DECISION, and every
statement tested), FROZEN (a blind build with no new defect). Each statement of the 35 clauses was looked at: its tag, and a test that would fail if it were broken.

## Result

| Release | Clauses | Text | Passed live |
| --- | --- | --- | --- |
| 0.2 Search and relationships | 8 | Nothing open | Yes, but for guards and use case conditions, which need the switch for runnable text |
| 0.3 Structure diagrams | 5 | Nothing open | Yes |
| 0.4 Behavior diagrams | 5 | Nothing open | Yes |
| 0.5 Clean-up | 7 | Nothing open | Yes |
| 0.6 Requirements | 3 | Nothing open | Yes |
| 0.6 Tables and matrices | 6 | CL-TAB-002, CL-TAB-003, CL-MTX-001 and CL-MTX-003 rest on assumptions | No |
| 0.6 Misleading text | 1 | Nothing open | Runs in the server; not tried on a real model yet |

The two clauses on snapshots (0.7) have nothing open either.

## Statements that had no test

Four, and all have one now: an Extend brings no extension point (CL-REL-006 B2), a circle of Extends is allowed (B3), a shape stays when the lane of its
element changes later (CL-DGM-014 B6), and how long a check may take for a long text (CL-VER-008 B4, CD-081). The plugin was right about the first three; the last
was a defect in the reference server. These need none: CL-DGM-014 B6 for a use case's subjects (Cameo was only probed with lanes), CL-VER-008 B3, CL-VER-010 B7 and
CL-SNP-001 B4, which say what the bridge does not promise.

## What is still assumed

| Where | What | What settles it |
| --- | --- | --- |
| CL-TAB-003, before B1 | A column's ID ends in the name of the derived property it shows | A table with a harmless derived property of our own; only with the owner's consent |
| CL-TAB-003 B1 | Cameo may work out hidden columns too, so a script in one is in the way | The same. If it does not, more tables can be read |

Settled by the probes of 2027-01-02: where columns, scope and types are stored (the rule for columns had to change), 2,000 rows, the cause in a cell, Satisfy found by its ID, where the
implied criterion and `MatrixFilter` lie. 500 elements of a matrix were measured up to 99.

## Decisions that are still Proposed

D-097 (0.2, conditions and guards need the switch), which waits for the owner's trial, and D-137 and D-140 (0.6), the size limits, which were measured on 2027-01-02 and wait for the owner. D-135, D-136, D-138, D-139 and D-141 were
accepted on 2027-01-01, the first and the fourth with a switch each. D-133 and D-134 concern every release and stay Proposed while their
effects are watched.

## What is missing, in order

1. The live session at version 12: the probes above, then every test, on one load.
2. The decisions above.
3. Live runs that need a switch, a validation suite or a save: the list in `FREEZE-0.1.md`.
4. Blind builds of both sides up to version 12. None covers 0.2 to 0.6 so far: the plugin was built blind for version 1, the server for versions 1 and 5.
5. Freeze.

Reports are no longer part of 0.6. They moved to 0.9 (D-142), because a report template is code (P-RPT-001).
