"""Release 0.3 in the fake Cameo (api_version 7, contract 5.9): what the black-box suite cannot see."""
from contract_constants import SYSML_DIAGRAM_TYPES

from .test_dgm_005 import DIAGRAMS, DrawingCase
from .test_release_02 import QUERY, Release02Case


class StructureCase(Release02Case, DrawingCase):
    api = 7

    def diagram(self, type_, parent_id, name="Drawn here"):
        return self.assert_ok(self.post(DIAGRAMS, {"type": type_, "name": name, "parent_id": parent_id}))["id"]

    def shape(self, diagram_id, element_id, x, y, inside=None, **size):
        return self.ask(diagram_id, "shapes", element_id=element_id, x=x, y=y, parent_shape_id=inside, **size)

    def put(self, *args, **size):
        return self.assert_ok(self.shape(*args, **size))["id"]

    def feature(self, type_, name, owner, typed_by=None):
        made = self.make(type_, name, owner)
        if typed_by:
            self.assert_ok(self.set(made, properties={"type_id": typed_by}))
        return made

    def car(self):
        """Car has front and rear, both an Axle; an Axle has a left Wheel and a port mount, a Wheel a port hub."""
        cameo = self.launch()
        m = {"pkg": self.make("Package", "P")}
        for name in ("Car", "Axle", "Wheel"):
            m[name] = self.make("Block", name, m["pkg"])
        m["front"], m["rear"] = (self.feature("Property", n, m["Car"], m["Axle"]) for n in ("front", "rear"))
        m["left"] = self.feature("Property", "left", m["Axle"], m["Wheel"])
        m["mount"], m["hub"] = self.feature("Port", "mount", m["Axle"]), self.feature("Port", "hub", m["Wheel"])
        return cameo, m

    def full(self, hub=(200, 240)):
        """The inside of Car: front with left in it and hub on that, and rear."""
        cameo, m = self.car()
        self.make("Property", "Bystander", m["Car"])                       # for the command "surprise"
        self.dgm = self.diagram("IBD", m["Car"])
        self.front = self.put(self.dgm, m["front"], 60, 80, width=420, height=320)
        self.rear = self.put(self.dgm, m["rear"], 600, 80, width=420, height=320)
        self.left = self.put(self.dgm, m["left"], 120, 180, self.front, width=160, height=120)
        self.hub = self.put(self.dgm, m["hub"], *hub, self.left)
        return cameo, m

    def nested(self, state, diagram_id):
        """What the fake has at any depth: presentation ID -> (its outer shape or None, element, bounds)."""
        found, todo = {}, [(None, s) for s in self.shown(state, diagram_id).values() if s["kind"] == "shape"]
        while todo:
            outer, one = todo.pop()
            found[one["id"]] = (outer, one["element"], one["bounds"])
            todo += [(one["id"], inner) for inner in one["shapes"]]
        return found

    def assert_told(self, diagram_id):
        """The reply says what the fake has."""
        told = {s["id"]: (s["parent_shape_id"], s["element_id"], [s["x"], s["y"], s["width"], s["height"]])
                for s in self.contents(diagram_id)["shapes"]}
        self.assertEqual(told, self.nested(self.cameo.state(), diagram_id))
        return told


class DiagramTypeTests(StructureCase):
    def test_t_dgm_010_06_only_the_diagram_is_added(self):
        """B3 and the shared rules: one session, not in front, and undone when Cameo changed anything else."""
        cameo, m = self.car()
        for type_, owner in (("IBD", m["Car"]), ("RequirementDiagram", m["pkg"]), ("ObjectDiagram", m["pkg"])):
            with self.subTest(type=type_):
                ask = lambda: self.post(DIAGRAMS, {"type": type_, "name": "New one", "parent_id": owner})  # noqa: E731,B023
                before = cameo.state()
                self.assert_ok(ask())
                after = self.assert_one_step(before)
                self.assertIsNone(after["active_diagram"])
                self.assertEqual(self.element(after, self.named(after, "New one")["id"])["owner"], owner)
                self.leaves_nothing(ask, 1)
                cameo.command("undo")
        self.make("Class", "Bystander", m["pkg"])
        for how in ("adds", "loses", "moves"):
            with self.subTest(surprise=how):
                before = cameo.state()
                cameo.command("surprise", how)
                self.assert_error(self.post(DIAGRAMS, {"type": "ClassDiagram", "name": "New one", "parent_id": m["pkg"]}), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())

    def test_t_dgm_010_07_refused_before_any_session(self):
        """B2 and the shared rules: a made-up owner, a protected one and a read-only one."""
        cameo, m = self.car()
        cameo.command("library")
        library = self.library_class()
        ask = lambda type_, parent: lambda: self.post(DIAGRAMS, {"type": type_, "name": "d", "parent_id": parent})  # noqa: E731
        self.refused_quietly([
            *((ask(t, m["pkg"]), "INVALID_PARENT_FOR_TYPE", {"type": t, "parent_type": "Package"})
              for t in ("IBD", "ParametricDiagram", "CompositeStructureDiagram", "ProfileDiagram")),
            (ask("IBD", cameo.root_id), "INVALID_PARENT_FOR_TYPE", {"type": "IBD", "parent_type": "Model"}),
            (ask("ClassDiagram", cameo.suite_id), "PROTECTED_STEREOTYPE", {"stereotype": "validationSuite", "id": cameo.suite_id}),
            (ask("IBD", library), "ELEMENT_READ_ONLY", {"id": library})])

    def test_t_dgm_010_08_what_only_a_person_can_make(self):
        """B4: a Node, an Artifact and the like can be shown, though the bridge cannot create them."""
        cameo, m = self.car()
        state = cameo.command("nodes")
        ids = {t: self.named(state, f"Some {t}")["id"] for t in ("Artifact", "Node", "Device", "ExecutionEnvironment", "InstanceSpecification", "Stereotype")}
        owner = self.named(state, "Own marks")["id"]
        for type_, parent, shown, other in (("DeploymentDiagram", m["pkg"], ("Artifact", "Node", "Device", "ExecutionEnvironment"), "InstanceSpecification"),
                                            ("ObjectDiagram", m["pkg"], ("InstanceSpecification",), "Node"), ("ProfileDiagram", owner, ("Stereotype",), "Artifact")):
            dgm = self.diagram(type_, parent)
            for i, one in enumerate(shown):
                with self.subTest(diagram=type_, element=one):
                    self.put(dgm, ids[one], 100 + 300 * i, 60)
            self.assert_error(self.shape(dgm, ids[other], 0, 0), "ELEMENT_NOT_ALLOWED_ON_DIAGRAM", details={"element_type": other, "diagram_type": type_})
            self.assert_told(dgm)
        self.assertEqual([e for e in cameo.state()["elements"] if e["kind"] == "InstanceSpecification"],
                         [e for e in state["elements"] if e["kind"] == "InstanceSpecification"])

    def test_t_dgm_010_09_sysml_is_not_loaded(self):
        """B1: in a project without SysML the four diagrams are refused before Cameo is asked, whatever the owner."""
        cameo = self.launch("uml-project")
        cls = self.make("Class", "C")
        self.refused_quietly([(lambda t=t, p=p: self.post(DIAGRAMS, {"type": t, "name": "d", "parent_id": p}), "REQUIRED_PROFILE_MISSING", {"diagram_type": t})
                              for t in SYSML_DIAGRAM_TYPES for p in (cls, cameo.root_id)])


class NestedShapeTests(StructureCase):
    def test_t_dgm_011_10_a_shape_and_not_a_row(self):
        """B4: headers, compartments and rows are views of elements too, and only their class tells. A person may have drawn what the model does not have."""
        cameo = self.launch()
        state = cameo.command("structure")
        for name, count in (("Car by hand", 7), ("Ports by hand", 3)):
            with self.subTest(diagram=name):
                self.assertEqual(len(self.assert_told(self.named(state, name)["id"])), count)
        dgm = self.named(state, "Car by hand")["id"]
        inner = {s["id"]: s for s in self.contents(dgm)["shapes"]}
        rear = self.named(state, "rear")["id"]
        self.assertEqual(sorted(s["parent_shape_id"] is None for s in inner.values() if s["element_id"] == rear), [False, True])
        path, = self.contents(dgm)["paths"]                                # drawn from its second end to its first
        self.assertEqual([self.owner_of(inner, path[f"{end}_shape_id"]) for end in ("source", "target")],
                         [self.named(state, "front")["id"], rear])
        package = self.named(state, "Opened")["id"]                        # a package's header shows the package itself
        dgm = self.diagram("PackageDiagram", self.make("Package", "Other"))
        self.put(dgm, package, 50, 50)
        self.assertEqual(len(self.assert_told(dgm)), 1)

    @staticmethod
    def owner_of(shapes, shape_id):
        return shapes[shapes[shape_id]["parent_shape_id"]]["element_id"]

    def test_t_dgm_011_11_each_lands_where_asked(self):
        """B1, B2: also a first shape, which the frame pushes aside. A port goes to the border, which is no reason for a second session."""
        cameo, m = self.car()
        m["socket"] = self.feature("Port", "socket", m["Car"])
        dgm = self.diagram("IBD", m["Car"])
        before = cameo.state()
        port = self.assert_ok(self.shape(dgm, m["socket"], 0, 300))
        self.assertEqual((port["x"], port["y"]), (0, 300))
        self.assertLessEqual(len(self.new_sessions(before, cameo.state())), 2)
        front = self.put(dgm, m["front"], 100, 100, width=400, height=300)
        for element, x, y, size in ((m["left"], 150, 200, {"width": 200, "height": 100}), (m["mount"], 250, 260, {})):
            before = cameo.state()
            made = self.assert_ok(self.shape(dgm, element, x, y, front, **size))
            self.assertEqual(self.new_sessions(before, cameo.state()), [("closed", True)])
            if size:
                self.assertEqual((made["x"], made["y"], made["width"], made["height"]), (x, y, 200, 100))
            else:
                self.assertTrue(made["x"] < 100 < made["x"] + 15 or made["y"] < 400 < made["y"] + 15 or made["x"] < 500 < made["x"] + 15 or made["y"] < 100 < made["y"] + 15)
        self.assert_told(dgm)

    def test_t_dgm_011_12_a_failure_at_any_step_leaves_nothing(self):
        """G-006, B7: also when Cameo makes nothing, or touches the model."""
        cameo, m = self.full()
        joined = self.assert_ok(self.relate("Connector", m["front"], m["rear"], context_id=m["Car"]))["id"]
        asks = {"shape": lambda: self.shape(self.dgm, m["left"], 650, 200, self.rear, width=200, height=100),
                "path": lambda: self.ask(self.dgm, "paths", relationship_id=joined)}
        for what, ask in asks.items():
            for command, hows in (("fail-draw", ("null", "vanishes")), ("surprise", ("adds", "loses", "moves"))):
                for how in hows:
                    with self.subTest(what=what, how=how):
                        before = cameo.state()
                        cameo.command(command, how)
                        self.assert_error(ask(), "INTERNAL_ERROR")
                        self.assert_untouched(before, cameo.state())
            with self.subTest(what=what):
                before = cameo.state()
                self.leaves_nothing(ask, 1)
                cameo.command("undo")
                self.assert_untouched(before, cameo.state())

    def test_t_dgm_011_13_moving_a_shape_with_what_is_in_it(self):
        """B5: one step, exactly undone, also the port two levels down, which a cancel would leave displaced."""
        cameo, _ = self.full()
        move = lambda *shapes: self.ask(self.dgm, "shapes/move", shapes=list(shapes))  # noqa: E731
        asks = {"along": lambda: move({"id": self.front, "x": 160, "y": 130}),
                "both": lambda: move({"id": self.left, "x": 40, "y": 60, "width": 100, "height": 80}, {"id": self.front, "x": 20, "y": 30, "width": 200, "height": 150})}
        for what, ask in asks.items():
            with self.subTest(what=what):
                start = before = cameo.state()
                self.assert_ok(ask())
                told = self.assert_told(self.dgm)
                self.assertEqual({i: o for i, (o, _, _) in told.items()}, {self.front: None, self.rear: None, self.left: self.front, self.hub: self.left})
                if what == "both":                                         # the outer one gets smaller although left was in its way at first
                    self.assertEqual((told[self.front][2], told[self.left][2]), ([20, 30, 200, 150], [40, 60, 100, 80]))
                self.assert_one_step(before)
                self.assert_untouched(start, cameo.state())
                self.leaves_nothing(ask, 1)
                cameo.command("undo")
                self.assert_untouched(start, cameo.state())

    def test_t_dgm_011_14_what_goes_comes_back(self):
        """B5: removing an outer shape, or deleting its element, takes what is in it, with its paths; an undo brings all of it back."""
        cameo, m = self.full()
        joined = self.assert_ok(self.relate("Connector", m["hub"], m["mount"], context_id=m["Axle"], source_part_id=m["left"]))["id"]
        self.put(self.dgm, m["mount"], 60, 200, self.front)
        path = self.assert_ok(self.ask(self.dgm, "paths", relationship_id=joined))["id"]
        everything = {s["id"] for s in self.contents(self.dgm)["shapes"]} | {path}
        before = cameo.state()
        gone = self.assert_ok(self.ask(self.dgm, "remove", ids=[self.front, self.hub]))["removed_ids"]
        self.assertEqual(set(gone), everything - {self.rear})
        self.assert_one_step(before)
        self.assert_untouched(before, cameo.state())
        delete = lambda **more: self.post(self.delete_path(m["front"]), more)  # noqa: E731
        delete_now = lambda: delete(allow_write=True, preview_token=self.assert_ok(delete())["preview_token"])  # noqa: E731
        for how in ("open", "closed", "rolled-back"):
            with self.subTest(close=how):
                cameo.command("fail-close", how)
                self.assert_error(delete_now(), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
        self.assert_ok(delete_now())
        self.assertEqual(set(self.assert_told(self.dgm)), {self.rear})
        cameo.command("undo")
        self.assert_untouched(before, cameo.state())

    def test_t_dgm_011_15_laying_out_keeps_what_is_in_what(self):
        """CL-DGM-009 for shapes inside shapes: counted, and each in the same outer one afterwards."""
        cameo, _ = self.full()
        before = cameo.state()
        self.assertEqual(self.assert_ok(self.ask(self.dgm, "layout"))["shape_count"], 4)
        outers = {i: o for i, (o, _, _) in self.assert_told(self.dgm).items()}
        self.assert_ok(self.ask(self.dgm, "layout", allow_write=True))
        self.assertEqual({i: o for i, (o, _, _) in self.assert_told(self.dgm).items()}, outers)
        self.assert_one_step(before)
        self.assertEqual(cameo.state()["diagrams"], before["diagrams"])


class ReparentTests(StructureCase):
    def test_t_dgm_012_06_the_element_keeps_its_owner(self):
        """B1: Cameo would move the element in the model too, unless it is told not to."""
        cameo, m = self.car()
        inner = self.make("Package", "Inner", m["pkg"])
        deep = self.make("Block", "Deep", inner)
        dgm = self.diagram("PackageDiagram", m["pkg"])
        box, shape = self.put(dgm, inner, 100, 100, width=400, height=300), self.put(dgm, deep, 700, 100)
        for parent in (box, None):
            with self.subTest(parent=parent):
                ask = lambda: self.ask(dgm, "shapes/reparent", shape_id=shape, parent_shape_id=parent, x=250, y=250)  # noqa: E731,B023
                before = cameo.state()
                self.assert_ok(ask())
                self.assertEqual(self.assert_told(dgm)[shape][0], parent)
                after = self.assert_one_step(before)
                self.assertEqual(after["elements"], before["elements"], "the model is untouched")
                self.assertEqual(cameo.state()["diagrams"], before["diagrams"])
                self.assert_ok(ask())

    def test_t_dgm_012_07_with_what_is_in_it_or_not_at_all(self):
        """B2, G-006: the port on it goes along and keeps its place there; a failure leaves nothing, also when Cameo leaves the shape where it was."""
        cameo, _ = self.full()
        ask = lambda: self.ask(self.dgm, "shapes/reparent", shape_id=self.left, parent_shape_id=self.rear, x=660, y=180)  # noqa: E731
        start = cameo.state()
        self.leaves_nothing(ask, 1)
        told = self.assert_told(self.dgm)
        self.assertEqual((told[self.left][0], told[self.left][2]), (self.rear, [660, 180, 160, 120]))
        was = self.nested(start, self.dgm)[self.hub]
        self.assertEqual((told[self.hub][0], told[self.hub][2]), (self.left, [was[2][0] + 540, *was[2][1:]]))
        cameo.command("undo")
        self.assert_untouched(start, cameo.state())
        for command, how in (("fail-canvas", "stays"), ("surprise", "adds"), ("surprise", "loses"), ("surprise", "moves")):
            with self.subTest(how=how):
                cameo.command(command, how)
                self.assert_error(ask(), "INTERNAL_ERROR")
                self.assert_untouched(start, cameo.state())

    def test_t_dgm_012_08_a_port_on_any_border(self):
        """B6: Cameo puts the shape and its ports there as one, and does so again when the session closes."""
        for border, hub in (("left", (120, 230)), ("upper", (190, 180)), ("lower", (190, 300))):
            with self.subTest(border=border):
                self.full(hub)
                was = self.nested(self.cameo.state(), self.dgm)
                self.assert_ok(self.ask(self.dgm, "shapes/reparent", shape_id=self.left, parent_shape_id=self.rear, x=660, y=190))
                told = self.assert_told(self.dgm)
                self.assertEqual((told[self.left][0], told[self.left][2]), (self.rear, [660, 190, 160, 120]))
                x, y, *size = was[self.hub][2]
                self.assertEqual(told[self.hub][2], [x + 660 - was[self.left][2][0], y + 190 - was[self.left][2][1], *size])
                self.doCleanups()


class ConnectorTests(StructureCase):
    def test_t_rel_008_06_in_the_model(self):
        """B1: owned by the context, the first end is the source, and each end knows its part."""
        cameo, m = self.car()
        ask = lambda: self.relate("Connector", m["mount"], m["left"], context_id=m["Car"], source_part_id=m["front"], target_part_id=m["rear"])  # noqa: E731
        before = cameo.state()
        made = self.assert_ok(ask())["id"]
        after = self.assert_one_step(before)
        self.assertEqual(self.element(after, made)["owner"], m["Car"])
        ends = [e["refers"] for e in after["elements"] if e["owner"] == made]
        self.assertEqual(ends, [{"role": [m["mount"]], "partWithPort": [m["front"]]}, {"role": [m["left"]], "partWithPort": [m["rear"]]}])
        self.leaves_nothing(ask, 1)

    def test_t_rel_008_07_whose_owner_can_be_changed(self):
        """B3: that is the context. The two ends may lie in a used project."""
        cameo, m = self.car()
        cameo.command("library")
        library = self.library_class()
        lent = self.assert_ok(self.post("/api/v1/elements/query", {"parent_id": self.id_of("Library", cameo.root_id)}))
        self.assertIn(library, [i["id"] for i in lent["items"]])
        cameo.command("lock", m["Axle"])
        self.refused_quietly([
            (lambda: self.relate("Connector", m["left"], m["mount"], context_id=m["Axle"]), "ELEMENT_READ_ONLY", {"id": m["Axle"]}),
            (lambda: self.relate("Connector", m["front"], m["rear"], context_id=library), "INVALID_ENDPOINTS",
             {"type": "Connector", "source_type": "Property", "target_type": "Property", "reason": "not_in_context"})])
        cameo.command("lock", m["front"])
        self.assert_ok(self.relate("Connector", m["front"], m["rear"], context_id=m["Car"]))

    def test_t_rel_008_08_what_a_person_drew(self):
        """B4, B6: two ends with a role each, and no part for an end that lies deeper than one."""
        cameo = self.launch()
        state = cameo.command("structure")
        ids = {n: self.named(state, n)["id"] for n in ("front", "rear", "left", "mount", "hub", "pipe", "one port twice", "deep")}
        found = lambda e, **more: {r["name"]: r for r in self.assert_ok(self.post(QUERY, {"element_id": ids[e], "type": "Connector", **more}))["items"]}  # noqa: E731
        self.assertEqual(set(found("front")), {"one port twice", "pipe", "deep"})
        self.assertEqual(set(found("front", direction="in")), {"deep"})
        self.assertEqual(set(found("rear", direction="in")), {"one port twice", "pipe"})
        self.assertEqual(set(found("mount")), {"one port twice"})
        deep = found("hub")["deep"]
        self.assertEqual((deep["source_id"], deep["source_part_id"], deep["target_id"], deep["target_part_id"]), (ids["hub"], None, ids["front"], None))
        twice = found("mount")["one port twice"]
        self.assertEqual((twice["source_part_id"], twice["target_part_id"]), (ids["front"], ids["rear"]))

    def test_t_rel_008_09_a_preview_knows_the_connector_of_a_part(self):
        """B4 and CL-ELM-003 B3: it goes with a port, and with the part that the port is on."""
        cameo = self.launch()
        state = cameo.command("structure")
        for victim in ("rear", "front", "mount", "hub", "left"):
            with self.subTest(victim=victim):
                before = cameo.state()
                path = self.delete_path(self.named(state, victim)["id"])
                plan = self.assert_ok(self.post(path, {}))
                self.assert_ok(self.post(path, {"allow_write": True, "preview_token": plan["preview_token"]}))
                kept = {e["id"] for e in cameo.state()["elements"]}
                bookkeeping = {e["id"] for e in before["elements"] if e["kind"] == "ConnectorEnd"}
                self.assertEqual({w["id"] for w in plan["would_delete"]}, {e["id"] for e in before["elements"]} - kept - bookkeeping)
                cameo.command("undo")
                self.assert_untouched(before, cameo.state())


class FlowTests(StructureCase):
    def test_t_rel_009_06_in_the_model(self):
        """B1: in the nearest package, with one source, one target, what it conveys and its connector; the stereotype is SysML's."""
        cameo, m = self.car()
        fuel, air = self.make("Signal", "Fuel", m["pkg"]), self.make("Signal", "Air", m["pkg"])
        pipe = self.assert_ok(self.relate("Connector", m["front"], m["rear"], context_id=m["Car"]))["id"]
        for type_, marks in (("InformationFlow", []), ("ItemFlow", ["ItemFlow"])):
            with self.subTest(type=type_):
                ask = lambda: self.relate(type_, m["rear"], m["front"], conveyed_ids=[fuel, air], connector_id=pipe)  # noqa: E731,B023
                before = cameo.state()
                made = self.assert_ok(ask())["id"]
                after = self.assert_one_step(before)
                one = self.element(after, made)
                self.assertEqual((one["kind"], one["owner"], one["stereotypes"]), ("InformationFlow", m["pkg"], marks))
                self.assertEqual({k: sorted(v) for k, v in one["refers"].items()},
                                 {"source": [m["rear"]], "target": [m["front"]], "conveyed": sorted([fuel, air]), "realizingConnector": [pipe]})
                self.leaves_nothing(ask, 1)

    def test_t_rel_009_07_what_a_person_drew(self):
        """B9: one with two sources is not listed, and of two connectors the first by ID is named. Another ItemFlow is not SysML's."""
        cameo = self.launch()
        state = cameo.command("structure")
        front = self.named(state, "front")["id"]
        found = self.assert_ok(self.post(QUERY, {"element_id": front, "type": "InformationFlow"}))["items"]
        self.assertEqual([r["name"] for r in found], ["two connectors"])
        self.assertEqual(found[0]["connector_id"], min(self.named(state, n)["id"] for n in ("pipe", "one port twice")))

    def test_t_rel_009_08_a_preview_does_not_list_what_stays(self):
        """B7: a flow stays when its connector or what it conveys goes, and goes with its source."""
        cameo, m = self.car()
        fuel = self.make("Signal", "Fuel", m["pkg"])
        pipe = self.assert_ok(self.relate("Connector", m["front"], m["rear"], context_id=m["Car"]))["id"]
        flow = self.assert_ok(self.relate("ItemFlow", m["front"], m["rear"], conveyed_ids=[fuel], connector_id=pipe))["id"]
        for victim, goes in ((pipe, [pipe]), (fuel, [fuel]), (m["front"], [m["front"], *sorted([pipe, flow])])):
            with self.subTest(victim=victim):
                before = cameo.state()
                plan = self.assert_ok(self.post(self.delete_path(victim), {}))
                self.assertEqual([w["id"] for w in plan["would_delete"]], goes)
                self.assert_ok(self.post(self.delete_path(victim), {"allow_write": True, "preview_token": plan["preview_token"]}))
                self.assertEqual(flow in {e["id"] for e in cameo.state()["elements"]}, flow not in goes)
                cameo.command("undo")
                self.assert_untouched(before, cameo.state())
