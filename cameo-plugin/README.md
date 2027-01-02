# Cameo MCP bridge: the plugin (authors only)

Not for the builder of a blind build (contract 2.4): it is a finished implementation of the contract.

Serves the HTTP routes of api_version 1 on `127.0.0.1` from inside Cameo, and only to programs that have its token (see below). It is for
local development.

**It has only run in the fake Cameo. Nothing here shows that it works in a real one.** Try it first on a disposable
project, with a copy of anything you care about.

## Build

Needs Python 3.10 or newer and a JDK 17 or later (`CAMEO_JAVA_HOME`, `JAVA_HOME` or the path).

```powershell
py build.py --cameo "C:\path\to\Cameo\lib"
```

The classes for tables and matrices lie in Cameo's `plugins` folder; `build.py` looks there by itself and says which jars it took.

This makes `dist\cameo.mcp.bridge\` with `cameo-mcp-bridge.jar` and `plugin.xml`.

Build against the Cameo you will install into. A jar built against the fake's jar is for tests only.

## Load it without installing, while developing

Run `../cameo-probe/shim/plugin_loader.groovy` as a macro in Cameo; see the README there. Run it again after each build.

## Install

For the final version.

1. Close Cameo.
2. Copy the folder `cameo.mcp.bridge` into Cameo's `plugins` folder.
3. Start Cameo. Then check, from the same computer:

```powershell
Invoke-RestMethod http://127.0.0.1:18740/api/v1/status -Headers @{'X-Cameo-Bridge-Token' = 'TOKEN'}
```

TOKEN is what the plugin shows in Cameo's message window: `listening on 127.0.0.1:18740, token=...`.

Messages from the plugin start with `[cameo-mcp]` and go to stderr, which you may only see if Cameo is started from a
console.

## The token

Every request must carry the token, so that only programs you gave it to can use the bridge. Give it to the Python server in
`CAMEO_BRIDGE_TOKEN`, usually in the MCP client's configuration. It stays the same until Cameo closes, also when the plugin is loaded again.

If a token leaks, set `newToken: true` in the loader macro for one run. Each start of Cameo makes a new token too. To keep one, start Cameo with `-Dcameo.mcp.token=...`: 16 to 200 letters, digits, dots, hyphens
or underscores. With anything else the plugin serves nothing. Treat it like a password: other programs of yours can read it where it is stored.

## The warning about text in models

When a program first reads a project, the plugin says in Cameo's message window that text from the model goes to the AI unchanged. A model from
somebody else can hold text written to mislead an AI. It says so once for each project you open, and stops nothing.

## Read only

With `-Dcameo.mcp.read_only=true`, or `readOnly: true` in the loader macro, the bridge reads a project but refuses every change. Use it for models
from somebody else.

## Changes are shown

After changes the plugin says in Cameo's message window how many there were and how many elements were deleted, at most once in 30 seconds. Undo in Cameo takes
them back, except a save.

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
`py -m unittest discover -s plugin_conformance -t . -v`. All 38 tests of api_version 1 pass; the later ones are skipped.

## Test in a live Cameo

See [LIVE-TEST.md](LIVE-TEST.md).

`python -m unittest discover -s selfcheck -t . -v` checks, in the fake Cameo, that `live_remote.py` puts everything right when the tunnel
breaks at any kind of request, that a failure writes only few and plain lines into Cameo's window, and that the plugin and the Python server work
together (`test_with_server.py`). `test_rehearsal.py` runs the whole of `live_remote.py` at the newest version, as on the day of a live session: with
a SysML project and its deletes, with a UML project, and with none. All of it takes several minutes.

`python3 review/full_check.py`, from the top folder, runs the self-checks of all packages and this plugin at every version.

## Known limits

- A write runs even while a dialog is open in Cameo. Whether to refuse it is decided after the live test.
- It serves api_version 1 unless told otherwise: no relationships, no diagrams, no editing of what exists, no validation, no search.

## Phase 2, switched off

The relationships and block definition diagrams of api_version 2 (CL-REL-001, -002, CL-DGM-001 to -004) are built, but only the fake
Cameo has run them. To serve them, start Cameo with the Java argument `-Dcameo.mcp.api=2`. Leave it out for the first live test.

Placing the first shape on a diagram can take two undo steps in Cameo, because Cameo moves it when the first one ends (CL-DGM-002 B2).

To test them, set `CAMEO_CONFORMANCE_API=2` and `CAMEO_PLUGIN_JVM_ARGS=-Dcameo.mcp.api=2` and run
`plugin_conformance`: the whole suite works at version 2 too, and at versions 3 to 7 with that number in both.

## Phase 3, switched off

Reading and changing names, documentation, properties, stereotypes, tagged values, transitions and state behaviors, the containment
tree, and saving (contract 5.5) are built too, and again only the fake Cameo has run them. `-Dcameo.mcp.api=3` serves them, together
with Phase 2.

Two things stay off even then, and answer 403 SWITCHED_OFF. Only a Java argument when Cameo starts can switch them on (G-025):

| Java argument | What it allows | Why it is off |
| --- | --- | --- |
| `-Dcameo.mcp.allow.save_project=true` | Saving the project to its own file, if the request also says `allow_write: true` | A saved change cannot be undone by closing the project without saving |
| `-Dcameo.mcp.allow.runnable_text=true` | Writing guards, change triggers, effects, entry, do and exit behaviors, and expressions of constraints | A simulation may run such text as a script |

The first time a switch stops something, Cameo's notification window says what was refused and which argument allows it: once for each
switch until the plugin is loaded again, in fixed words, so nothing from the request appears there.

Without the second one, reading all of these, removing them, and signal and plain time triggers still work.

Setting the `Id` of a new requirement takes two undo steps in Cameo, because Cameo numbers it when the first one ends.

## Phase 4a, switched off

Pictures of diagrams, moving, resizing, routing, removing, automatic layout, display settings and what the user has selected (contract 5.6)
are built too, and again only the fake Cameo has run them. `-Dcameo.mcp.api=4` serves them, together with Phases 2 and 3.

- An automatic layout only previews unless the request says `allow_write: true`, and is refused above 500 shapes and paths.
- After each edit of a drawing the plugin compares the elements of the model with those before. If one came, went or moved, it undoes the
  edit. On a very large model this may take a moment.

## Phase 5, switched off

Traces between requirements and design, control and object flows, and Cameo's own validation (contract 5.7) are built too, and again only
the fake Cameo has run them. `-Dcameo.mcp.api=5` serves them, together with the phases before. The bridge's own five checks run in
the Python server and need nothing more here.

One more thing stays off even then (G-025):

| Java argument | What it allows | Why it is off |
| --- | --- | --- |
| `-Dcameo.mcp.allow.model_suites=true` | Running a validation suite that did not come with Cameo | Its rules can hold scripts, and Cameo runs them. A model from somebody else can bring such a suite along |

Cameo's own suites run without it, and all suites are listed. A run may take up to 25 s, and Cameo does not react meanwhile.

## Release 0.2, switched off

Search, five more relationships, guards on flows, more properties, the details of an element, the list of profiles and stereotypes, and
checking a stereotype or profile without applying it (contract 5.8) are built too, and again only the fake Cameo has run them.
`-Dcameo.mcp.api=6` serves them, together with everything before.

- Guards on flows and the conditions of a use case need `-Dcameo.mcp.allow.runnable_text=true`, as guards on transitions do.
- Clearing a condition empties its Constraint and leaves it in the model; only a delete removes it.
- One search request looks at 20,000 elements at most. An empty page with a `next_cursor` is not the end.

## Release 0.3, switched off

Ten more kinds of structure diagram, shapes inside shapes, moving a shape into another one, connectors, information flows and item flows
(contract 5.9) are built too, and again only the fake Cameo has run them. `-Dcameo.mcp.api=7` serves them, together with everything before.

- A drawing may only say what the model says: a part goes only inside a shape of what has it. Nothing on a diagram changes an element's owner.
- After each new diagram, shape and path the plugin compares the elements of the model with those before, as for edits.
- A connector reaches a part, or a port on a part, and no deeper.
- Moving a shape out of a package's shape has not been tried in a real Cameo. If Cameo does not do it, the plugin undoes the write and says
  INTERNAL_ERROR.

## Release 0.4, switched off

Activity, state machine, use case and sequence diagrams, swimlanes, Interactions with Lifelines, and the partitions of a node (contract 5.10)
are built too, and again only the fake Cameo has run them. `-Dcameo.mcp.api=8` serves them, together with everything before.

- A node goes into a lane, a state into a state and a use case into its subject only where the model already has it there.
- Lanes are drawn on an empty diagram, and removed all at once. A diagram with lanes is not laid out automatically.
- Moved out of a lane, a node would leave that partition in the model. The plugin puts it back before the session ends.
- Cameo itself decides where pins and lifelines go; the reply says where that is.
- Messages are neither made nor drawn.

## Release 0.5, switched off

Labels of lines, many display settings at once, and replacing texts (contract 5.11), also run only in the fake Cameo. `-Dcameo.mcp.api=9`
serves them.

- A repair changes exactly what the request names. For texts, and for settings if the client says so, only while the old value is still there.
- Each repair is one undo step. If Cameo changes more than was asked, the plugin undoes it and reports an error.

## Release 0.6, switched off

Importing requirements (contract 5.12), also run only in the fake Cameo. `-Dcameo.mcp.api=10` serves it. The MCP server makes the export and the
plan of an import; the plugin only carries out what the plan names.

- It creates and changes, all or nothing. It never deletes, moves or clears anything.
- An import is one undo step, or two if new requirements bring their own Ids, because Cameo numbers new ones itself.

## Tables and matrices (version 12)

- It makes tables only of requirements and blocks, with columns from a short list, and always within a scope you name.
- It reads a table only if nothing in its set-up could run somebody else's script: no query, filter or custom column, and no derived
  property that came with the model. Otherwise it says why not. `-Dcameo.mcp.allow.table_scripts=true` lets it read those too. Cameo then runs what
  the table holds, so use it only for models whose authors you trust.
- It makes one kind of matrix, Blocks against the Requirements they satisfy, and keeps only Cameo's direct criterion in it. It reads other
  matrices only if they hold that criterion and nothing else. `-Dcameo.mcp.allow.matrix_expressions=true` lets it read those with other harmless
  kinds of expression, such as Cameo's own "Satisfy (Implied)". Scripts stay refused.
- Both switches are set when Cameo starts. The loader macro cannot turn them on. Cameo's window tells once how to allow what was refused.
- This has only run in the fake Cameo so far.

## Where it comes from

Blind build 3 (`review/blind-builds/2026-12-28-phase1-plugin/`), corrected for the contract changes that build led to: the `Host` check
(G-020), a Comment's text and null names (CL-ELM-001 B8), a counted `deleted_count` (CL-ELM-003 B7), and direct calls
instead of reflection (CL-ELM-003 B12), so that a call Cameo does not have fails when compiling. Later came a size limit (G-021),
refused characters (G-022), web pages and hidden characters (G-031, G-032), the project each write is meant for (G-023), the token that ties a delete to its preview (CL-ELM-003 B14)
and limits on requests at once and on stalled clients (G-024).
