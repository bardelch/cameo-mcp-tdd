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

### All waiting probes in one go

`live_session.ps1` runs the probes that still wait for a live run and zips the evidence. Since
2027-01-02 these are P-ENV-002, which compares names and runs again whenever the fake Cameo gains some,
and P-PRJ-002, which saves the project. Start `shim/probe_shim.groovy` in Cameo, have a disposable project ready that you have saved once by hand, then:

```powershell
powershell -ExecutionPolicy Bypass -File .\live_session.ps1
```

With `-Limits` it runs only the plugin's test of time limits and simultaneous requests (T-GLB-001-09), which a run through a tunnel
leaves out. That needs the plugin, but no shim or token.

It asks for the token, runs `doctor`, shows the open project's name and starts only after you type `yes`.
Each probe is its own command, so a crash loses at most one result. P-PRJ-002, which **saves the open
project**, runs only if you type the project's name. The result is `evidence/session-<time>.zip`; nothing is
sent anywhere. After a crash, run what is left with `-Probe P-DGM-005,P-VAL-002`.

The script was tested with PowerShell 7 against the stub Cameo and checked for 5.1 with
PSScriptAnalyzer. An earlier version ran on Windows on 2026-12-27; the
later live runs were made from another machine, through a tunnel.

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

The backlog probes (P-SES-002, P-SES-003, P-THR-001, P-THR-002, P-ELM-004, P-ELM-010, P-ELM-011) need
a disposable project, and P-ELM-004 needs one with SysML (it skips otherwise). Two of them act on more
than the probe's own elements:
- P-SES-002 calls Cameo's undo once, after two sessions of its own. If it finds no undo API, it
  only records where it looked.
- P-THR-002 keeps the EDT busy for about 2.5 s, so Cameo pauses briefly.

The Phase 2 probes (`--family diagrams`: P-REL-001, P-REL-002, P-DGM-001 to -004) create a package with
classes, relationships and diagrams, then remove it. P-DGM-002 to -004 need a project with SysML and
skip otherwise. P-DGM-001 on a UML project loads SysML into it for good, so it is reported as INCONCLUSIVE and only its
first run counts; close that project without saving.

The Phase 3 probes are `--family editing` (P-SPC-001, P-STR-001, P-STR-002, P-STM-001) and, on its own,
`--family saving` (P-PRJ-002). **P-PRJ-002 saves the open project to its file.** Use a disposable project
that you have saved once by hand; it skips otherwise. After it, the probe's class is removed from the open
model but stays in the saved file until you save again.

The Phase 4a probes are `--family drawing` (P-DGM-005 to -008, P-DSP-001, P-GUI-001) and need SysML. Run
P-GUI-001 with a diagram open and something selected in it and in the containment tree; it records only
types and counts of what is selected, no names.

The Phase 5 probes are `--family checks` (P-REL-003, P-REL-004, P-VAL-001, P-VAL-002); only P-REL-003
needs SysML. P-VAL-002 runs every validation suite on a small package of its own, which may take a while.

The follow-up probes are `--family followup` (`probes/followup.py`); all but P-VAL-003, P-VAL-004 and P-VAL-005 need SysML.
Several call Cameo's undo, each time right after a session of their own (P-DGM-010, P-ELM-018, P-ELM-019, P-STR-003), so do not
edit the project while they run. P-GUI-002 opens a diagram of its own, closes it and reopens the one you had.
P-THR-003 creates 2,000 elements.

The probes of releases 0.6 and 0.7 are in `probes/exchange.py`, also family `followup`, and need SysML: P-REQ-001, P-TAB-001, P-TAB-002, P-MTX-001, P-MTX-002, P-RPT-001, P-MAP-001,
P-MAP-002 and P-MAP-003 (one small Relation Map each; the last opens it, so it is not queued).
P-TAB-003 and P-TAB-004 (up to 2,000 requirements; it stops when one read takes more than 5 seconds) P-TAB-006 (one requirement, two small tables) and P-TAB-007 (one requirement, one block, a few small tables) are there too, and P-MTX-003 (one matrix, up to 50 blocks and 50 requirements).
P-GUI-003 is there too: it makes elements with HTML in their names and looks whether Cameo draws them so. The address is its own, on 127.0.0.1.
P-GUI-004 does the same on a diagram.
P-SPC-005 writes nothing: it counts the HTML tags in the texts of the open project, and tells more if somebody first formats a documentation by hand
and puts a link to another element into it.
P-REQ-001, P-TAB-001 and P-MTX-002 call Cameo's undo. P-RPT-001 reads the template files that came with Cameo and generates no report.

P-ENV-002 compares Cameo's Java names, signatures and checked exceptions with the ones the implementers' fake Cameo assumes
(`probes/fake_api.py`, made from the fake's sources by `python -m tests.test_fake_api`), and tries a Region under the root
model in a cancelled session. Its review holds for the classes the fake has now: after a change of them, run it live again. It names only profiles that Cameo itself calls attached.

P-THR-001 and P-THR-002 must run on the EDT, the default `--thread`. They start their own threads.

Cleanup convention: a probe creates its elements directly under the root model, or inside a package
there, named `__probe_<id>__`; `CLEANUP` removes only those (checked by `tests/test_hardening.py`).

### Clean-up

`run` ends with a clean-up section: it looks once more for elements named `__probe_...` directly under the root model, removes them
and says so. If something stays, or Cameo no longer answers, it says that too and the exit code is 1. `live_session.ps1` does the same.
After a dropped tunnel or a crash, do it by hand:

```powershell
py -m cameo_probe cleanup --url http://127.0.0.1:18750/probe            # only lists
py -m cameo_probe cleanup --url http://127.0.0.1:18750/probe --remove   # removes what it lists
```

Nothing is saved, and one undo in Cameo brings the removed elements back. When a session is open in Cameo, nothing is removed.


Review workflow: run the draft live, read the evidence, fix the snippet if it misbehaved, then
set `status="reviewed"` in the probe, re-run, and update the contract clause.

## Probe shim protocol v0

`HttpExecutor` POSTs `{"code": "<groovy>", "thread": "edt"|"http"}` with an `X-Probe-Token`
header and expects
`{"ok": true, "result": "<string>"}` or `{"ok": false, "error_type": "...", "error_message": "..."}`.
Either reply also has `"dialogs": ["<title> (<class>)"]` if Cameo asked the user something while an `edt` snippet waited or ran.
While such a dialog is open the shim refuses `edt` snippets, and `run` stops at the first one: no repeats and no further probes.
The shim runs the snippet inside the Cameo JVM with `project`, `application`, `primaryModel`
and `ef` bound. It executes arbitrary code: bind 127.0.0.1 only and probe disposable projects.
The shim is a Groovy macro, `shim/probe_shim.groovy` (contract D-005).

## Known gaps

- The ten Phase 1 probes are reviewed against live runs on Cameo 2024x Refresh 3 HF3
  (`../review/live-evidence/`). The seven backlog probes are `draft`: their Cameo API names
  (`getCommandHistory`, the `create<Type>Instance` factory methods, `getElementByID`, the
  two-argument `getStereotype`) come from general knowledge, and P-SES-002 records what it finds
  instead of assuming.
- Every probe runs in the Docker testbed on Groovy 2.5 to 5.0 against a stub `com.nomagic` API
  (`../review/shim-testbed/run_all.sh`). The stub's answers say nothing about Cameo.
- The ID patterns in `normalize.py` match the formats seen live: the root model and new elements.
