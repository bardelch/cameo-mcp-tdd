# cameo-probe (authors only)

Probe harness for the Cameo MCP Bridge TDD contract. It runs small experiments against a
live Cameo and records the observations the contract cites as evidence.

**Authoring tooling. Never give this package, the probe shim or the reference repository to
implementers** (contract section 2.4). Python 3.10+, standard library only.

## Run

The commands are for Windows PowerShell (5.1 or 7), which is where Cameo usually runs. Run them
from the `cameo-probe` folder: Python finds the `cameo_probe` package in the current folder.

```powershell
cd C:\path\to\cameo-mcp-tdd\cameo-probe
py --version                                          # Python 3.10 or newer
py -m unittest discover -s tests -t . -v              # harness tests, no Cameo needed
py -m cameo_probe list
$env:CAMEO_PROBE_TOKEN = "paste-the-token-here"
py -m cameo_probe doctor --url http://127.0.0.1:18750/probe --expect-project yes   # trust no probe before this is clean
py -m cameo_probe run --url http://127.0.0.1:18750/probe --family elements --repeat 3 --out evidence
```

- `py` is the Windows Python launcher. If PowerShell does not find it, use `python` instead.
  If `python` opens the Microsoft Store, Python is not installed: install it from python.org.
- `doctor` and `run` need the shim's token, either from `$env:CAMEO_PROBE_TOKEN` or from
  `--token "..."`. `$env:` lasts only as long as that PowerShell window. Keep the quotes, and do
  not type angle brackets around the token: PowerShell reserves `<`.
- To save output to send to someone, use `py -m cameo_probe doctor ... *> doctor.txt`
  (`*>` also captures errors). Characters the file's encoding cannot hold are written as escapes
  such as `\U0001f600`. Evidence files are always UTF-8 JSON.
- On Linux or macOS, use `python3` in place of `py` and `export CAMEO_PROBE_TOKEN=...`.

The shim is in `shim/` (see `shim/README.md`).

## How a probe works

A probe is a hypothesis plus Groovy snippets: optional precondition, setup, one action,
observation steps, and teardown (always run). Each snippet `return`s a JSON string
(`return __json([...])`). Behaviour under test is caught inside the snippet and returned;
anything that escapes is a probe failure, not an observation. A snippet that returns a top-level
`"ok": false` is also a probe failure (it could not do its job); put the behaviour under test in other
fields, as P-ELM-002's `applyNull` does. Snippets use fully qualified
names and no `import` lines, because the harness prepends a prelude defining `__json`.
Do not use `groovy.json` (`JsonOutput`, `JsonSlurper`): Cameo's macro engine does not ship it.
`tests/test_hardening.py` checks every built-in snippet for it.

The runner repeats each probe, replaces IDs with `<ID:n>` and timestamps with `<TS>`
(`normalize.py`), compares runs, and writes `evidence/<family>/<probe>.json`. Reports carry no
wall-clock time, so re-runs diff cleanly.

## Evidence levels

| Level | Meaning |
| --- | --- |
| `SCRIPTED` | From a test double. Written only to `evidence/_scratch/`, never counted. |
| `LIVE_DRAFT` | Live run of a probe a human has not reviewed. |
| `LIVE` | Live, reviewed probe, stable across repeats. Only this upgrades a contract tag to LIVE. |
| `INCONCLUSIVE` | Live but failed, flaky or left state behind (`run` snapshots the model before each run and after its teardown; `--no-state-check` turns that off). |
| `SKIPPED` | Precondition not met on every run. |

Run order on a new Cameo: `doctor`, then P-ENV-001 and P-SES-001, and review P-SES-001 before the
rest. P-ELM-021 calls `removeElement` on a standard profile and relies on `cancelSession` to undo it,
which is exactly what P-SES-001 establishes. `run` refuses probes that need a project when none is
open (only P-ENV-001 runs without one).

Cleanup convention: a probe creates its elements directly under the root model, or inside a package
there, named `__probe_<id>__`; `CLEANUP` removes only those (checked by `tests/test_hardening.py`).

Review workflow: run the draft live, read the evidence, fix the snippet if it misbehaved, then
set `status="reviewed"` in the probe, re-run, and update the contract clause.

## Probe shim protocol v0

`HttpExecutor` POSTs `{"code": "<groovy>", "thread": "edt"|"http"}` with an `X-Probe-Token`
header and expects
`{"ok": true, "result": "<string>"}` or `{"ok": false, "error_type": "...", "error_message": "..."}`.
The shim runs the snippet inside the Cameo JVM with `project`, `application`, `primaryModel`
and `ef` bound. It executes arbitrary code: bind 127.0.0.1 only and probe disposable projects.
The shim is a Groovy macro, `shim/probe_shim.groovy` (contract D-005).

## Known gaps

- No Groovy snippet has been run: they use Cameo API names written from general knowledge
  and are all `draft`. The Python harness itself is tested (including with mutation checks).
- The shim's Groovy has run outside Cameo (Groovy 2.5.9, 3.0 and 4.0.33 in Docker, against a stub
  `com.nomagic` API): `doctor` passes 18/18 and every probe completes. Nothing has run against a live
  Cameo, so the Cameo API names are still unverified. `doctor` is the acceptance test for the shim.
- The default ID patterns in `normalize.py` are assumptions to confirm with P-ELM-001.
