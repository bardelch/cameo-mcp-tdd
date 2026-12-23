# Live evidence

Probe evidence files from runs against a live Cameo, kept as they were produced (`evidence/` itself
is git-ignored). One folder per run date, then the harness's own `<family>/<probe>.json` layout.

| Date | Probe | Cameo | Result | Reviewed |
| --- | --- | --- | --- | --- |
| 2026-12-23 | P-ENV-001 (first version) | Java 17.0.19, Groovy 5.0.6, Windows 11 | Stable over 3 runs, no state left. The four bindings are present. **No Cameo version found**: none of the guessed `Application` getters exist, so `applicationGetters` is empty. The root element ID was not recorded. The probe was revised to discover both; rerun needed | Yes: not enough for LIVE (no Cameo version) |
