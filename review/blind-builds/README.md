# Blind builds (authors only)

What an agent built from the contract and the implementer package alone, unchanged, with its own notes.
Not part of the implementer package: a later blind build must not see it.

| Date | Built | First run | After its own fix | Defects |
| --- | --- | --- | --- | --- |
| 2026-12-25 | Phase 1 MCP server (`2026-12-25-phase1-server/`) | 25 of 29 passed | 29 of 29 | 30 notes, logged as CD-013 to CD-025, closed the same day |

The kept server was built before those fixes. It fails T-MCP-002-19, T-MCP-003-12 and T-MCP-003-13 of today's suite.
