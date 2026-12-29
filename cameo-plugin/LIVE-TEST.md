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

## 2. Does it load?

Start Cameo **without opening a project**, then:

```powershell
Invoke-RestMethod http://127.0.0.1:18740/api/v1/status | ConvertTo-Json
```

Expected: `ok` true, `project_open` false, and `cameo_version` with your build. No answer means it did not load: keep Cameo's log file.

## 3. The contract's tests

From `cameo-implementer-package`, once for each situation:

| Cameo shows | `CAMEO_CONFORMANCE_SCENARIO` |
| --- | --- |
| no project | `no-project` |
| a disposable UML project, without SysML | `uml-project` |
| a disposable SysML project | `sysml-project` |

```powershell
$env:CAMEO_CONFORMANCE_URL = "http://127.0.0.1:18740"
$env:CAMEO_CONFORMANCE_DISPOSABLE = "yes"
$env:CAMEO_CONFORMANCE_SCENARIO = "no-project"
py -m unittest discover -s conformance -t . -v *> live-no-project.txt
```

Change the scenario and the file name for the other two. For T-GLB-002-02 make a validation suite by hand first and set
`CAMEO_CONFORMANCE_SUITE_ID` (package README, "Check a plugin against the contract"); without it that test is skipped. At the end:

```powershell
Remove-Item Env:CAMEO_CONFORMANCE_* 
```

## 4. Deletes, by hand

The weakest point of the plugin is what a delete takes with it, and those tests cannot make relationships yet. In the SysML project draw a
small block diagram: three blocks, a composition, a generalization, and a requirement with a satisfy line. For each block:

1. Preview (nothing is deleted): `Invoke-RestMethod -Method Post -ContentType application/json -Body '{}' http://127.0.0.1:18740/api/v1/elements/<ID>/delete | ConvertTo-Json -Depth 5`.
   The bridge gives the IDs: `GET /api/v1/project` has `root_model_id`, and `POST /api/v1/elements/query` with
   `{"parent_id": "<ID>"}` lists what is inside.
2. The same with `-Body '{"allow_write": true}'`. Everything that vanished must have been in the preview, and `deleted_count` must equal its `count`.
3. Undo once in Cameo. Model **and diagram** must be as before.

## 5. Two probes

With the probe shim running, `cameo-probe\live_session.ps1` runs P-REL-010 (deletes nobody has tried) and P-ENV-002 (the names of
Cameo's classes). Say no to P-PRJ-002, unless the project may be saved.

## Afterwards

Close the projects without saving. To remove the plugin, close Cameo and delete `plugins\cameo.mcp.bridge`. The three `live-*.txt` files hold local
paths: do not commit them as they are.
