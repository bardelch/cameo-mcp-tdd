# Self-documentation test (authors only)

`self_document.groovy` builds a SysML model of this repository in Cameo, with twelve diagrams, and checks
each one by reading it back. It tests diagram kinds that no probe has covered yet. It needs no shim and no token.

1. In Cameo, create a new, empty **SysML** project.
2. Run `self_document.groovy` as a Groovy macro, the way `../shim/README.md` describes for the shim.
3. Look in `<your home folder>\cameo-self-document\<time>\`: `report.txt` and one PNG per diagram.

It adds one package, "Cameo MCP Bridge", and never saves the project. To run it again, delete that package or
start from a new project. If one diagram fails, the others are still drawn.

PASS means: every listed element has one shape, every relationship between shown elements has one line, no shapes
overlap, no line runs through a shape, the bends and requirement Ids were kept, and the picture was exported. Whether a diagram reads well is for a person to judge.

| Diagram | Kind |
| --- | --- |
| 01 Repository Map | Package |
| 02 System Context, 04 Tool Catalogue, 05 Test Tooling, 06 Evidence Model | Block definition |
| 03 Runtime Connections | Internal block |
| 07 Key Rules | Requirement |
| 08 Who Does What | Use case |
| 09 Develop a Clause, 10 Handle a Write | Activity |
| 11 Clause Status, 12 Write Timing | State machine |

Run in a real Cameo (2024x Refresh 3 HF3, 2026-12-27): 13 of 13 pass, all seven kinds of diagram included. There is
no sequence diagram. What those runs showed about Cameo:

- Adding shapes draws every relationship between them, on all seven kinds, each once.
- Cameo replaces a requirement's Id with its own number when the session that applied Requirement closes, even if
  that session set the Id. An Id set in a later session stays.
- `changePathBreakPoints` wants the whole line, both ends included, from the supplier to the client. It silently
  drops the first and last point it is given, so bends alone are lost.
- `cancelSession` does not restore a moved shape or a rerouted line. They were still changed in a later request.
- An opaque action shows its body, not its name, and a block hides its operations, until a display setting says otherwise.

The counts in the model (tools, tests, faults) are text in the macro: update them when the contract changes.
