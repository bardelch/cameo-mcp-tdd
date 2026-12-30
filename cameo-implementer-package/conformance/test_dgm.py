"""CL-DGM-001 to -004: create, list, fill and read a BDD (Phase 2, api_version 2)."""
import uuid

from contract_constants import DIAGRAM_CONTENT_FIELDS, DIAGRAM_FIELDS, PATH_FIELDS_BY_API, SHAPE_FIELDS_BY_API

from .base import ConformanceCase, declared_api, needs

SYSML = "sysml-project"
DIAGRAMS, LIST = "/api/v1/diagrams", "/api/v1/diagrams/query"


class DiagramCase(ConformanceCase):
    def bdd(self, name="Structure"):
        pkg = self.fresh_package("dgm")
        return pkg, self.assert_ok(self.post(DIAGRAMS, {"type": "BDD", "name": name, "parent_id": pkg}))

    def blocks(self, pkg, *names):
        return [self.create_ok("Block", n, pkg)["id"] for n in names]

    def shape_ok(self, diagram_id, element_id, x=50, y=50, **size):
        return self.assert_ok(self.add_shape(diagram_id, element_id=element_id, x=x, y=y, **size))

    def contents(self, diagram_id):
        return self.assert_ok(self.get_diagram(diagram_id))

    def related(self):
        pkg, dgm = self.bdd()
        vehicle, car = self.blocks(pkg, "Vehicle", "Car")
        gen = self.assert_ok(self.relate(type="Generalization", source_id=car, target_id=vehicle))["id"]
        return dgm["id"], vehicle, car, gen


class CreateDiagramTests(DiagramCase):
    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_001_01_create_a_bdd(self):
        pkg, dgm = self.bdd()
        self.assertEqual(set(dgm), set(DIAGRAM_FIELDS))
        self.assertEqual((dgm["type"], dgm["name"], dgm["parent_id"]), ("BDD", "Structure", pkg))
        element = self.assert_ok(self.get_element(dgm["id"]))
        self.assertEqual((element["type"], element["name"], element["parent_id"]), ("Diagram", "Structure", pkg))
        self.assertEqual(self.contents(dgm["id"]), {**dgm, "shapes": [], "paths": []})

    @needs(SYSML, api=2)
    def test_t_dgm_001_02_unknown_type_and_parent(self):
        self.assert_error(self.post(DIAGRAMS, {"type": "bdd", "name": "d", "parent_id": "nope"}), "UNSUPPORTED_TYPE",
                          details={"type": "bdd"})
        self.assert_error(self.post(DIAGRAMS, {"type": "BDD", "name": "d", "parent_id": "nope"}), "PARENT_NOT_FOUND",
                          details={"parent_id": "nope"})

    @needs("uml-project", mutates=True, api=2)
    def test_t_dgm_001_03_a_bdd_needs_sysml(self):
        pkg = self.fresh_package("dgm")
        self.assert_error(self.post(DIAGRAMS, {"type": "BDD", "name": "d", "parent_id": pkg}),
                          "REQUIRED_PROFILE_MISSING", details={"diagram_type": "BDD"})
        self.assertEqual(self.query_all(parent_id=pkg), [])
        # Asking Cameo first would load SysML into the project for good.
        self.assert_error(self.post("/api/v1/elements", {"type": "Block", "name": "b", "parent_id": pkg}), "REQUIRED_PROFILE_MISSING", details={"stereotype": "Block"})

    @needs(api=2)
    def test_t_dgm_001_04_invalid_requests(self):
        ok = {"type": "BDD", "name": "d", "parent_id": "p"}
        for body, field, reason in (({**ok, "x": 1}, "x", "unknown"), ({"name": "d", "parent_id": "p"}, "type", "missing"),
                                    ({**ok, "name": " "}, "name", "blank"), ({**ok, "parent_id": 3}, "parent_id", "wrong_type")):
            with self.subTest(body=body):
                self.assert_error(self.post(DIAGRAMS, body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs("no-project", api=2)
    def test_t_dgm_001_05_no_project(self):
        for resp in (self.post(DIAGRAMS, {"type": "BDD", "name": "d", "parent_id": "p"}), self.post(LIST, {}),
                     self.get_diagram("d"), self.add_shape("d", element_id="e", x=0, y=0),
                     self.add_path("d", relationship_id="r")):
            self.assert_error(resp, "NO_ACTIVE_PROJECT", details={})

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_001_07_a_bdd_in_a_block(self):
        block, = self.blocks(self.fresh_package("dgm"), "Vehicle")
        dgm = self.assert_ok(self.post(DIAGRAMS, {"type": "BDD", "name": "Inside", "parent_id": block}))
        self.assertEqual(dgm["parent_id"], block)
        self.assertEqual([i["id"] for i in self.query_all(parent_id=block)], [dgm["id"]])

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_001_06_list_diagrams(self):
        mine = [self.bdd(n)[1] for n in ("one", "two")]
        listed = self.pages(LIST, {"limit": 1})
        self.assertEqual([d["id"] for d in listed], sorted(d["id"] for d in listed))
        for dgm in mine:
            self.assertIn(dgm, listed)
            self.assertIn(dgm, self.pages(LIST, {"type": "BDD"}))
        self.assertEqual(self.pages(LIST, {"type": "no such type"}), [])


class ShapeTests(DiagramCase):
    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_002_01_add_a_shape_where_asked(self):
        pkg, dgm = self.bdd()
        block, = self.blocks(pkg, "Vehicle")
        shape = self.shape_ok(dgm["id"], block, x=70, y=140)
        self.assertEqual(set(shape), set(SHAPE_FIELDS_BY_API[declared_api()]))
        self.assertEqual((shape["element_id"], shape["x"], shape["y"]), (block, 70, 140))
        self.assertGreater(min(shape["width"], shape["height"]), 0)
        self.assertNotIn(shape["id"], (block, dgm["id"]))
        self.assertEqual(self.contents(dgm["id"])["shapes"], [shape])

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_002_02_a_requested_size_is_a_minimum(self):
        pkg, dgm = self.bdd()
        block, = self.blocks(pkg, "Vehicle")
        shape = self.shape_ok(dgm["id"], block, width=400, height=300)
        self.assertGreaterEqual(shape["width"], 400)
        self.assertGreaterEqual(shape["height"], 300)
        self.assertEqual(self.contents(dgm["id"])["shapes"], [shape])

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_002_03_once_per_diagram(self):
        pkg, dgm = self.bdd()
        block, = self.blocks(pkg, "Vehicle")
        shape = self.shape_ok(dgm["id"], block)
        self.assert_error(self.add_shape(dgm["id"], element_id=block, x=300, y=300), "ALREADY_ON_DIAGRAM",
                          details={"element_id": block, "presentation_id": shape["id"]})
        self.assertEqual(self.contents(dgm["id"])["shapes"], [shape])
        other = self.assert_ok(self.post(DIAGRAMS, {"type": "BDD", "name": "other", "parent_id": pkg}))
        self.shape_ok(other["id"], block)

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_002_04_only_block_like_elements(self):
        pkg, dgm = self.bdd()
        state_machine = self.create_ok("StateMachine", "M", pkg)["id"]
        self.assert_error(self.add_shape(dgm["id"], element_id=state_machine, x=0, y=0), "ELEMENT_NOT_ALLOWED_ON_DIAGRAM",
                          details={"element_type": "StateMachine", "diagram_type": "BDD"})
        for i, token in enumerate(("Block", "InterfaceBlock", "ConstraintBlock", "ValueType")):
            with self.subTest(token=token):
                self.shape_ok(dgm["id"], self.create_ok(token, token, pkg)["id"], x=200 * i)

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_002_05_unknown_diagram_and_element(self):
        pkg, dgm = self.bdd()
        for bad in ("nope", pkg):                                   # an element that is no diagram counts as unknown
            with self.subTest(diagram=bad):
                details = {"id": bad}
                self.assert_error(self.add_shape(bad, element_id="e", x=0, y=0), "DIAGRAM_NOT_FOUND", details=details)
                self.assert_error(self.add_path(bad, relationship_id="r"), "DIAGRAM_NOT_FOUND", details=details)
                self.assert_error(self.get_diagram(bad), "DIAGRAM_NOT_FOUND", details=details)
        self.assert_error(self.add_shape(dgm["id"], element_id="nope", x=0, y=0), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    @needs(api=2)
    def test_t_dgm_002_06_invalid_requests(self):
        ok = {"element_id": "e", "x": 0, "y": 0}
        for extra, field, reason in (
                ({"z": 1}, "z", "unknown"), ({"element_id": ""}, "element_id", "blank"), ({"x": 1.5}, "x", "wrong_type"),
                ({"x": True}, "x", "wrong_type"), ({"y": -1}, "y", "out_of_range"), ({"y": 100001}, "y", "out_of_range"),
                ({"width": 10}, "height", "missing"), ({"height": 10}, "width", "missing"),
                ({"width": 0, "height": 10}, "width", "out_of_range"), ({"width": 10, "height": None}, "height", "wrong_type")):
            with self.subTest(extra=extra):
                self.assert_error(self.add_shape("d", **{**ok, **extra}), "INVALID_REQUEST",
                                  details={"field": field, "reason": reason})
        self.assert_error(self.add_shape("d", element_id="e", y=0), "INVALID_REQUEST", details={"field": "x", "reason": "missing"})


class PathTests(DiagramCase):
    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_003_01_a_path_joins_the_shapes_of_its_ends(self):
        dgm, vehicle, car, gen = self.related()
        top, bottom = self.shape_ok(dgm, vehicle), self.shape_ok(dgm, car, y=300)
        path = self.assert_ok(self.add_path(dgm, relationship_id=gen))
        self.assertEqual(set(path), set(PATH_FIELDS_BY_API[declared_api()]))
        self.assertEqual({k: v for k, v in path.items() if k not in ("id", "points")},
                         {"relationship_id": gen, "source_shape_id": bottom["id"], "target_shape_id": top["id"]})
        self.assertEqual(self.contents(dgm)["paths"], [path])
        self.assert_error(self.add_path(dgm, relationship_id=gen), "ALREADY_ON_DIAGRAM",
                          details={"element_id": gen, "presentation_id": path["id"]})

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_003_02_both_ends_must_be_on_the_diagram(self):
        dgm, vehicle, car, gen = self.related()
        self.assert_error(self.add_path(dgm, relationship_id=gen), "ENDPOINT_NOT_ON_DIAGRAM", details={"element_id": car})
        self.shape_ok(dgm, car)
        self.assert_error(self.add_path(dgm, relationship_id=gen), "ENDPOINT_NOT_ON_DIAGRAM", details={"element_id": vehicle})
        self.assertEqual(self.contents(dgm)["paths"], [])

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_003_03_shapes_and_paths_are_not_interchangeable(self):
        dgm, vehicle, car, gen = self.related()
        self.assert_error(self.add_path(dgm, relationship_id=car), "ELEMENT_NOT_ALLOWED_ON_DIAGRAM",
                          details={"element_type": "Block", "diagram_type": "BDD"})
        self.assert_error(self.add_shape(dgm, element_id=gen, x=0, y=0), "ELEMENT_NOT_ALLOWED_ON_DIAGRAM",
                          details={"element_type": "Generalization", "diagram_type": "BDD"})
        self.assert_error(self.add_path(dgm, relationship_id="nope"), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_003_04_adding_shapes_draws_no_paths(self):
        dgm, vehicle, car, _ = self.related()
        self.shape_ok(dgm, vehicle)
        self.shape_ok(dgm, car, y=300)
        self.assertEqual(self.contents(dgm)["paths"], [])

    @needs(api=2)
    def test_t_dgm_003_05_invalid_requests(self):
        for body, field, reason in (({}, "relationship_id", "missing"), ({"relationship_id": 1}, "relationship_id", "wrong_type"),
                                    ({"relationship_id": "r", "color": "red"}, "color", "unknown")):
            with self.subTest(body=body):
                self.assert_error(self.add_path("d", **body), "INVALID_REQUEST", details={"field": field, "reason": reason})


class ReadBackTests(DiagramCase):
    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_004_01_contents_are_complete_and_sorted(self):
        pkg, dgm = self.bdd()
        names = ("A", "B", "C", "D")
        shapes = [self.shape_ok(dgm["id"], b, x=200 * i) for i, b in enumerate(self.blocks(pkg, *names))]
        data = self.contents(dgm["id"])
        self.assertEqual(set(data), set(DIAGRAM_CONTENT_FIELDS))
        self.assertEqual(data["shapes"], sorted(shapes, key=lambda s: s["id"]))
        self.assertEqual(self.contents(dgm["id"]), data)

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_004_02_deleting_a_diagram_keeps_the_model(self):
        pkg, dgm = self.bdd()
        block, = self.blocks(pkg, "Vehicle")
        self.shape_ok(dgm["id"], block)
        preview = self.assert_ok(self.delete(dgm["id"]))
        self.assertEqual([w["id"] for w in preview["would_delete"]], [dgm["id"]])
        self.assert_ok(self.delete(dgm["id"], {"allow_write": True}))
        self.assert_error(self.get_diagram(dgm["id"]), "DIAGRAM_NOT_FOUND", details={"id": dgm["id"]})
        self.assert_ok(self.get_element(block))

    def shown_twice(self):
        """Two diagrams, each showing <vehicle>, <car> and the Generalization between them."""
        first, vehicle, car, gen = self.related()
        second = self.assert_ok(self.post(DIAGRAMS, {"type": "BDD", "name": "Second", "parent_id": self.fresh_package("dgm")}))["id"]
        for dgm in (first, second):
            self.shape_ok(dgm, vehicle)
            self.shape_ok(dgm, car, y=300)
            self.assert_ok(self.add_path(dgm, relationship_id=gen))
        return (first, second), vehicle, car, gen

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_004_03_a_delete_preview_leaves_every_drawing_alone(self):
        """In Cameo, deleting and then cancelling the session brings the element back but not its shapes."""
        diagrams, vehicle, _, gen = self.shown_twice()
        before = [self.contents(d) for d in diagrams]
        preview = self.assert_ok(self.delete(vehicle))
        self.assertEqual([w["id"] for w in preview["would_delete"]], [vehicle, gen], "shapes are not elements")
        self.assertEqual([self.contents(d) for d in diagrams], before)

    @needs(SYSML, mutates=True, api=2)
    def test_t_dgm_004_04_deleting_a_shown_element_clears_it_from_every_diagram(self):
        diagrams, vehicle, car, _ = self.shown_twice()
        self.assert_ok(self.delete(vehicle, {"allow_write": True}))
        for dgm in diagrams:
            data = self.contents(dgm)
            self.assertEqual(([s["element_id"] for s in data["shapes"]], data["paths"]), ([car], []))


class PhaseTwoEndToEnd(DiagramCase):
    @needs(SYSML, mutates=True, api=2)
    def test_t_ph2_001_draw_a_bdd_and_read_it_back(self):
        """The Phase 2 exit scenario (contract 5.1)."""
        pkg, dgm = self.bdd(f"ph2-{uuid.uuid4().hex[:8]}")
        vehicle, car, engine = self.blocks(pkg, "Vehicle", "Car", "Engine")
        gen = self.assert_ok(self.relate(type="Generalization", source_id=car, target_id=vehicle))
        comp = self.assert_ok(self.relate(type="Composition", source_id=vehicle, target_id=engine, part_name="engine"))
        shapes = {b: self.shape_ok(dgm["id"], b, x=x, y=y)
                  for b, x, y in ((vehicle, 100, 50), (car, 100, 300), (engine, 500, 50))}
        paths = [self.assert_ok(self.add_path(dgm["id"], relationship_id=r["id"])) for r in (gen, comp)]
        data = self.contents(dgm["id"])
        self.assertEqual({s["id"]: s for s in data["shapes"]}, {s["id"]: s for s in shapes.values()})
        self.assertEqual({p["id"]: p for p in data["paths"]}, {p["id"]: p for p in paths})
        for path, rel in zip(paths, (gen, comp)):
            self.assertEqual((path["source_shape_id"], path["target_shape_id"]),
                             (shapes[rel["source_id"]]["id"], shapes[rel["target_id"]]["id"]))
        self.assert_ok(self.delete(pkg, {"allow_write": True}))
        for element_id in (pkg, dgm["id"], vehicle, car, engine, gen["id"], comp["id"], comp["part_property_id"]):
            self.assert_error(self.get_element(element_id), "ELEMENT_NOT_FOUND")
