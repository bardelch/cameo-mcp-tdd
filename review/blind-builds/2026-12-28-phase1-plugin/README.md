# Cameo MCP bridge: Phase 1 plugin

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

Build against the Cameo you will install into. A jar built against the fake's jar is for tests only: some return types
differ, so it would fail in a real Cameo.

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

As in the implementer package's README, "Check your plugin without Cameo", with
`CAMEO_PLUGIN_CLASS=cameomcp.BridgePlugin`. `final_run.txt` is the last run: 20 of 20 pass.

## What could not be checked without Cameo

Check these in this order.

1. **Loading.** That Cameo accepts `plugin.xml`, loads the class and calls `init()` once at start (contract A-006).
2. **Compiling against the real jars.** The source was compiled only against the fake.
3. **What a delete takes with it.** This is the weakest part. Everything beyond owned elements (generalizations,
   traces, flows, connectors, transitions, triggers' events, associations) comes from API calls made by reflection.
   **That code has never run**: the fake has none of those calls. For each case, compare the preview with what a commit
   really removes, then undo. `deleted_count` is taken from the prediction, so count the elements yourself.
4. **Hidden bookkeeping.** Documentation comments and the parts of a stereotype's Extension (also by reflection).
5. **Protected stereotypes.** A user's stereotype that specializes a protected one (also by reflection), and the real
   qualified names of the validation profile.
6. **Read-only checks** (`isEditable`) on real projects: if it is false for some element that Cameo creates itself,
   deletes will be refused.
7. **Threads.** Reads run off the Swing thread while the model changes.
8. **Shapes.** That a delete that fails half-way is undone with its diagrams intact.

Then run the black-box suite in `conformance/` against the live Cameo.

## Known limits

- A web page using DNS rebinding could reach the bridge; the contract's defences do not cover that (DEFECTS A15).
- A request body has no size limit, so a huge one could exhaust Cameo's memory (DEFECTS A18).
- A name given to a Comment is dropped (DEFECTS A11).
