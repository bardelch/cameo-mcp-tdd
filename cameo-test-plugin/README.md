# Test plugin (authors only)

A small plugin for releases 0.1 to 0.5, written by the authors to prove that the implementer package's layer-J suite
(`cameo-implementer-package/plugin_conformance/`, on `fake_cameo/`) can be passed and catches real mistakes. It has
only run in the fake Cameo.

**Never give this to implementers.** The plugin is their deliverable; handing them this would end the blind build
(contract section 2.4).

Python 3.10+ and a JDK 17 or later (`CAMEO_JAVA_HOME`, `JAVA_HOME` or the path). From this folder:

```powershell
py -m unittest discover -s selfcheck -t . -v
```

- The plugin passes every layer-J test, including the black-box suite in all three scenarios, at versions 1 to 10 and 12.
- 354 deliberate mistakes (`-Dtestplugin.faults`, listed in `selfcheck/test_layer_j.py`) are each caught by the test
  meant for them, and writing on the request threads is also caught by T-ELM-001-07.

It takes well over an hour in one go; each version has tests of its own, so several can run at the same time. The selfcheck finds the implementer package next to this folder, or at
`CAMEO_IMPLEMENTER_PACKAGE`.
