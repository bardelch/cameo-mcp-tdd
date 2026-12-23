# Live evidence

Probe evidence files from runs against a live Cameo, kept as they were produced (`evidence/` itself
is git-ignored). One folder per run date, then the harness's own `<family>/<probe>.json` layout.

| Date | Probe | Cameo | Result | Reviewed |
| --- | --- | --- | --- | --- |
| 2026-12-23 | P-ENV-001 r1 (first version) | Java 17.0.19, Groovy 5.0.6, Windows 11 | Stable over 3 runs, no state left. The four bindings are present. **No Cameo version found**: none of the guessed `Application` getters exist, so `applicationGetters` is empty. The root element ID was not recorded. The probe was revised to discover both; rerun needed | Yes: not enough for LIVE (no Cameo version) |
| 2026-12-23 | P-ENV-001 r2 (version discovery) | Cameo 2024x Refresh 3 HF3 (`Cameo 2024r3hf3`), core 2024.3.0-36, Java 17.0.19, Groovy 5.0.6 | Stable over 3 runs, no state left. The Cameo build appears only in the name of the jar that holds `Application`: `lib/core-2024.3.0-36-a3eb0400.jar`. `getOpenAPIVersion` = `1.2`. `getVersionManager` returns an obfuscated class (`com.nomagic.magicdraw.g.e`), and its hash code would change between sessions. `ApplicationEnvironment` exists but has no static version getter. Root ID `eee_1045467100313_135436_1`, normalized to `<ID:1>` (shape `xxx_#############_######_#`). Probe revised again (r3): look inside returned objects, use `getInstance()` instances, mask hash codes | Yes: Cameo version now recorded, but where the plugin should read it from is still open |
| 2026-12-23 | P-ENV-001 r3 (inside version objects) | Cameo 2024x Refresh 3 HF3, core 2024.3.0-36 | Stable over 3 runs, no state left. Results match r2, except that the version manager (`com.nomagic.magicdraw.g.e`) has no public interfaces and no version getters. Conclusion: in this build the public API does not expose the product version. Only the core jar's file name carries it | Yes: the search for a version source is finished |
| 2026-12-23 | P-SES-001 r1 | Cameo 2024x Refresh 3 HF3, core 2024.3.0-36 | Stable over 3 runs, no state left. `SessionManager.createSession`/`cancelSession`, `ElementsFactory.createClassInstance` and `ModelElementsManager.addElement` run without error, and no `__probe_ses001__` remains after the cancel. **Not enough for review:** the probe never checked that the element really was in the model before the cancel, so "0 remaining" could be vacuous, and it did not check G-006's "no session open". Revised (r2): `presentInSession`, `ownerAfterCancel`, `sessionOpenAfter`; rerun needed | Yes: not enough for LIVE |

Outcome: P-ENV-001 r3 is marked `reviewed`, so its later runs produce LIVE evidence. The contract tags CL-HSK-001 B5
LIVE from it, and D-025 sets the rule: read `cameo_version` from the core jar's file name, otherwise null.
