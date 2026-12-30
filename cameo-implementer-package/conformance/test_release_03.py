"""Release 0.3 (api_version 7, contract 5.9): structure diagrams, shapes inside shapes, connectors and item flows."""
import uuid

from contract_constants import (DIAGRAM_FIELDS, DIAGRAM_PARENTS, DIAGRAM_TYPES_V7, NEW_TYPES_V7, RELATIONSHIP_FIELDS_BY_API,
                                SHAPE_FIELDS_BY_API, SYSML_DIAGRAM_TYPES)

from .base import ConformanceCase, needs

SYSML, UML = "sysml-project", "uml-project"
ANY = (SYSML, UML)
DIAGRAMS, LIST, RELATED = "/api/v1/diagrams", "/api/v1/diagrams/query", "/api/v1/relationships/query"


class StructureCase(ConformanceCase):
    def diagram(self, type_, parent_id, name="D"):
        return self.assert_ok(self.post(DIAGRAMS, {"type": type_, "name": name, "parent_id": parent_id}))["id"]

    def shape(self, diagram_id, element_id, x=100, y=100, inside=None, **size):
        body = {"element_id": element_id, "x": x, "y": y, **size, **({"parent_shape_id": inside} if inside else {})}
        data = self.assert_ok(self.add_shape(diagram_id, **body))
        self.assertEqual(set(data), set(SHAPE_FIELDS_BY_API[7]))
        self.assertEqual((data["element_id"], data["parent_shape_id"]), (element_id, inside))
        return data

    def contents(self, diagram_id):
        return self.assert_ok(self.get_diagram(diagram_id))

    def places(self, diagram_id):
        return {s["id"]: s for s in self.contents(diagram_id)["shapes"]}

    def feature(self, type_, name, owner, typed_by=None):
        made = self.create_ok(type_, name, owner)["id"]
        if typed_by:
            self.assert_ok(self.set_spec(made, properties={"type_id": typed_by}))
        return made

    def related(self, **body):
        return self.assert_ok(self.relate(**body))

    def reparent(self, diagram_id, **body):
        return self.post(f"/api/v1/diagrams/{self.quoted(diagram_id)}/shapes/reparent", body)

    def refused(self, resp, reason, parent=None):
        self.assert_error(resp, "INVALID_SHAPE_PARENT", details={"parent_shape_id": parent, "reason": reason})

    def car(self):
        """Car has front and rear, both an Axle; an Axle has a left Wheel, a Wheel a port hub and an Axle a port mount."""
        t = self.block_type()
        m = {"pkg": self.fresh_package("ibd")}
        for name in ("Car", "Axle", "Wheel"):
            m[name] = self.create_ok(t, name, m["pkg"])["id"]
        m["front"], m["rear"] = (self.feature("Property", n, m["Car"], m["Axle"]) for n in ("front", "rear"))
        m["left"] = self.feature("Property", "left", m["Axle"], m["Wheel"])
        m["hub"], m["mount"] = self.feature("Port", "hub", m["Wheel"]), self.feature("Port", "mount", m["Axle"])
        m["socket"] = self.feature("Port", "socket", m["Car"])
        return m

    def inside(self, m):
        """A diagram of the inside of Car. A CompositeStructureDiagram needs no SysML."""
        return self.diagram("IBD" if self.block_type() == "Block" else "CompositeStructureDiagram", m["Car"], "Car inside")


class DiagramTypeTests(StructureCase):
    def owners(self):
        """A fitting owner for each new type."""
        pkg = self.fresh_package("types")
        made = {"Package": pkg, "Profile": self.create_ok("Profile", "House", pkg)["id"], "Class": self.create_ok("Class", "C", pkg)["id"]}
        return pkg, {t: next(made[k] for k in ("Package", "Profile", "Class") if k in DIAGRAM_PARENTS[t]) for t in DIAGRAM_PARENTS}

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_010_01_every_type_in_a_fitting_owner(self):
        pkg, owners = self.owners()
        for type_, owner in owners.items():
            if type_ in SYSML_DIAGRAM_TYPES and self.block_type() != "Block":
                continue
            with self.subTest(type=type_):
                before = [i["id"] for i in self.query_all(parent_id=owner)]
                made = self.assert_ok(self.post(DIAGRAMS, {"type": type_, "name": f"The {type_}", "parent_id": owner}))
                self.assertEqual(set(made), set(DIAGRAM_FIELDS))
                self.assertEqual((made["type"], made["name"], made["parent_id"]), (type_, f"The {type_}", owner))
                self.assertEqual(self.contents(made["id"]), {**made, "shapes": [], "paths": []})
                self.assertEqual([i["id"] for i in self.query_all(parent_id=owner)], before + [made["id"]], "and nothing else")
                self.assertEqual([d for d in self.pages(LIST, {"type": type_}) if d["id"] == made["id"]], [made])

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_010_02_no_owner_is_made_up(self):
        """Cameo would make a Class by itself for some of these (P-DGM-017)."""
        pkg = self.fresh_package("types")
        case = self.create_ok("UseCase", "U", pkg)["id"]
        cases = [("CompositeStructureDiagram", pkg, "Package"), ("ProfileDiagram", pkg, "Package"), ("ClassDiagram", case, "UseCase")]
        if self.block_type() == "Block":
            cases += [("IBD", pkg, "Package"), ("IBD", case, "UseCase"), ("ParametricDiagram", pkg, "Package"), ("RequirementDiagram", case, "UseCase")]
        for type_, owner, owner_type in cases:
            with self.subTest(type=type_, owner=owner_type):
                self.assert_error(self.post(DIAGRAMS, {"type": type_, "name": "d", "parent_id": owner}), "INVALID_PARENT_FOR_TYPE",
                                  details={"type": type_, "parent_type": owner_type})
        self.assertEqual([i["id"] for i in self.query_all(parent_id=pkg)], [case])
        self.assertEqual(self.query_all(parent_id=case), [])

    @needs(UML, mutates=True, api=7)
    def test_t_dgm_010_03_sysml_diagrams_need_sysml(self):
        _, owners = self.owners()
        for type_ in SYSML_DIAGRAM_TYPES[1:]:
            with self.subTest(type=type_):
                self.assert_error(self.post(DIAGRAMS, {"type": type_, "name": "d", "parent_id": owners[type_]}), "REQUIRED_PROFILE_MISSING",
                                  details={"diagram_type": type_})
        self.assert_error(self.post("/api/v1/elements", {"type": "Block", "name": "b", "parent_id": owners["ClassDiagram"]}),
                          "REQUIRED_PROFILE_MISSING", details={"stereotype": "Block"})        # it was not loaded on the way

    @needs(SYSML, mutates=True, api=7)
    def test_t_dgm_010_04_what_a_diagram_shows(self):
        pkg = self.fresh_package("types")
        make = lambda t: self.create_ok(t, t, pkg)["id"]  # noqa: E731
        made = {t: make(t) for t in ("Requirement", "Block", "UseCase", "Activity", "Signal", "Enumeration", "Component", "Interface")}
        for type_, shown, not_shown in (("RequirementDiagram", ("Requirement", "Block", "UseCase", "Activity"), ()),
                                        ("PackageDiagram", ("Block", "Requirement", "Signal"), ()),
                                        ("ClassDiagram", ("Signal", "Enumeration", "Component"), ("Block", "UseCase")),
                                        ("ComponentDiagram", ("Component", "Interface"), ("Signal",)),
                                        ("DeploymentDiagram", ("Component",), ("Interface",)), ("ObjectDiagram", (), ("Component",))):
            dgm = self.diagram(type_, pkg)
            for i, t in enumerate(shown):
                with self.subTest(diagram=type_, element=t):
                    self.shape(dgm, made[t], x=200 * i)
            for t in not_shown:
                with self.subTest(diagram=type_, element=t):
                    self.assert_error(self.add_shape(dgm, element_id=made[t], x=0, y=0), "ELEMENT_NOT_ALLOWED_ON_DIAGRAM",
                                      details={"element_type": t, "diagram_type": type_})

    @needs(SYSML, mutates=True, api=7)
    def test_t_dgm_010_05_traces_on_a_requirement_diagram(self):
        pkg = self.fresh_package("types")
        block, start, cold = (self.create_ok(t, n, pkg)["id"] for t, n in (("Block", "Engine"), ("Requirement", "Start"), ("Requirement", "Cold start")))
        rels = [self.related(type=t, source_id=a, target_id=b)["id"] for t, a, b in (("Satisfy", block, start), ("DeriveReqt", cold, start))]
        dgm = self.diagram("RequirementDiagram", pkg)
        shapes = {e: self.shape(dgm, e, x=300 * i)["id"] for i, e in enumerate((block, start, cold))}
        paths = [self.assert_ok(self.add_path(dgm, relationship_id=r)) for r in rels]
        self.assertEqual([(p["source_shape_id"], p["target_shape_id"]) for p in paths], [(shapes[block], shapes[start]), (shapes[cold], shapes[start])])


class NestedShapeTests(StructureCase):
    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_011_01_parts_and_ports_inside_parts(self):
        m = self.car()
        dgm = self.inside(m)
        front = self.shape(dgm, m["front"], width=400, height=300)
        left = self.shape(dgm, m["left"], x=150, y=180, inside=front["id"], width=200, height=120)
        hub = self.shape(dgm, m["hub"], x=150, y=200, inside=left["id"])
        socket = self.shape(dgm, m["socket"], x=0, y=0)                       # the block's own port, on the frame
        found = self.places(dgm)
        self.assertEqual({i: s["parent_shape_id"] for i, s in found.items()},
                         {front["id"]: None, left["id"]: front["id"], hub["id"]: left["id"], socket["id"]: None})
        self.assertEqual((left["x"], left["y"]), (150, 180), "counted from the diagram's corner, not the outer shape's")
        self.assertEqual({k: v for k, v in found[left["id"]].items()}, left)

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_011_02_a_part_once_in_each_place(self):
        m = self.car()
        dgm = self.inside(m)
        front, rear = (self.shape(dgm, m[n], x=x, width=300, height=200)["id"] for n, x in (("front", 0), ("rear", 500)))
        first = self.shape(dgm, m["left"], x=50, y=150, inside=front)["id"]
        self.shape(dgm, m["left"], x=550, y=150, inside=rear)
        for element, inside, there in ((m["left"], front, first), (m["front"], None, front)):
            self.assert_error(self.add_shape(dgm, element_id=element, x=60, y=160, parent_shape_id=inside), "ALREADY_ON_DIAGRAM",
                              details={"element_id": element, "presentation_id": there})
        self.assertEqual(len(self.places(dgm)), 4)

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_011_03_only_what_the_model_has_there(self):
        m = self.car()
        other = self.feature("Property", "loose", self.create_ok(self.block_type(), "Other", m["pkg"])["id"], m["Wheel"])
        untyped = self.feature("Property", "untyped", m["Car"])
        dgm = self.inside(m)
        front = self.shape(dgm, m["front"], width=300, height=200)["id"]
        port = self.shape(dgm, m["mount"], x=100, y=150, inside=front)["id"]
        blank = self.shape(dgm, untyped, x=600)["id"]
        for element, inside, reason in ((m["left"], None, "not_inside"), (other, None, "not_inside"), (other, front, "not_inside"),
                                        (m["left"], blank, "not_inside"), (m["hub"], front, "not_inside"), (m["left"], port, "type")):
            with self.subTest(element=element, inside=inside, reason=reason):
                self.refused(self.add_shape(dgm, element_id=element, x=120, y=150, parent_shape_id=inside), reason, inside)
        self.refused(self.add_shape(dgm, element_id=m["left"], x=500, y=150, parent_shape_id=front), "outside", front)
        for bad in ("nope", m["front"]):                                       # an element's ID is no shape's ID
            self.assert_error(self.add_shape(dgm, element_id=m["left"], x=120, y=150, parent_shape_id=bad), "PRESENTATION_NOT_FOUND",
                              details={"presentation_id": bad})
        self.assert_error(self.add_shape(dgm, element_id=m["Wheel"], x=0, y=0), "ELEMENT_NOT_ALLOWED_ON_DIAGRAM")
        self.assertEqual(set(self.places(dgm)), {front, port, blank})

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_011_04_inherited_features_count(self):
        m = self.car()
        taxi = self.create_ok(self.block_type(), "Taxi", m["pkg"])["id"]
        self.related(type="Generalization", source_id=taxi, target_id=m["Car"])
        dgm = self.inside({**m, "Car": taxi})
        self.shape(dgm, m["front"])

    @needs(SYSML, mutates=True, api=7)
    def test_t_dgm_011_05_ports_on_a_bdd_and_blocks_in_a_package(self):
        m = self.car()
        bdd = self.diagram("BDD", m["pkg"])
        wheel, axle = (self.shape(bdd, m[n], x=x, width=200, height=100)["id"] for n, x in (("Wheel", 0), ("Axle", 400)))
        self.shape(bdd, m["hub"], x=0, y=120, inside=wheel)
        self.refused(self.add_shape(bdd, element_id=m["hub"], x=0, y=0), "type")
        self.refused(self.add_shape(bdd, element_id=m["hub"], x=400, y=120, parent_shape_id=axle), "not_inside", axle)
        inner = self.create_ok("Package", "Inner", m["pkg"])["id"]
        deep = self.create_ok("Block", "Deep", inner)["id"]
        dgm = self.diagram("PackageDiagram", m["pkg"])
        box = self.shape(dgm, inner, width=400, height=300)["id"]
        shown = self.shape(dgm, deep, x=150, y=180, inside=box)["id"]
        self.refused(self.add_shape(dgm, element_id=m["Wheel"], x=150, y=180, parent_shape_id=box), "not_inside", box)
        self.assert_error(self.add_shape(dgm, element_id=deep, x=700, y=0), "ALREADY_ON_DIAGRAM", details={"element_id": deep, "presentation_id": shown})

    def full(self):
        m = self.car()
        dgm = self.inside(m)
        front = self.shape(dgm, m["front"], width=400, height=300)
        left = self.shape(dgm, m["left"], x=150, y=180, inside=front["id"], width=200, height=120)
        hub = self.shape(dgm, m["hub"], x=150, y=200, inside=left["id"])
        rear = self.shape(dgm, m["rear"], x=100, y=600, width=300, height=100)
        return m, dgm, front, left, hub, rear

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_011_06_what_is_inside_moves_along(self):
        _, dgm, front, left, hub, rear = self.full()
        move = lambda *shapes: {s["id"]: s for s in self.assert_ok(  # noqa: E731
            self.post(f"/api/v1/diagrams/{dgm}/shapes/move", {"shapes": list(shapes)}))["shapes"]}
        now = move({"id": front["id"], "x": 600, "y": 130})
        for one in (front, left, hub):
            self.assertEqual((now[one["id"]]["x"], now[one["id"]]["y"]), (one["x"] + 500, one["y"] + 30))
        self.assertEqual(now[rear["id"]], rear)
        now = move({"id": left["id"], "x": 700, "y": 240}, {"id": front["id"], "x": 650, "y": 130})     # named itself: where it was told
        self.assertEqual([(now[s["id"]]["x"], now[s["id"]]["y"]) for s in (front, left)], [(650, 130), (700, 240)])
        self.assertEqual(now[left["id"]]["parent_shape_id"], front["id"])
        before = self.contents(dgm)
        self.refused(self.post(f"/api/v1/diagrams/{dgm}/shapes/move", {"shapes": [{"id": rear["id"], "x": 0, "y": 700}, {"id": left["id"], "x": 0, "y": 0}]}),
                     "outside", front["id"])
        self.assertEqual(self.contents(dgm), before, "one that would leave its outer shape moves nothing")

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_011_07_what_is_inside_goes_along(self):
        m, dgm, front, left, hub, rear = self.full()
        gone = self.assert_ok(self.post(f"/api/v1/diagrams/{dgm}/remove", {"ids": [front["id"]]}))
        self.assertEqual(gone["removed_ids"], sorted(s["id"] for s in (front, left, hub)))
        self.assertEqual([s["id"] for s in gone["shapes"]], [rear["id"]])
        for element in ("front", "left", "hub"):
            self.assert_ok(self.get_element(m[element]))
        front = self.shape(dgm, m["front"], width=400, height=300)["id"]
        self.shape(dgm, m["left"], x=150, y=180, inside=front)
        self.assert_ok(self.delete(m["front"], {"allow_write": True}))        # the same when the element is deleted
        self.assertEqual(set(self.places(dgm)), {rear["id"]})

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_011_08_a_path_between_shapes_that_are_there_twice(self):
        m = self.car()
        joined = self.related(type="Connector", source_id=m["left"], target_id=m["mount"], context_id=m["Axle"])["id"]
        dgm = self.inside(m)
        ids = {}
        for n, x in (("front", 0), ("rear", 500)):
            ids[n] = self.shape(dgm, m[n], x=x, width=300, height=200)["id"]
            ids[n + " left"] = self.shape(dgm, m["left"], x=x + 100, y=150, inside=ids[n])["id"]
            ids[n + " mount"] = self.shape(dgm, m["mount"], x=x, y=150, inside=ids[n])["id"]
        both = sorted((ids["front left"], ids["rear left"]))
        self.assert_error(self.add_path(dgm, relationship_id=joined), "AMBIGUOUS_SHAPE", details={"field": "source_shape_id", "shape_ids": both})
        self.assert_error(self.add_path(dgm, relationship_id=joined, source_shape_id=ids["rear left"]), "AMBIGUOUS_SHAPE")
        self.assert_error(self.add_path(dgm, relationship_id=joined, source_shape_id=ids["rear"], target_shape_id=ids["rear mount"]),
                          "INVALID_VALUE", details={"name": "source_shape_id", "reason": "wrong_element"})
        self.assert_error(self.add_path(dgm, relationship_id=joined, source_shape_id="nope"), "PRESENTATION_NOT_FOUND", details={"presentation_id": "nope"})
        self.assertEqual(self.contents(dgm)["paths"], [])
        path = self.assert_ok(self.add_path(dgm, relationship_id=joined, source_shape_id=ids["rear left"], target_shape_id=ids["rear mount"]))
        self.assertEqual((path["source_shape_id"], path["target_shape_id"]), (ids["rear left"], ids["rear mount"]))
        self.assertEqual(self.contents(dgm)["paths"], [path])

    @needs(*ANY, api=7)
    def test_t_dgm_011_09_invalid_requests(self):
        shape, path = {"element_id": "e", "x": 0, "y": 0}, {"relationship_id": "r"}
        for send, body, field, reason in ((self.add_shape, {**shape, "parent_shape_id": 3}, "parent_shape_id", "wrong_type"),
                                          (self.add_shape, {**shape, "parent_shape_id": " "}, "parent_shape_id", "blank"),
                                          (self.add_path, {**path, "source_shape_id": ["s"]}, "source_shape_id", "wrong_type"),
                                          (self.add_path, {**path, "target_shape_id": ""}, "target_shape_id", "blank")):
            with self.subTest(body=body):
                self.assert_error(send("d", **body), "INVALID_REQUEST", details={"field": field, "reason": reason})


class ReparentTests(StructureCase):
    @needs(SYSML, mutates=True, api=7)
    def test_t_dgm_012_01_into_a_package_and_out_again(self):
        pkg = self.fresh_package("reparent")
        inner = self.create_ok("Package", "Inner", pkg)["id"]
        block = self.create_ok("Block", "Deep", inner)["id"]
        dgm = self.diagram("PackageDiagram", pkg)
        box, shape = self.shape(dgm, inner, width=400, height=300)["id"], self.shape(dgm, block, x=700)
        for parent, x, y in ((box, 200, 200), (None, 900, 40)):
            data = self.assert_ok(self.reparent(dgm, shape_id=shape["id"], parent_shape_id=parent, x=x, y=y))
            now = next(s for s in data["shapes"] if s["id"] == shape["id"])
            self.assertEqual((now["parent_shape_id"], now["x"], now["y"]), (parent, x, y))
            self.assertEqual(self.contents(dgm), data)
            self.assertEqual(self.assert_ok(self.get_element(block))["parent_id"], inner, "a drawing never moves an element")

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_012_02_from_one_part_to_another_with_what_is_inside(self):
        m = self.car()
        dgm = self.inside(m)
        front, rear = (self.shape(dgm, m[n], x=x, width=300, height=200)["id"] for n, x in (("front", 0), ("rear", 500)))
        left = self.shape(dgm, m["left"], x=50, y=150, inside=front, width=100, height=80)
        hub = self.shape(dgm, m["hub"], x=50, y=170, inside=left["id"])
        now = {s["id"]: s for s in self.assert_ok(self.reparent(dgm, shape_id=left["id"], parent_shape_id=rear, x=550, y=160))["shapes"]}
        self.assertEqual((now[left["id"]]["parent_shape_id"], now[left["id"]]["x"], now[left["id"]]["y"]), (rear, 550, 160))
        self.assertEqual((now[hub["id"]]["parent_shape_id"], now[hub["id"]]["x"], now[hub["id"]]["y"]), (left["id"], hub["x"] + 500, hub["y"] + 10))

    @needs(*ANY, mutates=True, api=7)
    def test_t_dgm_012_03_refused(self):
        t = self.block_type()
        pkg = self.fresh_package("reparent")
        node = self.create_ok(t, "Node", pkg)["id"]
        child, twin = (self.feature("Property", n, node, node) for n in ("child", "twin"))      # a Node holds two Nodes
        dgm = self.inside({"Car": node})
        outer = self.shape(dgm, child, width=600, height=400)["id"]
        inner = self.shape(dgm, child, x=150, y=150, inside=outer, width=300, height=200)["id"]
        beside = self.shape(dgm, twin, x=800, width=300, height=200)["id"]
        before = self.contents(dgm)
        self.refused(self.reparent(dgm, shape_id=outer, parent_shape_id=inner, x=200, y=200), "cycle", inner)
        self.refused(self.reparent(dgm, shape_id=outer, parent_shape_id=outer, x=200, y=200), "cycle", outer)
        self.refused(self.reparent(dgm, shape_id=inner, parent_shape_id=beside, x=0, y=0), "outside", beside)
        self.assert_error(self.reparent(dgm, shape_id=inner, parent_shape_id=None, x=0, y=0), "ALREADY_ON_DIAGRAM",
                          details={"element_id": child, "presentation_id": outer})
        for shape, parent, missing in (("nope", outer, "nope"), (inner, "nope", "nope"), (child, outer, child)):
            self.assert_error(self.reparent(dgm, shape_id=shape, parent_shape_id=parent, x=0, y=0), "PRESENTATION_NOT_FOUND",
                              details={"presentation_id": missing})
        self.assert_error(self.reparent("nope", shape_id=inner, parent_shape_id=outer, x=0, y=0), "DIAGRAM_NOT_FOUND", details={"id": "nope"})
        joined = self.related(type="Connector", source_id=child, target_id=twin, context_id=node)["id"]
        self.assertEqual(self.contents(dgm), before)
        path = self.assert_ok(self.add_path(dgm, relationship_id=joined, source_shape_id=outer))["id"]
        self.assert_error(self.reparent(dgm, shape_id=path, parent_shape_id=None, x=0, y=0), "NOT_APPLICABLE",
                          details={"type": "path", "name": "parent_shape_id"})

    @needs(*ANY, api=7)
    def test_t_dgm_012_04_invalid_requests(self):
        ok = {"shape_id": "s", "parent_shape_id": None, "x": 0, "y": 0}
        without = lambda f: {k: v for k, v in ok.items() if k != f}  # noqa: E731
        for body, field, reason in ((without("shape_id"), "shape_id", "missing"), ({**ok, "shape_id": 1}, "shape_id", "wrong_type"),
                                    (without("parent_shape_id"), "parent_shape_id", "missing"), ({**ok, "parent_shape_id": ""}, "parent_shape_id", "blank"),
                                    (without("x"), "x", "missing"), ({**ok, "x": 1.5}, "x", "wrong_type"), ({**ok, "y": -1}, "y", "out_of_range"),
                                    ({**ok, "width": 1}, "width", "unknown")):
            with self.subTest(body=body):
                self.assert_error(self.reparent("d", **body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs("no-project", api=7)
    def test_t_dgm_012_05_no_project(self):
        self.assert_error(self.reparent("d", shape_id="s", parent_shape_id=None, x=0, y=0), "NO_ACTIVE_PROJECT", details={})


class ConnectorTests(StructureCase):
    @needs(*ANY, mutates=True, api=7)
    def test_t_rel_008_01_between_two_parts(self):
        m = self.car()
        rel = self.related(type="Connector", source_id=m["front"], target_id=m["rear"], context_id=m["Car"])
        self.assertEqual(set(rel), set(RELATIONSHIP_FIELDS_BY_API[7]))
        self.assertEqual({k: v for k, v in rel.items() if k != "id"}, {
            "type": "Connector", "name": "front to rear", "parent_id": m["Car"], "source_id": m["front"], "target_id": m["rear"],
            "part_property_id": None, "target_end_id": None, "guard": None, "source_part_id": None, "target_part_id": None,
            "conveyed_ids": None, "connector_id": None})
        element = self.assert_ok(self.get_element(rel["id"]))
        self.assertEqual((element["type"], element["parent_id"]), ("Connector", m["Car"]))
        for end, way in (("front", "out"), ("rear", "in")):
            self.assertEqual(self.pages(RELATED, {"element_id": m[end], "direction": way, "type": "Connector"}), [rel])
        self.assertEqual(self.related(type="Connector", source_id=m["front"], target_id=m["socket"], context_id=m["Car"], name="wire")["name"], "wire")

    @needs(*ANY, mutates=True, api=7)
    def test_t_rel_008_02_between_ports_of_parts(self):
        m = self.car()
        rel = self.related(type="Connector", source_id=m["mount"], target_id=m["mount"], context_id=m["Car"],
                           source_part_id=m["front"], target_part_id=m["rear"])                 # one port, on two parts
        self.assertEqual((rel["source_part_id"], rel["target_part_id"], rel["parent_id"]), (m["front"], m["rear"], m["Car"]))
        self.assertEqual(self.pages(RELATED, {"element_id": m["front"], "direction": "out"}), [rel])      # found from the part too
        self.assertEqual(self.pages(RELATED, {"element_id": m["mount"]}), [rel])
        dgm = self.inside(m)
        shapes = {}
        for part, x in (("front", 0), ("rear", 500)):
            box = self.shape(dgm, m[part], x=x, width=300, height=200)["id"]
            shapes[part] = self.shape(dgm, m["mount"], x=x, y=150, inside=box)["id"]
        path = self.assert_ok(self.add_path(dgm, relationship_id=rel["id"]))                    # each end fits one shape only
        self.assertEqual((path["source_shape_id"], path["target_shape_id"]), (shapes["front"], shapes["rear"]))

    @needs(*ANY, mutates=True, api=7)
    def test_t_rel_008_03_refused_ends(self):
        m = self.car()
        t = self.block_type()
        for source, target, more, types, reason in (
                (m["front"], m["Axle"], {}, ("Property", t), "type"), (m["front"], m["left"], {}, ("Property", "Property"), "not_in_context"),
                (m["front"], m["hub"], {"target_part_id": m["rear"]}, ("Property", "Port"), "not_in_part"),
                (m["front"], m["hub"], {"target_part_id": m["left"]}, ("Property", "Port"), "not_in_context"),
                (m["front"], m["front"], {}, ("Property", "Property"), "cycle")):
            with self.subTest(reason=reason, types=types):
                self.assert_error(self.relate(type="Connector", source_id=source, target_id=target, context_id=m["Car"], **more), "INVALID_ENDPOINTS",
                                  details={"type": "Connector", "source_type": types[0], "target_type": types[1], "reason": reason})
        for more, name, reason in (({"context_id": "nope"}, "context_id", "not_found"), ({"context_id": m["pkg"]}, "context_id", "wrong_element_type"),
                                   ({"source_part_id": m["hub"]}, "source_part_id", "wrong_element_type")):
            with self.subTest(more=more):
                self.assert_error(self.relate(**{"type": "Connector", "source_id": m["front"], "target_id": m["rear"], "context_id": m["Car"], **more}),
                                  "INVALID_VALUE", details={"name": name, "reason": reason})
        self.assertEqual(self.query_all(parent_id=m["Car"], type="Connector"), [])

    @needs(*ANY, api=7)
    def test_t_rel_008_04_invalid_requests(self):
        ends = {"source_id": "a", "target_id": "b"}
        joined, flow = {"type": "Connector", "context_id": "c", **ends}, {"type": "InformationFlow", "conveyed_ids": ["c"], **ends}
        for body, field, reason in (
                ({"type": "Connector", **ends}, "context_id", "missing"), ({**joined, "context_id": 3}, "context_id", "wrong_type"),
                ({**joined, "target_part_id": ""}, "target_part_id", "blank"), ({**joined, "conveyed_ids": ["c"]}, "conveyed_ids", "not_allowed"),
                ({**joined, "guard": "x"}, "guard", "not_allowed"), ({"type": "Generalization", "context_id": "c", **ends}, "context_id", "not_allowed"),
                ({**flow, "source_part_id": "p"}, "source_part_id", "not_allowed"), ({"type": "ItemFlow", **ends}, "conveyed_ids", "missing"),
                ({**flow, "conveyed_ids": "c"}, "conveyed_ids", "wrong_type"), ({**flow, "conveyed_ids": []}, "conveyed_ids", "out_of_range"),
                ({**flow, "conveyed_ids": ["c", 1]}, "conveyed_ids[1]", "wrong_type"), ({**flow, "conveyed_ids": ["c", "c"]}, "conveyed_ids[1]", "duplicate"),
                ({**flow, "connector_id": " "}, "connector_id", "blank"), ({"type": "Dependency", "connector_id": "c", **ends}, "connector_id", "not_allowed")):
            with self.subTest(body=body):
                self.assert_error(self.relate(**body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs(*ANY, mutates=True, api=7)
    def test_t_rel_008_05_goes_with_what_it_joins(self):
        for victim in ("mount", "rear"):                                        # a port, and the part that a port is on
            with self.subTest(victim=victim):
                m = self.car()
                rel = self.related(type="Connector", source_id=m["front"], target_id=m["mount"], context_id=m["Car"], target_part_id=m["rear"])["id"]
                self.assertEqual([w["id"] for w in self.assert_ok(self.delete(m[victim]))["would_delete"]], [m[victim], rel])
                self.assert_ok(self.delete(m[victim], {"allow_write": True}))
                self.assert_error(self.get_element(rel), "ELEMENT_NOT_FOUND")
                self.assert_ok(self.get_element(m["front"]))


class FlowTests(StructureCase):
    def pipe(self):
        """Two parts of Car, a connector between them, and something that can flow."""
        m = self.car()
        m["Force"] = self.create_ok("Signal", "Force", m["pkg"])["id"]
        m["pipe"] = self.related(type="Connector", source_id=m["front"], target_id=m["rear"], context_id=m["Car"])["id"]
        return m

    @needs(*ANY, mutates=True, api=7)
    def test_t_rel_009_01_what_flows_over_a_connector(self):
        m = self.pipe()
        types = NEW_TYPES_V7[1:] if self.block_type() == "Block" else NEW_TYPES_V7[1:2]
        for type_ in types:
            with self.subTest(type=type_):
                rel = self.related(type=type_, source_id=m["rear"], target_id=m["front"], conveyed_ids=[m["Force"]], connector_id=m["pipe"])
                self.assertEqual({k: v for k, v in rel.items() if k != "id"}, {
                    "type": type_, "name": "rear to front", "parent_id": m["pkg"], "source_id": m["rear"], "target_id": m["front"],
                    "part_property_id": None, "target_end_id": None, "guard": None, "source_part_id": None, "target_part_id": None,
                    "conveyed_ids": [m["Force"]], "connector_id": m["pipe"]})
                element = self.assert_ok(self.get_element(rel["id"]))
                self.assertEqual((element["type"], "ItemFlow" in element["applied_stereotypes"]), ("InformationFlow", type_ == "ItemFlow"))
                self.assertEqual(self.pages(RELATED, {"element_id": m["front"], "direction": "in", "type": type_}), [rel])

    @needs(*ANY, mutates=True, api=7)
    def test_t_rel_009_02_refused(self):
        m = self.pipe()
        extra = self.feature("Property", "extra", m["Car"], m["Axle"])
        ask = {"type": "InformationFlow", "source_id": m["front"], "target_id": m["rear"], "conveyed_ids": [m["Force"]]}
        for more, name, reason in (({"conveyed_ids": [m["Force"], m["pkg"]]}, "conveyed_ids[1]", "wrong_element_type"),
                                   ({"conveyed_ids": ["nope"]}, "conveyed_ids[0]", "not_found"), ({"connector_id": m["front"]}, "connector_id", "wrong_element_type")):
            with self.subTest(more=more):
                self.assert_error(self.relate(**{**ask, **more}), "INVALID_VALUE", details={"name": name, "reason": reason})
        for more, types, reason in (({"target_id": extra, "connector_id": m["pipe"]}, ("Property", "Property"), "not_at_connector"),
                                    ({"target_id": m["front"]}, ("Property", "Property"), "cycle"), ({"target_id": m["Force"]}, ("Property", "Signal"), "type")):
            with self.subTest(more=more):
                self.assert_error(self.relate(**{**ask, **more}), "INVALID_ENDPOINTS", details={
                    "type": "InformationFlow", "source_type": types[0], "target_type": types[1], "reason": reason})
        self.assertEqual(self.query_all(parent_id=m["pkg"], type="InformationFlow"), [])

    @needs(UML, mutates=True, api=7)
    def test_t_rel_009_03_an_item_flow_needs_sysml(self):
        m = self.pipe()
        self.assert_error(self.relate(type="ItemFlow", source_id=m["front"], target_id=m["rear"], conveyed_ids=[m["Force"]]), "REQUIRED_PROFILE_MISSING",
                          details={"stereotype": "ItemFlow"})
        self.assertEqual(self.query_all(parent_id=m["pkg"], type="InformationFlow"), [])

    @needs(*ANY, mutates=True, api=7)
    def test_t_rel_009_04_drawn_as_a_line_of_its_own(self):
        """B5: Cameo shows nothing of a flow on its connector's line."""
        m = self.pipe()
        ask = {"type": "InformationFlow", "source_id": m["front"], "target_id": m["rear"], "conveyed_ids": [m["Force"]]}
        free, bound = self.related(**ask)["id"], self.related(**ask, connector_id=m["pipe"])["id"]
        dgm = self.inside(m)
        shapes = [self.shape(dgm, m[n], x=x)["id"] for n, x in (("front", 0), ("rear", 500))]
        paths = [self.assert_ok(self.add_path(dgm, relationship_id=r)) for r in (m["pipe"], free, bound)]
        for path in paths:
            self.assertEqual([path["source_shape_id"], path["target_shape_id"]], shapes)
        by_id = lambda path: path["id"]  # noqa: E731
        self.assertEqual(sorted(self.contents(dgm)["paths"], key=by_id), sorted(paths, key=by_id))

    @needs(*ANY, mutates=True, api=7)
    def test_t_rel_009_05_a_flow_outlives_its_connector_and_what_it_conveys(self):
        """B7: the preview lists only what goes, and the flow then names neither."""
        m = self.pipe()
        heat = self.create_ok("Signal", "Heat", m["pkg"])["id"]
        flow = self.related(type="InformationFlow", source_id=m["front"], target_id=m["rear"], conveyed_ids=[m["Force"], heat], connector_id=m["pipe"])
        for gone, left in ((m["pipe"], {"connector_id": None}), (heat, {"conveyed_ids": [m["Force"]]}), (m["Force"], {"conveyed_ids": []})):
            with self.subTest(left=left):
                self.assertEqual([w["id"] for w in self.assert_ok(self.delete(gone))["would_delete"]], [gone])
                self.assertEqual(self.assert_ok(self.delete(gone, {"allow_write": True}))["deleted_count"], 1)
                flow.update(left)
                self.assertEqual(self.pages(RELATED, {"element_id": m["front"], "type": "InformationFlow"}), [flow])


class ReleaseThreeEndToEnd(StructureCase):
    @needs(SYSML, mutates=True, api=7)
    def test_t_ph7_001_draw_the_inside_of_a_block(self):
        """The exit scenario of release 0.3 (contract 5.9)."""
        pkg = self.fresh_package(f"ph7-{uuid.uuid4().hex[:6]}")
        car, tank, engine = (self.create_ok("Block", n, pkg)["id"] for n in ("Car", "Tank", "Engine"))
        fuel = self.create_ok("ValueType", "Fuel", pkg)["id"]
        out, inlet = self.feature("Port", "outlet", tank), self.feature("Port", "inlet", engine)
        parts = [self.related(type="Composition", source_id=car, target_id=t, part_name=n)["part_property_id"] for t, n in ((tank, "tank"), (engine, "engine"))]
        line = self.related(type="Connector", source_id=out, target_id=inlet, context_id=car, source_part_id=parts[0], target_part_id=parts[1], name="fuel line")
        flow = self.related(type="ItemFlow", source_id=out, target_id=inlet, conveyed_ids=[fuel], connector_id=line["id"])
        ibd = self.diagram("IBD", car, "Car inside")
        boxes = [self.shape(ibd, p, x=x, y=100, width=200, height=150)["id"] for p, x in zip(parts, (50, 500))]
        ports = [self.shape(ibd, p, x=x, y=150, inside=b)["id"] for p, x, b in zip((out, inlet), (249, 500), boxes)]
        path, drawn = (self.assert_ok(self.add_path(ibd, relationship_id=r["id"])) for r in (line, flow))
        data = self.contents(ibd)
        self.assertEqual({s["id"]: s["parent_shape_id"] for s in data["shapes"]}, {boxes[0]: None, boxes[1]: None, ports[0]: boxes[0], ports[1]: boxes[1]})
        self.assertCountEqual(data["paths"], [path, drawn])
        for one in (path, drawn):
            self.assertEqual([one["source_shape_id"], one["target_shape_id"]], ports)
        self.assertEqual(self.pages(RELATED, {"element_id": out, "type": "ItemFlow"}), [flow])
        need = self.create_ok("Requirement", "Carries fuel", pkg)["id"]
        trace = self.related(type="Satisfy", source_id=car, target_id=need)["id"]
        req = self.diagram("RequirementDiagram", pkg, "Needs")
        self.shape(req, car), self.shape(req, need, x=500)
        self.assert_ok(self.add_path(req, relationship_id=trace))
        self.assert_ok(self.delete(pkg, {"allow_write": True}))
        for gone in (pkg, car, ibd, req, line["id"], flow["id"]):
            self.assert_error(self.get_element(gone), "ELEMENT_NOT_FOUND")


assert set(DIAGRAM_PARENTS) == set(DIAGRAM_TYPES_V7) - {"BDD"}   # T-DGM-010-01 tries each
