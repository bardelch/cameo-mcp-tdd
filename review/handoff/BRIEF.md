# Your task: build the Phase 1 Java plugin of the Cameo MCP bridge

You are the implementer. Build, in Java, the plugin that runs inside Cameo and serves the HTTP routes of api_version 1.
Its only specification is `cameo-contract.md` in this folder. This is a **blind build**: it measures whether the contract
is enough. A question that the contract leaves open is as valuable a result as working code, so write every one down.

## What you may use

- `cameo-contract.md`. For Phase 1 you need sections 1 to 4, 5.1, 5.2, 6 and 7, and the clause G-019. Section 5.3 is the
  Python server, which you do not build; 5.4 and later are later phases. Leave them out.
- `cameo-implementer-package/`: the constants, the fixtures, the fake Cameo to compile and run against, and the tests.
  Its README describes more folders than you have: `fake_plugin/`, `server_conformance/` and `selfcheck/` were left out
  on purpose, because the first is a finished implementation of the same rules.
- The vendor's public documentation of Cameo's API and of how to package a plugin.
- The JDK, 17 or later. Nothing else at run time (contract A-006).

## What you may not use

- Anything outside this folder on this computer, except the JDK, Python and, if it is there, an installed Cameo.
- Any existing Cameo or MagicDraw MCP bridge, its source, its documentation or its repository, on the web or elsewhere,
  or this project's own public repository. If you come across one, stop reading and note it.
- Notes or memory from other sessions about this project. If you have already seen any of the above, say so and stop.

Do not commit, push or publish anything.

## How to work

1. Read the contract. Start `DEFECTS.md` at once and add to it while you read, design and build.
2. Write the whole plugin **before you open or run anything in `conformance/` and `plugin_conformance/`**. You may read
   `fake_cameo/README.md`, the README of the package and the signatures in `fake_cameo/src/com/`, but not
   `fake_cameo/src/fakecameo/`. The Python files of `fake_cameo/` are free to read.
3. Compile against the fake Cameo's jar with `--release 17`. Copy your source, as it is then, to `first_version/`.
4. Run the layer-J tests as the README says ("Check your plugin without Cameo") and save the complete output of the first
   run, whatever it says, as `first_run.txt`.
5. Now read the tests, find each cause, and decide: a mistake of yours, an unclear contract, or a wrong test. Fix your own
   mistakes. **Never change a test, the fake Cameo or the contract.**
6. Save the output of the last run as `final_run.txt`. A failure you believe is not yours may stay; explain it.

`CAMEO_JAVA_HOME` names the JDK if it is not on the path. Two of the tests wait out a 25 s limit; the suite takes a few
minutes.

## What to hand over

All in the folder `plugin/`:

| Path | What |
| --- | --- |
| `src/` | The source |
| `build.py` or similar | Compiles against a given Cameo (the fake's jar, or the `lib` folder of a real one) and makes the folder to install: a jar and `plugin.xml` |
| `README.md` | How to build, install, start on another port and remove it; what you could not check without Cameo |
| `first_version/`, `first_run.txt`, `final_run.txt` | See above |
| `DEFECTS.md` | See below |

`DEFECTS.md` has a part A, found before you opened any test, and a part B, found after. For each point: the clause,
a severity (**blocker**, **guess**: built, but a reader could have done otherwise, or **nit**), the words you quote, what is unclear, what
you chose, and what else would have been reasonable. End with the results of both runs and the cause of every failure.

The plugin will then be installed in a real Cameo by a person and tested there. Do not claim that it works in Cameo:
passing here does not show that.
