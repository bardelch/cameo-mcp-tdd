"""Fault injection: each deliberately broken fake must be caught by the intended test."""
import unittest

from conformance.base import non_loopback_ip

from fake_plugin.phase2 import PHASE2_FAULTS
from fake_plugin.phase3 import PHASE3_FAULTS
from fake_plugin.phase4 import PHASE4_FAULTS
from fake_plugin.phase5 import PHASE5_FAULTS
from fake_plugin.phase6 import PHASE6_FAULTS
from fake_plugin.phase7 import PHASE7_FAULTS
from fake_plugin.phase8 import PHASE8_FAULTS
from fake_plugin.phase9 import PHASE9_FAULTS
from fake_plugin.phase10 import PHASE10_FAULTS
from fake_plugin.phase12 import PHASE12_FAULTS
from fake_plugin.phase12_matrices import MATRIX_FAULTS

from .helpers import SWITCHES, run_suite


class ConformanceHasTeeth(unittest.TestCase):
    def assert_detected(self, fault, scenario, expected_test, api=1, **target):
        result = run_suite(scenario, faults=(fault,), api=api, only=expected_test, **target)
        failing = [t.id() for t, _ in result.failures + result.errors]
        self.assertTrue(any(expected_test in f for f in failing),
                        f"fault {fault!r} was not caught by {expected_test}; failing: {failing}")

    def test_accepting_unknown_types_is_caught(self):
        self.assert_detected("accept_any_type", "sysml-project", "t_elm_001_02b")

    def test_silent_fallback_to_plain_uml_is_caught(self):
        self.assert_detected("sysml_without_profile_ok", "uml-project", "t_elm_001_03")

    def test_accepting_any_content_type_is_caught(self):
        self.assert_detected("any_content_type", "no-project", "t_glb_001_05")

    def test_serving_another_host_name_is_caught(self):
        self.assert_detected("any_host", "no-project", "t_glb_001_06")
        self.assert_detected("host_by_prefix", "no-project", "t_glb_001_06")

    def test_a_request_without_the_token_is_caught(self):
        for fault in ("no_token_needed", "status_without_token", "token_by_prefix", "token_after_routing"):
            with self.subTest(fault=fault):
                self.assert_detected(fault, "no-project", "t_glb_005_01")

    def test_accepting_a_large_body_is_caught(self):
        self.assert_detected("any_size", "no-project", "t_glb_001_07")
        self.assert_detected("declared_size_only", "no-project", "t_glb_001_07")

    def test_unlimited_requests_are_caught(self):
        self.assert_detected("any_number_at_once", "no-project", "t_glb_001_09")
        self.assert_detected("busy_after_waiting", "no-project", "t_glb_001_09")

    def test_stalled_requests_are_caught(self):
        self.assert_detected("stalled_clients_stay", "no-project", "t_glb_001_09")
        self.assert_detected("stalled_headers_stay", "no-project", "t_glb_001_09")

    def test_accepting_what_xml_cannot_hold_is_caught(self):
        self.assert_detected("any_character", "no-project", "t_glb_001_08")
        self.assert_detected("flat_character_check", "no-project", "t_glb_001_08")

    def test_storing_html_and_hidden_characters_is_caught(self):
        for fault, test, api in (("names_may_be_html", "11", 1), ("exact_html_check", "11", 1), ("flat_html_check", "11", 1), ("html_anywhere_is_refused", "11", 1),
                                 ("texts_are_escaped", "11", 1), ("hidden_characters_pass", "11", 1), ("reversals_pass", "11", 1), ("joiners_are_refused", "11", 1),
                                 ("names_may_be_html", "12", 2), ("texts_may_be_html", "13", 3), ("tags_keep_attributes", "13", 3), ("formatting_is_refused", "13", 3),
                                 ("overwrites_formatting", "14", 3), ("texts_may_be_html", "15", 10), ("code_may_be_html", "16", 3)):
            with self.subTest(fault=fault, test=test):
                self.assert_detected(fault, "sysml-project", "t_glb_001_" + test, api=api)

    def test_writing_to_another_project_is_caught(self):
        self.assert_detected("project_id_optional", "no-project", "t_glb_003_01")
        self.assert_detected("any_project", "uml-project", "t_glb_003_02")
        self.assert_detected("any_project_for_previews", "uml-project", "t_glb_003_03")
        self.assert_detected("project_id_changes", "uml-project", "t_prj_001_01")

    def test_losing_a_comment_s_text_is_caught(self):
        self.assert_detected("comment_text_lost", "uml-project", "t_elm_001_20", api=3)
        self.assert_detected("comment_text_as_name", "uml-project", "t_elm_001_20")

    def test_wrong_error_precedence_is_caught(self):
        self.assert_detected("check_parent_before_type", "sysml-project", "t_elm_001_10b")

    def test_non_envelope_404_is_caught(self):
        self.assert_detected("html_404", "sysml-project", "t_glb_001_01")

    def test_a_state_machine_without_its_region_is_caught(self):
        self.assert_detected("no_default_region", "uml-project", "t_elm_001_16")
        self.assert_detected("unnamed_default_region", "uml-project", "t_elm_001_16")
        self.assert_detected("fixed_region_name", "uml-project", "t_elm_001_16")

    def test_an_initial_state_directly_in_a_state_machine_is_caught(self):
        self.assert_detected("initial_state_in_machine", "uml-project", "t_elm_001_16")

    def test_ignoring_parent_compatibility_is_caught(self):
        self.assert_detected("accept_any_parent", "uml-project", "t_elm_001_12")

    def test_rejecting_duplicate_sibling_names_is_caught(self):
        self.assert_detected("reject_duplicate_names", "uml-project", "t_elm_001_11")

    def test_losing_metaclasses_is_caught(self):
        self.assert_detected("ignore_metaclasses", "uml-project", "t_elm_001_19")
        self.assert_detected("bind_unknown_metaclass", "uml-project", "t_elm_001_19", api=3)

    def test_trimming_names_is_caught(self):
        self.assert_detected("trim_names", "sysml-project", "t_elm_001_01b")

    def test_creating_inside_a_validation_suite_is_caught(self):
        self.assert_detected("create_in_suite", "uml-project", "t_glb_002_02", api=1)

    # ---- v0.4: capabilities, get and query, guarded delete
    def test_a_wrong_child_count_is_caught(self):
        self.assert_detected("child_count_zero", "uml-project", "t_elm_002_10")

    def test_unlisted_route_is_caught(self):
        self.assert_detected("capabilities_missing_route", "no-project", "t_hsk_002_03")

    def test_decoding_before_splitting_the_path_is_caught(self):
        self.assert_detected("decode_before_split", "sysml-project", "t_elm_002_02b")

    def test_template_shadowing_a_literal_route_is_caught(self):
        self.assert_detected("template_shadows_literal", "no-project", "t_elm_002_02c")

    def test_get_disagreeing_with_create_is_caught(self):
        self.assert_detected("get_omits_stereotypes", "sysml-project", "t_elm_002_01")

    def test_type_filter_following_subtypes_is_caught(self):
        self.assert_detected("type_filter_follows_subtyping", "sysml-project", "t_elm_002_03b")

    def test_trailing_empty_page_is_caught(self):
        self.assert_detected("query_trailing_empty_page", "uml-project", "t_elm_002_04")

    def test_preview_that_deletes_is_caught(self):
        self.assert_detected("preview_commits", "uml-project", "t_elm_003_01")

    def test_previewing_the_root_is_caught(self):
        self.assert_detected("preview_allows_root", "uml-project", "t_elm_003_04")

    def test_truthy_strings_committing_a_delete_is_caught(self):
        self.assert_detected("truthy_allow_write", "uml-project", "t_elm_003_07")

    def test_deleting_what_no_preview_showed_is_caught(self):
        self.assert_detected("preview_token_optional", "no-project", "t_elm_003_14")
        self.assert_detected("preview_token_ignored", "uml-project", "t_elm_003_15")
        self.assert_detected("preview_token_counts_only", "uml-project", "t_elm_003_15")
        self.assert_detected("preview_token_from_shown", "uml-project", "t_elm_003_06b")

    def test_orphaned_children_after_delete_are_caught(self):
        self.assert_detected("delete_keeps_children", "uml-project", "t_elm_003_03")

    # ---- Phase 2 (api_version 2)
    PHASE2 = {
        "relate_in_suite": ("uml-project", "t_glb_002_03"),
        "any_endpoints": ("uml-project", "t_rel_001_03"),
        "allow_generalization_cycle": ("uml-project", "t_rel_001_04"),
        "composition_without_part": ("uml-project", "t_rel_001_02"),
        "blank_association_name": ("uml-project", "t_rel_001_02"),
        "hide_generalization_elsewhere": ("uml-project", "t_rel_001_06"),
        "reversed_directions": ("uml-project", "t_rel_002_01"),
        "bdd_without_profile": ("uml-project", "t_dgm_001_03"),
        "ignore_position": ("sysml-project", "t_dgm_002_01"),
        "shape_twice": ("sysml-project", "t_dgm_002_03"),
        "any_element_on_bdd": ("sysml-project", "t_dgm_002_04"),
        "path_reversed": ("sysml-project", "t_dgm_003_01"),
        "path_without_shapes": ("sysml-project", "t_dgm_003_02"),
        "contents_omit_paths": ("sysml-project", "t_ph2_001"),
        "preview_erases_shapes": ("sysml-project", "t_dgm_004_03"),
        "delete_keeps_shapes": ("sysml-project", "t_dgm_004_04"),
        "refused_bdd_loads_sysml": ("uml-project", "t_dgm_001_03"),
        "composition_delete_takes_block_part": ("sysml-project", "t_rel_001_10"),
        "composition_delete_keeps_class_part": ("uml-project", "t_rel_001_11"),
    }

    def test_each_phase_2_fault_is_caught(self):
        self.assertEqual(set(self.PHASE2), set(PHASE2_FAULTS))
        for fault, (scenario, test) in self.PHASE2.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, scenario, test, api=2)

    # ---- Phase 3 (api_version 3)
    PHASE3 = {
        "mixed_composition_keeps_its_part": ("sysml-project", "t_rel_001_18"),
        "omit_unset_properties": ("uml-project", "t_spc_001_01"),
        "ignore_unknown_property": ("uml-project", "t_spc_002_05"),
        "partial_specification": ("uml-project", "t_spc_002_03"),
        "rename_follows": ("uml-project", "t_spc_002_02"),
        "lower_above_upper": ("uml-project", "t_spc_002_03"),
        "any_reference": ("uml-project", "t_spc_002_03"),
        "apply_wrong_stereotype": ("sysml-project", "t_str_001_03"),
        "ignore_unknown_tag": ("sysml-project", "t_str_001_04"),
        "cameo_decides_the_fit": ("sysml-project", "t_str_001_10"),
        "stereotype_keeps_type": ("sysml-project", "t_str_001_01"),
        "transition_across_regions": ("uml-project", "t_stm_001_02"),
        "unnamed_transition": ("uml-project", "t_stm_001_01"),
        "triggers_append": ("uml-project", "t_stm_001_03"),
        "behaviors_clear_unspecified": ("uml-project", "t_stm_002_01"),
        "tree_ignores_depth": ("uml-project", "t_tre_001_01"),
        "save_without_guard": ("uml-project", "t_prj_002_02"),
        "new_requirement_loses_id": ("sysml-project", "t_str_001_08"),
        "list_tagged_values": ("sysml-project", "t_str_001_09"),
        "list_documentation": ("uml-project", "t_spc_002_08"),
        "list_profile_bookkeeping": ("uml-project", "t_str_002_02"),
        "guard_left_behind": ("uml-project", "t_stm_001_06"),
        "apply_protected_stereotype": ("uml-project", "t_glb_002_01"),
        "protect_two_packages_only": ("uml-project", "t_glb_002_01"),
        "apply_table_stereotype": ("uml-project", "t_glb_002_06"),
        "edit_rules": ("uml-project", "t_glb_002_04"),
    }

    def test_each_phase_3_fault_is_caught(self):
        self.assertEqual(set(self.PHASE3), set(PHASE3_FAULTS))
        for fault, (scenario, test) in self.PHASE3.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, scenario, test, api=3, file_path="C:/work/demo.mdzip")

    def test_each_mistake_about_a_switch_is_caught(self):
        """G-025, with everything switched off."""
        for fault, test in (("ignores_switches", "t_glb_004_01"), ("ignores_switches", "t_glb_004_03"),
                            ("constraint_text_is_free", "t_glb_004_01"), ("any_time_is_plain", "t_glb_004_01"),
                            ("previews_a_save_when_off", "t_glb_004_03"), ("says_nothing_is_on", "t_hsk_002_07")):
            with self.subTest(fault=fault, test=test):
                self.assert_detected(fault, "uml-project", test, api=3, file_path="C:/work/demo.mdzip",
                                     switches=("save_project",) if fault == "says_nothing_is_on" else ())

    # ---- Phase 4a (api_version 4)
    PHASE4 = {
        "partial_move": "t_dgm_006_03",
        "move_resets_size": "t_dgm_006_01",
        "move_skips_paths": "t_dgm_006_04",
        "route_ignores_points": "t_dgm_007_01",
        "remove_deletes_element": "t_dgm_008_01",
        "remove_keeps_paths": "t_dgm_008_01",
        "layout_does_nothing": "t_dgm_009_01",
        "layout_without_guard": "t_dgm_009_03",
        "image_ignores_scale": "t_dgm_005_01",
        "stale_image": "t_dgm_005_02",
        "unlimited_image": "t_dgm_005_03",
        "ignore_unknown_setting": "t_dsp_002_02",
        "convert_setting_values": "t_dsp_002_02",
        "editing_opens_diagram": "t_gui_001_02",
    }

    def test_each_phase_4a_fault_is_caught(self):
        self.assertEqual(set(self.PHASE4), set(PHASE4_FAULTS))
        for fault, test in self.PHASE4.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, "sysml-project", test, api=4)

    # ---- Phase 5 (api_version 5)
    PHASE5 = {
        "trace_backwards": ("sysml-project", "t_rel_003_01"),
        "unnamed_trace": ("sysml-project", "t_rel_003_01"),
        "trace_any_ends": ("sysml-project", "t_rel_003_02"),
        "derive_cycle": ("sysml-project", "t_rel_003_03"),
        "trace_without_profile": ("uml-project", "t_rel_003_04"),
        "flow_across_activities": ("uml-project", "t_rel_004_02"),
        "validation_ignores_severity": ("uml-project", "t_val_002_01"),
        "validation_ignores_scope": ("uml-project", "t_val_002_01"),
        "runs_any_suite": ("uml-project", "t_val_002_05"),
        "validation_count_is_page": ("uml-project", "t_val_002_01"),
        "hide_related_elsewhere": ("uml-project", "t_rel_004_03"),
    }

    def test_each_phase_5_fault_is_caught(self):
        self.assertEqual(set(self.PHASE5), set(PHASE5_FAULTS))
        for fault, (scenario, test) in self.PHASE5.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, scenario, test, api=5, switches=() if fault == "runs_any_suite" else SWITCHES)

    # ---- release 0.2 (api_version 6)
    PHASE6 = {
        "search_is_case_sensitive": "t_elm_004_01",
        "search_misses_the_deep": "t_elm_004_01",
        "search_skips_the_root": "t_elm_004_01",
        "search_filters_with_or": "t_elm_004_02",
        "search_ignores_cursor": "t_elm_004_03",
        "search_without_a_filter": "t_elm_004_05",
        "association_owned_by_source": "t_rel_005_01",
        "directed_end_in_association": "t_rel_005_02",
        "directed_delete_keeps_block_end": "t_rel_005_10",
        "unnamed_ends": "t_rel_005_01",
        "ignores_end_name": "t_rel_005_02",
        "association_any_ends": "t_rel_005_03",
        "dependency_on_itself": "t_rel_005_03",
        "ignores_given_name": "t_rel_005_05",
        "include_backwards": "t_rel_006_01",
        "include_in_package": "t_rel_006_01",
        "include_cycle": "t_rel_006_02",
        "extend_cycle": "t_rel_006_02",
        "ignores_flow_guard": "t_rel_007_01",
        "any_visibility": "t_spc_003_03",
        "condition_deletes_constraint": "t_spc_003_02",
        "condition_adds_another": "t_spc_003_02",
        "unnamed_condition": "t_spc_003_02",
        "condition_text_is_free": "t_glb_004_05",
        "flow_guard_is_free": "t_glb_004_05",
        "check_only_writes": "t_str_004_01",
        "details_unsorted": "t_spc_004_01",
        "hides_protection": "t_str_003_02",
    }

    def test_each_release_0_2_fault_is_caught(self):
        self.assertEqual(set(self.PHASE6), set(PHASE6_FAULTS))
        for fault, test in self.PHASE6.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, "sysml-project", test, api=6, switches=() if fault.endswith("_is_free") else SWITCHES)

    # ---- release 0.3 (api_version 7)
    PHASE7 = {
        "ibd_in_package": "t_dgm_010_02",
        "ibd_makes_a_class": "t_dgm_010_02",
        "ibd_without_profile": "t_dgm_010_03",
        "shows_anything": "t_dgm_010_04",
        "nests_anything": "t_dgm_011_03",
        "nests_by_type_only": "t_dgm_011_03",
        "nested_outside": "t_dgm_011_03",
        "ignores_inheritance": "t_dgm_011_04",
        "part_twice_in_parent": "t_dgm_011_02",
        "part_once_per_diagram": "t_dgm_011_02",
        "hides_nested_shapes": "t_dgm_011_01",
        "parent_not_reported": "t_dgm_011_01",
        "move_out_of_the_outer": "t_dgm_011_06",
        "move_leaves_the_inside": "t_dgm_011_06",
        "remove_leaves_the_inside": "t_dgm_011_07",
        "guesses_the_shape": "t_dgm_011_08",
        "any_shape_for_an_end": "t_dgm_011_08",
        "reparent_moves_element": "t_dgm_012_01",
        "reparent_ignores_place": "t_dgm_012_01",
        "reparent_leaves_the_inside": "t_dgm_012_02",
        "reparent_in_a_circle": "t_dgm_012_03",
        "connector_in_package": "t_rel_008_01",
        "connector_loses_part": "t_rel_008_02",
        "connector_not_found_from_part": "t_rel_008_02",
        "connector_anywhere": "t_rel_008_03",
        "conveys_nothing": "t_rel_008_04",
        "conveys_anything": "t_rel_009_02",
        "flow_off_its_connector": "t_rel_009_02",
        "item_flow_is_information_flow": "t_rel_009_01",
        "refuses_a_flow_on_a_connector": "t_rel_009_04",
        "flow_goes_with_its_connector": "t_rel_009_05",
        "flow_keeps_what_is_gone": "t_rel_009_05",
    }

    def test_each_release_0_3_fault_is_caught(self):
        self.assertEqual(set(self.PHASE7), set(PHASE7_FAULTS))
        for fault, test in self.PHASE7.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, "uml-project" if fault == "ibd_without_profile" else "sysml-project", test, api=7)

    # ---- release 0.4 (api_version 8)
    PHASE8 = {
        "activity_makes_an_owner": "t_dgm_013_02",
        "behavior_without_profile": "t_dgm_013_03",
        "shows_foreign_nodes": "t_dgm_013_04",
        "any_pin": "t_dgm_014_01",
        "any_state_inside": "t_dgm_014_02",
        "guesses_the_region": "t_dgm_014_03",
        "case_without_its_subject": "t_dgm_014_04",
        "lanes_sorted": "t_dgm_015_01",
        "any_lane": "t_dgm_015_02",
        "ignores_lanes_below": "t_dgm_015_02",
        "moves_into_a_lane": "t_dgm_015_02",
        "lanes_on_any_diagram": "t_dgm_015_03",
        "lanes_over_shapes": "t_dgm_015_03",
        "any_partition": "t_dgm_015_03",
        "partition_from_elsewhere": "t_dgm_015_03",
        "lane_moves_alone": "t_dgm_015_04",
        "one_lane_goes": "t_dgm_015_04",
        "lanes_ignore_orientation": "t_dgm_015_05",
        "lifeline_anywhere": "t_elm_005_01",
        "lifeline_stands_for_anything": "t_spc_005_01",
        "pins_not_drawn": "t_dgm_014_01",
        "pin_goes_alone": "t_dgm_014_01",
        "case_leaves_its_subject": "t_dgm_014_04",
        "layout_tears_lanes": "t_dgm_015_04",
        "node_in_foreign_partition": "t_spc_005_02",
        "partition_leaves_its_nodes": "t_spc_005_03",
        "partition_takes_shared_nodes": "t_spc_005_03",
    }

    def test_each_release_0_4_fault_is_caught(self):
        self.assertEqual(set(self.PHASE8), set(PHASE8_FAULTS))
        for fault, test in self.PHASE8.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, "uml-project" if fault == "behavior_without_profile" else "sysml-project", test, api=8)

    # ---- release 0.5 (api_version 9)
    PHASE9 = {
        "labels_unsorted": "t_lbl_001_01",
        "hidden_labels_are_listed": "t_lbl_001_01",
        "labels_ignore_the_filter": "t_lbl_001_02",
        "labels_of_shapes": "t_lbl_001_02",
        "reset_straightens": "t_lbl_002_01",
        "reset_shows_names": "t_lbl_002_01",
        "batch_replies_with_everything": "t_dsp_003_01",
        "batch_in_part": "t_dsp_003_02",
        "batch_checks_as_it_goes": "t_dsp_003_02",
        "batch_ignores_expected": "t_dsp_003_03",
        "batch_names_the_first": "t_dsp_003_03",
        "texts_without_guard": "t_txt_001_01",
        "texts_rename_children": "t_txt_001_01",
        "texts_ignore_expected": "t_txt_001_02",
        "texts_expect_loosely": "t_txt_001_02",
        "texts_in_part": "t_txt_001_02",
        "texts_tell_what_is_there": "t_txt_001_02",
        "any_requirement_text": "t_txt_001_03",
    }

    def test_each_release_0_5_fault_is_caught(self):
        self.assertEqual(set(self.PHASE9), set(PHASE9_FAULTS))
        for fault, test in self.PHASE9.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, "sysml-project", test, api=9)

    # ---- release 0.6 (api_version 10)
    PHASE10 = {
        "import_without_guard": "t_req_003_01",
        "import_loses_ids": "t_req_003_01",
        "import_flattens": "t_req_003_01",
        "import_trims_texts": "t_req_003_01",
        "import_renumbers": "t_req_003_01",
        "import_counts_one_step": "t_req_003_01",
        "import_ignores_expected": "t_req_003_02",
        "import_expects_loosely": "t_req_003_02",
        "import_none_is_empty": "t_req_003_02",
        "import_in_part": "t_req_003_02",
        "import_names_the_first": "t_req_003_02",
        "import_any_element": "t_req_003_03",
        "import_any_parent": "t_req_003_03",
        "import_checks_as_it_goes": "t_req_003_03",
        "import_parent_beyond": "t_req_003_04",
    }

    def test_each_release_0_6_fault_is_caught(self):
        self.assertEqual(set(self.PHASE10) | {"import_without_sysml"}, set(PHASE10_FAULTS))
        for fault, test in self.PHASE10.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, "sysml-project", test, api=10)
        self.assert_detected("import_without_sysml", "uml-project", "t_req_003_03", api=10)

    PHASE12 = {
        "table_in_the_root": "t_tab_001_01", "table_drops_columns": "t_tab_001_01", "table_sorts_columns": "t_tab_001_01",
        "table_one_scope": "t_tab_001_01", "table_one_type": "t_tab_001_01", "table_not_listed": "t_tab_001_01",
        "table_any_parent": "t_tab_001_02", "table_any_scope": "t_tab_001_02", "table_checks_scope_first": "t_tab_001_02",
        "table_text_of_blocks": "t_tab_001_03", "table_repeats_columns": "t_tab_001_03", "table_any_diagram": "t_tab_002_01",
        "table_ignores_scope": "t_tab_003_01", "table_rows_flat": "t_tab_003_01", "table_empty_is_text": "t_tab_003_01",
        "table_owner_as_name": "t_tab_003_01", "table_stays_as_made": "t_tab_003_02",
    }

    def test_phase_12_faults_are_caught(self):
        self.assertEqual(set(self.PHASE12) | {"table_without_sysml"}, set(PHASE12_FAULTS))
        for fault, test in self.PHASE12.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, "sysml-project", test, api=12)
        self.assert_detected("table_without_sysml", "uml-project", "t_tab_001_04", api=12)

    MATRICES = {
        "matrix_in_the_root": "t_mtx_001_01", "matrix_one_scope": "t_mtx_001_01", "matrix_swaps_scopes": "t_mtx_001_01", "matrix_not_listed": "t_mtx_001_01",
        "matrix_any_parent": "t_mtx_001_02", "matrix_any_scope": "t_mtx_001_02", "matrix_checks_scope_first": "t_mtx_001_02",
        "matrix_any_kind": "t_mtx_001_03", "matrix_any_diagram": "t_mtx_002_01",
        "matrix_scopes_exclude": "t_mtx_003_01", "matrix_turned": "t_mtx_003_01", "matrix_cells_flat": "t_mtx_003_01", "matrix_every_relationship": "t_mtx_003_01",
        "matrix_first_relationship": "t_mtx_003_01", "matrix_lists_empty_cells": "t_mtx_003_01", "matrix_ignores_scope": "t_mtx_003_01",
        "matrix_only_linked_rows": "t_mtx_003_02", "matrix_stays_as_made": "t_mtx_003_02",
    }

    def test_matrix_faults_are_caught(self):
        self.assertEqual(set(self.MATRICES) | {"matrix_without_sysml"}, set(MATRIX_FAULTS))
        for fault, test in self.MATRICES.items():
            with self.subTest(fault=fault):
                self.assert_detected(fault, "sysml-project", test, api=12)
        self.assert_detected("matrix_without_sysml", "uml-project", "t_mtx_001_04", api=12)

    @unittest.skipIf(non_loopback_ip() is None, "no non-loopback interface in this environment")
    def test_binding_all_interfaces_is_caught(self):
        self.assert_detected("bind_all_interfaces", "sysml-project", "t_hsk_001_05")


if __name__ == "__main__":
    unittest.main()
