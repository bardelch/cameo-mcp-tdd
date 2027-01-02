"""Fault injection: each deliberately broken reference server is caught by the intended test."""
import unittest

from reference_server.server import FAULTS

from .helpers import run_suite, server_command

EXPECTED = {
    "no_compat_check": "t_hsk_002_05",
    "check_every_call": "t_mcp_003_01",
    "status_refused_when_incompatible": "t_hsk_001_04",
    "keep_result_after_unreachable": "t_mcp_003_03",
    "encode_keep_slash": "t_mcp_002_04",
    "validate_create": "t_mcp_002_05",
    "jsonrpc_errors_for_tool_failures": "t_mcp_002_03",
    "single_timeout": "t_mcp_003_06",
    "retry_writes": "t_mcp_002_10",
    "log_to_stdout": "t_mcp_001_05",
    "html_404_protocol_error": "t_mcp_003_04",
    "missing_routes_unsorted": "t_hsk_002_05",
    "no_instructions": "t_mcp_001_15",
    "no_token_sent": "t_mcp_001_13",
    "token_in_the_log": "t_mcp_001_07",
    "token_required_at_start": "t_mcp_001_14",
    "ignore_port_env": "t_mcp_001_08",
    "contact_plugin_on_initialize": "t_mcp_001_03",
    "default_on_bad_config": "t_mcp_001_07",
    "pass_route_not_found": "t_mcp_003_04",
    "hold_failed_check": "t_mcp_003_12",
    "status_keeps_result": "t_mcp_003_12",
    "no_sent_flag": "t_mcp_003_13",
    "connect_timeout_code": "t_mcp_003_16",
    "limit_per_read": "t_mcp_003_15",
    "loose_envelope": "t_mcp_003_05",
    "wrong_content_type": "t_mcp_002_18",
    "query_out_of_sync": "t_mcp_002_19",
    "exit_waits_for_request": "t_mcp_001_10",
    "ignore_malformed": "t_mcp_001_11",
    "run_notifications": "t_mcp_001_12",
    "phase2_needed_by_all": "t_mcp_003_09",
    "phase2_unchecked": "t_mcp_003_10",
    "path_id_in_body": "t_mcp_002_11",
    "guesses_the_project": "t_mcp_002_05",
    "no_unavailable_tools": "t_mcp_003_09",
    "phase2_read_timeout": "t_mcp_003_11",
    "image_bytes_in_text": "t_mcp_002_16",
    "unchecked_image": "t_mcp_002_16",
    "unchecked_types": "t_ver_007_03",
    "ignore_duplicate_ids": "t_ver_001_01",
    "words_as_substrings": "t_ver_001_02",
    "warnings_fail": "t_ver_001_02",
    "containers_need_satisfy": "t_ver_002_01",
    "flows_both_ways": "t_ver_003_01",
    "pins_are_nodes": "t_ver_003_02",
    "touching_is_overlap": "t_ver_005_01",
    "inside_is_overlap": "t_ver_005_03",
    "flow_on_a_connector_is_exempt": "t_mcp_002_22",
    "graph_ignores_depth": "t_ver_006_01",
    "scan_stops_at_first_page": "t_ver_007_01",
    "unfinished_passes": "t_ver_007_06",
    "ids_untrimmed": "t_ver_001_04",
    "judge_unread_groups": "t_ver_007_05",
    "empty_when_unfinished": "t_ver_007_05",
    "asks_for_every_leaf": "t_ver_007_02",
    "nulls_last": "t_ver_005_02",
    "ignore_other_nodes": "t_ver_003_04",
    "limit_reached_is_truncated": "t_ver_006_02",
    "no_check_limit": "t_ver_007_06",
    "unverified_replies": "t_ver_007_07",
    "blank_names_are_hidden": "t_ver_008_01",
    "distance_from_the_middle": "t_ver_008_01",
    "outer_shapes_are_in_the_way": "t_ver_008_01",
    "touching_labels_overlap": "t_ver_008_01",
    "colons_are_marks": "t_ver_008_02",
    "words_across_marks": "t_ver_008_02",
    "suggests_for_judgement": "t_ver_008_02",
    "suggests_for_formatted": "t_ver_008_06",
    "reads_names_only": "t_ver_008_02",
    "plans_everything": "t_ver_008_04",
    "plans_other_kinds": "t_ver_008_04",
    "plan_is_cut_silently": "t_ver_008_04",
    "export_skips_the_root": "t_req_001_01",
    "export_parent_is_the_owner": "t_req_001_01",
    "export_ends_lines_with_lf": "t_req_001_01",
    "export_keeps_edges_bare": "t_req_001_01",
    "incomplete_export_looks_whole": "t_req_001_01",
    "formulas_are_exported": "t_req_001_02",
    "formulas_in_ascii_only": "t_req_001_02",
    "apostrophes_get_lost": "t_req_001_02",
    "apostrophes_stay": "t_req_001_02",
    "json_gets_apostrophes": "t_req_001_02",
    "old_duplicates_block": "t_req_002_01",
    "line_ends_are_changes": "t_req_002_01",
    "table_ids_untrimmed": "t_req_002_01",
    "tables_match_by_name": "t_req_002_02",
    "children_come_first": "t_req_002_02",
    "new_ones_lose_their_parent": "t_req_002_02",
    "table_expects_the_new_form": "t_req_002_02",
    "blank_cells_clear": "t_req_002_03",
    "a_part_of_the_table": "t_req_002_03",
    "new_duplicates_pass": "t_req_002_03",
    "table_parents_unchecked": "t_req_002_03",
    "circles_pass": "t_req_002_03",
    "unknown_columns_pass": "t_req_002_04",
    "quotes_are_guessed": "t_req_002_04",
    "plans_on_half_a_scope": "t_req_002_05",
    "tables_of_any_size": "t_req_002_05",
    "snapshots_drop_the_oldest": "t_snp_001_01",
    "snapshot_ids_come_back": "t_snp_001_01",
    "snapshots_of_a_part": "t_snp_001_02",
    "snapshots_of_what_was_reached": "t_snp_001_03",
    "snapshots_trust_the_project": "t_snp_001_04",
    "snapshots_on_disk": "t_snp_001_05",
    "snapshot_labels_of_any_length": "t_snp_001_06",
    "diffs_match_names": "t_snp_002_01",
    "diffs_miss_moves": "t_snp_002_01",
    "diffs_miss_tags": "t_snp_002_01",
    "diffs_mix_profiles": "t_snp_002_01",
    "diffs_keep_the_present": "t_snp_002_01",
    "diffs_show_long_values": "t_snp_002_02",
    "diffs_cut_silently": "t_snp_002_02",
    "diffs_count_what_they_list": "t_snp_002_03",
    "diffs_of_other_roots": "t_snp_002_04",
    "diffs_of_other_projects": "t_snp_002_04",
    "misleading_names_only": "t_ver_010_03",
    "misleading_skips_tags": "t_ver_010_03",
    "misleading_skips_lists": "t_ver_010_05",
    "misleading_shows_it_raw": "t_ver_010_01",
    "misleading_lists_everything": "t_ver_010_04",
    "misleading_repeats": "t_ver_010_04",
    "misleading_any_zero_width": "t_ver_010_02",
    "misleading_any_greek": "t_ver_010_01",
    "misleading_mixes_across_words": "t_ver_010_02",
    "misleading_any_address": "t_ver_010_02",
    "misleading_any_html": "t_ver_010_02",
    "misleading_hidden_is_a_warning": "t_ver_010_01",
    "misleading_misses_tag_characters": "t_ver_010_01",
    "misleading_misses_encoded": "t_ver_010_01",
    "misleading_misses_styles": "t_ver_010_01",
    "misleading_believes_the_tags": "t_ver_010_01",
    "misleading_reports_names_of_formats": "t_ver_010_02",
    "misleading_takes_ages": "t_ver_010_04",
    "spaces_take_ages": "t_ver_008_07",
}


class ServerSuiteHasTeeth(unittest.TestCase):
    def test_every_fault_has_an_expected_catcher(self):
        self.assertEqual(set(EXPECTED), set(FAULTS))

    def each_is_caught(self, part):
        """A third of them, so that the three tests can run at the same time."""
        for fault, test in list(EXPECTED.items())[part::3]:
            with self.subTest(fault=fault):
                result = run_suite(faults=(fault,), only=test)
                failing = [t.id() for t, _ in result.failures + result.errors]
                self.assertTrue(any(test in f for f in failing),
                                f"fault {fault!r} was not caught by {test}")

    def test_each_fault_is_caught_by_its_test_1(self):
        self.each_is_caught(0)

    def test_each_fault_is_caught_by_its_test_2(self):
        self.each_is_caught(1)

    def test_each_fault_is_caught_by_its_test_3(self):
        self.each_is_caught(2)

    def test_a_launch_command_without_dash_s_is_caught(self):
        # A-005: without -S, a site-wide sitecustomize.py can print to stdout before the server runs.
        result = run_suite(only="t_mcp_001_09", command=server_command(site=True))
        failing = [t.id() for t, _ in result.failures + result.errors]
        self.assertTrue(any("t_mcp_001_09" in f for f in failing), "T-MCP-001-09 missed a command without -S")


if __name__ == "__main__":
    unittest.main()
