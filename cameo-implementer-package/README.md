# Cameo MCP Bridge: implementer package v0.6

Everything you may use, besides the contract document, to build the bridge. Build from the
contract alone: there is no reference repository and no probe harness in this package, and
you must not look for them.

## Contents

| Path | What it is |
| --- | --- |
| `contract_constants.py` | Machine-readable extract of the contract: routes' field sets, type tokens, error-to-status map. The document wins if they differ. |
| `conformance/` | (Phase 1; Phase 2 adds `test_rel.py` and `test_dgm.py`, Phase 3 `test_spc.py` and `test_stm.py`, Phase 4a `test_drawing.py`, Phase 5 `test_trace.py`, release 0.2 `test_release_02.py`, release 0.3 `test_release_03.py`, release 0.4 `test_release_04.py`, release 0.5 `test_release_05.py`, release 0.6 `test_release_06.py`, see below) Black-box tests for the plugin's HTTP boundary: every Phase 1 clause (CL-GLB-001, CL-HSK-001, CL-HSK-002, CL-PRJ-001, CL-ELM-001, CL-ELM-002, CL-ELM-003) plus the Phase 1 end-to-end scenario T-PH1-001. Test names carry the contract test IDs. |
| `server_conformance/` | Layer-C tests of your Python MCP server (contract Section 5.3: CL-MCP-001 to -003, plus T-HSK-001-04 and T-HSK-002-05; for version 5 servers also CL-VER-001 to -006). They launch your server over stdio and point it at the fake plugin or a scripted stub plugin. |
| `fake_plugin/` | A contract-derived fake of the plugin, for building the Python MCP server without Cameo. |
| `fake_cameo/` | A stand-in for the parts of Cameo a Phase 1 plugin uses, so that your Java plugin runs without Cameo. Its own `README.md` lists what it does and on what evidence. Needs a JDK 17 or later. |
| `plugin_conformance/` | Layer-J tests of your plugin inside the fake Cameo: sessions, threads, time limits, failures midway, read-only elements and what a delete takes with it, and then the whole black-box suite in each scenario. |
| `fixtures/` | Request/response pairs per clause (illustrative until replaced by live captures). |
| `selfcheck/` | Tests of this package itself: the fake passes the suite in every scenario, every test runs in at least one scenario, the suite catches every injected fault, fixtures match the fake. |

Python 3.10+, standard library only. The fake Cameo also needs a JDK 17 or later, and nothing else.

Commands are shown for Windows PowerShell, run from this folder. `py` is the Windows Python
launcher; use `python` if PowerShell does not find it. An `$env:` variable lasts for that
PowerShell window, so remove it when you are done (shown below). On Linux or macOS, use
`python3` and put `NAME=value` in front of the command instead.

## Build the Python server against the fake

```powershell
py -m fake_plugin --scenario sysml-project --port 18740
```

Scenarios: `no-project`, `uml-project` (no SysML profile), `sysml-project`.

Every request needs a token (contract G-029). The fake prints the one it expects, `token-for-tests-only` unless you give another with
`--token`. Your server reads it from `CAMEO_BRIDGE_TOKEN`; the test suites set that themselves.

`--api 1` (the default) is Phase 1. `--api 2` adds the Phase 2 routes: relationships and BDDs
(contract 5.4). `--api 3` adds Phase 3: specifications, stereotypes, state machines, the tree and
saving (contract 5.5). `--api 4` adds Phase 4a: editing diagrams, images, display settings and the UI
state (contract 5.6). `--api 5` adds Phase 5: traces, activity flows and native validation (contract
5.7); its rule checks are part of your server, not of the plugin. `--api 6` adds release 0.2: search, more relationships and more properties
(contract 5.8). `--api 7` adds release 0.3: more kinds of diagram, shapes inside shapes, connectors and item flows (contract 5.9). `--api 8` adds release 0.4: activity, state machine, use case and sequence diagrams, and swimlanes (contract 5.10). `--api 9` adds release 0.5: labels of lines, many settings at once, and replacing texts (contract 5.11). `--api 10` adds release 0.6: importing requirements (contract 5.12). `--api 12` adds its second part: tables and matrices (contract 5.14); there is no version 11 of a plugin.
Build the phases in order.

## Check your Python MCP server against the contract

```powershell
$env:CAMEO_SERVER_CMD = "py -S -m cameo_mcp_server"
py -m unittest discover -s server_conformance -t . -v
Remove-Item Env:CAMEO_SERVER_CMD
```

The suite expects a version 1 server (seven tools). For a server with the Phase 2 tools (contract
5.4.6), also set `$env:CAMEO_SERVER_API = "2"`, or `"3"` for the Phase 3 tools as well (5.5.8), `"4"` for the Phase 4a tools too (5.6.8), `"5"` for the Phase 5 tools and checks (5.7), `"6"` for the tools of release 0.2 (5.8), `"7"` for those of release 0.3 (5.9), `"8"` for those of release 0.4 (5.10), `"9"` for those of release 0.5 (5.11), `"10"` for those of release 0.6 (5.12), `"11"` for the snapshots of release 0.7 (5.13), or `"12"` for the tables, matrices and misleading-text check of release 0.6 (5.14, 5.15), and remove it afterwards.

`-S` also hides `site-packages`, so Python finds your package only in the current folder or on
`PYTHONPATH`: set `$env:PYTHONPATH` to the folder that holds it.

Start Python with `-S` and use only the standard library (contract A-005). On the target
workstation pip is disabled, and a site-wide `sitecustomize.py` prints a line to stdout at every
Python start, which would corrupt the MCP stream; `-S` skips it. T-MCP-001-09 checks this.

On Windows the command line is passed to Windows unsplit, so a full path such as
`C:\venv\Scripts\python.exe -S -m cameo_mcp_server` works; quote a path that contains spaces.

`CAMEO_SERVER_CMD` is the command that starts your server (contract CL-MCP-001). Each test starts
its own server process with `CAMEO_BRIDGE_PORT` and the timeout variables set, and its own plugin on
a free port, so nothing needs to be running first. The suite takes about a minute for a version 1
server and three to four minutes for a server of version 5 or 6.

## Check your plugin without Cameo

Compile the fake Cameo, and then your plugin against the jar it prints:

```powershell
py -m fake_cameo build --out C:\work\fake-cameo
```

Then run the layer-J tests:

```powershell
$env:CAMEO_PLUGIN_CLASS = "your.package.YourPlugin"
$env:CAMEO_PLUGIN_CLASSPATH = "C:\work\your-plugin\classes"
py -m unittest discover -s plugin_conformance -t . -v
Remove-Item Env:CAMEO_PLUGIN_CLASS, Env:CAMEO_PLUGIN_CLASSPATH
```

Set `$env:CAMEO_JAVA_HOME` if the JDK is neither in `JAVA_HOME` nor on the path. Each test starts its own fake
Cameo, so nothing needs to run first. The tests cover api_version 1 and, with
`$env:CAMEO_CONFORMANCE_API = "2"` to `"6"`, those of that version and the ones before. They take a few minutes; two of them wait
out the 25 s limit of G-008. To try the plugin by hand, use `py -m fake_cameo run --help`.

Passing here is not proof that the plugin works in Cameo: that takes the black-box suite against a live one.

## Check a plugin against the contract

```powershell
$env:CAMEO_CONFORMANCE_URL = "http://127.0.0.1:18740"
$env:CAMEO_CONFORMANCE_SCENARIO = "sysml-project"
$env:CAMEO_CONFORMANCE_DISPOSABLE = "yes"
$env:CAMEO_CONFORMANCE_TOKEN = "..."     # what the plugin shows in Cameo's window; leave it out for the fake plugin
py -m unittest discover -s conformance -t . -v
Remove-Item Env:CAMEO_CONFORMANCE_TOKEN, Env:CAMEO_CONFORMANCE_URL, Env:CAMEO_CONFORMANCE_SCENARIO, Env:CAMEO_CONFORMANCE_DISPOSABLE
```

The suite checks api_version 1 unless you also set `$env:CAMEO_CONFORMANCE_API = "2"`; then the
Phase 2 tests run too, and with `"3"` the Phase 3 tests, with `"4"` the Phase 4a tests, with `"5"` the Phase 5 tests, with `"6"` those of release 0.2, with `"7"` those of release 0.3, with `"8"` those of release 0.4, with `"9"` those of release 0.5, with `"10"` those of release 0.6, and with `"12"` its tables and matrices. The layer-J tests and the fake Cameo reach version 12; there is no version 11 of a plugin. **T-PRJ-002-02 saves the open project** if it
has a file, so use a disposable one. Remove that variable afterwards as well.

Run it once per scenario: tests that need another scenario are skipped, never faked.
`CAMEO_CONFORMANCE_DISPOSABLE=yes` is required by the tests that create elements; use a disposable
project, and remove the variable afterwards so a later run in the same window cannot write to a
real one.

From version 3 on, saving the project and storing text that Cameo might run are off until you start Cameo with
`-Dcameo.mcp.allow.save_project=true` or `-Dcameo.mcp.allow.runnable_text=true` (contract G-025). From version 5 on there
is a third, `-Dcameo.mcp.allow.model_suites=true`, for running validation suites that are not Cameo's own. Version 12 adds
`table_scripts` and `matrix_expressions`, for reading tables and matrices that hold more than the contract lets through otherwise. Say what is on in
`$env:CAMEO_CONFORMANCE_SWITCHES`, for example `"save_project,runnable_text"`; if you do not set it, the suite
expects them to be off, checks that they are, and skips the tests that need them. T-PRJ-002-02 needs `save_project`. The
fake plugin has `--switch-on NAME` for this.

Three of the G-019 tests (`test_glb_002.py`) check that nobody can write to a validation suite. The bridge
cannot make one, so make it by hand in the disposable project: a package with the stereotype
`validationSuite`, holding a Constraint with `validationRule`. Put the ID of the package in
`$env:CAMEO_CONFORMANCE_SUITE_ID`; without it those tests are skipped. The fake makes one, and prints its
ID, with `--with-suite`.

## Check this package

```powershell
py -m unittest discover -s selfcheck -t .
```

## Rules

- Never edit a conformance test to make it pass. A test you believe is wrong is a contract
  defect: write it down (contract section 11) and ask.
- The fake plugin answers `501 UNMODELED` where the contract still lists behaviour as OPEN
  (duplicate sibling names, parent/type compatibility). Do not rely on or reproduce it.
- The fake plugin never models read-only elements (CL-ELM-003 B8) or references owned elsewhere
  (B3), except the relationships it can create. The fake Cameo has both.
- Error `message` text is informative; tests assert `code` and `details` only.

## Not in this package yet

- The fake Cameo beyond Phase 3: drawing edits and validation. Layer-J tests of
  those phases wait for it.
- Phases 4b, 6 and 7 (contract 5.1).
