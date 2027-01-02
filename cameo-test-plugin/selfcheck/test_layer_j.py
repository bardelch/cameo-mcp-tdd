"""The test plugin passes layer J, and every deliberate mistake is caught by the test meant for it."""
import unittest

from .helpers import problems, run_layer_j

GLB = "test_glb_002.ProtectedStereotypeTests."
GLB5 = "test_glb_005.TokenTests."
GLB6 = "test_glb_006.ReadOnlyTests."
GLB3 = "test_glb_003.ExpectedProjectTests."
HSK, ELM1, ELM2, ELM3 = ("test_hsk_001.StatusTests.", "test_elm_001.CreateTests.", "test_elm_002.ReadTests.", "test_elm_003.DeleteTests.")
# fault in src/testplugin -> the layer-J test that must fail
FAULTS = {
    "waiting_writes_are_free": "test_glb_001.RequestLimitTests.test_t_glb_001_10_writes_that_wait_for_cameo_count",
    "status_on_edt": HSK + "test_t_hsk_001_03_status_answers_while_the_edt_is_blocked",
    "version_from_path": HSK + "test_t_hsk_001_07_version_comes_from_the_jar_name",
    "version_from_part_of_name": HSK + "test_t_hsk_001_07_version_comes_from_the_jar_name",
    "version_error_escapes": HSK + "test_t_hsk_001_07b_no_version_when_the_jar_cannot_be_found",
    "init_throws": HSK + "test_t_hsk_001_08_a_port_it_cannot_use_does_not_disturb_cameo",
    "bad_port_means_default": HSK + "test_t_hsk_001_08_a_port_it_cannot_use_does_not_disturb_cameo",
    "read_only_allows_previews": GLB6 + "test_t_glb_006_01_nothing_can_be_changed",
    "read_only_needs_true": GLB6 + "test_t_glb_006_02_only_the_word_false_allows_changes",
    "token_in_the_log": GLB5 + "test_t_glb_005_02_the_token_is_shown_in_cameos_window",
    "token_can_be_guessed": GLB5 + "test_t_glb_005_02_the_token_is_shown_in_cameos_window",
    "token_not_kept": GLB5 + "test_t_glb_005_03_the_token_stays_when_the_plugin_is_loaded_again",
    "bad_token_is_replaced": GLB5 + "test_t_glb_005_04_a_bad_token_serves_nothing",
    "close_keeps_serving": HSK + "test_t_hsk_001_09_closing_frees_the_port",
    "falls_back_to_plain_uml": ELM1 + "test_t_elm_001_03_a_refused_create_does_nothing",
    "trusts_the_profile_name": ELM1 + "test_t_elm_001_18_only_sysml_s_own_stereotype_counts",
    "failure_leaves_session_open": ELM1 + "test_t_elm_001_05_a_failure_midway_leaves_nothing",
    "failure_is_committed": ELM1 + "test_t_elm_001_05_a_failure_midway_leaves_nothing",
    "failed_close_is_kept": ELM1 + "test_t_elm_001_23_a_failed_close_leaves_nothing",
    "failed_close_always_undone": ELM3 + "test_t_elm_003_13_a_failed_close_leaves_everything",
    "region_in_a_second_session": ELM1 + "test_t_elm_001_06_one_session_per_request",
    "write_off_edt": ELM1 + "test_t_elm_001_06_one_session_per_request",
    "late_write_still_runs": ELM1 + "test_t_elm_001_13_a_write_that_cannot_start_never_runs",
    "waits_too_long": ELM1 + "test_t_elm_001_13_a_write_that_cannot_start_never_runs",
    "overrun_says_not_started": ELM1 + "test_t_elm_001_14_a_write_that_overruns_says_it_started",
    "cancels_their_session": ELM1 + "test_t_elm_001_15_somebody_elses_session_is_left_alone",
    "joins_their_session": ELM1 + "test_t_elm_001_15_somebody_elses_session_is_left_alone",
    "conflict_is_internal_error": ELM1 + "test_t_elm_001_15_somebody_elses_session_is_left_alone",
    "reads_on_edt": ELM2 + "test_t_elm_002_11_reads_do_not_wait_for_the_edt",
    "preview_deletes_and_cancels": ELM3 + "test_t_elm_003_09_a_preview_opens_no_session",
    "read_only_is_internal_error": ELM3 + "test_t_elm_003_10_an_element_of_a_used_profile_is_read_only",
    "preview_ignores_read_only": ELM3 + "test_t_elm_003_10_an_element_of_a_used_profile_is_read_only",
    "comment_text_lost": ELM1 + "test_t_elm_001_21_a_comment_keeps_the_text",
    "read_only_parent_ignored": ELM1 + "test_t_elm_001_22_a_read_only_parent",
    "lists_bookkeeping": ELM2 + "test_t_elm_002_12_cameo_s_bookkeeping_is_not_there",
    "hides_every_comment": ELM2 + "test_t_elm_002_12_cameo_s_bookkeeping_is_not_there",
    "empty_name_for_unnamed": ELM2 + "test_t_elm_002_13_what_has_no_name_says_null",
    "specializing_is_free": GLB + "test_t_glb_002_05_a_specializing_stereotype_is_protected",
    "writes_to_any_project": GLB3 + "test_t_glb_003_05_another_project_with_the_same_ids",
    "root_id_is_the_project_id": GLB3 + "test_t_glb_003_05_another_project_with_the_same_ids",
    "project_checked_too_early": GLB3 + "test_t_glb_003_06_a_switch_while_a_write_waits_for_its_turn",
    "preview_compared_too_early": ELM3 + "test_t_elm_003_16_changes_by_the_user_outdate_a_preview",
    "preview_ignores_the_owner": ELM3 + "test_t_elm_003_16_changes_by_the_user_outdate_a_preview",
    "preview_ignores_names": ELM3 + "test_t_elm_003_16_changes_by_the_user_outdate_a_preview",
    "preview_forgets_the_rest": ELM3 + "test_t_elm_003_12_a_preview_lists_what_goes_elsewhere",
    "preview_forgets_connectors": ELM3 + "test_t_elm_003_12_a_preview_lists_what_goes_elsewhere",
    "preview_forgets_partitions": ELM3 + "test_t_elm_003_12_a_preview_lists_what_goes_elsewhere",
    "preview_takes_shared_nodes": ELM3 + "test_t_elm_003_12_a_preview_lists_what_goes_elsewhere",
    "delete_trusts_the_preview": ELM3 + "test_t_elm_003_17_nothing_goes_that_the_preview_did_not_list",
    "preview_forgets_events": ELM3 + "test_t_elm_003_12_a_preview_lists_what_goes_elsewhere",
    "preview_keeps_any_block_end": ELM3 + "test_t_elm_003_12_a_preview_lists_what_goes_elsewhere",
    "preview_takes_block_parts": ELM3 + "test_t_elm_003_12_a_preview_lists_what_goes_elsewhere",
    "delete_in_many_sessions": ELM3 + "test_t_elm_003_11_a_delete_is_one_session_or_nothing",
}

REL = "test_rel_001.RelationshipTests."
DGM = "test_dgm_001.DiagramTests."
# The same for api_version 2.
FAULTS_2 = {
    "rel_in_two_sessions": REL + "test_t_rel_001_12_one_session_and_one_undo_step",
    "failure_is_committed": REL + "test_t_rel_001_13_a_failure_at_any_step_leaves_nothing",
    "failed_close_is_kept": REL + "test_t_rel_001_17_a_failed_close_leaves_nothing",
    "rel_part_not_composite": REL + "test_t_rel_001_14_what_a_composition_is_in_the_model",
    "rel_parent_is_the_owner": REL + "test_t_rel_001_14_what_a_composition_is_in_the_model",
    "rel_checks_in_a_session": REL + "test_t_rel_001_15_refused_before_any_session",
    "rel_ignores_read_only": REL + "test_t_rel_001_16_only_what_changes_must_be_editable",
    "rel_needs_an_editable_target": REL + "test_t_rel_001_16_only_what_changes_must_be_editable",
    "rel_second_end_is_the_part": REL + "test_t_rel_002_06_relationships_that_somebody_drew",
    "rel_reports_every_association": REL + "test_t_rel_002_06_relationships_that_somebody_drew",
    "dgm_opens_it": DGM + "test_t_dgm_001_08_one_session_and_the_screen_stays",
    "dgm_leaves_it_shifted": DGM + "test_t_dgm_002_07_a_shape_lands_where_asked",
    "dgm_trusts_cameo": DGM + "test_t_dgm_002_08_what_cameo_did_not_draw_is_a_failure",
    "dgm_keeps_the_first_half": DGM + "test_t_dgm_002_09_a_failure_at_any_step_leaves_nothing",
    "dgm_ignores_read_only": DGM + "test_t_dgm_002_10_a_read_only_diagram",
    "dgm_client_is_the_source": DGM + "test_t_dgm_003_06_a_path_starts_where_cameo_wants_it",
    "dgm_shows_the_frame": DGM + "test_t_dgm_004_05_a_drawing_that_somebody_made",
    "dgm_never_loads": DGM + "test_t_dgm_004_06_other_kinds_and_unloaded_diagrams",
    "dgm_loads_off_the_edt": DGM + "test_t_dgm_004_08_a_diagram_that_is_not_loaded_waits_for_the_edt",
    "dgm_waits_as_for_a_write": DGM + "test_t_dgm_004_08_a_diagram_that_is_not_loaded_waits_for_the_edt",
    "reads_on_edt": DGM + "test_t_dgm_004_07_reads_do_not_wait_for_the_edt",
    "dgm_draws_lines": DGM + "test_the_black_box_tests_of_diagrams",
    "dgm_cancels_a_delete": DGM + "test_t_dgm_002_11_a_failed_delete_keeps_the_drawing",
    "rel_uses_move": REL + "test_the_black_box_tests_of_relationships",
}
SPC, STR = "test_spc_001.SpecificationTests.", "test_spc_001.StereotypeTests."
STM, SWI, PRJ = "test_stm_001.TransitionTests.", "test_stm_001.SwitchTests.", "test_stm_001.SaveTests."
FAULTS_3 = {
    "spc_in_two_sessions": SPC + "test_t_spc_002_09_one_session_and_one_undo_step",
    "failed_close_is_kept": SPC + "test_t_spc_002_10_a_failure_at_any_step_leaves_nothing",
    "p3_ignores_read_only": SPC + "test_t_spc_002_11_refused_before_any_session",
    "spc_documentation_is_any_comment": SPC + "test_t_spc_001_04_what_somebody_wrote_by_hand",
    "str_id_in_the_first_session": STR + "test_t_str_001_11_a_new_requirements_id_takes_two_sessions",
    "str_keeps_the_first_half": STR + "test_t_str_001_11_a_new_requirements_id_takes_two_sessions",
    "str_any_element": STR + "test_t_str_001_12_a_stereotype_of_the_users_own",
    "str_takes_the_first": STR + "test_t_str_001_13_which_stereotype_is_meant",
    "str_opens_a_session_anyway": STR + "test_t_str_001_14_nothing_to_do",
    "elm_stereotypes_as_applied": STR + "test_t_str_001_14_nothing_to_do",
    "str_applies_a_profile_again": STR + "test_t_str_002_03_a_profile_is_applied_once",
    "stm_unnamed_triggers": STM + "test_t_stm_001_07_where_everything_is",
    "stm_always_relative": STM + "test_t_stm_001_07_where_everything_is",
    "stm_keeps_the_old_guard": STM + "test_t_stm_001_08_a_failure_at_any_step_keeps_the_old_ones",
    "spc_replaces_every_language": STM + "test_t_stm_001_12_a_text_in_several_languages_is_not_replaced",
    "stm_replaces_every_language_of_a_trigger": STM + "test_t_stm_001_12_a_text_in_several_languages_is_not_replaced",
    "stm_deletes_a_shared_event": STM + "test_t_stm_001_09_a_shared_event_stays",
    "stm_hides_text_when_off": STM + "test_t_stm_001_10_what_somebody_wrote_by_hand",
    "stm_from_any_pseudostate": STM + "test_t_stm_001_11_refused_before_any_session",
    "switch_in_any_case": SWI + "test_t_glb_004_04_only_true_switches_on",
    "prj_saves_in_a_session": PRJ + "test_t_prj_002_04_a_save_is_no_session",
    "prj_may_show_a_dialog": PRJ + "test_t_prj_002_04_a_save_is_no_session",
    "prj_ignores_a_failed_save": PRJ + "test_t_prj_002_05_a_save_that_fails",
    "prj_ignores_a_session": PRJ + "test_t_prj_002_05_a_save_that_fails",
    "prj_trusts_the_file_name": PRJ + "test_t_prj_002_06_a_project_that_cannot_be_saved",
    "prj_saves_remote": PRJ + "test_t_prj_002_06_a_project_that_cannot_be_saved",
}

DRW, LIN, LAY = "test_dgm_005.EditingTests.", "test_dgm_005.LineTests.", "test_dgm_005.LayoutTests."
PIC, DSP, GUI = "test_dgm_005.PictureTests.", "test_dgm_005.SettingTests.", "test_dgm_005.ScreenTests."
FAULTS_4 = {
    "drw_two_sessions": DRW + "test_t_dgm_006_08_one_session_and_one_undo_step",
    "drw_cancels": DRW + "test_t_dgm_006_09_a_failure_at_any_step_leaves_nothing",
    "drw_trusts_the_model": DRW + "test_t_dgm_006_10_the_model_is_untouched_or_nothing_happens",
    "drw_counts_bookkeeping": DRW + "test_t_dgm_006_10_the_model_is_untouched_or_nothing_happens",
    "drw_only_bdd": DRW + "test_t_dgm_006_11_every_type_of_diagram",
    "dgm_ignores_read_only": DRW + "test_t_dgm_006_12_refused_before_any_session",
    "drw_finds_nested": DRW + "test_t_dgm_006_13_only_what_the_diagram_lists",
    "rte_never_reverses": LIN + "test_t_dgm_007_04_points_run_from_source_to_target",
    "rte_bends_only": LIN + "test_t_dgm_007_04_points_run_from_source_to_target",
    "rte_keeps_the_style": LIN + "test_t_dgm_007_04_points_run_from_source_to_target",
    "rte_trusts_cameo": LIN + "test_t_dgm_007_05_the_line_is_what_counts",
    "rte_compares_points": LIN + "test_t_dgm_007_05_the_line_is_what_counts",
    "rte_always_oblique": LIN + "test_t_dgm_007_06_a_style_that_keeps_bends_stays",
    "rem_removes_twice": LIN + "test_t_dgm_008_05_a_shape_and_its_path_in_one_request",
    "lay_previews_in_a_turn": LAY + "test_t_dgm_009_04_a_preview_is_a_read",
    "lay_counts_the_tree": LAY + "test_t_dgm_009_04_a_preview_is_a_read",
    "lay_without_a_limit": LAY + "test_t_dgm_009_05_too_much_to_lay_out",
    "lay_ignores_false": LAY + "test_t_dgm_009_06_cameo_says_it_did_not",
    "lay_only_the_selected": LAY + "test_t_dgm_009_07_the_whole_diagram_whatever_is_selected",
    "lay_forgets_the_selection": LAY + "test_t_dgm_009_07_the_whole_diagram_whatever_is_selected",
    "img_in_a_session": PIC + "test_t_dgm_005_06_a_picture_is_no_session",
    "img_draws_first": PIC + "test_t_dgm_005_07_a_picture_that_is_too_large_or_missing",
    "img_any_bytes": PIC + "test_t_dgm_005_07_a_picture_that_is_too_large_or_missing",
    "dsp_other_has_a_value": DSP + "test_t_dsp_001_02_what_cameo_has",
    "dsp_any_number": DSP + "test_t_dsp_002_05_cameo_would_store_anything",
    "dsp_any_choice": DSP + "test_t_dsp_002_05_cameo_would_store_anything",
    "dsp_without_a_clone": DSP + "test_t_dsp_002_05_cameo_would_store_anything",
    "gui_hides_nested": GUI + "test_t_gui_001_03_what_the_user_selected",
    "gui_trusts_the_tree": GUI + "test_t_gui_001_03_what_the_user_selected",
    "gui_off_the_edt": GUI + "test_t_gui_001_03_what_the_user_selected",
    "gui_waits_as_for_a_write": GUI + "test_t_gui_001_04_it_gives_up_before_the_client_does",
}

TRC, VAL = "test_val_001.TraceTests.", "test_val_001.ValidationTests."
FAULTS_5 = {
    "trc_owner_is_the_root": TRC + "test_t_rel_003_06_what_a_trace_is_in_the_model",
    "trc_two_sessions": TRC + "test_t_rel_003_06_what_a_trace_is_in_the_model",
    "trc_backwards": TRC + "test_t_rel_003_06_what_a_trace_is_in_the_model",
    "failure_leaves_session_open": TRC + "test_t_rel_003_07_a_failure_leaves_nothing",
    "trc_finds_only_near_circles": TRC + "test_t_rel_003_08_refused_before_any_session",
    "trc_ignores_read_only": TRC + "test_t_rel_003_08_refused_before_any_session",
    "trc_any_abstraction": TRC + "test_t_rel_003_09_traces_that_somebody_drew",
    "trc_takes_the_first_client": TRC + "test_t_rel_003_09_traces_that_somebody_drew",
    "flw_owned_beside_the_source": TRC + "test_t_rel_004_04_what_a_flow_is_in_the_model",
    "flw_backwards": TRC + "test_t_rel_004_04_what_a_flow_is_in_the_model",
    "val_only_plain_suites": VAL + "test_t_val_001_02_every_suite_is_listed",
    "val_only_direct_kinds": VAL + "test_t_val_001_02_every_suite_is_listed",
    "val_lists_in_a_turn": VAL + "test_t_val_001_02_every_suite_is_listed",
    "val_in_a_session": VAL + "test_t_val_002_06_a_run_is_a_read",
    "val_offers_the_settings": VAL + "test_t_val_002_06_a_run_is_a_read",
    "val_keeps_ignored": VAL + "test_t_val_002_07_ignored_ones_and_ones_about_nothing",
    "val_drops_findings_about_nothing": VAL + "test_t_val_002_07_ignored_ones_and_ones_about_nothing",
    "val_runs_any_suite": VAL + "test_t_val_002_08_scripts_of_others_run_only_with_the_switch",
    "val_trusts_used_projects": VAL + "test_t_val_002_08_scripts_of_others_run_only_with_the_switch",
    "val_trusts_known_stereotypes": VAL + "test_t_val_002_08_scripts_of_others_run_only_with_the_switch",
    "val_checks_after_running": VAL + "test_t_val_002_08_scripts_of_others_run_only_with_the_switch",
    "val_waits_longer": VAL + "test_t_val_002_09_a_run_that_overruns",
}


SRC, REL, PRP, CAT = ("test_release_02." + c + "Tests.test_t_" for c in ("Search", "Relationship", "Property", "Catalogue"))
FAULTS_6 = {
    "src_shows_used_projects": SRC + "elm_004_08_used_projects_stay_out",
    "src_hides_a_used_root": SRC + "elm_004_08_used_projects_stay_out",
    "src_never_stops": SRC + "elm_004_09_a_page_ends_after_20000_elements",
    "src_opens_a_session": SRC + "elm_004_08_used_projects_stay_out",
    "src_goes_on_outside": SRC + "elm_004_10_changes_between_two_pages",
    "src_starts_again": SRC + "elm_004_10_changes_between_two_pages",
    "asc_moves_the_far_end": REL + "rel_005_07_what_they_are_in_the_model",
    "asc_keeps_the_far_end": REL + "rel_005_07_what_they_are_in_the_model",
    "asc_leaves_the_near_end": REL + "rel_005_07_what_they_are_in_the_model",
    "asc_two_sessions": REL + "rel_005_07_what_they_are_in_the_model",
    "asc_goes_by_the_order": REL + "rel_005_08_associations_that_somebody_drew",
    "asc_only_owned_ends_are_navigable": REL + "rel_005_08_associations_that_somebody_drew",
    "asc_lists_extensions": REL + "rel_005_08_associations_that_somebody_drew",
    "dep_takes_the_first_client": REL + "rel_005_08_associations_that_somebody_drew",
    "asc_ignores_read_only": REL + "rel_005_09_what_must_be_editable",
    "asc_forgets_the_package": REL + "rel_005_09_what_must_be_editable",
    "asc_needs_an_editable_target": REL + "rel_005_09_what_must_be_editable",
    "inc_owned_by_the_package": REL + "rel_006_03_use_cases_in_the_model",
    "inc_finds_only_near_circles": REL + "rel_006_03_use_cases_in_the_model",
    "grd_in_its_own_session": REL + "rel_007_02_a_guard_in_the_model",
    "cnd_each_in_its_own_session": PRP + "spc_003_06_one_session_and_one_undo_step",
    "failure_leaves_session_open": PRP + "spc_003_06_one_session_and_one_undo_step",
    "cnd_takes_the_last": PRP + "spc_003_07_conditions_that_somebody_wrote",
    "cnd_ignores_protection": PRP + "spc_003_07_conditions_that_somebody_wrote",
    "cnd_ignores_read_only": PRP + "spc_003_07_conditions_that_somebody_wrote",
    "dtl_shows_derived": PRP + "spc_004_03_what_the_details_leave_out",
    "dtl_shows_ownership": PRP + "spc_004_03_what_the_details_leave_out",
    "dtl_shows_ways_back": PRP + "spc_004_03_what_the_details_leave_out",
    "dtl_shows_bookkeeping": PRP + "spc_004_03_what_the_details_leave_out",
    "dtl_never_cuts": PRP + "spc_004_03_what_the_details_leave_out",
    "dtl_cuts_in_silence": PRP + "spc_004_03_what_the_details_leave_out",
    "dtl_fails_as_a_whole": PRP + "spc_004_03_what_the_details_leave_out",
    "cat_protected_by_name": CAT + "str_003_05_stereotypes_of_the_users_own",
    "cat_other_is_text": CAT + "str_003_05_stereotypes_of_the_users_own",
    "cat_forgets_several": CAT + "str_003_05_stereotypes_of_the_users_own",
    "cat_lists_computed_tags": CAT + "str_003_05_stereotypes_of_the_users_own",
    "chk_opens_a_session": CAT + "str_004_03_a_check_opens_no_session",
    "chk_reports_their_session": CAT + "str_004_03_a_check_opens_no_session",
    "chk_always_says_yes": CAT + "str_004_03_a_check_opens_no_session",
}

DGT, NST, RPT, CON, FLW = ("test_release_03." + c + "Tests.test_t_" for c in ("DiagramType", "NestedShape", "Reparent", "Connector", "Flow"))
FAULTS_7 = {
    "nst_trusts_the_model": DGT + "dgm_010_06_only_the_diagram_is_added",
    "dgm_opens_it": DGT + "dgm_010_06_only_the_diagram_is_added",
    "dgm_lets_cameo_choose": DGT + "dgm_010_07_refused_before_any_session",
    "dgm_ignores_protection": DGT + "dgm_010_07_refused_before_any_session",
    "dgm_only_what_it_creates": DGT + "dgm_010_08_what_only_a_person_can_make",
    "dgm_checks_the_owner_first": DGT + "dgm_010_09_sysml_is_not_loaded",
    "nst_lists_headers": NST + "dgm_011_10_a_shape_and_not_a_row",
    "nst_hides_what_does_not_fit": NST + "dgm_011_10_a_shape_and_not_a_row",
    "nst_goes_by_the_port": NST + "dgm_011_10_a_shape_and_not_a_row",
    "nst_moves_ports_back": NST + "dgm_011_11_each_lands_where_asked",
    "dgm_trusts_cameo": NST + "dgm_011_12_a_failure_at_any_step_leaves_nothing",
    "failure_leaves_session_open": NST + "dgm_011_12_a_failure_at_any_step_leaves_nothing",
    "nst_moves_in_the_given_order": NST + "dgm_011_13_moving_a_shape_with_what_is_in_it",
    "nst_shrinks_once": NST + "dgm_011_13_moving_a_shape_with_what_is_in_it",
    "drw_cancels": NST + "dgm_011_13_moving_a_shape_with_what_is_in_it",
    "rem_forgets_nested": NST + "dgm_011_14_what_goes_comes_back",
    "dgm_cancels_a_delete": NST + "dgm_011_14_what_goes_comes_back",
    "lay_counts_only_the_outer": NST + "dgm_011_15_laying_out_keeps_what_is_in_what",
    "rep_moves_the_element": RPT + "dgm_012_06_the_element_keeps_its_owner",
    "rep_onto_the_diagram": RPT + "dgm_012_06_the_element_keeps_its_owner",
    "rep_forgets_the_ports": RPT + "dgm_012_08_a_port_on_any_border",
    "rep_trusts_cameo": RPT + "dgm_012_07_with_what_is_in_it_or_not_at_all",
    "con_owned_by_the_package": CON + "rel_008_06_in_the_model",
    "con_backwards": CON + "rel_008_06_in_the_model",
    "con_two_sessions": CON + "rel_008_06_in_the_model",
    "con_needs_editable_ends": CON + "rel_008_07_whose_owner_can_be_changed",
    "con_ignores_read_only": CON + "rel_008_07_whose_owner_can_be_changed",
    "con_takes_the_first_ends": CON + "rel_008_08_what_a_person_drew",
    "con_names_any_part": CON + "rel_008_08_what_a_person_drew",
    "preview_forgets_the_part_of_an_end": CON + "rel_008_09_a_preview_knows_the_connector_of_a_part",
    "inf_owned_beside_the_source": FLW + "rel_009_06_in_the_model",
    "inf_two_sessions": FLW + "rel_009_06_in_the_model",
    "inf_forgets_the_connector": FLW + "rel_009_06_in_the_model",
    "inf_takes_the_first_source": FLW + "rel_009_07_what_a_person_drew",
    "inf_names_the_last_connector": FLW + "rel_009_07_what_a_person_drew",
    "preview_takes_the_flow": FLW + "rel_009_08_a_preview_does_not_list_what_stays",
}

ACT, INS, SWM, WHO = ("test_release_04." + c + "Tests.test_t_" for c in ("BehaviorDiagram", "Inside", "Swimlane", "Property"))
FAULTS_8 = {
    "nst_trusts_the_model": ACT + "dgm_013_05_only_the_diagram_is_added",
    "dgm_opens_it": ACT + "dgm_013_05_only_the_diagram_is_added",
    "dgm_lets_cameo_choose": ACT + "dgm_013_05_only_the_diagram_is_added",
    "dgm_checks_the_owner_first": ACT + "dgm_013_06_sysml_is_not_loaded",
    "failure_leaves_session_open": INS + "dgm_014_06_each_lands_where_asked",
    "act_looks_only_at_owners": INS + "dgm_014_07_a_changed_lane_or_subject_is_noticed",
    "drw_trusts_the_model": INS + "dgm_014_07_a_changed_lane_or_subject_is_noticed",
    "act_forgets_the_cells": INS + "dgm_014_08_what_a_person_drew",
    "act_lane_is_its_header": INS + "dgm_014_08_what_a_person_drew",
    "nst_lists_top_lines": INS + "dgm_014_08_what_a_person_drew",
    "act_moves_into_the_state": INS + "dgm_014_09_a_state_goes_into_its_state",
    "act_insists_on_places": INS + "dgm_014_10_pins_and_lifelines_are_placed_by_cameo",
    "act_sizes_in_a_second_session": SWM + "dgm_015_07_lanes_are_drawn_at_once",
    "act_trusts_cameo_with_lanes": SWM + "dgm_015_07_lanes_are_drawn_at_once",
    "act_lets_cameo_change_lanes": SWM + "dgm_015_08_from_lane_to_lane_and_out",
    "act_moves_into_the_header": SWM + "dgm_015_08_from_lane_to_lane_and_out",
    "act_removes_one_lane": SWM + "dgm_015_09_all_lanes_or_none",
    "spc_in_two_sessions": WHO + "spc_005_04_in_the_model",
}

LBL, BAT, TXT = ("test_release_05." + c for c in ("LabelTests.test_t_lbl_", "BatchTests.test_t_dsp_", "TextTests.test_t_txt_"))
FAULTS_9 = {
    "lbl_lists_empty_ones": LBL + "001_05_what_a_label_is",
    "lbl_lists_every_part": LBL + "001_05_what_a_label_is",
    "lbl_forgets_stereotypes": LBL + "001_05_what_a_label_is",
    "rst_resets_every_line": LBL + "002_02_one_session_for_all_lines",
    "rst_a_session_for_each": LBL + "002_02_one_session_for_all_lines",
    "rst_failed_close_is_kept": LBL + "002_02_one_session_for_all_lines",
    "rst_trusts_cameo": LBL + "002_03_only_labels_or_nothing_happens",
    "drw_trusts_the_model": LBL + "002_03_only_labels_or_nothing_happens",
    "bat_a_session_for_each": BAT + "003_05_one_session_for_all",
    "bat_always_a_session": BAT + "003_05_one_session_for_all",
    "bat_compares_too_early": BAT + "003_06_what_changed_while_it_waited",
    "bat_compares_first": BAT + "003_06_what_changed_while_it_waited",
    "txt_a_session_for_each": TXT + "001_05_one_session_for_all",
    "txt_always_a_session": TXT + "001_05_one_session_for_all",
    "txt_previews_in_a_session": TXT + "001_05_one_session_for_all",
    "txt_failed_close_is_kept": TXT + "001_05_one_session_for_all",
    "txt_only_sysml_requirements": TXT + "001_06_whose_texts",
    "txt_ignores_protection": TXT + "001_06_whose_texts",
    "txt_previews_what_is_read_only": TXT + "001_06_whose_texts",
    "txt_nothing_equals_nothing": TXT + "001_06_whose_texts",
    "txt_compares_too_early": TXT + "001_07_what_the_user_changed_while_it_waited",
}

IMP = "test_release_06.ImportTests.test_t_req_003_"
FAULTS_10 = {
    "imp_a_session_for_each": IMP + "05_one_or_two_sessions",
    "imp_always_a_session": IMP + "05_one_or_two_sessions",
    "imp_previews_in_a_session": IMP + "05_one_or_two_sessions",
    "imp_ids_in_the_first_session": IMP + "05_one_or_two_sessions",
    "imp_always_two_sessions": IMP + "05_one_or_two_sessions",
    "imp_keeps_the_first_half": IMP + "05_one_or_two_sessions",
    "imp_failed_close_is_kept": IMP + "05_one_or_two_sessions",
    "imp_ids_twice": IMP + "08_an_id_that_cameo_gave_by_itself",
    "imp_only_sysml_requirements": IMP + "06_whose_requirements",
    "imp_ignores_protection": IMP + "06_whose_requirements",
    "imp_ignores_protected_parents": IMP + "06_whose_requirements",
    "imp_previews_what_is_read_only": IMP + "06_whose_requirements",
    "imp_compares_too_early": IMP + "07_what_the_user_changed_while_it_waited",
}

TAB = "test_tables.TableTests.test_t_tab_00"
FAULTS_12 = {
    **{f: TAB + "1_05_one_session_or_nothing" for f in ("tab_a_session_for_each", "tab_trusts_cameo", "tab_ignores_the_rest", "tab_keeps_what_went_wrong")},
    **{f: TAB + "1_06_where_one_may_lie" for f in ("tab_ignores_protection", "tab_ignores_read_only")},
    **{f: TAB + "2_03_what_a_person_set_up" for f in ("tab_only_cameos_stereotype", "tab_builds_it_to_look", "tab_shows_what_is_hidden")},
    **{f: TAB + "3_03_what_is_not_read" for f in (
        "tab_misses_queries", "tab_misses_smart_packages", "tab_misses_filters", "tab_misses_custom_columns", "tab_misses_scripts", "tab_misses_hidden_scripts", "tab_trusts_used_projects",
        "tab_misses_rows_by_hand", "tab_misses_smart_packages_inside", "smart_by_name_only", "tab_reads_the_whole_project", "tab_gives_one_reason", "tab_reads_first")},
    **{f: TAB + "3_04_one_call_for_all_cells" for f in ("tab_mistrusts_cameo", "tab_any_script_will_do", "tab_reads_in_a_session", "tab_asks_for_each_row")},
    **{f: TAB + "3_05_every_kind_of_cell" for f in ("tab_everything_is_text", "tab_nothing_is_a_list", "tab_joins_texts", "tab_hides_the_unknown")},
    **{f: TAB + "3_07_switched_on" for f in ("tab_ignores_the_switch", "tab_switch_lifts_the_limit")},
    "tab_loses_the_name": TAB + "1_05_one_session_or_nothing",
    "tab_takes_any_switch": TAB + "3_03_what_is_not_read",
    **{f: TAB + "3_06_how_large_it_may_be" for f in ("tab_counts_twice", "tab_counts_only_the_top")},
    **{f: GLB + "test_t_glb_002_07_how_a_table_is_set_up" for f in ("set_up_is_a_tag", "own_set_up_is_a_tag", "tables_are_read_only")},
}

MTX = "test_matrices.MatrixTests.test_t_mtx_00"
MATRIX_FAULTS = {
    **{f: MTX + "1_05_one_session_or_nothing" for f in ("mtx_a_session_for_each", "mtx_trusts_cameo", "mtx_empty_is_fine", "mtx_ignores_the_rest", "mtx_keeps_what_went_wrong")},
    **{f: MTX + "1_06_where_one_may_lie" for f in ("mtx_ignores_protection", "mtx_ignores_read_only")},
    **{f: MTX + "3_03_what_is_not_read" for f in (
        "mtx_looks_at_rows_only", "mtx_misses_queries", "mtx_misses_smart_packages", "mtx_misses_smart_packages_inside", "mtx_misses_filters", "mtx_runs_any_criterion", "mtx_misses_whole_model",
        "mtx_builds_it_anyway")},
    **{f: MTX + "3_04_built_once" for f in (
        "mtx_only_cameos_stereotype", "mtx_builds_it_to_look", "mtx_reads_in_a_session", "mtx_builds_it_twice", "mtx_first_cause", "mtx_groups_are_rows")},
    **{f: MTX + "3_05_which_criteria" for f in (
        "mtx_looks_for_bad_words", "mtx_takes_a_doctype", "mtx_looks_at_the_top_only", "mtx_trusts_a_missing_rule", "mtx_trusts_any_rule", "mtx_only_types",
        "mtx_what_is_no_xml_is_fine", "mtx_any_attribute", "mtx_any_text", "mtx_any_entry", "mtx_any_object", "mtx_looks_at_the_first_block")},
    **{f: MTX + "3_07_only_direct_unless_switched_on" for f in (
        "mtx_ignores_the_switch", "mtx_takes_any_switch", "mtx_needs_no_switch", "mtx_any_relation_is_direct", "mtx_looks_at_the_first_relation", "mtx_trusts_a_namesake")},
    **{f: MTX + "3_06_how_large_it_may_be" for f in ("mtx_counts_twice", "mtx_counts_each_side", "mtx_counts_only_the_top", "mtx_hides_odd_cells")},
    "mtx_keeps_the_implied": "test_p_suite.BlackBoxSuiteTests.test_sysml_project",
}


class LayerJTests(unittest.TestCase):
    def test_the_test_plugin_passes(self):
        result = run_layer_j()
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual({t.id().split(".")[1] for t, _ in result.skipped}, {"test_rel_001", "test_dgm_001", "test_dgm_005", "test_spc_001", "test_stm_001", "test_val_001", "test_release_02", "test_release_03", "test_release_04", "test_release_05", "test_release_06", "test_tables", "test_matrices", "test_glb_002", "test_p_suite"})
        self.assertGreater(len(result.passed), 0)

    def test_the_test_plugin_passes_the_tests_of_version_2(self):
        result = run_layer_j("test_rel_001", "test_dgm_001", "test_p_suite", api=2)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(len(result.skipped), 1, "only the test of the switches")
        self.assertEqual(len(result.passed), 8 + 14 + 3)

    def test_the_test_plugin_passes_the_tests_of_version_3(self):
        result = run_layer_j("test_spc_001", "test_stm_001", "test_p_suite", api=3)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 9 + 12 + 4)

    def test_the_test_plugin_passes_the_tests_of_version_4(self):
        result = run_layer_j("test_dgm_005", "test_p_suite", api=4)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 20 + 4)

    def test_the_test_plugin_passes_the_tests_of_version_5(self):
        result = run_layer_j("test_val_001", "test_p_suite", api=5)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 10 + 4)

    def test_the_test_plugin_passes_the_tests_of_version_6(self):
        result = run_layer_j("test_release_02", "test_p_suite", api=6)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 13 + 4)

    def test_the_test_plugin_passes_the_tests_of_version_7(self):
        result = run_layer_j("test_release_03", "test_p_suite", api=7)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 20 + 4)

    def test_the_test_plugin_passes_the_tests_of_version_8(self):
        result = run_layer_j("test_release_04", "test_p_suite", api=8)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 11 + 4)

    def test_the_test_plugin_passes_the_tests_of_version_9(self):
        result = run_layer_j("test_release_05", "test_p_suite", api=9)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 9 + 4)

    def test_the_test_plugin_passes_the_tests_of_version_10(self):
        result = run_layer_j("test_release_06", "test_p_suite", api=10)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 4 + 4)

    def test_the_test_plugin_passes_the_tests_of_version_12(self):
        result = run_layer_j("test_tables", "test_matrices", "test_glb_002", "test_p_suite", api=12)
        self.assertEqual(problems(result), "", "\n" + problems(result))
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.passed), 8 + 7 + 2 + 4)

    def mistakes_are_caught(self, api, faults):
        for fault, test in faults.items():
            with self.subTest(fault=fault, api=api):
                result = run_layer_j(test, faults=fault, api=api)
                self.assertTrue(result.failures, f"not caught by {test}; errors: {problems(result)}")
                self.assertEqual(result.errors, [], problems(result))

    def test_every_mistake_is_caught_at_version_1(self):
        self.mistakes_are_caught(1, FAULTS)

    def test_every_mistake_is_caught_at_version_2(self):
        self.mistakes_are_caught(2, FAULTS_2)

    def test_every_mistake_is_caught_at_version_3(self):
        self.mistakes_are_caught(3, FAULTS_3)

    def test_every_mistake_is_caught_at_version_4(self):
        self.mistakes_are_caught(4, FAULTS_4)

    def test_every_mistake_is_caught_at_version_5(self):
        self.mistakes_are_caught(5, FAULTS_5)

    def test_every_mistake_is_caught_at_version_6(self):
        self.mistakes_are_caught(6, FAULTS_6)

    def test_every_mistake_is_caught_at_version_7(self):
        self.mistakes_are_caught(7, FAULTS_7)

    def test_every_mistake_is_caught_at_version_8(self):
        self.mistakes_are_caught(8, FAULTS_8)

    def test_every_mistake_is_caught_at_version_9(self):
        self.mistakes_are_caught(9, FAULTS_9)

    def test_every_mistake_is_caught_at_version_10(self):
        self.mistakes_are_caught(10, FAULTS_10)

    def test_every_mistake_is_caught_at_version_12(self):
        self.mistakes_are_caught(12, FAULTS_12)

    def test_every_mistake_with_matrices_is_caught(self):
        self.mistakes_are_caught(12, MATRIX_FAULTS)

    def test_writes_that_do_not_take_turns_are_caught(self):
        """A plugin that writes on its request threads: the second create meets the first one's session."""
        result = run_layer_j(ELM1 + "test_t_elm_001_07_two_writes_take_turns", faults="write_off_edt")
        self.assertTrue(result.failures, problems(result))


if __name__ == "__main__":
    unittest.main()
