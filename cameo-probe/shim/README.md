# Author probe shim (Groovy), authors only

Lets the Python probe harness run Groovy snippets inside a live Cameo. It is **authoring
tooling**: never give it, the harness or the reference repository to implementers.

| File | Purpose |
| --- | --- |
| `probe_shim.groovy` | Starts the shim on `127.0.0.1:18750` and prints a token. Re-running restarts it. |
| `probe_shim_stop.groovy` | Stops it and forgets the token. |
| `plugin_loader.groovy` | Development only: loads the plugin's newest build into a running Cameo. Re-running reloads it. |
| `plugin_loader_stop.groovy` | Stops the plugin that the loader loaded. |
| `html_samples.groovy` | Makes samples with and without HTML in the open project and asks, in a window beside Cameo, how each one is drawn (D-133). Needs neither tunnel nor token. |
| `text_samples.groovy` | Mock-up: which views of Cameo fetch a picture that a text names (from this macro's own listener on 127.0.0.1), and what a person sees of hidden characters. Needs neither tunnel nor token. |
| `text_scan.groovy` | Mock-up, read only: counts suspicious texts in the open project and times it, to see whether such a check is worth building. Its result holds no name or text. Needs neither tunnel nor token. |

## Run it

1. Copy both files onto the machine running Cameo.
2. Run `probe_shim.groovy` with Cameo's Groovy script or macro engine. The menu differs by
   version; in the versions I know it is Tools > Macros > Organize Macros... (add a macro,
   language Groovy, file `probe_shim.groovy`), then Tools > Macros > your macro. I have not
   confirmed those labels on your install: any way of running a Groovy script inside Cameo works.
3. Copy the token from Cameo's message window or log (`Cameo probe shim listening on ... token=...`).
4. Open a **disposable** project in Cameo, then in PowerShell, in the `cameo-probe` folder
   (see `../README.md` for `py` versus `python`):

   ```powershell
   $env:CAMEO_PROBE_TOKEN = "paste-the-token-here"
   py -m cameo_probe doctor --url http://127.0.0.1:18750/probe --expect-project yes *> doctor.txt
   Get-Content doctor.txt
   ```

   `doctor` runs 18 checks with known answers: transport and escaping, errors and nulls, the
   four bindings, EDT versus HTTP thread, the harness prelude, probe P-ENV-001, and the
   security gates. **Do not trust probe results until it shows no FAIL.**
5. Run probes: `py -m cameo_probe run --url ... --probe P-ENV-001 --repeat 3`, then the
   rest. Stop the shim with `probe_shim_stop.groovy` (it also stops itself after 120 minutes).

Cameo and the harness on different machines: use an SSH tunnel to the loopback port (Windows
includes OpenSSH: `ssh -N -L 18750:127.0.0.1:18750 user@cameo-host`). Do not change `cfg.host`
away from `127.0.0.1`.

## What it does

- `POST /probe` with `{"code": "...", "thread": "edt"|"http"}`; the reply is `{"ok": true, "result": "<string or null>", "ran_on": "<thread>"}` or `{"ok": false, "error_type": "...", "error_message": "..."}`.
- Snippets see `application`, `project` (the project active when the request arrives),
  `primaryModel` and `ef`; all are null when no project is open.
- `edt` (default) queues the snippet on the Swing event thread and waits up to 25 s. If the
  EDT never starts it, it is cancelled before it runs, so it cannot change the model after the
  client has given up. A snippet already running cannot be stopped; the reply then says so
  ("still running"), and the model may still change after the client has given up.
- If Cameo opens a dialog that waits for an answer, the reply names it (`dialogs`), and until it is answered no further `edt` snippet
  runs. The harness then stops, so a probe cannot make Cameo ask the same thing again and again. It looks every 0.2 s.
- The result is stringified; `null` stays `null`.
- Compile-error line numbers are 27 higher than in the probe, because the harness prepends the
  27-line `__json` prelude.

## Load the plugin while developing

`plugin_loader.groovy` saves installing the plugin and restarting Cameo after every change. Only the final version belongs in Cameo's
`plugins` folder. The loader does not need the shim, and both can run at once.

1. Build: `py build.py --cameo "C:\path\to\Cameo\lib"` in `cameo-plugin`.
2. Run `plugin_loader.groovy` as a Groovy macro, like the shim. The first time it asks for `cameo-mcp-bridge.jar`, which is in
   `cameo-plugin\dist\cameo.mcp.bridge`; it remembers that until Cameo closes. To skip the question, set the environment variable
   `CAMEO_DEV_PLUGIN_JAR` to the jar's full path before starting Cameo.
3. The message window shows when the jar was built, its SHA-256 and the plugin's status. After each build, run the macro again.

- It serves `api_version` 1 unless Cameo was started with `-Dcameo.mcp.api`; `cfg.api` at the top of the macro sets another, 2 to 9.
- `cfg.readOnly` lets the bridge read a project but refuse every change; use it for models from somebody else. `cfg.newToken` makes a new token for
  the plugin, for example after the old one leaked; set it back afterwards.
- The switches for risky functions (`cameo.mcp.allow...`) stay as Cameo was started; the macro cannot turn them on.
- A jar that cannot be loaded leaves the last copy running. If the port is taken, for example by an installed plugin, nothing is loaded.
- The plugin shows its token in the message window (`token=...`) and answers only requests that carry it. It is another token than the shim's, and
  stays the same until Cameo closes, also when you run the macro again. The plugin listens on `127.0.0.1` only. It stops itself after 4 hours, or
  with `plugin_loader_stop.groovy`. `cfg.sha256` limits the macro to one exact jar.
- **It does not test the installation:** `plugin.xml`, the start and stop by Cameo itself, and how Cameo loads the classes. That is tested
  with release 1.0, from the `plugins` folder (`../../cameo-plugin/LIVE-TEST.md`, sections 1 and 2).

Tried on Groovy 4.0 and 5.0 (Java 17) with the fake Cameo: load, reload, a broken jar, a wrong hash, a taken port, stop and automatic stop.
In a real Cameo (2024x Refresh 3 HF3) since 2026-12-30: load, reload, version 1, 5 and 7, and the automatic stop.

## Security

It executes arbitrary code with your Cameo session's rights. It binds loopback only, requires
the `X-Probe-Token` header, requires `Content-Type: application/json` (a web page cannot send
that cross-origin without a preflight the shim never answers), rejects any `Host` header other
than `127.0.0.1:<port>` or `localhost:<port>` (blocks DNS rebinding), caps bodies at 1 MB, and
stops itself after two hours. The token appears in Cameo's log. Any local process that knows
it can run code as you in Cameo, so use a developer machine and disposable projects.

## Troubleshooting

| Symptom | Likely cause and fix |
| --- | --- |
| `Address already in use` | Another process holds 18750. Run the stop script, or change `cfg.port` and the harness `--url`. |
| `doctor` fails at `ping` with HTTP 401 | Wrong or missing token. |
| `doctor` fails at `ping` with a connection error | The shim is not running; check Cameo's message window. |
| `No module named cameo_probe` | PowerShell is not in the `cameo-probe` folder. `cd` there first. |
| `doctor` fails at `ping` with HTTP 401 although the token looks right | The token was typed with `<` `>` around it, or `$env:CAMEO_PROBE_TOKEN` was set in a different PowerShell window. |
| `unable to resolve class groovy.json.JsonSlurper` when starting the shim | You are running a shim from before the fix. Cameo's macro engine ships core Groovy only, without the `groovy-json` module, so the shim and the harness prelude now carry their own JSON code. Copy the current `probe_shim.groovy` over the old one. |
| `prelude_json_is_exact` fails | The prelude's `__json` encoder gave output that did not decode to the expected value, or output that was not ASCII. No evidence is trustworthy until this passes. |
| `project_binding_is_consistent` fails with `--expect-project yes` | No project is open or active in Cameo. |
| `default_thread_is_edt` or `http_thread_is_not_edt` fails | The shim is ignoring the `thread` field; tell me which one and I will fix it. |

## What is and is not verified

Verified: the Python side (the harness, `doctor` and their tests, including 11 injected shim faults
run against a Python stand-in), and the shim's Groovy itself, run unmodified on Groovy 2.5.9, 3.0,
4.0.33 and 5.0.6, with the `groovy-json` jar removed as in Cameo, against a stub `com.nomagic` API: `doctor` 18/18, every probe completes, an EDT timeout
reports truthfully whether the snippet ran, and chunked bodies over 1 MB are refused.

**Seen in a real Cameo (2026-12-23):**
- The macro engine has no `groovy.json`. The first start failed with `unable to resolve class
  groovy.json.JsonSlurper`. Fixed: nothing sent to Cameo uses it.
- After the fix, `doctor` passed 18 of 18. Cameo runs Java 17.0.19 and Groovy 5.0.6. The calls the
  shim and P-ENV-001 make work: `Application.getInstance`, `getProject`, `getPrimaryModel`,
  `getElementsFactory` and the GUI log.

**Not verified yet inside a real Cameo:** every other Cameo API name the probes use. Your first `doctor` run
on Cameo is the real test, and each failure names the behavior at fault. Probes stay `draft` until
a live run has been reviewed.
