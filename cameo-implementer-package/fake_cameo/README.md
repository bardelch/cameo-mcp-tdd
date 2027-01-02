# The fake Cameo (test layer J)

A stand-in for the parts of Cameo that a plugin for releases 0.1 to 0.5 uses, for running your plugin without Cameo. All of it was
written for this package from the contract and its evidence. None of it is Cameo's code.

`python -m fake_cameo build --out DIR` makes one jar with these classes under Cameo's names. Compile your plugin
against it for the tests, and against the real Cameo for use.

## What it does

| Area | Behaviour | Evidence |
| --- | --- | --- |
| Sessions | One at a time; creating a second, or closing or cancelling none, throws `IllegalStateException`; a cancel takes everything back | P-SES-001, P-SES-003 |
| Undo | Every closed session is one step, also an empty one; `undo()` takes the last one back whole | P-SES-002, P-ELM-019 |
| Threads | The Swing thread is a real one; reads from other threads see changes that are not committed yet | P-THR-001, P-THR-002 |
| Parents | `addElement` throws `IllegalArgumentException` for the refused pairs of CL-ELM-001 B6 | P-ELM-010, P-ELM-014, P-ELM-017, P-ENV-002 |
| Names | Never null; blank and duplicate names are accepted; a Comment has none | P-ELM-003, P-ELM-011 |
| What comes along | A StateMachine's unnamed Region, a Profile's PackageImport, a Constraint's OpaqueExpression, a Requirement's tagged value (its Id, when the session closes); a Pseudostate starts as an exit point | P-ELM-014, P-ELM-015 |
| SysML | Six stereotypes; null in `uml-project`; applying null throws. `getStereotype` prefers the profile named, and otherwise gives a stereotype of that name from any profile | P-ELM-002, P-ELM-004, P-ENV-002 |
| Used profiles | Children of the root; not editable; `removeElement` throws `ReadOnlyElementException` | P-ELM-021, P-ENV-002 |
| New relationships | Generalizations and Associations can be made. The factory gives an Association its two ends; `addElement` moves one to the element at the other side. Between Blocks, closing the session gives the part `PartProperty`. Cameo checks neither ends nor cycles | P-REL-001, P-REL-005 |
| `moveElement` | Refuses a second child of the same type and name; `addElement` does not. Assumed; P-REL-011 is to show it | Vendor's Javadoc |
| Relationships | The command `relations` puts one of each kind in the model, also kinds that a plugin cannot make yet. The calls of CL-ELM-003 B12 find them | P-REL-006; the calls it did not try: vendor's Javadoc |
| Deletes | `removeElement` takes what CL-ELM-003 B2 and B3 say; an element typed by a deleted one loses its type. A case nobody tried throws `NotModeled` | P-ELM-018, P-ELM-020, P-REL-008 to -010, P-REL-012, P-STM-001 |
| New diagrams | `createDiagram` makes one of the eleven structure diagrams of 5.9.1 with a frame, named after its parent; it opens nothing, unless the form with four arguments asks for it. An internal block or parametric diagram under a package gets a Class made up for it. An unknown type throws `IllegalArgumentException`; other types, and parents nobody tried, throw `NotModeled`, and so does a SysML diagram in a project without SysML, where the real one loads SysML | P-DGM-001, P-DGM-017, P-DGM-018, P-DGM-026 |
| Shapes | At least 44 by 33. Closing the session moves the first ones on a diagram by 5 to the right and down. Null for a Constraint or an Operation. `true` as third argument also draws lines | P-DGM-002, P-DGM-013, P-DGM-015, P-DGM-019, P-DGM-023 |
| Shapes inside shapes | As in Cameo, a shape also holds views that are none: headers, compartments and rows, some of them of the same element. Between an outer and an inner shape a compartment can lie. A port sits on the border. The outer shape grows around what is in it, moves it along, and does not get smaller than it. The same part twice in one place gives null. A pair of diagram and element nobody tried throws `NotModeled` | P-DGM-027, P-DGM-028, P-DGM-033 |
| `movePresentationElement` | Gives a shape another outer one, and its element another owner, unless the last argument is false. A part that does not belong on the diagram itself stays where it was, without a word. A shape inside itself is accepted | P-DGM-028; out of a package's shape: assumed, P-DGM-034 is to show it |
| Activities, state machines, use cases, lifelines | The four diagrams of 5.10.1, under a fitting owner only. An action comes with its pins, which stay on its border and are not removed alone. A state drawn into a State lands in its first Region; moved there, only the `RegionView` lets it in. A use case drawn or moved into a class gets it as a subject. A lifeline is always at y 75, on a grid of 7 | P-DGM-035, P-DGM-037, P-DGM-038, P-DGM-041 to -045 |
| Swimlanes | `createSwimlane` gives a header and a cell for each partition. Moved into a cell, a node is put into that partition, and moved out it leaves it; a header lets nothing in. Nodes do not follow their lanes. Laying out a diagram with lanes, and lanes both ways at once, throw `NotModeled` | P-DGM-036, P-DGM-040, P-DGM-043, P-DGM-044 |
| Connectors | Two ends from the factory. Cameo checks neither roles nor parts. They go with a role and with a part. A line must meet the shapes of the roles, but may be drawn the wrong way round between two shapes of one port | P-REL-007, P-REL-013, P-REL-015 |
| Flows of information | Stay when their connector or what they convey goes. A line of their own | P-REL-014 |
| Paths | Drawn in the session of its ends, one lies in what holds its source; otherwise on the diagram (P-DGM-046). The client's shape first, or `IllegalArgumentException`; the client of an Association is the type of its second end. A second path for the same relationship is accepted | P-DGM-003, P-DGM-014, P-DGM-023 |
| Drawings and deletes | Shapes and paths of deleted elements go when the session closes. After a cancelled delete they do not come back, and a cancel does not move a shape back; an undo does both | P-DGM-004, P-DGM-009, P-ELM-018, P-REL-009 |
| Loading | A diagram that is not loaded shows nothing until `ensureLoaded()`. Calling that on another thread than the EDT throws `NotModeled`: the real one can then hang and refuse every session. A loaded one can be read from any thread | Vendor's Javadoc, P-DGM-024, P-DGM-030 |
| Documentation | The owned Comment that annotates its owner; `getComment` gives "" without one | P-SPC-001, P-ELM-022 |
| Multiplicity | 1 to 1 without literals; `setMultiplicity` takes "0..*" or "2..5" | P-SPC-001, P-ELM-016 |
| Tags | Those of SysML's six stereotypes, inherited, computed and internal ones too. An unknown tag is ignored, a number becomes text, text for an integer throws `IllegalArgumentException`. Computed tags cannot be read here | P-STR-001, P-STR-004 |
| A new Requirement | Gets an Id when the session closes, over one set in that session | P-STR-003 |
| `canApplyStereotype` | As generous as Cameo's; for a kind nobody asked about, `NotModeled` | P-STR-005 |
| Metaclasses, profiles | `setBaseClasses` makes `base_X` and an Extension; a ProfileApplication lies in its package | P-STR-002 |
| State machines | Transitions in Regions, triggers in Transitions, events in packages. A replaced effect or state behavior goes, a replaced guard stays. An event goes with its last trigger | P-STM-001, P-STM-002 |
| Saving | On the user interface thread, without a session, `silent` true, and only a project with a file that is not on a server. It writes no file | Vendor's Javadoc; P-PRJ-002 is to show it |
| Lines | `changePathBreakPoints` drops the first and last point it gets. RECTILINEAR moves bends; bends that make no difference are merged | P-DGM-007, P-DGM-012, P-DGM-023 |
| Layout | One below the other, larger, with a `TreeView`; only what is selected, if anything is | P-DGM-008, P-DGM-016; the selection: P-DGM-049 |
| Display settings | Some of Cameo's, of every kind. Nearly any value is stored without a word. Only a clone may be changed and given back | P-DSP-001, P-DSP-002; the clone: vendor's Javadoc |
| Pictures | The frame and 10 more, times the scale; boxes only. On the user interface thread, without a session | P-DGM-005, P-DGM-021 |
| The user interface | The diagram in front, and what is selected on it and in the tree; only on its own thread | P-GUI-001, P-GUI-002 |
| Cancelled edits | A cancel leaves moves, routes and layouts as they are; an undo takes them back | P-DGM-009, P-DGM-010 |
| Traces | Six SysML stereotypes on an Abstraction, five in Requirements and Allocate in Allocations; one with an open end cannot be closed | P-REL-003, P-REL-009 |
| Flows | In an Activity only; Cameo itself checks no ends | P-REL-004 |
| Validation | Three suites of Cameo's own. One finds classes and attributes without a name and requirements without a text. A suite in the model or in a used library "runs scripts": the state lists them. No session, no change | P-VAL-001 to P-VAL-005 |
| Associations | Any classifier but a UseCase or an Actor can own the far end. A new one can be navigated at every end it owns, until that end is taken out of `getNavigableOwnedEnd()` | P-ELM-010, P-REL-012; taking it out: seen live on 2026-12-31 |
| Include, Extend, Dependency | Listed by the calls that list a Generalization; Cameo checks neither ends nor circles | Vendor's Javadoc; P-REL-012 is to show it |
| A flow's guard | A value the flow owns; a replaced one goes | Assumed; P-SPC-003 is to show it |
| Visibility, ordering, uniqueness, service and behavior ports | Stored as given. New elements are public, unique, not ordered, and a Port a service | Vendor's Javadoc; P-SPC-003 is to show it |
| What EMF tells about an element | A few features, one of every sort: plain, reference, derived, owned, and one whose name begins with "_" | Assumed; P-SPC-003 is to show it |
| Version | Only in the name of the jar that holds `Application` | P-ENV-001 |

Anything else throws `fakecameo.NotModeled` or does not compile. That is not Cameo's answer. It means that the
contract does not say what Cameo does, so the test fails and names the call. If you need such a call, write it down as
a contract defect (contract section 11).

## How sure the names and signatures are

The fake's types and their methods, super types and checked exceptions were compared with a live Cameo (P-ENV-002, 2026-12-31, Cameo 2024x
Refresh 3 HF3), those for version 9 included, and all are there. Mind three that surprise: `addElement` returns nothing, `getElementByID` returns
`BaseElement`, so cast it, and a pseudostate's kind is a `PseudostateKind`, whose values are constants in
`PseudostateKindEnum`, which is not a Java enum. A real class has far more methods than the fake's.

## Assumed, not seen on a live Cameo

- The used profiles hold only a few stereotypes here; the real ones hold hundreds.
- Deleting a stereotype also takes its Extension, and deleting a profile the ProfileApplications that point at it.
- Where exactly a line's label lies is made up; what it shows, and that a reset puts it back, was seen (P-DGM-047, P-DGM-048).
- Shapes grow with the length of the name; the real minimum sizes are not modeled.
- A deleted Signal leaves its events, without a signal (P-STM-002 saw the events stay).
- Without a file, `getFileName()` gives the project's name (vendor's Javadoc).
- `init()` is called once, before a project is open (contract A-006).

- `isStandardSystemProfile` is true for the UML and SysML profiles that come with Cameo and for nothing else (P-VAL-006 is to show it).
- `getAllProfiles` lists the profiles of used projects too (P-STR-006 is to show it).
- A table keeps its columns, scope and types in the tags of `DiagramTable`, and lists the columns it does not show in `columnIds` and `hideColumns` (P-TAB-006, P-TAB-007). Real Cameo lists more of them.
- `GenericTableManager`, the matrix classes and their methods have not been compared with a live Cameo yet. Those that the plugin calls compile and work there (2027-01-02); those of the matrices follow the vendor's public Javadoc.
- `MatrixFilter` lies beside `DependencyMatrix`, and the cause of a direct Satisfy is that relationship (P-MTX-003).
- What the made-up suites find, except in "UML completeness constraints", and that `isIgnored` tells what the user has marked.

## Commands for tests

`FakeCameo` in `cameo.py` starts it. It takes one command per line on stdin and answers with its state as JSON on
stdout; it opens no port of its own. Commands: `state`, `hold-edt`, `hold-edit` (the next change of the model),
`release`, `fail-edit N` (the N-th change from now throws), `fail-close HOW [N]` (the next close, or the N-th, throws and leaves the session
`open`, `closed` or `rolled-back`; made up, nobody has seen Cameo do it), `delete-more` (the next delete also takes the element "Bystander" beside the target; made up), `sync`, `open-session` and `close-session` (somebody
else's), `switch-project` (to another project with the same elements and IDs, and back again), `rename ID NAME` and `move ID OWNER-ID` (what a user does, outside any session), `own-stereotype NAME` (one the user made, in a profile of their own), `own-rule` (a Constraint
whose stereotype specializes `validationRule`), `own-requirement` (a stereotype `houseRequirement` that specializes SysML's Requirement), `drag-labels DIAGRAM-ID PATH-ID X Y` (the user drags the labels of a line), `relations` (a package "Wired" with relationships of every kind), `library`
(a used package "Library" with two classes and a diagram that can be read but not changed), `machine` (a package "Handmade" with a state machine, texts, a shared event and a trigger without one), `labels` (a package "Labelled" with a stereotype that has a tag of every kind), `fail-save HOW` (the next save returns `false`, or `throws`), `no-file` and `remote` (from now on the project was never saved, or is on a server), `fail-draw HOW` (the next shape or path is `null`, or `vanishes` when the session closes), `fail-canvas HOW` (the next layout returns `false`, the next line runs `elsewhere`, also at a reset of its labels, the next picture is `null` or `noisy`, the next shape given another outer one `stays`), `surprise HOW` (the next edit of a drawing also `adds`, `loses` or `moves` an element beside the diagram, or adds `bookkeeping`; made up; it needs an element "Bystander"), `show DIAGRAM-ID SHAPE-ID…` and `select-tree ID…` (what a user opens and selects; `-` is a line of the tree without an element), `crowd N` (a diagram "Crowded" with N text boxes), `traces` (a package "Traced" with Abstractions as a person can draw them), `uses` (a package "Drawn by hand" with Associations and Dependencies in every arrangement, use cases with conditions, and Comments), `many N` (a package "Vast" with N Classes, ten in each of its packages), `lock ID` (an element of the project that cannot be edited), `fail-feature NAME` (from now on reading that feature throws), `suites` (a used "House library" and a package "Company rules", each with a validation suite), `nameless PACKAGE-ID` (elements that the completeness suite finds), `ignore ID` (the user ignores what validation finds there), `loose-finding` (the next validation also finds something without a rule and an element), `drawings` (a package "Drawn" with
diagrams as a person may have left them, not loaded yet: two shapes of one element, a text box, a nested shape, a tree, paths without an
element or a listed end, and a package diagram), `structure` (a package "Opened" with parts in parts, Connectors and flows as a person can make them, and two diagrams with shapes inside shapes, not loaded yet), `nodes` (a package "Deployed" with a Node, an Artifact and the like, which a plugin cannot create), `behavior` (a package "Acted" with lanes and a state machine as a person drew them, not loaded yet), `unload` (every diagram, as after opening the project again), `languages` (a package "Translated" with every text a client can set, each in two languages), `table WORDS…` (a package "Tabled" with a table "By hand" as a person may have set it up; the words, such as `query`, `filter` or `script`, are listed at `Tables.plant`), `fail-table WHAT` (the next time the `types`, `scope` or `columns` of a table are set, the last one is lost; made up), `matrix WORDS…` (a package "Crossed" with a matrix "By hand"; the words are listed at `Matrices.plant`), `fail-matrix WHAT` (the next time this tag is set, its first item is lost; `direct`: the next new matrix has no direct criterion; made up), `close-plugin` (calls the plugin's `close()`), `reload-plugin` (closes it and loads it again with new classes, as a loader for development does; made up), `undo`.
