# First live test of the plugin

On the Windows machine with Cameo, in PowerShell. Work on disposable projects only and never save them: the tests create
elements and delete some of them. You need Python 3.10 or newer and a JDK 17 or newer (`javac -version`).

## 1. Build and install

```powershell
cd <this repository>\cameo-plugin
py build.py --cameo "C:\Program Files\<your Cameo folder>\lib"
```

- It must end with the path of `dist\cameo.mcp.bridge`. If `javac` reports errors, stop and keep the text: the contract has a call wrong.
- Close Cameo. Copy the folder `dist\cameo.mcp.bridge` into Cameo's `plugins` folder (as administrator, if Windows asks).

**Until release 1.0 the plugin is not installed.** `..\cameo-probe\shim\plugin_loader.groovy` loads the build as a macro instead, without installing it or restarting Cameo
(see the README there). Sections 3 to 5 work the same then. Leave out the copying above, and run the macro in section 2 before you
ask for the status. Whether an installed plugin loads when Cameo starts is tested with 1.0.

## 2. Does it load?

Start Cameo **without opening a project**, then:

```powershell
Invoke-RestMethod http://127.0.0.1:18740/api/v1/status -Headers @{'X-Cameo-Bridge-Token' = 'TOKEN'} | ConvertTo-Json
```

TOKEN is what the plugin shows in Cameo's message window after `token=`. It stays the same until Cameo closes.

Expected: `ok` true, `project_open` false, and `cameo_version` with your build. No answer means it did not load: keep Cameo's log file.

## Without questions

Sections 3 to 5 can run by themselves, also from another computer through an SSH tunnel to ports 18740 (plugin) and 18750 (probe shim).
Do sections 1 and 2 first. Then leave Cameo running **with no project open**, start `cameo-probe\shim\probe_shim.groovy` in it, and
where this repository is:

```bash
export CAMEO_PROBE_TOKEN=...          # printed by the shim
export CAMEO_BRIDGE_TOKEN=...         # shown by the plugin
python3 live_remote.py --uml-file '~\Documents\uml.mdzip' --sysml-file '~\Documents\sysml.mdzip' --wait 30
```

- The files are paths on Cameo's computer. Naming one says that it is disposable: the tests write to it.
- It opens both projects itself, builds the delete package with a diagram, undoes each delete through the shim, and runs the probes that still wait (`PROBES` in `live_remote.py`).
- It stops before writing if both projects have the same `project_id`, and every write names the project it is meant for (G-023).
- It never saves or closes a project. It removes the package it made and, after each suite, what the tests added directly under the root.
  Anything else that is new there stays, and is named. It stops deleting as soon as one undo does not restore the model.
- It leaves out P-PRJ-002, which saves the project. Do not use Cameo while it runs.
- `--stage deletes` runs one stage alone.
- **Later versions.** Set `api` at the top of `plugin_loader.groovy`, for example to `"5"`, and run the macro again. The script asks the plugin for
  its version and runs that version's tests. It refuses to start the tests while saving is switched on (`cameo.mcp.allow.save_project`).
- **If the tunnel drops,** open it again; the script waits 10 minutes for it (`--reconnect MINUTES`). It then checks that the same project
  is still open, compares the model with what it recorded and undoes a delete only if the elements are still gone. An interrupted suite
  or probe is run again. If anything is unclear it stops and changes nothing more. `summary.json` lists every loss (`connection_lost`)
  and names a package it could not remove (`left_behind`). Closing the project without saving always brings back the file as it was.
- One test, T-GLB-001-09, is left out, because stalled connections and time limits would test the tunnel too. It has passed through
  a tunnel once (2026-12-31), but a failure there would prove nothing. Run it on Cameo's computer,
  not at the same time as the script (about 15 seconds, changes nothing, asks for the plugin's token):

  ```powershell
  powershell -ExecutionPolicy Bypass -File ..\cameo-probe\live_session.ps1 -Limits
  ```

## 3. The contract's tests

One script asks for the plugin's token, and then for each situation in turn, checks that Cameo is in it, runs the tests and records the results:

```powershell
py live_test.py
```

| Stage | Cameo shows |
| --- | --- |
| `no-project` | no project |
| `uml-project` | a disposable UML project, without SysML |
| `sysml-project` | a disposable SysML project |
| `deletes` | the same SysML project, with the package of section 4 |

`py live_test.py --stage deletes` runs one stage alone, for example after a crash. Most tests are listed as skipped each time: they
belong to another situation or a later phase. For T-GLB-002-02 make a validation suite by hand first (package README, "Check a plugin
against the contract") and add `--suite-id <ID>`; without it that test is skipped.

## 4. Deletes

The weakest point of the plugin is what a delete takes with it, and the tests above cannot make relationships yet. So before the stage
`deletes`, make a package named `Live deletes` directly in the model, and in it:

- a block diagram with blocks Vehicle, Car and Engine: Car specializes Vehicle, and Vehicle is composed of Engine;
- a requirement Need, with a Satisfy line from Engine;
- a state machine with two states and one transition, if there is time.

The script first previews everything, which changes nothing. Then it deletes one element at a time and compares what went with what was
announced. After each delete, press Ctrl+Z **once** in Cameo; the script checks the model and asks you about the diagram.
You can skip elements or stop at any point. The blocks, the requirement and the relationships matter most.

## 5. The probes

With the probe shim running and the SysML project open, `cameo-probe\live_session.ps1` runs the probes
that still wait, the smallest first (`$QueuedProbes` at its top). Say no to P-PRJ-002, unless the project may be saved. P-MAP-003 opens a window and is not among them.

## Afterwards

Close the projects without saving. To remove the plugin, close Cameo and delete `plugins\cameo.mcp.bridge`. The results are in
`live-results\<time>\` and, for the probes, in a zip in `cameo-probe\evidence\`. They hold project names and the home folder is
written as `~`, but look through them before you share them.
