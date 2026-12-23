# cameo-probe author package: review (2026-11-24)

Scope: the author package (`cameo-probe/`) against contract v0.4. There is no live Cameo here, so the
unmodified Groovy shim was run in Docker (Groovy 2.5.9, 3.0 and 4.0.33) against a stub `com.nomagic`
API (`review/shim-testbed/`). That proves the shim and harness plumbing. It does **not** prove any
Cameo API name the probes use.

## Verdict
The harness is well built and the shim works on its first real run: `doctor` passed 18/18 in both
project and no-project modes, restart keeps the token, and the stop script works. Two defects could
produce **false evidence** or **unannounced model writes**, though, and both should be fixed before
the first live run. The fixes for everything below are applied to `cameo-probe/` in this
repository. Tests went from 74 to 87, all green.

## Findings, most severe first
1. **In-snippet failures were recorded as evidence** (`runner.py`). Only transport errors failed a run.
   A snippet returning `{"ok": false, ...}` (session threw, no project, setup missing) came out
   LIVE_DRAFT and "stable". Observed: with a broken stub, P-SES-001's add threw, yet its observe step
   recorded `remaining: 0`, which reads as proof that "cancel leaves nothing behind". After review
   that would have become LIVE. Fix: a top-level `ok:false` in any phase is a probe failure.
2. **The shim's EDT timeout misreported a running snippet as "cancelled before it ran"**
   (`probe_shim.groovy` `dispatch`). `FutureTask.cancel(false)` returns true for a task that is
   already running. Observed: a 28 s snippet was reported cancelled at 25 s, then wrote to the
   model anyway. Fix: an `AtomicBoolean` claim decides which side wins. Re-tested: a running snippet
   is now reported "still running", and a queued one is cancelled and provably never runs.
3. **"Left state behind" was defined but never checked.** Fix: `run` snapshots the model (element
   count plus the root's children) before each run and after teardown; a difference gives the new
   `left_state` outcome, which counts as INCONCLUSIVE. `--no-state-check` turns it off.
4. **Probes ran with no project open** and produced LIVE_DRAFT reports. Fix: `Probe.needs_project`
   (False only for P-ENV-001); `run` refuses with exit 2. A failed fingerprint now stops the run.
5. **The 1 MB body cap was bypassable** with a chunked request (no Content-Length): 3 MB was read and
   compiled. Fix: the stream read itself is capped and over-limit bodies get 413. Re-tested.
6. **P-ELM-021 is destructive if cancel does not roll back**: it removes a standard profile inside a
   cancelled session. The README now documents the run order (P-SES-001 reviewed first).
7. **The cleanup convention was implicit.** It is now documented and linted: everything added to
   the root must be named `__probe_*`.
8. Minor: `skipped_reason` was never normalized (fixed). The shim README said 73 tests
   (stale; updated). `test_cli.py` and `test_probes.py` define test classes after
   `if __name__ == "__main__"` (harmless). The implementer README still says "the slice has no
   delete clause" although CL-ELM-003 exists (implementer package, not patched).

## First live run: no groovy.json in Cameo
Starting the shim in Cameo failed at compile time: `unable to resolve class groovy.json.JsonSlurper`.
Cameo's macro engine ships core Groovy without the `groovy-json` module. The Docker testbed had
missed this because the stock Groovy images include it. Fix:
- The shim has its own strict JSON parser and an ASCII-only encoder.
- The harness prelude's `__json` is self-contained.
- The doctor check `groovy_json_available` is replaced by `prelude_json_is_exact`, which round-trips
  escapes, non-ASCII, an emoji, numbers, null and nesting.
- `tests/test_hardening.py` (`CoreGroovyOnlyTests`) fails if the shim or any snippet uses `groovy.json`.
- The testbed now deletes the `groovy-json` jar. Verified on Groovy 2.5.9, 3.0.25 and 4.0.33: doctor
  18/18, every probe stable over `--repeat 2`, and `parser_checks.py` 20/20, including 15
  malformed bodies that get HTTP 400.

## Second live run: doctor 18/18, Groovy 5, and the target's Python
- With the fix, `doctor` passed 18 of 18 inside Cameo: **Java 17.0.19, Groovy 5.0.6**. That is newer
  than anything the testbed covered, so Groovy 5.0 (`groovy:5.0-jdk17`, which happens to be the same
  5.0.6 on Java 17.0.19) was added. All four versions pass with `run_all.sh`.
- The Cameo calls the shim and P-ENV-001 make work (`Application.getInstance`, `getProject`,
  `getPrimaryModel`, `getElementsFactory`, the GUI log). All other API names in the probes are still unverified.
- **The target's Python** (3.15 in `C:\Program Files\Python315`, PowerShell) prints `[SECURITY] Pip
  installation is disabled in this Python environment.` **to stdout** at every start, from
  `Lib\site-packages\sitecustomize.py`. `python -S` suppresses it. The harness is unaffected, but an
  MCP server's stdout would be corrupted. With pip blocked, packages such as the `mcp` SDK cannot be
  installed either. Recorded in the contract as A-005 and D-024: the server is standard-library only,
  launched with `-S`, and checked by the new T-MCP-001-09. The reference server's selfcheck shows that
  the test catches a launch without `-S`.
- Windows: the doctor's output viewed with `Get-Content` shows mojibake (`├⌐`) because the file is
  UTF-8. Use `Get-Content -Encoding utf8`. The check compares inside Python and passed.

## Still needs a live Cameo
Every Cameo API name in the probes and the shim (SessionManager, ModelElementsManager,
StereotypesHelper, ProjectUtilities, getHumanType, eClass, ...; `ElementsFactory` is only known to be
obtainable). Cameo's Groovy (5.0.6) and the macro route are now known to work. The 7 backlog probes (P-SES-002/003,
P-THR-001/002, P-ELM-004/010/011) are not written.

Optional: a `doctor` check for finding 2 would need to block Cameo's EDT for about 25 s, so it is
left as a manual check (`late_write.py` in the testbed).

## Reproduce
    cd cameo-probe && python3 -m unittest discover -s tests -t .     # 90 tests
    review/shim-testbed/run_all.sh    # from the repo root: Groovy 2.5/3.0/4.0/5.0, no groovy-json; doctor, probes, parser
    # or one version by hand, from the repo root:
    W=$PWD/review/shim-testbed
    docker run --rm -u $(id -u) -v $W:/w -w /w/stubs groovy:4.0-jdk17 bash -c 'groovyc -d /w/classes $(find . -name "*.groovy")'
    docker run -d --name shim --network host -v $W:/w -v $PWD/cameo-probe/shim:/shim \
      -e JAVA_OPTS="-Djava.awt.headless=true -Dcameo.probe.shim.token=t" \
      -u 0 groovy:4.0-jdk17 bash -c 'rm -f $GROOVY_HOME/lib/groovy-json*.jar   # as in Cameo
        groovy -cp /w/classes /w/run_shim.groovy /shim/probe_shim.groovy'
    cd cameo-probe && CAMEO_PROBE_TOKEN=t python3 -m cameo_probe doctor --url http://127.0.0.1:18750/probe --expect-project yes
    python3 ../review/shim-testbed/late_write.py      # EDT timeout honesty (takes ~35 s)
    python3 ../review/shim-testbed/parser_checks.py   # the shim's own JSON parser and encoder
