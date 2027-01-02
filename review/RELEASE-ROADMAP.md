# Release roadmap: 0.1 to 1.0 (authors only)

**Agreed 2026-12-27 (contract D-062).** Do not give this file to implementers (contract 2.4). Tool names are the reference's
(github.com/ajhcs/cameo-mcp-bridge, commit `c00f0cf`, version 2.3.5), without the `cameo_` prefix. `TOOL-ROADMAP.md`
has the older map by phase, with the reason for each folded or excluded tool; where they differ, this file is newer.

- **0.1** is the small coherent set now in the contract: 40 tools, phases 1, 2, 3, 4a and 5.
- **1.0** is a functional clone in what matters: whatever is useful in the reference can be done with ours, and every tool
  left out has a recorded reason.
  Full compatibility is not a design constraint (D-057, Decided): tool names, routes, replies and behavior may differ, and
  several reference tools may become one of ours.

These numbers are releases of the bridge. The contract document has its own version (now v0.6).

**Tags** (user's decision, 2026-12-30)

- `contract-vX.Y-draft` marks a version of the contract document.
- `vX.Y.0-alpha.N` marks a preview of release X.Y, the newest release it has parts of (user's decision, 2027-01-01). N counts up within X.Y. The tag's
  message names what is missing. The two tags before that, `v0.1.0-alpha.1` and `-alpha.2`, keep their names, although the second has everything up to
  0.5 and the import of 0.6. The next one is `v0.6.0-alpha.1`. The plugin's status reports the same
  version, and the tag's message says which `api_version`s were tested live.
- An alpha needs a passing live run of the plugin on exactly the tagged commit. Before 1.0 the macro loader is enough.
- `vX.Y.0` needs every phase of every release up to X.Y to pass live, and their clauses FROZEN. Earlier releases need no final tag of their own, so the
  first one may be `v0.6.0`. `v1.0.0` also needs the plugin installed in the `plugins` folder.
- Every tag carries a message, and no jars or zips. A pushed tag never moves; a correction gets the next number.

## The map

"Covers" counts the reference tools each release accounts for, whether matched or left out for a stated reason. Every release adds a new `api_version`; nothing earlier breaks.

| Release | Adds | Covers | Total | Needs | Live Cameo needed for |
| --- | --- | --- | --- | --- | --- |
| 0.1 Core | Model reads and writes, BDDs, images, checks | 58 | 58 | - | Proving the Java plugin |
| 0.2 Search and relationships | Whole-model search, 5 more relationships, more properties | 3 | 61 | 0.1 | Proving the Java plugin |
| 0.3 Structure diagrams | 10 diagram types, shapes inside shapes, connectors, item flows | 1 | 62 | 0.2 | The plugin's part and its tests |
| 0.4 Behavior diagrams | 8 diagram types, swimlanes, regions, lifelines | 2 | 64 | 0.3 | Many probes: containers, messages |
| 0.5 Clean-up | Label presets, repairs, text proofing | 11 | 75 | 0.3, 0.4 | Diagrams with real defects |
| 0.6 Data in and out | Matrices, tables, requirements CSV and JSON | 16 | 91 | 0.2 | Tables and matrices |
| 0.7 Relation Maps | Relation Maps, criteria, snapshots | 25 | 116 | 0.2 | Almost all of it; can freeze Cameo on large maps |
| 0.8 Methodology (optional) | OOSEM packs, recipes, review packets, PPT and PDF | 10 | 126 | 0.3, 0.4 | One end-to-end run |
| 0.9 Reports and optional products | Documents from report templates (5 tools); one reply on which products are present, 5 tools matched, 20 left out | 30 | 156 | 0.1 | Report templates; a check with and without a product |
| 1.0 Clone | Five special tools, `execute_macro` left out, a parity check, everything frozen | 6 | 162 | All but 0.8 | A full acceptance run |

After 0.2, the diagram work (0.3 to 0.5) and the data work (0.6, 0.7) do not depend on each other and can swap places.

Of the 162 tools, 131 are matched by 1.0 if the reports of 0.9 are built, 10 more if 0.8 is built, and 21 are left out: `execute_macro` (D-058) and 20 of 0.9.

**Security gate.** Relation Map criteria (0.7), and report templates and simulations (0.9) may be able to run code. A probe
settles that before their clauses are written; whatever can run code is not accepted from a client (D-058, G-019).

## Intended differences from the reference

These stay different in 1.0 on purpose; they are not gaps. The reference column was checked in its source at `c00f0cf`, by
reading, not by running it. The last column names the decision in the contract.

**Safety**

| Subject | Reference | Ours | Decision |
| --- | --- | --- | --- |
| Deleting an element | Deletes at once | Shows what would go; deletes only with `allow_write` true and only what was shown; the root is protected | D-010, D-016, D-078 Decided |
| Saving | Saves at once | Shows first; saves only with `allow_write` true; refuses Teamwork projects | D-038 Decided |
| A write that fails half-way | Always cancels, which does not restore moved or deleted drawings | Closes and undoes when cancelling is not safe | D-053 Decided |
| A list with one bad item | Moves the good shapes, reports the bad one | Changes nothing | 5.6, shared rules |
| A write that times out | "May still be running" | Cancels it if it has not started, and says which it was | D-027 Decided |
| Request bodies | Any content type, so a web page could post to it | `application/json` only | D-011 Decided |
| Running code | `execute_macro` runs any script inside Cameo | Never, not even as an option | D-058 Decided |
| Closing a stuck session | Cancels any open session, whoever opened it | Only one the bridge opened | D-059 Decided |
| State machine tools | Send Groovy macros | Plugin routes of their own | D-036 Decided |
| Label and shape repairs (0.5) | Write unless `dry_run` is true | Report first, write only when told to | D-116 |
| Who may use the bridge | Any program on the computer | Only one that has the token shown in Cameo's window | D-122 Decided |
| A model that must not change | No such setting | The bridge can be loaded read only | D-123 Decided |

**What ends up in the model**

| Subject | Reference | Ours | Decision |
| --- | --- | --- | --- |
| Composition | The Association owns both ends; names only the Association, and only if asked | A real part property in the whole; both ends and the Association get names | D-033 Decided |
| Traces, flows, transitions | No name unless given | Always named, "<source> to <target>" | D-048 Decided |
| Same element twice on a diagram | Adds another shape | Refused, with the ID of the shape already there | D-034 Decided |
| Traceability check | Also matches names by similar words | Only Satisfy and Verify relationships | D-047 Decided |

**The interface**

| Subject | Reference | Ours | Decision |
| --- | --- | --- | --- |
| Tools | 162, many overlapping | Fewer; several of theirs become one of ours. Clients written for the reference need changes | D-036, D-039, D-057 Decided |
| Replies and errors | Plain objects; `error`, `code`, `message` | One envelope for all; fixed codes with testable `details` | D-003, D-006 Decided |
| Images | PNG, JPEG or WebP, resized on request, as base64 in the reply | PNG only, as an MCP image; too large is refused, never shrunk | D-040, D-043 Decided |
| Native validation | Keeps the last 50 results to fetch later | Findings in the reply, nothing kept | D-046 Decided |
| Python packages | `mcp`, `httpx`, `Pillow`, `python-pptx` | Standard library only | D-024 Decided |

**Not settled:** making PPT and PDF files (0.8) may need an exception to "standard library only".

**Not intended, only not built yet:** the other diagram types and relationships, searching the whole model by part of a name, guards on
flows, and the properties we do not read or write. Releases 0.2 to 0.4 close these; what 0.2 closes is built and has passed in Cameo. Naming traces and flows ourselves becomes the
default rather than the rule once 0.2 lets the client choose a name.

## 0.1 Core

**Covers:** `status`, `get_capabilities`, `get_project`, `create_element`, `get_element`, `query_elements`, `delete_element`,
`create_relationship`, `get_relationships`, `create_diagram`, `list_diagrams`, `add_to_diagram`, `add_diagram_paths`,
`list_diagram_shapes`, `list_diagram_types`, `modify_element`, `get_specification`, `set_specification`, `set_usecase_subject`,
`get_containment_tree`, `apply_stereotype`, `set_tagged_values`, `apply_profile`, `set_stereotype_metaclasses`,
`get_transition_triggers`, `set_transition_trigger`, `get_state_behaviors`, `set_state_behaviors`, `save_project`,
`list_containment_children`, `get_diagram_image`, `move_shapes`, `delete_shapes`, `route_paths`, `auto_layout`,
`get_shape_properties`, `set_shape_properties`, `set_shape_compartments`, `get_ui_state`, `get_active_diagram`,
`get_ui_selection`, `dump_presentation_properties`, `dump_diagram_properties`, `list_typed_diagrams`, `inspect_typed_diagram`,
`verify_requirement_quality`, `verify_activity_flow_semantics`, `verify_port_boundary_consistency`,
`verify_cross_diagram_traceability`, `get_traceability_graph`, `verify_diagram_visual`, `list_validation_suites`,
`run_native_validation`, `get_validation_result`, `run_validation`, `get_validation_capabilities`,
`detect_cross_diagram_inconsistencies`, `build_cross_diagram_remediation_plan`.

Covered means the tool's purpose is met, not every option; 0.2 to 0.4 fill in the options.

**Left before release**

- What is left, clause by clause: `FREEZE-0.1.md`.
- Without Cameo: the blind builds. Of the decisions, only D-083, D-093, D-133 and D-134 are open; the owner tries the bridge with both switches off first, and D-133 and D-134 stay open while their effects are watched. The fake Cameo, the plugin tests and `cameo-plugin/` cover phases 1 to 5 and release 0.2; the plugin serves the later
  ones only when asked.
- The blind build of the Java plugin, phase by phase. Phase 1 was built on 2026-12-28; its corrected copy, `cameo-plugin/`, passed
  its first live tests on 2026-12-30 and, with the correction for partitions (D-115), on 2026-12-31, loaded by a macro: tag `v0.1.0-alpha.1`. At
  version 5 the same build passed both projects on 2026-12-31 too (173 different tests, 37 deletes). Runs with no project open and over slow connections
  passed the same day. Not run live yet: the switches (saving, runnable text, a suite of the model), and read only (G-030).
  At version 7 two faults showed (CD-070, CD-071); the rest passed, 221 tests on the SysML project. Tag `v0.1.0-alpha.2` (2027-01-01) passed live at version 10
  with a SysML project, a UML project and none (267, 184 and 62 tests), and at version 9 with the SysML project (262), with 37 deletes at each version. Not run live on
  it: 10 tests that need a switch, 4 that need a suite made by hand, and the slow connections of T-GLB-001-09, which the message of the tag does not name. Until 1.0 the plugin is tested live only as loaded by the
  macro; an installation in Cameo's `plugins` folder comes with 1.0 (user's decision, 2026-12-30). `review/make_handoff.py` makes the folder for a build,
  with `review/handoff/BRIEF.md`. The person who installs the result needs Cameo's libraries.
- With a live Cameo, in this order (list of 2027-01-01, none of it done yet):
  1. T-GLB-001-09, slow connections, on the computer that runs Cameo: `cameo-probe/live_session.ps1 -Limits`. About 15 seconds.
  2. A validation suite made by hand, for the 4 tests that need one.
  3. The owner's trial with the switches off, which settles D-083, D-093 and D-097.
  4. Cameo started with runnable text switched on, for 8 tests. The macro loader can only make the plugin stricter, so this is a setting of Cameo's start.
  5. Saving: 2 tests and P-PRJ-002, on a disposable project. This needs the owner's word each time, because it really saves.

**Done when:** all 42 clauses are FROZEN and the end-to-end scenario of every phase passes on a live Cameo.

## 0.2 Search and relationships

**Covers:** `get_profile_capabilities`, `export_profile_summary`, `preview_profile_operation`.

- Search the whole model or any subtree, by part of a name.
- Relationships: Association, DirectedAssociation, Dependency, Include, Extend. A name of the client's choice; guards on flows.
- Properties: visibility, direction, ordering, uniqueness, service and behavior ports, use case conditions (pre, post, goal,
  assumption). A read of everything else Cameo shows, as text.
- Which profiles and stereotypes exist, with their tags.
- `preview_profile_operation` writes nothing. A general "check only" option on our write tools would serve the same purpose.

**State (2026-12-30).** Contract 5.8, its tests and the plugin are written, and pass against the fake Cameo only (`api_version` 6, off unless
asked for). Direction needs no property of its own: it is a tag of FlowProperty, which 0.1 can set. The "check only" option is `check_only`.
Its probes ran live on 2026-12-30 and bear the clauses out.
It passed live as part of the runs at versions 7 and 8.
Its decisions (D-094 to D-101) are accepted, except D-097: the owner first tries the bridge with that switch off.

**Done when:** a use case model with includes, extends and conditions is built, found again by search, and read back.

## 0.3 Structure diagrams

**Covers:** `reparent_shapes`.

- Diagram types, in this order: Internal Block, Requirement, Parametric, Package, Class; then Component, Composite Structure,
  Deployment, Object, Profile.
- Shapes inside shapes, with a parent on every shape: parts in a block, ports on a border. This changes the shape object, so
  it comes before any other diagram work.
- Connector (with the part at each end), InformationFlow and ItemFlow (with what they convey).
- Drawing the traces that 0.1 can already create.

**Known already:** Cameo accepts 20 of the 21 type names tried, refuses an Internal Block or Parametric diagram under a use case,
and creates a Class by itself when either is put under a package (P-DGM-017, -018). The one refused name is "SysML Requirement Diagram";
"Requirement Diagram" works. The diagram then belongs to that Class. The same goes for the Activity, the StateMachine or the Interaction (in a Collaboration)
that Cameo makes for a behavior diagram under an owner that does not fit.

**State (2026-12-30).** Contract 5.9 and its black-box and server tests are written, and pass against the fake plugin only (`api_version` 7).
Its probes ran live on 2026-12-30 and corrected two rules on flows. The plugin serves version 7 since; its first live run (2026-12-31)
showed two faults (CD-070, CD-071), corrected and confirmed by the run at version 8.
A drawing may only say what the model says, so the bridge accepts only owners for which Cameo makes no Class by itself, and never lets a drawing
change who owns an element. Decisions D-102 to D-107, D-109 and D-110 are accepted. Left for later: connector ends deeper than one part and an item flow's
item property, for which D-109 says what a later release must do itself, and creating Nodes, Artifacts and InstanceSpecifications.

**Done when:** a block's inside is drawn with parts, ports, a connector and an item flow, and read back; a requirement diagram
shows its satisfy and derive lines.

## 0.4 Behavior diagrams

**Covers:** `get_typed_diagram_capabilities`, `preview_typed_diagram_operation`.

- Diagram types, in this order: Activity, State Machine, Use Case, Sequence; then Communication, Interaction Overview, Timing,
  Content.
- Swimlanes, composite states and their regions, system boundaries.
- Cameo creates an Activity, a StateMachine, or a Collaboration with an Interaction by itself when an Activity, State Machine or
  Sequence diagram is put under a package (P-DGM-017).
- Sequence diagrams: lifelines, as in the reference; Cameo draws them like other shapes (P-DGM-022). The reference only previews messages, so creating them goes beyond parity
  and is optional. `createPathElement` did not draw one (P-DGM-022); `createSequenceMessage` is the call to try.

**State (2026-12-30).** Contract 5.10, its black-box and server tests and live probes P-DGM-035 to -042 have run, and the clauses follow what they showed. **Since 2026-12-31** the fake Cameo,
the layer-J tests and the plugin reach `api_version` 8, after four more probes (-043 to -046). It passed live at version 8 on 2026-12-31. A node goes into a lane,
a state into a state and a use case into its subject only where the model already has it there; lanes are drawn on an empty diagram; nothing is drawn into
a state with several regions. Decisions D-111 to D-114 are accepted. Left for later: messages, and Communication, Interaction Overview, Timing and Content diagrams.

**Done when:** the 0.1 activity and state machine examples are drawn, laid out, exported and read back.

## 0.5 Clean-up

**Covers:** `set_transition_label_presentation`, `set_item_flow_label_presentation`, `set_allocation_compartment_presentation`,
`normalize_compartment_presets`, `repair_hidden_labels`, `repair_label_positions`, `repair_conveyed_item_labels`,
`prune_diagram_presentations`, `prune_path_decorations`, `proof_model_text`, `apply_proofing_patch_plan`.

Every repair first reports what it would change. Proofing belongs in the Python server and needs no plugin route.

**Known already (P-DGM-047, P-DGM-048, 2026-12-31).** What a label shows, and which compartments a shape has, are display settings, so 0.1's
CL-DSP-001 and -002 can already read and set them; the presets can be built in the Python server. A label is a shape in its line, with a text and a place.
Cameo's `resetLabelPositions` puts a line's labels back, and an undo restores them. Still open: how a Connector shows what the flow over it conveys.

**State (2026-12-31).** Contract 5.11, its black-box tests, the fake plugin and the server's checks are written, and pass (`api_version` 9).
The authors' plugin passes the black-box and layer-J tests in the fake Cameo. Four routes: read labels, reset them, set many display settings
at once, replace texts. The server reports hidden or stray labels and untidy texts, and plans display presets. By decision D-119 nothing is ever
removed by itself, so the two prune tools become a report. D-116 to D-121 are accepted.
P-DGM-050 has run and confirmed what 0.5 assumed; it also drew a Dependency for the first time. The live run at version 9 passed on 2027-01-01 (`v0.1.0-alpha.2`).

**Done when:** for each tool, a diagram with one seeded defect is reported, repaired, and then reported clean.

## 0.6 Data in and out

**Covers:** `list_matrices`, `get_matrix`, `create_matrix`, `verify_matrix_consistency`, `list_matrix_kinds`,
`list_generic_tables`, `get_generic_table`, `list_generic_table_columns`, `create_generic_table`, `export_requirements`,
`export_requirements_preview`, `preview_requirements_import`, `import_requirements_preview`, `apply_requirements_import`,
`get_requirements_capabilities`, `get_import_export_capabilities`.

Order: requirements exchange, tables, matrices. Imports are guarded (G-007). Reports moved to 0.9 (D-142). ReqIF import is not part of
parity: the reference only previews or refuses it.

**State (2026-12-31).** The requirements exchange is written as contract 5.12 (`api_version` 10) with its tests, the fake plugin, the server's export and
plan, and the plugin's import; all pass in the fake Cameo, and the import passed live at version 10 on 2027-01-01 (`v0.1.0-alpha.2`). D-125 to D-128 are accepted. `DRAFT-0.6.md` has the security rules for the rest
of 0.6, and the questions that probes must answer about tables, matrices and reports.

**Probed (2027-01-01).** Tables and matrices can be made, set up and read while closed, so both can be built. A table is read in one call, never cell by cell.
Matrix criteria are expressions, so a client chooses among Cameo's own kinds. A report template is code, so the gate for reports stays closed. Two questions
need a live Cameo before the clauses on tables: how many rows one read can take, since nothing can stop it, and whether reading a derived column runs a stored expression.

**Tables (2027-01-01).** Written as contract 5.14 (`api_version` 12), with black-box tests and the stand-in. Both questions have a cautious answer until a probe
settles them: a scope of more than 2,000 elements is not read, and neither is a table with a column whose script is stored in the project (D-135 to D-138; only the limit, D-137, is still Proposed).

In the same version: **matrices** (Blocks against the Requirements they satisfy; D-139, D-140) and a **read-only check for texts that mislead** (D-141); D-140 is still Proposed. Two switches,
`table_scripts` and `matrix_expressions`, allow more when Cameo is started with them.
The server has them too (67 tools). The authors' plugin and test plugin pass everything in the fake Cameo. `FREEZE-0.6.md` lists what stands between 0.2 to 0.6 and a final release. The probes ran on 2027-01-02, and so did the
plugin at version 12: matrices worked, tables did not, because Cameo lists hidden columns too. That is fixed; a live run of the fixed plugin is still to come.

**Done when:** requirements imported from CSV appear in a table and a matrix, and export unchanged.

## 0.7 Relation Maps

**Covers:** `list_relation_maps`, `get_relation_map`, `create_relation_map`, `configure_relation_map`, `render_relation_map`,
`verify_relation_map`, `list_relation_map_criteria_templates`, `set_relation_map_criteria`, `refresh_relation_map`,
`expand_relation_map`, `collapse_relation_map`, `list_relation_map_presentations`, `dump_relation_map_raw_settings`,
`compare_relation_maps`, `get_criteria_capabilities`, `list_criteria_templates`, `build_criteria_expression`,
`parse_criteria_expression`, `apply_criteria_template`, `capture_criteria_template_from_diff`, `create_snapshot`,
`list_snapshots`, `get_snapshot`, `delete_snapshot`, `diff_snapshots`.

Snapshots come first: the reference learned the map settings by comparing the model before and after a change in the UI. The
Relation Map diagram type, the last of the 20, arrives here. A refresh of a large map can block Cameo, so it needs a size limit.

**State (2026-12-31).** Snapshots are contract 5.13, with their tests and the server's part; they need no new plugin route (`api_version` 11 of the server). `DRAFT-0.7.md` has the questions about maps and their criteria; P-MAP-001 answered the first of them on 2027-01-01. Since then it also has draft rules for maps, and P-MAP-002 and -003 are written.

**Done when:** a map over the 0.6 requirements has the expected nodes and lines, and matches one made by hand in Cameo.

## 0.8 Methodology (optional)

1.0 does not wait for this release (D-062).

**Covers:** `list_methodology_packs`, `get_methodology_pack`, `get_methodology_guidance`, `execute_methodology_recipe`,
`validate_methodology_recipe`, `generate_review_packet`, `compare_expected_artifact_list`, `validate_methodology_package`,
`export_required_diagrams`, `assemble_ppt_pdf`.

All of it is Python over earlier tools, with no new plugin route. Making PPT and PDF files with only the standard library
(A-005) is an open question.

**Done when:** one OOSEM recipe runs on an empty package, passes its own validation, and gives a review packet with its diagrams.

## 0.9 Reports and optional products

### Reports

**Covers:** `list_report_templates`, `generate_report`, `generate_report_preview`, `get_report_job`, `get_report_capabilities`.

Moved here from 0.6 (D-142), because a report template is code (P-RPT-001) and nothing else waits for reports. The gate stays closed until a probe has
shown whether even Cameo's own templates run text from the open model. The proposed rules are in part 4 of `DRAFT-0.6.md`: only Cameo's own templates, and
files only in one folder that is set when Cameo starts. 1.0 needs reports built, or a decision to leave them out.

**Done when:** one report is generated from one of Cameo's own templates, and nothing stored in the model has run.

### Optional products

**Covers:** `get_simulation_capabilities`, `list_simulation_configurations`, `run_simulation_preview`, `run_simulation`,
`get_simulation_result`, `terminate_simulation`, `get_teamwork_capabilities`, `get_teamwork_project`,
`preview_teamwork_commit`, `preview_teamwork_update`, `list_teamwork_descriptors`, `list_teamwork_branches`,
`get_teamwork_history`, `get_teamwork_locks`, `get_datahub_capabilities`, `list_datahub_sources`, `preview_datahub_sync`,
`get_variant_capabilities`, `analyze_variants_preview`, `install_variant_pattern_preview`, `export_variant_configuration`,
`get_extension_capabilities`, `scan_extensions`, `list_extension_profiles`, `install_extension_pattern_preview`.

**Matched:** the five `get_..._capabilities` tools, by one part of our capabilities reply that says which products are present.

**Left out (D-062):** the other 20. In the reference most of them preview or refuse, and compatibility is not a goal (D-057). A
family is built for real only when its product is available and wanted. Simulation also needs a security decision first,
because it runs behavior text stored in the model (D-058, D-061).

**Done when:** the reply is right for each product, with and without it, and nothing fails when it is missing (G-009).

## 1.0 Clone

**Covers:** `execute_macro`, `list_probe_templates`, `execute_probe`, `reset_session`, `probe_bridge`, `refuse_compliance_claim`.

| Tool | Proposal |
| --- | --- |
| `execute_macro` | **Not matched** (D-058): a security hole. The bridge never runs code from a client |
| `list_probe_templates`, `execute_probe` | Fixed read-only probes only, never a script from the client (D-058) |
| `reset_session` | Only ever closes a session the bridge opened (D-059) |
| `probe_bridge` | Part of `status` |
| `refuse_compliance_claim` | A fixed refusal text in the server |

**Done when**

- Every reference tool has a row naming our tool and a test for it, or a recorded decision not to match it.
- Every difference that remains is listed under "Intended differences", with a Decided decision.
- One acceptance model built with each bridge gives the same elements, relationships and diagrams.
- Every clause is FROZEN after a blind build of both sides.
- The plugin installed in Cameo's `plugins` folder loads when Cameo starts and passes the live test. Until then only the macro loader has been used,
  so `plugin.xml` and the start of Cameo are untested. Tables and matrices are plugins of Cameo's own (seen on 2027-01-02), so
  `plugin.xml` must name them as required plugins. They lie in
  the folders `com.nomagic.magicdraw.dependencymatrix` and `com.nomagic.magicdraw.diagramtable`; whether those are their ids is to be looked up.

## Changes to earlier decisions

D-062 replaces the part of D-031 after phase 5. Phase 4b became 0.5, phase 6 became 0.6 and phase 7 became 0.7. Of what was
"not planned", proofing went to 0.5, snapshots and generic criteria to 0.7, methodology to 0.8, and the preview tools to 0.2 and
0.4. The optional products stay on hold, except for the reply of 0.9 on which products are present. D-142 moved reports from 0.6 to 0.9.
