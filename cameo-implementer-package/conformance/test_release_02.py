"""Release 0.2 (api_version 6, contract 5.8): search, five more relationships, more properties, details, profiles, and
checking without writing."""
from contract_constants import (CHECK_ONLY_FIELDS, CONDITIONS, DETAIL_FIELDS, DETAIL_KINDS, DETAIL_TEXT_MAX, DETAIL_VALUES_MAX,
                                DETAILS_FIELDS, NEW_TYPES_V6, PROFILE_FIELDS, PROPERTIES_V6, REFUSED_EXAMPLES,
                                QUERY_ITEM_FIELDS, RELATIONSHIP_FIELDS_BY_API, RUNNABLE_TEXT, STEREOTYPE_ITEM_FIELDS, SYSML_TYPES,
                                TAG_FIELDS, TAG_KINDS, VISIBILITIES)

from .base import ConformanceCase, declared_api, needs
from .test_trace import RelatedCase

SYSML = "sysml-project"
ANY = (SYSML, "uml-project")
SEARCH, PROFILES, STEREOTYPES = "/api/v1/elements/search/query", "/api/v1/profiles/query", "/api/v1/stereotypes/query"
RELATED = "/api/v1/relationships/query"


class SearchTests(RelatedCase):
    def search(self, **body):
        """Every page. One may be short or empty while there is more (CL-ELM-004 B5)."""
        items, cursor = [], None
        for _ in range(10000):
            page = self.assert_ok(self.post(SEARCH, {**body, **({"cursor": cursor} if cursor else {})}))
            self.assertEqual(set(page), {"items", "next_cursor"})
            self.assertLessEqual(len(page["items"]), body.get("limit", 100))
            items += page["items"]
            cursor = page["next_cursor"]
            if cursor is None:
                return items
        self.fail("paging did not terminate")

    def garden(self):
        """pkg > Engine room > (engine, Pump > ENGINES), Other."""
        pkg = self.fresh_package("search")
        room = self.create_ok("Package", "Engine room", pkg)["id"]
        engine = self.create_ok("Class", "engine", room)["id"]
        pump = self.create_ok("Class", "Pump", room)["id"]
        deep = self.create_ok("Property", "ENGINES", pump)["id"]
        other = self.create_ok("Class", "Other", pkg)["id"]
        return pkg, room, engine, pump, deep, other

    @needs(*ANY, mutates=True, api=6)
    def test_t_elm_004_01_part_of_a_name_at_any_depth(self):
        pkg, room, engine, _, deep, _ = self.garden()
        found = self.search(root_id=pkg, name_contains="eNgInE")
        self.assertEqual([i["id"] for i in found], [room, engine, deep])                       # B2, B3
        for item in found:
            self.assertEqual(set(item), set(QUERY_ITEM_FIELDS))
            self.assertEqual({k: v for k, v in item.items() if k != "child_count"}, self.assert_ok(self.get_element(item["id"])))
        self.assertEqual([i["child_count"] for i in found], [2, 0, 0])
        self.assertEqual([i["id"] for i in self.search(root_id=room, name_contains="Engine")], [room, engine, deep])
        self.assertEqual(self.search(root_id=pkg, name_contains="engine*"), [], "the text is no pattern")

    @needs(*ANY, mutates=True, api=6)
    def test_t_elm_004_02_filters_are_combined(self):
        pkg, room, engine, pump, deep, other = self.garden()
        ids = lambda **body: [i["id"] for i in self.search(root_id=pkg, **body)]  # noqa: E731
        self.assertEqual(ids(type="Class"), [engine, pump, other])
        self.assertEqual(ids(type="Class", name_contains="p"), [pump])
        self.assertEqual(ids(type="class"), [])
        self.assertEqual(ids(type="Class", stereotype="Nobody has this"), [])
        note = self.create_ok("Comment", "engine note", pkg)["id"]
        self.assertNotIn(note, ids(name_contains="engine"))                                     # it has no name

    @needs(*ANY, mutates=True, api=6)
    def test_t_elm_004_03_the_whole_model_and_paging(self):
        import uuid
        pkg, tag = self.fresh_package("search"), uuid.uuid4().hex[:10]
        made = [self.create_ok("Class", f"{tag} \u00c9t\u00e9 {n}", pkg)["id"] for n in range(5)]
        self.assertEqual([i["id"] for i in self.search(name_contains=tag)], made)               # B1: the root by default
        for limit in (1, 2, 5):
            with self.subTest(limit=limit):
                self.assertEqual([i["id"] for i in self.search(name_contains=tag.upper() + " \u00e9T\u00c9", limit=limit)], made)

        way = self.create_ok("Class", "\u039f\u0394\u039f\u03a3", pkg)["id"]          # a capital sigma at the end of a word
        self.assertEqual([i["id"] for i in self.search(root_id=pkg, name_contains="\u03b4\u03bf\u03c3")], [way], "letter by letter")

    @needs(*ANY, mutates=True, api=6)
    def test_t_elm_004_04_cursors(self):
        pkg, *_ = self.garden()
        first = self.assert_ok(self.post(SEARCH, {"root_id": pkg, "name_contains": "engine", "limit": 1}))
        cursor = first["next_cursor"]
        self.assertIsNotNone(cursor)
        for body in ({"root_id": pkg, "name_contains": "pump", "cursor": cursor}, {"name_contains": "engine", "cursor": cursor},
                     {"root_id": pkg, "name_contains": "engine", "include_used": True, "cursor": cursor},
                     {"root_id": pkg, "name_contains": "engine", "cursor": "made up"}):
            with self.subTest(body=body):
                self.assert_error(self.post(SEARCH, body), "INVALID_REQUEST", details={"field": "cursor", "reason": "invalid"})

    @needs(api=6)
    def test_t_elm_004_05_invalid_requests(self):
        ok = {"name_contains": "x"}
        for body, field, reason in (
                ({**ok, "name": "x"}, "name", "unknown"), ({**ok, "root_id": 1}, "root_id", "wrong_type"),
                ({"name_contains": " "}, "name_contains", "blank"), ({"type": None}, "type", "wrong_type"),
                ({"stereotype": ""}, "stereotype", "blank"), ({**ok, "include_used": "yes"}, "include_used", "wrong_type"),
                ({**ok, "limit": 501}, "limit", "out_of_range"), ({**ok, "cursor": 3}, "cursor", "wrong_type")):
            with self.subTest(body=body):
                self.assert_error(self.post(SEARCH, body), "INVALID_REQUEST", details={"field": field, "reason": reason})
        for body in ({}, {"root_id": "x", "limit": 5}):
            self.assert_error(self.post(SEARCH, body), "INVALID_REQUEST", details={"reason": "nothing_to_search"})

    @needs(*ANY, api=6)
    def test_t_elm_004_06_unknown_root(self):
        self.assert_error(self.post(SEARCH, {"root_id": "nope", "type": "Class"}), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    @needs("no-project", api=6)
    def test_t_elm_004_07_no_project(self):
        for path, body in ((SEARCH, {"type": "Class"}), (PROFILES, {}), (STEREOTYPES, {})):
            self.assert_error(self.post(path, body), "NO_ACTIVE_PROJECT", details={})
        self.assert_error(self.get("/api/v1/elements/x/details"), "NO_ACTIVE_PROJECT", details={})


class RelationshipTests(RelatedCase):
    def expect(self, rel, **fields):
        whole = {**dict.fromkeys(RELATIONSHIP_FIELDS_BY_API[declared_api()]), **fields}         # what a type has no use for is null
        del whole["id"]
        self.assertIsInstance(rel.get("id"), str)
        self.assertEqual({k: v for k, v in rel.items() if k != "id"}, whole)
        found = self.pages(RELATED, {"element_id": fields["target_id"], "direction": "in", "type": fields["type"]})
        self.assertIn(rel, found)

    @needs(*ANY, mutates=True, api=6)
    def test_t_rel_005_01_an_association_owns_both_ends(self):
        pkg = self.fresh_package("assoc")
        actor, case = self.make(pkg, ("Actor", "Driver"), ("UseCase", "Start car"))
        rel = self.related("Association", actor, case)
        self.expect(rel, type="Association", name="A_driver_start car", parent_id=pkg, source_id=actor, target_id=case,
                    target_end_id=rel["target_end_id"])
        self.assertEqual(self.assert_ok(self.get_element(rel["id"]))["type"], "Association")
        ends = self.query_all(parent_id=rel["id"])
        self.assertEqual([(e["type"], e["name"]) for e in ends], [("Property", "driver"), ("Property", "start car")])
        self.assertEqual(ends[1]["id"], rel["target_end_id"])
        self.assertEqual([self.specification(e["id"])["properties"]["type_id"] for e in ends], [actor, case])
        self.assertEqual((self.query_all(parent_id=actor), self.query_all(parent_id=case)), ([], []))

    @needs(*ANY, mutates=True, api=6)
    def test_t_rel_005_02_a_directed_association_gives_the_source_a_property(self):
        pkg = self.fresh_package("assoc")
        car, garage = self.make(pkg, (self.block_type(), "Car"), (self.block_type(), "Garage"))
        rel = self.assert_ok(self.relate(type="DirectedAssociation", source_id=car, target_id=garage, end_name="home", name="parks in"))
        self.expect(rel, type="DirectedAssociation", name="parks in", parent_id=pkg, source_id=car, target_id=garage,
                    target_end_id=rel["target_end_id"])
        self.assertEqual([(e["id"], e["name"]) for e in self.query_all(parent_id=car)], [(rel["target_end_id"], "home")])
        properties = self.specification(rel["target_end_id"])["properties"]
        self.assertEqual((properties["type_id"], properties["aggregation"]), (garage, "none"))
        self.assertEqual([e["name"] for e in self.query_all(parent_id=rel["id"])], ["car"])

    @needs(*ANY, mutates=True, api=6)
    def test_t_rel_005_10_the_source_loses_the_property_again(self):
        """CL-ELM-003 B3: also between two Blocks, where a Composition would leave it."""
        for piece in ("id", "target_id"):
            with self.subTest(deleting=piece):
                pkg = self.fresh_package("assoc")
                car, garage = self.make(pkg, (self.block_type(), "Car"), (self.block_type(), "Garage"))
                rel = self.assert_ok(self.relate(type="DirectedAssociation", source_id=car, target_id=garage, end_name="home"))
                listed = [w["id"] for w in self.assert_ok(self.delete(rel[piece]))["would_delete"]]
                self.assertEqual(listed[0], rel[piece])
                self.assertLessEqual({rel["id"], rel["target_end_id"]}, set(listed))
                self.assertEqual(self.assert_ok(self.delete(rel[piece], {"allow_write": True}))["deleted_count"], len(listed))
                self.assertEqual(self.query_all(parent_id=car), [])

    @needs(*ANY, mutates=True, api=6)
    def test_t_rel_005_03_ends_that_make_no_sense(self):
        pkg = self.fresh_package("assoc")
        cls, actor, case, state = self.make(pkg, ("Class", "C"), ("Actor", "A"), ("UseCase", "U"), ("StateMachine", "M"))
        self.refused("Association", cls, state, "Class", "StateMachine", "type")
        self.refused("DirectedAssociation", actor, case, "Actor", "UseCase", "type")
        self.refused("DirectedAssociation", case, cls, "UseCase", "Class", "type")
        self.refused("Include", actor, case, "Actor", "UseCase", "type")
        self.refused("Extend", case, cls, "UseCase", "Class", "type")
        self.refused("Dependency", cls, cls, "Class", "Class", "cycle")
        self.refused("Extend", case, case, "UseCase", "UseCase", "cycle")
        self.assertEqual(len(self.query_all(parent_id=pkg)), 4)
        self.assertEqual(self.query_all(parent_id=case), [])

    @needs(*ANY, mutates=True, api=6)
    def test_t_rel_005_04_a_dependency(self):
        pkg = self.fresh_package("dep")
        cls, port = self.make(pkg, ("Class", "Client"), ("Interface", "Service"))
        rel = self.related("Dependency", cls, port)
        self.expect(rel, type="Dependency", name="Client to Service", parent_id=pkg, source_id=cls, target_id=port)
        self.assertEqual(self.assert_ok(self.get_element(rel["id"]))["type"], "Dependency")
        self.goes_too(port, rel["id"])

    @needs(*ANY, mutates=True, api=6)
    def test_t_rel_005_05_a_name_of_the_client_s_choice(self):
        pkg = self.fresh_package("named")
        a, b = self.make(pkg, ("Class", "A"), ("Class", "B"))
        for body in ({"type": "Dependency"}, {"type": "Association"}, {"type": "Composition", "part_name": "b"}):
            with self.subTest(type=body["type"]):
                rel = self.assert_ok(self.relate(source_id=a, target_id=b, name="  My \u00fcber name ", **body))
                self.assertEqual(rel["name"], "  My \u00fcber name ")
                self.assertEqual(self.assert_ok(self.get_element(rel["id"]))["name"], rel["name"])
        self.assertEqual(rel["target_end_id"], rel["part_property_id"])                         # a Composition's part

    @needs(api=6)
    def test_t_rel_005_06_invalid_requests(self):
        ends = {"source_id": "a", "target_id": "b"}
        for body, field, reason in (
                ({"type": "Generalization", "name": "x"}, "name", "not_allowed"), ({"type": "Dependency", "name": " "}, "name", "blank"),
                ({"type": "Dependency", "end_name": "x"}, "end_name", "not_allowed"), ({"type": "Association", "end_name": None}, "end_name", "wrong_type"),
                ({"type": "Transition", "guard": "x"}, "guard", "not_allowed"), ({"type": "ControlFlow", "guard": None}, "guard", "wrong_type"),
                ({"type": "Association", "part_name": "x"}, "part_name", "not_allowed"), ({"type": "Include", "ends": "x"}, "ends", "unknown")):
            with self.subTest(body=body):
                self.assert_error(self.relate(**ends, **body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs(*ANY, mutates=True, api=6)
    def test_t_rel_006_01_include_and_extend(self):
        pkg = self.fresh_package("cases")
        buy, pay, refund = self.make(pkg, ("UseCase", "Buy"), ("UseCase", "Pay"), ("UseCase", "Refund"))
        include, extend = self.related("Include", buy, pay), self.related("Extend", refund, buy)
        self.expect(include, type="Include", name="Buy to Pay", parent_id=buy, source_id=buy, target_id=pay)
        self.expect(extend, type="Extend", name="Refund to Buy", parent_id=refund, source_id=refund, target_id=buy)
        for rel in (include, extend):
            self.assertEqual(self.assert_ok(self.get_element(rel["id"]))["type"], rel["type"])
        children = [{i["id"] for i in self.query_all(parent_id=case)} for case in (buy, refund)]
        self.assertEqual(children, [{include["id"]}, {extend["id"]}], "B2: no extension point, and no condition")
        self.goes_too(pay, include["id"])

    @needs(*ANY, mutates=True, api=6)
    def test_t_rel_006_02_a_use_case_cannot_include_itself(self):
        a, b, c = self.make(self.fresh_package("cases"), *(("UseCase", n) for n in "abc"))
        self.related("Include", a, b)
        self.related("Include", b, c)
        self.refused("Include", a, a, "UseCase", "UseCase", "cycle")
        self.refused("Include", c, a, "UseCase", "UseCase", "cycle")
        self.related("Extend", c, a)                                                            # that is no circle of includes
        self.related("Extend", a, c)                                                            # and one of Extends is allowed

    @needs(*ANY, mutates=True, api=6, on=RUNNABLE_TEXT)
    def test_t_rel_007_01_a_flow_with_a_guard(self):
        activity = self.create_ok("Activity", "Drive", self.fresh_package("flow"))["id"]
        choice, act = self.make(activity, ("DecisionNode", "ready?"), ("OpaqueAction", "go"))
        rel = self.assert_ok(self.relate(type="ControlFlow", source_id=choice, target_id=act, name="yes", guard="speed > 0"))
        self.expect(rel, type="ControlFlow", name="yes", parent_id=activity, source_id=choice, target_id=act, guard="speed > 0")
        self.assertEqual(self.specification(rel["id"])["properties"], {"guard": "speed > 0"})
        self.assertEqual(self.assert_ok(self.set_spec(rel["id"], properties={"guard": None}))["properties"], {"guard": None})
        found, = self.pages(RELATED, {"element_id": act, "type": "ControlFlow"})
        self.assertIsNone(found["guard"])
        self.assertEqual([i["child_count"] for i in self.query_all(parent_id=activity, type="ControlFlow")], [0])

    @needs(*ANY, mutates=True, api=6)
    def test_t_ph6_001_a_use_case_model(self):
        """The exit scenario of release 0.2, without the conditions: they need a switch (T-SPC-003-02)."""
        pkg = self.fresh_package("shop")
        actor, buy, pay = self.make(pkg, ("Actor", "Customer"), ("UseCase", "Buy ticket"), ("UseCase", "Pay for ticket"))
        for kind, source, target in (("Association", actor, buy), ("Include", buy, pay)):
            self.related(kind, source, target)
        found = self.assert_ok(self.post(SEARCH, {"root_id": pkg, "name_contains": "TICKET", "type": "UseCase"}))["items"]
        self.assertEqual([i["id"] for i in found], [buy, pay])
        self.assertEqual(sorted(r["type"] for r in self.pages(RELATED, {"element_id": buy})), ["Association", "Include"])
        self.assert_ok(self.delete(pkg, {"allow_write": True}))
        self.assertEqual(self.assert_ok(self.post(SEARCH, {"name_contains": "Buy ticket", "type": "UseCase"}))["items"], [])


class PropertyTests(RelatedCase):
    @needs(*ANY, mutates=True, api=6)
    def test_t_spc_003_01_more_properties(self):
        pkg = self.fresh_package("spc6")
        cls, = self.make(pkg, ("Class", "C"))
        port, prop = self.make(cls, ("Port", "p"), ("Property", "q"))
        for element_id, type_ in ((cls, "Class"), (port, "Port"), (prop, "Property")):
            with self.subTest(type=type_):
                properties = self.specification(element_id)["properties"]
                self.assertEqual(set(properties), {n for n, (_, types) in PROPERTIES_V6.items() if type_ in types})
                self.assertIn(properties["visibility"], (None,) + VISIBILITIES)
        first = self.specification(port)["properties"]
        self.assertEqual({n: first[n] for n in ("is_behavior", "is_ordered", "is_service", "is_unique")},
                         {"is_behavior": False, "is_ordered": False, "is_service": True, "is_unique": True})
        wanted = {"is_behavior": True, "is_ordered": True, "is_service": False, "is_unique": False, "visibility": "protected"}
        self.assertEqual(self.assert_ok(self.set_spec(port, properties=wanted))["properties"], {**first, **wanted})
        self.assertEqual(self.specification(port)["properties"], {**first, **wanted})
        self.assert_error(self.set_spec(prop, properties={"is_service": True}), "NOT_APPLICABLE", details={"type": "Property", "name": "is_service"})
        self.assert_error(self.set_spec(pkg, properties={"visibility": "public"}), "NOT_APPLICABLE", details={"type": "Package", "name": "visibility"})

    @needs(*ANY, mutates=True, api=6)
    def test_t_spc_003_03_visibility_in_a_package(self):
        cls, = self.make(self.fresh_package("spc6"), ("Class", "C"))
        self.assertEqual(self.assert_ok(self.set_spec(cls, properties={"visibility": "private"}))["properties"]["visibility"], "private")
        for value in ("protected", "package"):
            self.assert_error(self.set_spec(cls, name="changed", properties={"visibility": value}), "INVALID_VALUE",
                              details={"name": "visibility", "reason": "not_in_package"})
        self.assertEqual(self.assert_ok(self.get_element(cls))["name"], "C")

    @needs(*ANY, mutates=True, api=6, on=RUNNABLE_TEXT)
    def test_t_spc_003_02_the_conditions_of_a_use_case(self):
        case, = self.make(self.fresh_package("spc6"), ("UseCase", "Withdraw"))
        self.assertEqual({n: self.specification(case)["properties"][n] for n in CONDITIONS}, dict.fromkeys(CONDITIONS))
        texts = {"pre_condition": "The card is valid", "post_condition": "Cash is out", "goal": "Get cash", "assumption": "Power is on"}
        spec = self.assert_ok(self.set_spec(case, properties=texts))
        self.assertEqual({n: spec["properties"][n] for n in CONDITIONS}, texts)
        held = self.query_all(parent_id=case, type="Constraint")
        self.assertEqual(sorted(c["name"] for c in held), sorted(CONDITIONS.values()))          # B3: ordinary Constraints
        by_name = {c["name"]: c["id"] for c in held}
        self.assertEqual(self.specification(by_name["Goal"])["properties"], {"expression": "Get cash"})
        self.assert_ok(self.set_spec(case, properties={"goal": "Get it fast", "assumption": None}))
        after = self.specification(case)["properties"]
        self.assertEqual({n: after[n] for n in CONDITIONS}, {**texts, "goal": "Get it fast", "assumption": None})
        self.assertEqual({c["name"]: c["id"] for c in self.query_all(parent_id=case, type="Constraint")}, by_name)   # B4

    @needs(*ANY, mutates=True, api=6)
    def test_t_spc_003_05_clearing_what_is_not_there_makes_nothing(self):
        case, = self.make(self.fresh_package("spc6"), ("UseCase", "Withdraw"))
        self.assert_ok(self.set_spec(case, properties={"goal": None}))                          # needs no switch either
        self.assertEqual(self.query_all(parent_id=case), [])

    @needs(api=6)
    def test_t_spc_003_04_invalid_requests(self):
        for name, value, reason in (("visibility", None, "wrong_type"), ("visibility", "Public", "not_allowed"), ("goal", " ", "blank"),
                                    ("pre_condition", 1, "wrong_type"), ("is_unique", "yes", "wrong_type"), ("guard", "", "blank")):
            with self.subTest(property=name, value=value):
                self.assert_error(self.set_spec("x", properties={name: value}), "INVALID_REQUEST",
                                  details={"field": "properties." + name, "reason": reason})

    @needs(*ANY, mutates=True, api=6, off=RUNNABLE_TEXT)
    def test_t_glb_004_05_guards_and_conditions_need_the_switch(self):
        """G-025. A refused request changes nothing, and clearing needs no switch."""
        pkg = self.fresh_package("off")
        case, activity = self.make(pkg, ("UseCase", "U"), ("Activity", "Drive"))
        start, act = self.make(activity, ("InitialNode", "s"), ("OpaqueAction", "a"))
        off = {"switch": RUNNABLE_TEXT}
        for name in CONDITIONS:
            self.assert_error(self.set_spec(case, properties={name: "x"}), "SWITCHED_OFF", details=off)
        self.assertEqual(self.query_all(parent_id=case), [])
        self.assert_error(self.relate(type="ControlFlow", source_id="nope", target_id=act, guard="x"), "SWITCHED_OFF", details=off)
        flow = self.related("ControlFlow", start, act)["id"]
        self.assert_error(self.set_spec(flow, properties={"guard": "x"}), "SWITCHED_OFF", details=off)
        self.assertEqual(self.assert_ok(self.set_spec(flow, properties={"guard": None}))["properties"], {"guard": None})


class LookingTests(ConformanceCase):
    @needs(*ANY, mutates=True, api=6)
    def test_t_spc_004_01_details_of_an_element(self):
        pkg = self.fresh_package("details")
        cls = self.create_ok("Class", "C", pkg)["id"]
        prop = self.create_ok("Property", "p" * (DETAIL_TEXT_MAX + 1), cls)["id"]
        self.assert_ok(self.set_spec(prop, properties={"type_id": cls}))
        for element_id in (pkg, cls, prop):
            data = self.assert_ok(self.get(f"/api/v1/elements/{self.quoted(element_id)}/details"))
            self.assertEqual(set(data), set(DETAILS_FIELDS))
            element = self.assert_ok(self.get_element(element_id))
            self.assertEqual({k: data[k] for k in ("id", "type", "name")}, {k: element[k] for k in ("id", "type", "name")})
            names = [d["name"] for d in data["details"]]
            self.assertEqual(names, sorted(set(names)))
            for detail in data["details"]:
                self.assertEqual(set(detail), set(DETAIL_FIELDS))
                self.assertIn(detail["kind"], DETAIL_KINDS)
                self.assertTrue(1 <= len(detail["values"]) <= DETAIL_VALUES_MAX)
                self.assertTrue(all(isinstance(v, str) and len(v) <= DETAIL_TEXT_MAX for v in detail["values"]))
                self.assertIs(type(detail["truncated"]), bool)
        name = next(d for d in data["details"] if d["name"] == "name")
        self.assertEqual((name["values"], name["truncated"]), (["p" * DETAIL_TEXT_MAX], True))
        self.assertIn([cls], [d["values"] for d in data["details"] if d["kind"] == "reference"])

    @needs(*ANY, api=6)
    def test_t_spc_004_02_unknown_element(self):
        self.assert_error(self.get("/api/v1/elements/nope/details"), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    def listed(self, **body):
        return self.pages(STEREOTYPES, body)

    @needs(*ANY, mutates=True, api=6)
    def test_t_str_003_01_profiles_and_stereotypes_of_the_model(self):
        pkg = self.fresh_package("profiles")
        profile = self.create_ok("Profile", "House", pkg)["id"]
        kind = self.assert_ok(self.post("/api/v1/elements", {"type": "Stereotype", "name": "Beam", "parent_id": profile,
                                                             "metaclasses": ["Property", "Class"]}))["id"]
        found = self.pages(PROFILES, {"limit": 1})
        self.assertEqual([p["id"] for p in found], sorted({p["id"] for p in found}))
        for one in found:
            self.assertEqual(set(one), set(PROFILE_FIELDS))
            self.assertTrue(one["qualified_name"].endswith(one["name"]))
        ours, = (p for p in found if p["id"] == profile)
        self.assertEqual((ours["name"], ours["stereotype_count"]), ("House", 1))
        self.assertTrue(ours["qualified_name"].endswith("::House"))
        self.assertEqual(self.listed(profile_id=profile), [{
            "id": kind, "name": "Beam", "profile": "House", "metaclasses": ["Class", "Property"], "protected": False, "tags": []}])
        self.assertIn(kind, [s["id"] for s in self.listed(name_contains="bEa")])
        self.assertEqual(self.listed(profile_id=profile, name_contains="column"), [])

    @needs(*ANY, api=6)
    def test_t_str_003_02_protected_stereotypes_say_so(self):
        """G-019: what the bridge refuses to apply."""
        found = {s["name"]: s for s in self.listed() if s["name"] in REFUSED_EXAMPLES}
        self.assertLessEqual({"validationRule", "DiagramTable", "RelationMap", "DependencyMatrix", "MatrixFilter"}, set(found))
        self.assertEqual([n for n, s in found.items() if s["protected"] is not True], [])

    @needs(SYSML, api=6)
    def test_t_str_003_03_sysml_with_its_tags(self):
        sysml = {s["name"]: s for s in self.listed() if s["profile"] == "SysML"}
        self.assertLessEqual(set(SYSML_TYPES), set(sysml))
        for stereotype in sysml.values():
            self.assertEqual(set(stereotype), set(STEREOTYPE_ITEM_FIELDS))
            names = [t["name"] for t in stereotype["tags"]]
            self.assertEqual(names, sorted(set(names)))
            for tag in stereotype["tags"]:
                self.assertEqual(set(tag), set(TAG_FIELDS))
                self.assertIn(tag["kind"], TAG_KINDS)
                self.assertEqual(tag["kind"] == "choice", isinstance(tag["choices"], list))
        tags = lambda name: {t["name"]: t for t in sysml[name]["tags"]}  # noqa: E731
        self.assertEqual({n: tags("Requirement")[n]["kind"] for n in ("Id", "Text")}, {"Id": "text", "Text": "text"})
        self.assertEqual(tags("Block")["isEncapsulated"]["kind"], "boolean")
        self.assertEqual(sorted(tags("FlowProperty")["direction"]["choices"]), ["in", "inout", "out"])

    @needs(*ANY, mutates=True, api=6)
    def test_t_str_003_04_unusable_profile_ids_and_invalid_requests(self):
        pkg = self.fresh_package("profiles")
        for bad, reason in (("nope", "not_found"), (pkg, "wrong_element_type")):
            self.assert_error(self.post(STEREOTYPES, {"profile_id": bad}), "INVALID_VALUE", details={"name": "profile_id", "reason": reason})
        for path, body, field, reason in ((PROFILES, {"name": "x"}, "name", "unknown"), (STEREOTYPES, {"profile_id": 3}, "profile_id", "wrong_type"),
                                          (STEREOTYPES, {"name_contains": ""}, "name_contains", "blank"), (STEREOTYPES, {"limit": 0}, "limit", "out_of_range")):
            with self.subTest(path=path, body=body):
                self.assert_error(self.post(path, body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    def checked(self, element_id, would_change, reply):
        data = self.assert_ok(reply)
        self.assertEqual(set(data), set(CHECK_ONLY_FIELDS))
        self.assertEqual(data, {"id": element_id, "check_only": True, "would_change": would_change})

    @needs(SYSML, mutates=True, api=6)
    def test_t_str_004_01_checking_a_stereotype_writes_nothing(self):
        cls = self.create_ok("Class", "C", self.fresh_package("check"))["id"]
        before = self.specification(cls)
        self.checked(cls, True, self.stereotype(cls, stereotype="Block", check_only=True))
        self.assertEqual(self.specification(cls), before)
        self.assert_error(self.stereotype(cls, stereotype="Block", values={"isEncapsulated": "yes"}, check_only=True), "INVALID_VALUE",
                          details={"name": "isEncapsulated", "reason": "wrong_type"})
        self.assertIn("Block", [s["name"] for s in self.assert_ok(self.stereotype(cls, stereotype="Block", check_only=False))["stereotypes"]])
        self.checked(cls, False, self.stereotype(cls, stereotype="Block", check_only=True))
        self.checked(cls, True, self.stereotype(cls, stereotype="Block", values={"isEncapsulated": True}, check_only=True))

    @needs(*ANY, mutates=True, api=6)
    def test_t_str_004_02_checking_a_profile_writes_nothing(self):
        pkg = self.fresh_package("check")
        profile = self.create_ok("Profile", "House", pkg)["id"]
        path = f"/api/v1/elements/{self.quoted(pkg)}/profiles"
        for _ in range(2):                                      # the second would say false had the first one written
            self.checked(pkg, True, self.post(path, {"profile_id": profile, "check_only": True}))
        self.assert_ok(self.post(path, {"profile_id": profile}))
        self.checked(pkg, False, self.post(path, {"profile_id": profile, "check_only": True}))
        self.assert_error(self.post(path, {"profile_id": profile, "check_only": "yes"}), "INVALID_REQUEST",
                          details={"field": "check_only", "reason": "wrong_type"})


assert len(NEW_TYPES_V6) == 5   # each has a test above
