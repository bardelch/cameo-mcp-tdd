# Reference MCP server (authors only)

A contract-derived implementation of the Python MCP server (contract v0.5, Section 5.3), written by
the authors for one purpose: to prove that the implementer package's layer-C suite
(`cameo-implementer-package/server_conformance/`) can be passed and catches real defects.

**Never give this to implementers.** The MCP server is their deliverable; handing them this would
end the blind build (contract section 2.4).

Python 3.10+, standard library only.

## Run the selfcheck

    python -m unittest discover -s selfcheck -t . -v

- `test_reference_passes`: every server conformance test passes, none skipped (about 50 s).
- `test_server_suite_has_teeth`: 16 injected faults (`CAMEO_REFSERVER_FAULTS`, listed in
  `reference_server/server.py`), each caught by the test it targets (about 100 s).

The selfcheck finds the implementer package next to this folder, or at `CAMEO_IMPLEMENTER_PACKAGE`.

## Run the server suite by hand

    cd ../cameo-implementer-package
    CAMEO_SERVER_CMD="python -m reference_server" PYTHONPATH=../cameo-reference-server \
      python -m unittest discover -s server_conformance -t . -v
