# Reference MCP server (authors only)

A contract-derived implementation of the Python MCP server (contract v0.6, Sections 5.3, 5.4.6 and 5.5.8), written by
the authors for one purpose: to prove that the implementer package's layer-C suite
(`cameo-implementer-package/server_conformance/`) can be passed and catches real defects.

**Never give this to implementers.** The MCP server is their deliverable; handing them this would
end the blind build (contract section 2.4).

Python 3.10+, standard library only. Commands are for Windows PowerShell, run from this folder
(`py` or `python`; on Linux or macOS, `python3` and `NAME=value` prefixes).

## Run the selfcheck

```powershell
py -m unittest discover -s selfcheck -t . -v
```

- `test_reference_passes`: every server conformance test passes, none skipped, at version 12; at
  versions 1 to 11 only the later tests are skipped (in three tests, which can run at the same time).
- `test_server_suite_has_teeth`: 116 injected faults (`CAMEO_REFSERVER_FAULTS`, listed in
  `reference_server/server.py`), each caught by the test it targets (a few minutes), and a launch
  command without `-S` (contract A-005), caught by T-MCP-001-09.
- `test_windows_stdio`: the server command keeps Windows paths intact, and stdio is UTF-8 with
  bare `\n` whatever the locale.

The selfcheck launches the server as `python -B -S -m reference_server`.

The selfcheck finds the implementer package next to this folder, or at `CAMEO_IMPLEMENTER_PACKAGE`.

## Run the server suite by hand

```powershell
cd ..\cameo-implementer-package
$env:CAMEO_SERVER_CMD = "py -S -m reference_server"
$env:CAMEO_SERVER_API = "12"         # for version 1 to 11, set this and CAMEO_REFSERVER_API to it
$env:PYTHONPATH = (Resolve-Path ..\cameo-reference-server).Path
py -m unittest discover -s server_conformance -t . -v
Remove-Item Env:CAMEO_SERVER_CMD, Env:CAMEO_SERVER_API, Env:PYTHONPATH
```
