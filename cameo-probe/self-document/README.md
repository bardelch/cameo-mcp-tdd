# Self-documentation test (authors only)

`self_document.groovy` builds a SysML model of this repository in Cameo, with twelve diagrams, and checks
each one by reading it back. It tests diagram kinds that no probe has covered yet. It needs no shim and no token.

1. In Cameo, create a new, empty **SysML** project.
2. Run `self_document.groovy` as a Groovy macro, the way `../shim/README.md` describes for the shim.
3. Look in `<your home folder>\cameo-self-document\<time>\`: `report.txt` and one PNG per diagram.

It adds one package, "Cameo MCP Bridge", and never saves the project. To run it again, delete that package or
start from a new project. If one diagram fails, the others are still drawn.

PASS means: every listed element has one shape, every relationship between shown elements has one path, no
shapes overlap, and the picture was exported. Whether a diagram reads well is for a person to judge.

| Diagram | Kind |
| --- | --- |
| 01 Repository Map | Package |
| 02 System Context, 04 Tool Catalogue, 05 Test Tooling, 06 Evidence Model | Block definition |
| 03 Runtime Connections | Internal block |
| 07 Key Rules | Requirement |
| 08 Who Does What | Use case |
| 09 Develop a Clause, 10 Handle a Write | Activity |
| 11 Clause Status, 12 Write Timing | State machine |

First run in a real Cameo (2024x Refresh 3 HF3, 2026-12-27): all seven kinds were created, and Cameo drew all 93
expected paths by itself, each once. Twelve diagrams were reported as FAIL only because the macro counted a shape's
header and compartments as further shapes; that count is fixed. There is no sequence diagram.
The counts in the model (tools, tests, faults) are text in the macro: update them when the contract changes.
