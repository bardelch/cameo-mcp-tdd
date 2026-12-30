"""CL-SPC-001, CL-SPC-002, CL-STR-001 and CL-STR-002: read and change what exists (Phase 3, api_version 3)."""
from contract_constants import PROPERTIES, PROPERTIES_BY_API, SPECIFICATION_FIELDS, STEREOTYPE_FIELDS, SUPPORTED_TYPES

from .base import ConformanceCase, declared_api, needs

OPEN, SYSML = ("uml-project", "sysml-project"), "sysml-project"


def old(spec):
    """The properties of version 3; later versions add some (5.8.4)."""
    return {n: v for n, v in spec["properties"].items() if n in PROPERTIES}


class SpecificationTests(ConformanceCase):
    def attribute(self):
        """A package, a class C and its property p."""
        pkg = self.fresh_package("spc")
        cls = self.create_ok("Class", "C", pkg)["id"]
        return pkg, cls, self.create_ok("Property", "p", cls)["id"]

    @needs(*OPEN, mutates=True, api=3)
    def test_t_spc_001_01_every_property_of_the_type_is_listed(self):
        pkg, cls, prop = self.attribute()
        for element_id, type_ in ((pkg, "Package"), (cls, "Class"), (prop, "Property")):
            with self.subTest(type=type_):
                spec = self.specification(element_id)
                self.assertEqual(set(spec), set(SPECIFICATION_FIELDS))
                element = self.assert_ok(self.get_element(element_id))
                self.assertEqual({k: spec[k] for k in ("id", "type", "name")}, {k: element[k] for k in ("id", "type", "name")})
                self.assertEqual(set(spec["properties"]), {n for n, (_, types) in PROPERTIES_BY_API[declared_api()].items() if type_ in types})
                self.assertIsNone(spec["documentation"])
        self.assertEqual(old(self.specification(prop)), {
            "aggregation": "none", "is_derived": False, "is_read_only": False, "lower": 1, "type_id": None, "upper": 1})

    @needs(*OPEN, mutates=True, api=3)
    def test_t_spc_001_02_a_composition_part_is_typed_and_composite(self):
        pkg = self.fresh_package("spc")
        whole, part = (self.create_ok("Class", n, pkg)["id"] for n in ("Vehicle", "Engine"))
        rel = self.assert_ok(self.relate(type="Composition", source_id=whole, target_id=part, part_name="engine"))
        properties = self.specification(rel["part_property_id"])["properties"]
        self.assertEqual((properties["type_id"], properties["aggregation"]), (part, "composite"))

    @needs(*OPEN, mutates=True, api=3)
    def test_t_spc_002_01_set_replies_with_the_new_specification(self):
        _, cls, prop = self.attribute()
        spec = self.assert_ok(self.set_spec(prop, name="speed", documentation="In m/s.\nNever negative.", properties={
            "type_id": cls, "lower": 0, "upper": "*", "aggregation": "shared", "is_read_only": True}))
        self.assertEqual((spec["name"], spec["documentation"]), ("speed", "In m/s.\nNever negative."))
        self.assertEqual(old(spec), {"aggregation": "shared", "is_derived": False, "is_read_only": True, "lower": 0,
                                              "type_id": cls, "upper": "*"})
        self.assertEqual(self.specification(prop), spec)
        cleared = self.assert_ok(self.set_spec(prop, documentation=None, properties={"type_id": None}))
        self.assertEqual((cleared["documentation"], cleared["properties"]["type_id"]), (None, None))
        self.assertEqual((cleared["name"], cleared["properties"]["upper"]), ("speed", "*"), "absent fields must not change")

    @needs(*OPEN, mutates=True, api=3)
    def test_t_spc_002_08_the_documentation_is_not_a_child(self):
        """Cameo keeps it in a Comment of its own; an ordinary Comment, even with the same text, stays a child."""
        pkg, cls, prop = self.attribute()
        note = self.create_ok("Comment", "n", cls)["id"]
        self.assert_ok(self.set_spec(note, properties={"body": "Same text."}))
        self.assertIsNone(self.specification(cls)["documentation"])
        self.assertEqual(self.assert_ok(self.set_spec(cls, documentation="Same text."))["documentation"], "Same text.")
        self.assertEqual({i["id"] for i in self.query_all(parent_id=cls)}, {prop, note})
        self.assertEqual([i["child_count"] for i in self.query_all(parent_id=pkg)], [2])
        self.assertEqual(self.assert_ok(self.delete(cls))["count"], 3)
        self.assertEqual(self.assert_ok(self.delete(note, {"allow_write": True}))["deleted_count"], 1)
        self.assertEqual(self.specification(cls)["documentation"], "Same text.")

    @needs(*OPEN, mutates=True, api=3)
    def test_t_spc_002_02_a_rename_changes_nothing_else(self):
        machine = self.create_ok("StateMachine", "M", self.fresh_package("spc"))["id"]
        (region,) = self.query_all(parent_id=machine)
        self.assert_ok(self.set_spec(machine, name="Engine control"))
        self.assertEqual(self.assert_ok(self.get_element(machine))["name"], "Engine control")
        self.assertEqual(self.query_all(parent_id=machine), [region])

    @needs(*OPEN, mutates=True, api=3)
    def test_t_spc_002_03_a_refused_change_changes_nothing(self):
        pkg, cls, prop = self.attribute()
        before = self.specification(prop)
        cases = [
            ({"lower": 2}, "INVALID_VALUE", {"name": "lower", "reason": "above_upper"}),
            ({"lower": 5, "upper": 4}, "INVALID_VALUE", {"name": "lower", "reason": "above_upper"}),
            ({"type_id": "nope"}, "INVALID_VALUE", {"name": "type_id", "reason": "not_found"}),
            ({"type_id": pkg}, "INVALID_VALUE", {"name": "type_id", "reason": "wrong_element_type"}),
            ({"is_abstract": True, "upper": 3}, "NOT_APPLICABLE", {"type": "Property", "name": "is_abstract"}),
        ]
        for properties, code, details in cases:
            with self.subTest(properties=properties):
                self.assert_error(self.set_spec(prop, name="changed", documentation="changed", properties=properties), code, details)
                self.assertEqual(self.specification(prop), before)

    @needs(*OPEN, mutates=True, api=3, on="runnable_text")
    def test_t_spc_002_04_references_text_and_metaclasses(self):
        pkg, cls, _ = self.attribute()
        case = self.create_ok("UseCase", "U", pkg)["id"]
        other = self.create_ok("Class", "D", pkg)["id"]
        for ids in ([other, cls, other], [cls], []):
            spec = self.assert_ok(self.set_spec(case, properties={"subject_ids": ids}))
            self.assertEqual(spec["properties"]["subject_ids"], sorted(set(ids)))
        rule = self.create_ok("Constraint", "R", cls)["id"]
        self.assertEqual(self.assert_ok(self.set_spec(rule, properties={"expression": "p > 0"}))["properties"], {"expression": "p > 0"})
        note = self.create_ok("Comment", "n", pkg)["id"]
        self.assertEqual(self.assert_ok(self.set_spec(note, properties={"body": "Check this"}))["properties"], {"body": "Check this"})
        self.assert_error(self.set_spec(note, name="x"), "NOT_APPLICABLE", details={"type": "Comment", "name": "name"})
        stereotype = self.create_ok("Stereotype", "S", self.create_ok("Profile", "P", pkg)["id"])["id"]
        spec = self.assert_ok(self.set_spec(stereotype, properties={"metaclasses": ["Property", "Class", "Class"]}))
        self.assertEqual(spec["properties"], {"metaclasses": ["Class", "Property"]})
        self.assert_error(self.set_spec(stereotype, properties={"metaclasses": ["Gadget"]}), "INVALID_VALUE",
                          details={"name": "metaclasses", "reason": "not_found"})

    @needs(api=3)
    def test_t_spc_002_05_invalid_requests(self):
        p = lambda **properties: {"properties": properties}  # noqa: E731
        cases = [
            ({}, {"reason": "nothing_to_set"}), (p(), {"reason": "nothing_to_set"}),
            ({"title": "x"}, {"field": "title", "reason": "unknown"}), ({"name": " "}, {"field": "name", "reason": "blank"}),
            ({"documentation": ""}, {"field": "documentation", "reason": "blank"}),
            ({"properties": []}, {"field": "properties", "reason": "wrong_type"}),
            (p(speed=1, colour="red", lower="1"), {"field": "properties.colour", "reason": "unknown"}),
            (p(upper=0, lower="1"), {"field": "properties.lower", "reason": "wrong_type"}),
            (p(lower=True), {"field": "properties.lower", "reason": "wrong_type"}),
            (p(lower=-1), {"field": "properties.lower", "reason": "out_of_range"}),
            (p(upper=2 ** 31), {"field": "properties.upper", "reason": "out_of_range"}),
            (p(upper="many"), {"field": "properties.upper", "reason": "out_of_range"}),
            (p(aggregation="Composite"), {"field": "properties.aggregation", "reason": "not_allowed"}),
            (p(is_abstract="true"), {"field": "properties.is_abstract", "reason": "wrong_type"}),
            (p(is_abstract=None), {"field": "properties.is_abstract", "reason": "wrong_type"}),
            (p(subject_ids="a"), {"field": "properties.subject_ids", "reason": "wrong_type"}),
            (p(body="  "), {"field": "properties.body", "reason": "blank"}),
        ]
        for body, details in cases:
            with self.subTest(body=body):
                self.assert_error(self.set_spec("any", **body), "INVALID_REQUEST", details=details)

    @needs(*OPEN, api=3)
    def test_t_spc_002_06_unknown_elements(self):
        self.assert_error(self.get("/api/v1/elements/nope/specification"), "ELEMENT_NOT_FOUND", details={"id": "nope"})
        self.assert_error(self.set_spec("nope", name="x"), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    @needs("no-project", api=3)
    def test_t_spc_002_07_no_project_on_every_phase_3_route(self):
        e = "/api/v1/elements/x/"
        for resp in (self.get(e + "specification"), self.set_spec("x", name="n"), self.stereotype("x", stereotype="Block"),
                     self.post(e + "profiles", {"profile_id": "p"}), self.get("/api/v1/transitions/x"),
                     self.post("/api/v1/transitions/x", {"guard": "g"}), self.get("/api/v1/states/x/behaviors"),
                     self.post("/api/v1/states/x/behaviors", {"entry": None}),
                     self.post("/api/v1/elements/tree", {"root_id": "x"}), self.post("/api/v1/project/save", {})):
            self.assert_error(resp, "NO_ACTIVE_PROJECT", details={})


class StereotypeTests(ConformanceCase):
    def values(self, spec, name):
        (entry,) = [s for s in spec["stereotypes"] if s["name"] == name]
        self.assertEqual(set(entry), set(STEREOTYPE_FIELDS))
        self.assertEqual(entry["profile"], "SysML")
        return entry["values"]

    @needs(SYSML, mutates=True, api=3)
    def test_t_str_001_01_applying_block_makes_a_block(self):
        cls = self.create_ok("Class", "C", self.fresh_package("str"))["id"]
        spec = self.assert_ok(self.stereotype(cls, stereotype="Block"))
        self.assertEqual(spec["type"], "Block")
        self.values(spec, "Block")
        element = self.assert_ok(self.get_element(cls))
        self.assertEqual((element["type"], element["applied_stereotypes"]), ("Block", ["Block"]))
        self.assertEqual(self.assert_ok(self.stereotype(cls, stereotype="Block")), spec, "applying again changes nothing")

    @needs(SYSML, mutates=True, api=3)
    def test_t_str_001_02_requirement_id_and_text(self):
        req = self.create_ok("Requirement", "Stop", self.fresh_package("str"))["id"]
        text = "The vehicle shall stop within 40 m."
        spec = self.assert_ok(self.stereotype(req, stereotype="Requirement", profile="SysML", values={"Id": "R-1", "Text": text}))
        got = self.values(spec, "Requirement")
        self.assertEqual((got["Id"], got["Text"]), ("R-1", text))
        self.assertEqual(self.specification(req), spec)
        spec = self.assert_ok(self.stereotype(req, stereotype="Requirement", values={"Id": "R-2"}))
        self.assertEqual(self.values(spec, "Requirement")["Text"], text, "a tag that is not named must not change")

    @needs(SYSML, mutates=True, api=3)
    def test_t_str_001_03_stereotypes_that_do_not_fit(self):
        pkg = self.fresh_package("str")
        block = self.create_ok("Block", "B", pkg)["id"]
        for element_id, name, type_ in ((pkg, "Block", "Package"), (block, "Requirement", "Block")):
            with self.subTest(name=name):
                before = self.specification(element_id)
                self.assert_error(self.stereotype(element_id, stereotype=name), "NOT_APPLICABLE", details={"type": type_, "name": name})
                self.assertEqual(self.specification(element_id), before)

    @needs(SYSML, mutates=True, api=3)
    def test_t_str_001_04_bad_tag_values_change_nothing(self):
        pkg = self.fresh_package("str")
        req = self.create_ok("Requirement", "R", pkg)["id"]
        cls = self.create_ok("Block", "B", pkg)["id"]
        flow = self.create_ok("FlowProperty", "f", cls)["id"]
        for element_id, name, values, details in (
                (req, "Requirement", {"Id": "X", "Txt": "x"}, {"name": "Txt", "reason": "unknown_tag"}),
                (req, "Requirement", {"Id": "X", "Text": 5}, {"name": "Text", "reason": "wrong_type"}),
                (flow, "FlowProperty", {"direction": "up"}, {"name": "direction", "reason": "unknown_literal"})):
            with self.subTest(values=values):
                before = self.specification(element_id)
                self.assert_error(self.stereotype(element_id, stereotype=name, values=values), "INVALID_VALUE", details=details)
                self.assertEqual(self.specification(element_id), before)
        spec = self.assert_ok(self.stereotype(flow, stereotype="FlowProperty", values={"direction": "out"}))
        self.assertEqual(self.values(spec, "FlowProperty")["direction"], "out")

    @needs(*OPEN, mutates=True, api=3)
    def test_t_str_001_05_unknown_stereotypes(self):
        cls = self.create_ok("Class", "C", self.fresh_package("str"))["id"]
        self.assert_error(self.stereotype(cls, stereotype="NoSuchThing"), "STEREOTYPE_NOT_FOUND",
                          details={"stereotype": "NoSuchThing", "profile": None})
        self.assert_error(self.stereotype(cls, stereotype="Block", profile="NoSuchProfile"), "STEREOTYPE_NOT_FOUND",
                          details={"stereotype": "Block", "profile": "NoSuchProfile"})

    @needs(SYSML, mutates=True, api=3)
    def test_t_str_001_08_an_id_given_with_the_stereotype_is_kept(self):
        """Cameo numbers a new Requirement when the session that made it one closes, over any Id set in that session."""
        cls = self.create_ok("Class", "Stop", self.fresh_package("str"))["id"]
        spec = self.assert_ok(self.stereotype(cls, stereotype="Requirement", values={"Id": "R-1", "Text": "It shall stop."}))
        got = self.values(spec, "Requirement")
        self.assertEqual((got["Id"], got["Text"]), ("R-1", "It shall stop."))
        self.assertEqual(self.specification(cls), spec)

    @needs(SYSML, mutates=True, api=3)
    def test_t_str_001_09_tagged_values_are_not_child_elements(self):
        pkg = self.fresh_package("str")
        req = self.create_ok("Requirement", "Stop", pkg)["id"]
        self.assert_ok(self.stereotype(req, stereotype="Requirement", values={"Id": "R-1", "Text": "It shall stop."}))
        self.assertEqual(self.query_all(parent_id=req), [])
        self.assertEqual([i["child_count"] for i in self.query_all(parent_id=pkg)], [0])
        self.assertEqual([i["id"] for i in self.assert_ok(self.post("/api/v1/elements/tree", {"root_id": pkg}))["items"]], [pkg, req])
        self.assertEqual(self.assert_ok(self.delete(req))["count"], 1)
        self.assertEqual(self.assert_ok(self.delete(req, {"allow_write": True}))["deleted_count"], 1)

    @needs(SYSML, mutates=True, api=3)
    def test_t_str_001_10_a_sysml_type_needs_its_own_base_type(self):
        """Cameo itself would accept all of these; the element would then lose the type it reports."""
        pkg = self.fresh_package("str")
        cls = self.create_ok("Class", "C", pkg)["id"]
        for type_, parent, names in (("Activity", pkg, ("Block", "Requirement", "InterfaceBlock", "ConstraintBlock")),
                                     ("Enumeration", pkg, ("ValueType",)), ("Port", cls, ("FlowProperty",))):
            element_id = self.create_ok(type_, "x " + type_, parent)["id"]
            before = self.specification(element_id)
            for name in names:
                with self.subTest(type=type_, name=name):
                    self.assert_error(self.stereotype(element_id, stereotype=name), "NOT_APPLICABLE", details={"type": type_, "name": name})
                    self.assertEqual(self.specification(element_id), before)

    @needs("uml-project", mutates=True, api=3)
    def test_t_str_001_06_block_without_sysml(self):
        cls = self.create_ok("Class", "C", self.fresh_package("str"))["id"]
        self.assert_error(self.stereotype(cls, stereotype="Block"), "STEREOTYPE_NOT_FOUND", details={"stereotype": "Block", "profile": None})

    @needs(api=3)
    def test_t_str_001_07_invalid_requests(self):
        for body, field, reason in (({}, "stereotype", "missing"), ({"stereotype": "S", "profile": None}, "profile", "wrong_type"),
                                    ({"stereotype": "S", "values": []}, "values", "wrong_type"), ({"stereotype": "S", "tag": 1}, "tag", "unknown")):
            with self.subTest(body=body):
                self.assert_error(self.stereotype("any", **body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs(*OPEN, mutates=True, api=3)
    def test_t_str_002_01_apply_a_profile(self):
        pkg = self.fresh_package("prf")
        profile = self.create_ok("Profile", "P", pkg)["id"]
        user = self.create_ok("Package", "User", pkg)["id"]
        cls = self.create_ok("Class", "C", pkg)["id"]
        path = "/api/v1/elements/{}/profiles"
        for _ in range(2):                                          # applying again changes nothing
            self.assertEqual(self.assert_ok(self.post(path.format(self.quoted(user)), {"profile_id": profile})),
                             {"id": user, "applied_profile_ids": [profile]})
        self.assert_error(self.post(path.format(self.quoted(cls)), {"profile_id": profile}), "NOT_APPLICABLE",
                          details={"type": "Class", "name": "profile_id"})
        for bad, reason in (("nope", "not_found"), (cls, "wrong_element_type")):
            self.assert_error(self.post(path.format(self.quoted(user)), {"profile_id": bad}), "INVALID_VALUE",
                              details={"name": "profile_id", "reason": reason})


    @needs(*OPEN, mutates=True, api=3)
    def test_t_str_002_02_what_cameo_adds_to_a_profile_is_not_a_child(self):
        """A PackageImport in the profile, an Extension and base_Class in the stereotype, a ProfileApplication in the package."""
        pkg = self.fresh_package("prf")
        profile = self.create_ok("Profile", "P", pkg)["id"]
        stereotype = self.create_ok("Stereotype", "S", profile)["id"]
        self.assert_ok(self.set_spec(stereotype, properties={"metaclasses": ["Class"]}))
        user = self.create_ok("Package", "User", pkg)["id"]
        self.assert_ok(self.post(f"/api/v1/elements/{self.quoted(user)}/profiles", {"profile_id": profile}))
        self.assertEqual([i["id"] for i in self.query_all(parent_id=profile)], [stereotype])
        self.assertEqual((self.query_all(parent_id=stereotype), self.query_all(parent_id=user)), ([], []))
        tree = self.assert_ok(self.post("/api/v1/elements/tree", {"root_id": pkg, "depth": 5}))["items"]
        self.assertEqual({i["id"]: i["child_count"] for i in tree}, {pkg: 2, profile: 1, stereotype: 0, user: 0})
        self.assertEqual(self.assert_ok(self.delete(pkg))["count"], 4)


class CatalogueTests(ConformanceCase):
    @needs(*OPEN, api=3)
    def test_t_spc_001_03_the_table_names_only_known_types(self):
        for name, (_, types) in PROPERTIES.items():
            self.assertLessEqual(types, set(SUPPORTED_TYPES), name)
