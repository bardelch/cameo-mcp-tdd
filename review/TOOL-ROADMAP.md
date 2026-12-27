# Tool roadmap (authors only)

`RELEASE-ROADMAP.md` (agreed 2026-12-27, contract D-062) maps the same tools to releases 0.1 to 1.0 and is newer where the two differ.

Maps every MCP tool in the reference repository (github.com/ajhcs/cameo-mcp-bridge, commit `c00f0cf`, version 2.3.5) to a delivery phase. **Agreed 2026-12-24 (contract D-031).** Do not give this file to implementers (contract 2.4). Tool names omit the `cameo_` prefix.

Of 162 tools: **82 to build**, 19 folded into another tool, 25 on hold for an optional Cameo product, 36 not planned.

| Phase | Build | Folded in | Needs |
| --- | --- | --- | --- |
| 1: Basics | 7 | 0 | Nothing earlier. |
| 2: Diagrams from scratch | 7 | 1 | Phase 1. |
| 3: Full model editing | 14 | 1 | Phase 1; Transitions need Phase 2 relationships. |
| 4a: Diagram editing and images | 10 | 6 | Phase 2. |
| 4b: Label presets and repairs | 9 | 0 | Phase 4a. |
| 5: Checks | 9 | 4 | Phase 2 (relationships, shapes), Phase 3 (specifications); `verify_diagram_visual` needs Phase 4a images. |
| 6: Tables, requirements exchange and reports | 14 | 7 | Phase 3 (requirement text and IDs), Phase 2 (relationships fill matrices). |
| 7: Relation Maps | 12 | 0 | Phases 2 and 4a. Last because the reference reports that a native refresh can block Cameo's EDT on large maps. |

## Phase 1: Basics

Check health and compatibility, find the root, create, read, query and delete an element.

- **Done when:** The contract's existing Phase 1 exit criteria (5.1).
- **State:** Contract written. Outstanding: P-ELM-014 (on hold, no Cameo access), the rest of CL-ELM-003 B3, the layer-J fake executor, the live end-to-end run and the blind build round.

| Group | Tools |
| --- | --- |
| Handshake | `status`, `get_capabilities`, `get_project` |
| Elements | `create_element`, `get_element`, `query_elements`, `delete_element` |

## Phase 2: Diagrams from scratch

Build a BDD with blocks and relationships on it and read it back.

- **Done when:** The contract's Phase 2 acceptance scenario (5.1).
- **State:** Not started: CL-REL-001, CL-DGM-001 to -004.

| Group | Tools |
| --- | --- |
| Relationships | `create_relationship`, `get_relationships` |
| Diagrams | `create_diagram`, `list_diagrams`, `add_to_diagram`, `add_diagram_paths`, `list_diagram_shapes` |

Folded in:

- `list_diagram_types`: into `get_capabilities`, as `element_types` already is (the reference returns a fixed list).

## Phase 3: Full model editing

Change what exists: names, documentation, properties, stereotypes, tagged values, state behaviour. Save the project.

- **Done when:** Create a Requirement, set its ID and text, read them back; give a Transition a trigger and a State an entry behaviour, read them back; save.
- **State:** Not in the contract yet.

| Group | Tools |
| --- | --- |
| Elements | `modify_element`, `get_specification`, `set_specification`, `set_usecase_subject`, `get_containment_tree` |
| Stereotypes and profiles | `apply_stereotype`, `set_tagged_values`, `apply_profile`, `set_stereotype_metaclasses` |
| State machines | `get_transition_triggers`, `set_transition_trigger`, `get_state_behaviors`, `set_state_behaviors` |
| Project | `save_project` |

Folded in:

- `list_containment_children`: into `query_elements` with `parent_id`, which already pages.

## Phase 4a: Diagram editing and images

Tidy a diagram and look at it.

- **Done when:** Take the Phase 2 BDD, move, resize and lay it out, hide a compartment, export a PNG and read the new bounds back.
- **State:** Contract written (5.6) as eight tools; probes wait for Cameo.

| Group | Tools |
| --- | --- |
| Output | `get_diagram_image` |
| Layout | `move_shapes`, `delete_shapes`, `reparent_shapes`, `route_paths`, `auto_layout` |
| Appearance | `get_shape_properties`, `set_shape_properties`, `set_shape_compartments` |
| What the user is looking at | `get_ui_state` |

Folded in:

- `get_active_diagram`: into `get_ui_state`.
- `get_ui_selection`: into `get_ui_state`.
- `dump_presentation_properties`: into `get_shape_properties`.
- `dump_diagram_properties`: into `get_shape_properties`, extended to the diagram itself.
- `list_typed_diagrams`: into `list_diagrams`.
- `inspect_typed_diagram`: into `list_diagram_shapes`.

## Phase 4b: Label presets and repairs

Convenience operations over 4a. Build each one only when real diagrams show the need.

- **Done when:** Per tool: a diagram with the defect, a dry run that reports it, and a repair that removes it.
- **State:** Not in the contract yet.

| Group | Tools |
| --- | --- |
| Presets | `set_transition_label_presentation`, `set_item_flow_label_presentation`, `set_allocation_compartment_presentation`, `normalize_compartment_presets` |
| Repairs | `repair_hidden_labels`, `repair_label_positions`, `repair_conveyed_item_labels`, `prune_diagram_presentations`, `prune_path_decorations` |

## Phase 5: Checks

Verify a model with the bridge's own rules and with Cameo's native validation.

- **Done when:** A model with one seeded defect per rule: each check reports its defect and nothing else.
- **State:** Contract written (5.7) as eight tools; the rule checks are fully tested, four probes wait for Cameo.

| Group | Tools |
| --- | --- |
| Rules over readback | `verify_requirement_quality`, `verify_activity_flow_semantics`, `verify_port_boundary_consistency`, `verify_cross_diagram_traceability`, `get_traceability_graph`, `verify_diagram_visual` |
| Native validation | `list_validation_suites`, `run_native_validation`, `get_validation_result` |

Folded in:

- `run_validation`: into `run_native_validation` (both post to `/validation/run`).
- `get_validation_capabilities`: into `get_capabilities`.
- `detect_cross_diagram_inconsistencies`: into the individual checks, which it runs together.
- `build_cross_diagram_remediation_plan`: into the individual checks: each finding should name its fix.

## Phase 6: Tables, requirements exchange and reports

Get data in and out in bulk.

- **Done when:** Round trip: import requirements from CSV, trace them in a matrix, list them in a table, export them unchanged, generate one report.
- **State:** Not in the contract yet.

| Group | Tools |
| --- | --- |
| Matrices | `list_matrices`, `get_matrix`, `create_matrix`, `verify_matrix_consistency` |
| Generic tables | `list_generic_tables`, `get_generic_table`, `list_generic_table_columns`, `create_generic_table` |
| Requirements CSV/JSON | `export_requirements`, `preview_requirements_import`, `apply_requirements_import` |
| Report Wizard | `list_report_templates`, `generate_report`, `get_report_job` |

Folded in:

- `list_matrix_kinds`: into `get_capabilities`.
- `get_report_capabilities`: into `get_capabilities`.
- `get_requirements_capabilities`: into `get_capabilities`.
- `get_import_export_capabilities`: into `get_capabilities`.
- `generate_report_preview`: into `generate_report` without `allow_write` (G-007).
- `export_requirements_preview`: into `export_requirements`.
- `import_requirements_preview`: into `preview_requirements_import`.

## Phase 7: Relation Maps

Create, configure, render and check native Relation Maps.

- **Done when:** Build a map over the Phase 6 requirements, render it, and check its node and edge counts.
- **State:** Not in the contract yet.

| Group | Tools |
| --- | --- |
| Core | `list_relation_maps`, `get_relation_map`, `create_relation_map`, `configure_relation_map`, `render_relation_map`, `verify_relation_map` |
| Criteria | `list_relation_map_criteria_templates`, `set_relation_map_criteria` |
| Presentation | `refresh_relation_map`, `expand_relation_map`, `collapse_relation_map`, `list_relation_map_presentations` |

## On hold: needs an optional Cameo product

Schedule one only when you have the product and a use for it.

| Product | Tools | Why |
| --- | --- | --- |
| Simulation Toolkit | `get_simulation_capabilities`, `list_simulation_configurations`, `run_simulation_preview`, `run_simulation`, `get_simulation_result`, `terminate_simulation` | Run is refused in the reference until the toolkit is proven; its own status page says `missing-plugin`. |
| Teamwork Cloud | `get_teamwork_capabilities`, `get_teamwork_project`, `preview_teamwork_commit`, `preview_teamwork_update`, `list_teamwork_descriptors`, `list_teamwork_branches`, `get_teamwork_history`, `get_teamwork_locks` | Needs a server project. Commit is disabled in the reference; the previews only record the request. |
| DataHub | `get_datahub_capabilities`, `list_datahub_sources`, `preview_datahub_sync` | Reported `missing-plugin`; sync is preview only. |
| Variants | `get_variant_capabilities`, `analyze_variants_preview`, `install_variant_pattern_preview`, `export_variant_configuration` | Previews only, no native writes. |
| Safety and cyber extensions | `get_extension_capabilities`, `scan_extensions`, `list_extension_profiles`, `install_extension_pattern_preview` | Read-only scans; install is preview only. |

## Not planned

| Group | Tools | Why |
| --- | --- | --- |
| Arbitrary code | `execute_macro`, `list_probe_templates`, `execute_probe` | The contract already excludes macros (5.1). Our probe shim does this job for authors. |
| Forced session close | `reset_session` | Conflicts with D-028: the bridge never touches a session it did not open. |
| Methodology (OOSEM) and packaging | `list_methodology_packs`, `get_methodology_pack`, `get_methodology_guidance`, `execute_methodology_recipe`, `validate_methodology_recipe`, `generate_review_packet`, `compare_expected_artifact_list`, `validate_methodology_package`, `export_required_diagrams`, `assemble_ppt_pdf` | Python logic layered on the bridge, not bridge functions. Better as a separate client or skill once Phase 5 exists. |
| Text proofing | `proof_model_text`, `apply_proofing_patch_plan` | The AI client can proofread with Phase 3 reads and writes. |
| Snapshots and raw dumps | `create_snapshot`, `list_snapshots`, `get_snapshot`, `delete_snapshot`, `diff_snapshots`, `dump_relation_map_raw_settings`, `compare_relation_maps` | The reference's tools for discovering how Cameo behaves. Our probes fill that role. |
| Generic criteria | `get_criteria_capabilities`, `list_criteria_templates`, `build_criteria_expression`, `parse_criteria_expression`, `apply_criteria_template`, `capture_criteria_template_from_diff` | Generic apply is gated in the reference; the part that works is the Relation Map one, in Phase 7. |
| Profile and typed-diagram previews | `get_profile_capabilities`, `export_profile_summary`, `preview_profile_operation`, `get_typed_diagram_capabilities`, `preview_typed_diagram_operation` | Previews that write nothing. Phase 3 does the real profile work; `query_elements` lists profiles and stereotypes. |
| Redundant or policy only | `probe_bridge`, `refuse_compliance_claim` | `status` covers the first; the second returns a fixed refusal. |

## Findings that shape the contract

- **The four state-machine tools have no route of their own.** In the reference they send Groovy through `execute_macro`. We exclude macros, so Phase 3 must define real plugin routes for them.
- **The rule checks need only reads.** Requirement quality uses `get_element` and `get_specification`; activity flow uses shapes, elements and relationships. Once those reads exist, the rules can be built and tested without Cameo.
- **CL-VER-001 comes after Phase 3**, because it reads requirement ID and text through `get_specification`.
- **One capability call.** The reference has a separate capability probe per feature family. Reporting them all in `get_capabilities` keeps one compatibility check (CL-HSK-002).

## In the contract

Contract 5.1 now lists these phases (D-031). Phase 2 has two reads beyond its original outline: `get_relationships` and `list_diagrams`.

As written in the contract, Phases 2 and 3 have fewer tools than the tables above, because some were folded:

- Phase 2: `list_diagram_shapes` became `get_diagram`, and `add_diagram_paths` adds one path at a time as `add_diagram_path`.
- Phase 3 (10 tools): `modify_element`, `set_usecase_subject` and `set_stereotype_metaclasses` are part of `set_specification`; `set_tagged_values` is part of `apply_stereotype`; `get_transition_triggers` and `set_transition_trigger` became `get_transition` and `set_transition`, which also cover guard and effect.
- Phase 4a (8 tools): `get_shape_properties`, `set_shape_properties` and `set_shape_compartments` became `get_display_settings` and `set_display_settings`; `delete_shapes` became `remove_from_diagram`; `auto_layout` became `layout_diagram`. `reparent_shapes` waits for the first diagram type whose shapes contain others (D-044).
- Phase 5 (8 tools): `verify_requirement_quality`, `verify_activity_flow_semantics`, `verify_port_boundary_consistency` and `verify_diagram_visual` became `check_requirements`, `check_activity`, `check_interfaces` and `check_diagram`; `verify_cross_diagram_traceability` became `check_traceability`, over Satisfy and Verify relationships instead of similar names (D-047); `get_validation_result` is part of `run_validation` (D-046). This phase also had to add trace relationships and activity flows, which the roadmap had missed.
