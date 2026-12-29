"""CL-ELM-001 Create element (HTTP-observable behaviour only).

Not covered here because they need control of Cameo: atomic failure, one session per request,
serialization, time limits and session conflicts (T-ELM-001-05 to -07 and -13 to -15). They are in
plugin_conformance/ (layer J).
"A request that fails creates nothing" is checked through CL-ELM-002 (T-ELM-002-06).
"""
import uuid

from contract_constants import ELEMENT_FIELDS, SUPPORTED_TYPES, SYSML_TYPES

from .base import ConformanceCase, declared_api, declared_scenario, needs

PATH = "/api/v1/elements"


def unique(prefix="conf"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


class CreateElementTests(ConformanceCase):
    def create(self, **body):
        return self.post(PATH, body)

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_01_valid_request_returns_the_documented_schema(self):
        token = "Block" if declared_scenario() == "sysml-project" else "Class"
        name, root = unique(), self.root_id()
        data = self.assert_ok(self.create(type=token, name=name, parent_id=root))
        self.assertEqual(set(data), set(ELEMENT_FIELDS))
        self.assertIsInstance(data["id"], str)
        self.assertTrue(data["id"])
        self.assertEqual((data["type"], data["name"], data["parent_id"]), (token, name, root))
        self.assertEqual(data["applied_stereotypes"], ["Block"] if token == "Block" else [])

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_01b_name_is_stored_exactly_as_given(self):
        name = f"  \u00e9 {unique()}  "
        data = self.assert_ok(self.create(type="Class", name=name, parent_id=self.root_id()))
        self.assertEqual(data["name"], name)

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_20_a_comment_has_a_text_and_no_name(self):
        """B8: `name` is what a Comment says, and is read back as its body."""
        made = self.assert_ok(self.create(type="Comment", name="  Check this.  ", parent_id=self.fresh_package()))
        self.assertIsNone(made["name"])
        self.assertEqual(self.assert_ok(self.get_element(made["id"])), made)
        if declared_api() >= 3:
            self.assertEqual(self.specification(made["id"])["properties"]["body"], "  Check this.  ")

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_19_metaclasses_are_bound_or_refused(self):
        """B13: never silently dropped."""
        pkg = self.assert_ok(self.create(type="Package", name=unique(), parent_id=self.root_id()))["id"]
        self.assert_ok(self.create(type="Stereotype", name="None", parent_id=pkg, metaclasses=[]))
        if declared_api() < 3:
            self.assert_error(self.create(type="Stereotype", name="S", parent_id=pkg, metaclasses=["Class"]),
                              "INVALID_REQUEST", details={"field": "metaclasses", "reason": "not_supported"})
        else:
            made = self.assert_ok(self.create(type="Stereotype", name="S", parent_id=pkg, metaclasses=["Property", "Class", "Class"]))
            spec = self.assert_ok(self.get(f"/api/v1/elements/{made['id']}/specification"))
            self.assertEqual(spec["properties"], {"metaclasses": ["Class", "Property"]})
            self.assert_error(self.create(type="Stereotype", name="T", parent_id=pkg, metaclasses=["Class", "Gadget"]),
                              "INVALID_VALUE", details={"name": "metaclasses", "reason": "not_found"})
        items = self.assert_ok(self.post("/api/v1/elements/query", {"parent_id": pkg}))["items"]
        self.assertEqual([i["name"] for i in items], ["None"] if declared_api() < 3 else ["None", "S"])

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_11_siblings_may_share_a_name(self):
        """B5 (LIVE, P-ELM-003): Cameo accepts two siblings with one name, and so does the bridge."""
        pkg = self.fresh_package()
        first = self.create_ok("Class", "twin", pkg)
        second = self.create_ok("Class", "twin", pkg)
        self.assertNotEqual(first["id"], second["id"])
        found = sorted(i["id"] for i in self.query_all(parent_id=pkg, name="twin"))
        self.assertEqual(found, sorted([first["id"], second["id"]]))

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_12_parent_compatibility_follows_cameo(self):
        """B6 (LIVE, P-ELM-010): an incompatible pair is refused and creates nothing; a compatible one works."""
        pkg = self.fresh_package()
        cls = self.create_ok("Class", "owner", pkg)
        resp = self.create(type="Package", name="not-here", parent_id=cls["id"])
        self.assert_error(resp, "INVALID_PARENT_FOR_TYPE", details={"type": "Package", "parent_type": "Class"})
        self.assertEqual(self.query_all(parent_id=cls["id"]), [], "a refused create must leave nothing")
        prop = self.create_ok("Property", "p", cls["id"])
        self.assertEqual(prop["parent_id"], cls["id"])
        self.assert_error(self.create(type="Property", name="loose", parent_id=pkg), "INVALID_PARENT_FOR_TYPE",
                          details={"type": "Property", "parent_type": "Package"})

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_16_state_machines_come_with_a_region(self):
        """B12 (D-030): a StateMachine is created with one Region; states and initial pseudostates go in a Region."""
        machine = self.create_ok("StateMachine", "M", self.fresh_package())
        (region,) = self.query_all(parent_id=machine["id"])
        self.assertEqual((region["type"], region["name"]), ("Region", "M region"))
        state = self.create_ok("State", "S", region["id"])
        self.assertEqual(state["parent_id"], region["id"])
        initial = self.create_ok("InitialState", "start", region["id"])
        self.assertEqual(initial["type"], "Pseudostate")
        for token in ("State", "InitialState", "Pseudostate"):
            with self.subTest(token=token):
                self.assert_error(self.create(type=token, name="loose", parent_id=machine["id"]),
                                  "INVALID_PARENT_FOR_TYPE", details={"type": token, "parent_type": "StateMachine"})
        second = self.create_ok("Region", "second", machine["id"])
        self.assertEqual(sorted(r["id"] for r in self.query_all(parent_id=machine["id"], type="Region")),
                         sorted([region["id"], second["id"]]))

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_02a_no_supported_token_is_rejected_as_unsupported(self):
        root = self.root_id()
        for token in SUPPORTED_TYPES:
            with self.subTest(token=token):
                resp = self.create(type=token, name=unique(), parent_id=root)
                body = self.assert_envelope(resp)
                code = (body.get("error") or {}).get("code")
                self.assertNotIn(code, ("UNSUPPORTED_TYPE", "INTERNAL_ERROR"), body)

    @needs("uml-project", "sysml-project")
    def test_t_elm_001_02b_other_tokens_are_unsupported(self):
        root = self.root_id()
        for token in ("Widget", "block", "BLOCK", "Package ", "uml:Class"):
            with self.subTest(token=token):
                resp = self.create(type=token, name=unique(), parent_id=root)
                self.assert_error(resp, "UNSUPPORTED_TYPE", details={"type": token})

    @needs("uml-project", mutates=True)
    def test_t_elm_001_03_sysml_types_without_the_profile_are_refused(self):
        root = self.root_id()
        for token in SYSML_TYPES:
            with self.subTest(token=token):
                resp = self.create(type=token, name=unique(), parent_id=root)
                self.assert_error(resp, "REQUIRED_PROFILE_MISSING", details={"stereotype": token})

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_elm_001_17_parents_beyond_the_first_eleven(self):
        pkg = self.fresh_package("par")
        enum = self.create_ok("Enumeration", "E", pkg)["id"]
        self.create_ok("Property", "p", enum)
        machine = self.create_ok("StateMachine", "M", pkg)["id"]
        (region,) = self.query_all(parent_id=machine)
        state = self.create_ok("State", "S", region["id"])["id"]
        inner = self.create_ok("Region", "inner", state)["id"]
        self.create_ok("State", "N", inner)
        self.create_ok("Pseudostate", "start", inner)
        for type_, parent, parent_type in (("Class", enum, "Enumeration"), ("State", state, "State"), ("Pseudostate", state, "State")):
            with self.subTest(type=type_, parent=parent_type):
                self.assert_error(self.create(type=type_, name=unique(), parent_id=parent), "INVALID_PARENT_FOR_TYPE",
                                  details={"type": type_, "parent_type": parent_type})

    @needs("uml-project", "sysml-project")
    def test_t_elm_001_04_unknown_parent(self):
        missing = "no-such-element-" + uuid.uuid4().hex
        resp = self.create(type="Class", name=unique(), parent_id=missing)
        self.assert_error(resp, "PARENT_NOT_FOUND", details={"parent_id": missing})

    @needs()
    def test_t_elm_001_09_invalid_requests(self):
        ok = {"type": "Class", "name": "n", "parent_id": "p"}
        cases = [
            ("not json", b"not json", {"reason": "not_a_json_object"}),
            ("json array", b"[]", {"reason": "not_a_json_object"}),
            ("unknown field", {**ok, "extra": 1}, {"field": "extra", "reason": "unknown"}),
            ("first unknown field alphabetically", {**ok, "zz": 1, "aa": 2}, {"field": "aa", "reason": "unknown"}),
            ("missing type", {"name": "n", "parent_id": "p"}, {"field": "type", "reason": "missing"}),
            ("missing name", {"type": "Class", "parent_id": "p"}, {"field": "name", "reason": "missing"}),
            ("missing parent_id", {"type": "Class", "name": "n"}, {"field": "parent_id", "reason": "missing"}),
            ("type not a string", {**ok, "type": 5}, {"field": "type", "reason": "wrong_type"}),
            ("blank type", {**ok, "type": ""}, {"field": "type", "reason": "blank"}),
            ("blank name", {**ok, "name": "   "}, {"field": "name", "reason": "blank"}),
            ("metaclasses on a Class", {**ok, "metaclasses": ["Class"]},
             {"field": "metaclasses", "reason": "not_allowed"}),
            ("metaclasses not an array", {**ok, "type": "Stereotype", "metaclasses": "Class"},
             {"field": "metaclasses", "reason": "wrong_type"}),
        ]
        for label, body, details in cases:
            with self.subTest(case=label):
                resp = self.post(PATH, raw=body) if isinstance(body, bytes) else self.post(PATH, body)
                self.assert_error(resp, "INVALID_REQUEST", details=details)

    @needs("no-project")
    def test_t_elm_001_10a_no_project_is_a_409(self):
        self.assert_error(self.create(type="Class", name=unique(), parent_id="p"), "NO_ACTIVE_PROJECT", details={})

    @needs("uml-project", "sysml-project")
    def test_t_elm_001_10b_type_is_checked_before_parent(self):
        resp = self.create(type="Widget", name=unique(), parent_id="missing-" + uuid.uuid4().hex)
        self.assert_error(resp, "UNSUPPORTED_TYPE", details={"type": "Widget"})

    @needs("uml-project")
    def test_t_elm_001_10c_parent_is_checked_before_the_profile(self):
        missing = "missing-" + uuid.uuid4().hex
        resp = self.create(type="Block", name=unique(), parent_id=missing)
        self.assert_error(resp, "PARENT_NOT_FOUND", details={"parent_id": missing})

    @needs("no-project")
    def test_t_elm_001_10d_validation_precedes_the_project_check(self):
        resp = self.create(type="Class", parent_id="p")
        self.assert_error(resp, "INVALID_REQUEST", details={"field": "name", "reason": "missing"})
