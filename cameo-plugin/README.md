# Cameo MCP bridge: the plugin (authors only)

Not for the builder of a blind build (contract 2.4): it is a finished implementation of the contract.

Serves the HTTP routes of api_version 1 on `127.0.0.1` from inside Cameo. There is no authentication: it is for local
development only.

**It has only run in the fake Cameo. Nothing here shows that it works in a real one.** Try it first on a disposable
project, with a copy of anything you care about.

## Build

Needs Python 3.10 or newer and a JDK 17 or later (`CAMEO_JAVA_HOME`, `JAVA_HOME` or the path).

```powershell
py build.py --cameo "C:\path\to\Cameo\lib"
```

This makes `dist\cameo.mcp.bridge\` with `cameo-mcp-bridge.jar` and `plugin.xml`.

Build against the Cameo you will install into. A jar built against the fake's jar is for tests only.

## Install

1. Close Cameo.
2. Copy the folder `cameo.mcp.bridge` into Cameo's `plugins` folder.
3. Start Cameo. Then check, from the same computer:

```powershell
Invoke-RestMethod http://127.0.0.1:18740/api/v1/status
```

Messages from the plugin start with `[cameo-mcp]` and go to stderr, which you may only see if Cameo is started from a
console.

## Another port

Start Cameo with the Java system property `cameo.mcp.port`, for example `-Dcameo.mcp.port=18741` among Cameo's Java
options (in the launcher's `.properties` file in Cameo's `bin` folder; how to add it depends on the installation). Give
the Python server the same number in `CAMEO_BRIDGE_PORT`.

If the port is taken or the value is not a number from 1 to 65535, the plugin says so and serves nothing.

## Remove

Close Cameo and delete `plugins\cameo.mcp.bridge`.

## Test without Cameo

From `cameo-implementer-package/`, after `py -m fake_cameo build --out FAKE` and a build of this plugin against the jar in FAKE:
set `CAMEO_PLUGIN_CLASS=cameomcp.BridgePlugin` and `CAMEO_PLUGIN_CLASSPATH` to this plugin's jar, and run
`py -m unittest discover -s plugin_conformance -t . -v`. All 32 tests of api_version 1 pass; the later ones are skipped.

## Test in a live Cameo

See [LIVE-TEST.md](LIVE-TEST.md).

`python -m unittest discover -s selfcheck -t . -v` checks, in the fake Cameo, that `live_remote.py` puts everything right when the tunnel
breaks at any kind of request. It takes about two minutes.

## Known limits

- A write runs even while a dialog is open in Cameo. Whether to refuse it is decided after the live test.
- It serves api_version 1 unless told otherwise: no relationships or diagrams. Properties are not built yet.

## Phase 2, switched off

The relationships and block definition diagrams of api_version 2 (CL-REL-001, -002, CL-DGM-001 to -004) are built, but only the fake
Cameo has run them. To serve them, start Cameo with the Java argument `-Dcameo.mcp.api=2`. Leave it out for the first live test.

Placing the first shape on a diagram can take two undo steps in Cameo, because Cameo moves it when the first one ends (CL-DGM-002 B2).

To test them, set `CAMEO_CONFORMANCE_API=2` and `CAMEO_PLUGIN_JVM_ARGS=-Dcameo.mcp.api=2` and run
`plugin_conformance`: the whole suite works at version 2 too.

## Where it comes from

Blind build 3 (`review/blind-builds/2026-12-28-phase1-plugin/`), corrected for the contract changes that build led to: the `Host` check
(G-020), a Comment's text and null names (CL-ELM-001 B8), a counted `deleted_count` (CL-ELM-003 B7), and direct calls
instead of reflection (CL-ELM-003 B12), so that a call Cameo does not have fails when compiling. Later came a size limit (G-021),
refused characters (G-022), the project each write is meant for (G-023), the token that ties a delete to its preview (CL-ELM-003 B14)
and limits on requests at once and on stalled clients (G-024).
