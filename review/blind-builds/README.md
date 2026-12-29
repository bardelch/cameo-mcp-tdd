# Blind builds (authors only)

What an agent built from the contract and the implementer package alone, unchanged, with its own notes.
Not part of the implementer package: a later blind build must not see it.

| Date | Built | First run | After its own fix | Defects |
| --- | --- | --- | --- | --- |
| 2026-12-25 | Phase 1 MCP server (`2026-12-25-phase1-server/`) | 25 of 29 passed | 29 of 29 | 30 notes, logged as CD-013 to CD-025, closed the same day |
| 2026-12-26 | Version 5 MCP server, all 40 tools (`2026-12-26-phases1-5-server/`) | 60 of 64 passed | 64 of 64 | 31 notes, logged as CD-026 to CD-037, closed the same day |
| 2026-12-28 | Phase 1 Java plugin (`2026-12-28-phase1-plugin/`) | 18 of 20 passed | 20 of 20 | 24 notes, logged as CD-038 to CD-051, closed the same day except what waits for P-REL-010 |

Each build is kept as it was made, before those fixes, so none is the version to use. The only change: the builder's folder was cut
from the paths in the plugin's `first_run.txt`. The first fails T-MCP-002-19, T-MCP-003-12 and T-MCP-003-13 of today's suite.

The second fails 7 of today's 72 tests, all on rules that its notes led to: T-MCP-001-07 and T-VER-007-06 (the time limit
for a check), T-VER-002-03, T-VER-003-04, T-VER-007-02, T-VER-007-05 and T-VER-007-07.

The plugin fails T-GLB-001-06, T-GLB-001-07, T-ELM-001-20, T-ELM-001-21 and T-ELM-002-13 of today's tests, again on rules that its notes led to. Its
corrected copy is `cameo-plugin/`.

`python3 review/make_handoff.py OUT` makes the folder for a blind build of the plugin, outside this repository, and
refuses if anything in it names the authors' side. Run the build in a new session started in that folder, ideally on a computer
or account without this repository.
