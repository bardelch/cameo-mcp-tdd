import re
import unittest

from cameo_probe.model import Probe, Step
from cameo_probe.registry import Registry, builtin


def probe(pid="P-ABC-001", **over):
    base = dict(id=pid, family="f", hypothesis="h", action=Step("a", "return 1"))
    base.update(over)
    return Probe(**base)


class ProbeValidationTests(unittest.TestCase):
    def test_rejects_bad_ids_statuses_clauses_and_blank_hypotheses(self):
        for bad in (dict(pid="bad"), dict(status="weird"), dict(clauses=("nope",)), dict(hypothesis=" ")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                probe(**bad)


class RegistryTests(unittest.TestCase):
    def test_rejects_duplicates_and_filters(self):
        reg = Registry([probe("P-ABC-001", family="x"), probe("P-ABC-002", family="y")])
        with self.assertRaises(ValueError):
            reg.register(probe("P-ABC-001"))
        self.assertEqual([p.id for p in reg.select(family="y")], ["P-ABC-002"])
        self.assertEqual([p.id for p in reg.select(ids=["P-ABC-002", "P-ABC-001"])],
                         ["P-ABC-002", "P-ABC-001"])

    def test_unknown_probe_id_raises_keyerror(self):
        with self.assertRaises(KeyError):
            Registry([probe()]).select(ids=["P-NOP-999"])


class BuiltinProbeLintTests(unittest.TestCase):
    """Quality gates every shipped probe must pass before a human reviews it."""

    def setUp(self):
        self.probes = builtin().all()

    def all_steps(self, p):
        steps = list(p.setup) + [p.action] + list(p.observe) + list(p.teardown)
        if p.precondition:
            steps.append(p.precondition)
        return steps

    def test_there_are_builtin_probes_with_unique_ids(self):
        ids = [p.id for p in self.probes]
        self.assertGreaterEqual(len(ids), 5)
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_snippet_returns_a_value(self):
        for p in self.probes:
            for step in self.all_steps(p):
                with self.subTest(probe=p.id, step=step.name):
                    self.assertIn("return ", step.code)

    def test_snippets_use_no_import_statements(self):
        for p in self.probes:
            for step in self.all_steps(p):
                with self.subTest(probe=p.id, step=step.name):
                    self.assertIsNone(re.search(r"^\s*import\s", step.code, re.M))

    def test_mutating_probes_clean_up_after_themselves(self):
        for p in self.probes:
            if any("createSession" in s.code for s in [p.action, *p.setup]):
                with self.subTest(probe=p.id):
                    self.assertTrue(p.teardown, "mutating probe has no teardown")

    def test_probes_name_the_contract_clauses_they_inform(self):
        mutating = [p for p in self.probes if p.family == "elements"]
        self.assertTrue(mutating)
        for p in mutating:
            with self.subTest(probe=p.id):
                self.assertTrue(p.clauses)


if __name__ == "__main__":
    unittest.main()


class PhaseOneProbeCoverageTests(unittest.TestCase):
    """Contract section 8: every Phase 1 open item has a probe that names its clause."""

    EXPECTED = {
        "P-ELM-012": "CL-ELM-002", "P-ELM-013": "CL-ELM-002",
        "P-ELM-020": "CL-ELM-003", "P-ELM-021": "CL-ELM-003",
        "P-PRJ-001": "CL-PRJ-001",
        # Backlog probes (contract section 8), written 2026-12-23.
        "P-SES-002": "CL-ELM-001", "P-SES-003": "CL-ELM-001", "P-THR-001": "CL-ELM-002",
        "P-THR-002": "CL-MCP-003", "P-ELM-004": "CL-ELM-001", "P-ELM-010": "CL-ELM-001",
        "P-ELM-011": "CL-ELM-001", "P-ELM-014": "CL-ELM-001",
        # Phase 2, written 2026-12-24.
        "P-REL-001": "CL-REL-001", "P-REL-002": "CL-ELM-003", "P-DGM-001": "CL-DGM-001",
        "P-DGM-002": "CL-DGM-002", "P-DGM-003": "CL-DGM-003", "P-DGM-004": "CL-DGM-004",
        # Phase 3, written 2026-12-24.
        "P-SPC-001": "CL-SPC-001", "P-STR-001": "CL-STR-001", "P-STR-002": "CL-STR-002",
        "P-STM-001": "CL-STM-001", "P-PRJ-002": "CL-PRJ-002",
        # Phase 4a, written 2026-12-24.
        "P-DGM-005": "CL-DGM-005", "P-DGM-006": "CL-DGM-006", "P-DGM-007": "CL-DGM-007",
        "P-DGM-008": "CL-DGM-009", "P-DSP-001": "CL-DSP-001", "P-GUI-001": "CL-GUI-001",
        # Phase 5, written 2026-12-24.
        "P-REL-003": "CL-REL-003", "P-REL-004": "CL-REL-004", "P-VAL-001": "CL-VAL-001", "P-VAL-002": "CL-VAL-002",
        # Follow-up probes, written 2026-12-27.
        "P-ELM-019": "CL-ELM-003", "P-DGM-023": "CL-DGM-002", "P-REL-008": "CL-ELM-003", "P-REL-009": "CL-ELM-003", "P-ELM-022": "CL-ELM-002",
        "P-VAL-005": "CL-VAL-002",
        "P-DGM-009": "CL-DGM-006", "P-DGM-010": "CL-DGM-006", "P-DGM-011": "CL-DGM-006", "P-DGM-012": "CL-DGM-007",
        "P-DGM-013": "CL-DGM-002", "P-DGM-014": "CL-DGM-003", "P-DGM-015": "CL-DGM-002", "P-DGM-016": "CL-DGM-009",
        "P-DGM-020": "CL-DGM-002", "P-DGM-017": "CL-DGM-001", "P-DGM-018": "CL-DGM-001", "P-DGM-019": "CL-DGM-002",
        "P-DGM-022": "CL-DGM-001", "P-DGM-021": "CL-DGM-005", "P-DSP-002": "CL-DSP-001", "P-STR-003": "CL-STR-001",
        "P-STR-004": "CL-STR-001", "P-STR-005": "CL-STR-001", "P-ELM-015": "CL-ELM-001", "P-ELM-016": "CL-ELM-001",
        "P-ELM-017": "CL-ELM-001", "P-ELM-018": "CL-ELM-003", "P-REL-005": "CL-REL-001", "P-REL-006": "CL-REL-002",
        "P-REL-007": "CL-REL-001", "P-STM-002": "CL-STM-001", "P-THR-003": "CL-ELM-002", "P-VAL-003": "CL-VAL-001",
        "P-VAL-004": "CL-VAL-002", "P-GUI-002": "CL-GUI-001",
        # What the fake Cameo assumes, written 2026-12-28.
        "P-ENV-002": "CL-ELM-001",
        # Release 0.6, written 2026-12-31.
        "P-REQ-001": "CL-REQ-003", "P-TAB-001": "CL-TAB-001", "P-TAB-002": "CL-TAB-001", "P-TAB-003": "CL-TAB-001", "P-TAB-004": "CL-TAB-001", "P-TAB-006": "CL-TAB-001", "P-TAB-007": "CL-TAB-001", "P-MTX-003": "CL-MTX-001", "P-MTX-001": "CL-MTX-001", "P-RPT-001": "CL-RPT-001",
        "P-MTX-002": "CL-MTX-001", "P-MAP-001": "CL-MAP-001", "P-MAP-002": "CL-MAP-001", "P-MAP-003": "CL-MAP-001", "P-GUI-003": "CL-ELM-001", "P-GUI-004": "CL-ELM-001", "P-SPC-005": "CL-SPC-001",
    }

    def test_phase_one_probes_exist_and_name_their_clause(self):
        probes = {p.id: p for p in builtin().all()}
        for probe_id, clause in self.EXPECTED.items():
            with self.subTest(probe=probe_id):
                self.assertIn(probe_id, probes)
                self.assertIn(clause, probes[probe_id].clauses)

    # Probes whose live evidence has been reviewed (review/live-evidence/README.md). Changing a status
    # must change this list too, so no probe becomes "reviewed" by accident.
    REVIEWED = {"P-ENV-001", "P-PRJ-001", "P-SES-001", "P-ELM-001", "P-ELM-002", "P-ELM-003", "P-ELM-012",
                "P-ELM-013", "P-ELM-020", "P-ELM-021", "P-SES-002", "P-SES-003", "P-THR-001", "P-THR-002",
                "P-ELM-004", "P-ELM-010", "P-ELM-011",
                # 2026-12-27, group 1; P-ELM-018 in part.
                "P-DGM-009", "P-DGM-010", "P-DGM-011", "P-ELM-018", "P-ELM-019", "P-STR-003", "P-DGM-002", "P-DGM-015",
                # 2026-12-27, group 2; P-REL-002, -003, -004, -007 and P-DGM-004 in part.
                "P-REL-001", "P-REL-002", "P-REL-003", "P-REL-004", "P-REL-005", "P-REL-006", "P-REL-007", "P-DGM-004", "P-STM-002",
                # 2026-12-27, group 3; P-STM-001 in part.
                "P-ELM-014", "P-STM-001", "P-SPC-001", "P-STR-001", "P-STR-002", "P-STR-004", "P-STR-005",
                # 2026-12-27, group 4.
                "P-ELM-015", "P-ELM-016", "P-ELM-017",
                # 2026-12-28, group 5; P-DGM-005 and -014 in part. P-DGM-001 r1 is too.
                "P-DGM-003", "P-DGM-005", "P-DGM-006", "P-DGM-007", "P-DGM-008", "P-DGM-012", "P-DGM-013", "P-DGM-014", "P-DGM-016",
                # 2026-12-28, group 6; P-DGM-022 in part. So are P-DGM-018 r1 and P-GUI-002 r1.
                "P-DGM-017", "P-DGM-019", "P-DGM-020", "P-DGM-021", "P-DGM-022", "P-DSP-001", "P-DSP-002",
                # 2026-12-28, group 7. P-VAL-002 r1 in part.
                "P-VAL-001", "P-VAL-003", "P-VAL-004", "P-THR-003",
                # 2026-12-28, the live run of that day: the revisions named in review/live-evidence/README.md.
                "P-DGM-001", "P-DGM-018", "P-DGM-023", "P-ELM-022", "P-GUI-001", "P-GUI-002", "P-REL-008", "P-REL-009",
                "P-VAL-002", "P-VAL-005",
                # 2026-12-30.
                "P-REL-010", "P-REL-011", "P-DGM-024", "P-SPC-002", "P-DGM-025", "P-VAL-006", "P-REL-012", "P-SPC-003", "P-STR-006",
                "P-DGM-026", "P-DGM-027", "P-DGM-028", "P-DGM-029", "P-DGM-030", "P-DGM-031", "P-DGM-032", "P-DGM-033",
                "P-REL-013", "P-REL-014", "P-REL-015",
                "P-DGM-034", "P-DGM-035", "P-DGM-036", "P-DGM-037", "P-DGM-038", "P-DGM-039", "P-DGM-040", "P-DGM-041", "P-DGM-042", "P-DGM-043", "P-DGM-044", "P-DGM-045", "P-DGM-046", "P-DGM-047", "P-DGM-048", "P-DGM-049", "P-DGM-050",
                # 2027-01-01.
                "P-SPC-004", "P-REQ-001", "P-TAB-001", "P-TAB-002", "P-TAB-003", "P-MTX-001", "P-MTX-002", "P-RPT-001", "P-MAP-001", "P-GUI-003", "P-GUI-004", "P-SPC-005",
                # 2027-01-02.
                "P-TAB-004", "P-TAB-006", "P-TAB-007", "P-MTX-003", "P-MAP-002"}

    def test_reviewed_status_matches_the_review_record(self):
        reviewed = {p.id for p in builtin().all() if p.status == "reviewed"}
        self.assertEqual(reviewed, self.REVIEWED)
