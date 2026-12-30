"""CL-REL-001 Create relationship and CL-REL-002 Query relationships (Phase 2, api_version 2)."""
import uuid

from contract_constants import RELATIONSHIP_FIELDS, RELATIONSHIP_FIELDS_BY_API

from .base import ConformanceCase, declared_api, needs

OPEN = ("uml-project", "sysml-project")
SYSML = "sysml-project"
REL, QUERY = "/api/v1/relationships", "/api/v1/relationships/query"


class RelationshipCase(ConformanceCase):
    def three(self):
        """A package holding Vehicle, Car and Engine (Blocks with SysML, else Classes)."""
        pkg = self.fresh_package("rel")
        return [pkg] + [self.create_ok(self.block_type(), n, pkg)["id"] for n in ("Vehicle", "Car", "Engine")]

    def generalize(self, source, target):
        return self.assert_ok(self.relate(type="Generalization", source_id=source, target_id=target))

    def compose(self, whole, part, name="engine"):
        return self.assert_ok(self.relate(type="Composition", source_id=whole, target_id=part, part_name=name))


class CreateRelationshipTests(RelationshipCase):
    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_001_01_generalization(self):
        pkg, vehicle, car, _ = self.three()
        rel = self.generalize(car, vehicle)
        self.assertEqual(set(rel), set(RELATIONSHIP_FIELDS_BY_API[declared_api()]))
        self.assertEqual({k: rel[k] for k in RELATIONSHIP_FIELDS if k != "id"}, {
            "type": "Generalization", "name": None, "parent_id": car, "source_id": car, "target_id": vehicle,
            "part_property_id": None})
        element = self.assert_ok(self.get_element(rel["id"]))
        self.assertEqual((element["type"], element["name"], element["parent_id"]), ("Generalization", None, car))

    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_001_02_composition_makes_a_named_part(self):
        pkg, vehicle, _, engine = self.three()
        rel = self.compose(vehicle, engine)
        self.assertEqual((rel["type"], rel["parent_id"], rel["source_id"], rel["target_id"]),
                         ("Composition", pkg, vehicle, engine))
        self.assertEqual(rel["name"], "A_vehicle_engine")
        part = self.assert_ok(self.get_element(rel["part_property_id"]))
        self.assertEqual((part["type"], part["name"], part["parent_id"]), ("Property", "engine", vehicle))
        self.assertIn(part["id"], [i["id"] for i in self.query_all(parent_id=vehicle)])
        association = self.assert_ok(self.get_element(rel["id"]))
        self.assertEqual((association["type"], association["name"]), ("Association", "A_vehicle_engine"))
        (whole_end,) = self.query_all(parent_id=rel["id"])
        self.assertEqual((whole_end["type"], whole_end["name"]), ("Property", "vehicle"))

    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_001_03_ends_of_the_wrong_type_are_refused(self):
        pkg, vehicle, *_ = self.three()
        actor = self.create_ok("Actor", "Driver", pkg)["id"]
        other = self.create_ok("Actor", "Passenger", pkg)["id"]
        before = self.query_all(parent_id=pkg)
        block = self.block_type()
        for body, ends in (
                (dict(type="Generalization", source_id=actor, target_id=vehicle), ("Actor", block)),
                (dict(type="Generalization", source_id=pkg, target_id=pkg), ("Package", "Package")),
                (dict(type="Composition", source_id=actor, target_id=other, part_name="p"), ("Actor", "Actor"))):
            with self.subTest(body=body):
                self.assert_error(self.relate(**body), "INVALID_ENDPOINTS", details={
                    "type": body["type"], "source_type": ends[0], "target_type": ends[1], "reason": "type"})
        self.assertEqual(self.query_all(parent_id=pkg), before)

    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_001_04_generalization_cycles_are_refused(self):
        _, a, b, c = self.three()
        self.generalize(b, a)
        self.generalize(c, b)
        block = self.block_type()
        for source, target in ((a, a), (a, b), (a, c)):
            with self.subTest(source=source, target=target):
                self.assert_error(self.relate(type="Generalization", source_id=source, target_id=target),
                                  "INVALID_ENDPOINTS", details={"type": "Generalization", "source_type": block,
                                                                "target_type": block, "reason": "cycle"})

    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_001_05_repeating_a_request_creates_another(self):
        _, vehicle, _, engine = self.three()
        self.assertNotEqual(self.compose(vehicle, engine, "front")["id"], self.compose(vehicle, engine, "rear")["id"])
        self.assertNotEqual(self.compose(vehicle, engine, "front")["id"], self.compose(vehicle, engine, "front")["id"])

    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_001_06_deleting_the_general_end_lists_and_removes_the_generalization(self):
        _, vehicle, car, _ = self.three()
        rel = self.generalize(car, vehicle)
        preview = self.assert_ok(self.delete(vehicle))
        self.assertEqual([w["id"] for w in preview["would_delete"]], [vehicle, rel["id"]])
        self.assertEqual(self.assert_ok(self.delete(vehicle, {"allow_write": True}))["deleted_count"], 2)
        self.assert_error(self.get_element(rel["id"]), "ELEMENT_NOT_FOUND")
        self.assertEqual(self.query_all(parent_id=car), [])

    def deleted(self, type_, piece):
        """Delete one piece of a new Composition. Gives the names the preview listed, target first, and whether the
        part property is still there."""
        pkg = self.fresh_package("rel")
        whole, part = (self.create_ok(type_, n, pkg)["id"] for n in ("Vehicle", "Engine"))
        rel = self.compose(whole, part)
        target = {"whole": whole, "part": part, "association": rel["id"], "property": rel["part_property_id"]}[piece]
        listed = self.assert_ok(self.delete(target))["would_delete"]
        ids = [w["id"] for w in listed]
        self.assertEqual(ids[0], target)
        self.assertEqual(self.assert_ok(self.delete(target, {"allow_write": True}))["deleted_count"], len(ids))
        for i in ids:
            self.assert_error(self.get_element(i), "ELEMENT_NOT_FOUND")
        left = {i for i in (whole, part, rel["part_property_id"]) if i not in ids}
        for i in left:
            self.assert_ok(self.get_element(i))
        return sorted(w["name"] for w in listed), rel["part_property_id"] in left

    @needs(SYSML, mutates=True, api=2)
    def test_t_rel_001_10_deleting_a_piece_of_a_composition_of_blocks(self):
        line = ["A_vehicle_engine", "vehicle"]                  # the Association and the end it owns
        for piece, also, part_stays in (("association", [], True), ("part", ["Engine"], True),
                                        ("property", ["engine"], False), ("whole", ["Vehicle", "engine"], False)):
            with self.subTest(piece=piece):
                self.assertEqual(self.deleted("Block", piece), (sorted(line + also), part_stays))

    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_001_11_deleting_a_piece_of_a_composition_of_classes(self):
        line = ["A_vehicle_engine", "engine", "vehicle"]        # here the part property always goes too
        for piece, also in (("association", []), ("part", ["Engine"]), ("property", []), ("whole", ["Vehicle"])):
            with self.subTest(piece=piece):
                self.assertEqual(self.deleted("Class", piece), (sorted(line + also), False))

    @needs(SYSML, mutates=True, api=3)
    def test_t_rel_001_18_deleting_a_composition_of_a_block_and_a_class(self):
        """CL-ELM-003 B3: only the part of a Block, itself a Block or an InterfaceBlock, stays."""
        for whole, part, stays in (("Block", "Class", False), ("Class", "Block", False), ("Block", "InterfaceBlock", True)):
            with self.subTest(whole=whole, part=part):
                pkg = self.fresh_package("mixed")
                a, b = (self.create_ok("Class", n, pkg)["id"] for n in ("Vehicle", "Engine"))
                rel = self.compose(a, b)
                for end, type_ in ((a, whole), (b, part)):       # CL-REL-001 B4 wants both alike, so they change afterwards
                    if type_ != "Class":
                        self.assert_ok(self.stereotype(end, stereotype=type_))
                listed = {w["id"] for w in self.assert_ok(self.delete(rel["id"]))["would_delete"]}
                self.assertEqual(rel["part_property_id"] in listed, not stays)
                self.assertEqual(self.assert_ok(self.delete(rel["id"], {"allow_write": True}))["deleted_count"], len(listed))
                self.assertEqual([e["id"] for e in self.query_all(parent_id=a)], [rel["part_property_id"]] if stays else [])

    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_001_07_unknown_type_and_ends(self):
        _, vehicle, car, _ = self.three()
        missing = "missing-" + uuid.uuid4().hex
        self.assert_error(self.relate(type="generalization", source_id=missing, target_id=missing),
                          "UNSUPPORTED_TYPE", details={"type": "generalization"})
        for source, target in ((missing, car), (car, missing), (missing, missing)):
            with self.subTest(source=source, target=target):
                self.assert_error(self.relate(type="Generalization", source_id=source, target_id=target),
                                  "ELEMENT_NOT_FOUND", details={"id": missing})

    @needs(api=2)
    def test_t_rel_001_08_invalid_requests(self):
        ok = {"type": "Composition", "source_id": "a", "target_id": "b", "part_name": "p"}
        without = lambda field: {k: v for k, v in ok.items() if k != field}  # noqa: E731
        cases = [
            ("array", [], {"reason": "not_a_json_object"}),
            ("unknown", {**ok, "nome": "n"}, {"field": "nome", "reason": "unknown"}),
            ("no type", without("type"), {"field": "type", "reason": "missing"}),
            ("null source", {**ok, "source_id": None}, {"field": "source_id", "reason": "wrong_type"}),
            ("blank target", {**ok, "target_id": " "}, {"field": "target_id", "reason": "blank"}),
            ("no part name", without("part_name"), {"field": "part_name", "reason": "missing"}),
            ("blank part name", {**ok, "part_name": ""}, {"field": "part_name", "reason": "blank"}),
            ("part name on a generalization", {**ok, "type": "Generalization"},
             {"field": "part_name", "reason": "not_allowed"}),
        ]
        for label, body, details in cases:
            with self.subTest(case=label):
                self.assert_error(self.post(REL, body), "INVALID_REQUEST", details=details)

    @needs("no-project", api=2)
    def test_t_rel_001_09_no_project(self):
        self.assert_error(self.relate(type="Generalization", source_id="a", target_id="b"), "NO_ACTIVE_PROJECT",
                          details={})


class QueryRelationshipTests(RelationshipCase):
    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_002_01_directions_and_types(self):
        _, vehicle, car, engine = self.three()
        gen, comp = self.generalize(car, vehicle), self.compose(vehicle, engine)
        by_id = lambda *rels: sorted(rels, key=lambda r: r["id"])  # noqa: E731
        for body, expected in (
                ({"element_id": vehicle}, by_id(gen, comp)),
                ({"element_id": vehicle, "direction": "both"}, by_id(gen, comp)),
                ({"element_id": vehicle, "direction": "in"}, [gen]),
                ({"element_id": vehicle, "direction": "out"}, [comp]),
                ({"element_id": vehicle, "type": "Generalization"}, [gen]),
                ({"element_id": vehicle, "type": "Association"}, []),
                ({"element_id": engine, "direction": "out"}, [])):
            with self.subTest(body=body):
                self.assertEqual(self.pages(QUERY, body), expected)
                self.assertEqual(self.pages(QUERY, {**body, "limit": 1}), expected)

    @needs(*OPEN, mutates=True, api=2)
    def test_t_rel_002_02_cursors_are_bound_to_the_query(self):
        _, vehicle, car, engine = self.three()
        self.generalize(car, vehicle)
        self.compose(vehicle, engine)
        cursor = self.assert_ok(self.post(QUERY, {"element_id": vehicle, "limit": 1}))["next_cursor"]
        for body in ({"element_id": car}, {"element_id": vehicle, "direction": "in"},
                     {"element_id": vehicle, "type": "Composition"}):
            with self.subTest(body=body):
                self.assert_error(self.post(QUERY, {**body, "cursor": cursor}), "INVALID_REQUEST",
                                  details={"field": "cursor", "reason": "invalid"})

    @needs(api=2)
    def test_t_rel_002_03_invalid_requests(self):
        for body, field, reason in (({}, "element_id", "missing"), ({"element_id": "e", "direction": "up"}, "direction", "not_allowed"),
                                    ({"element_id": "e", "direction": None}, "direction", "wrong_type"),
                                    ({"element_id": "e", "type": ""}, "type", "blank"),
                                    ({"element_id": "e", "limit": 0}, "limit", "out_of_range")):
            with self.subTest(body=body):
                self.assert_error(self.post(QUERY, body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs(*OPEN, api=2)
    def test_t_rel_002_04_unknown_element(self):
        self.assert_error(self.post(QUERY, {"element_id": "nope"}), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    @needs("no-project", api=2)
    def test_t_rel_002_05_no_project(self):
        self.assert_error(self.post(QUERY, {"element_id": "e"}), "NO_ACTIVE_PROJECT", details={})
