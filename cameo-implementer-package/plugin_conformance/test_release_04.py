"""Release 0.4 in the fake Cameo (api_version 8, contract 5.10): what the black-box suite cannot see."""
from contract_constants import NEW_DIAGRAM_PARENTS_V8

from .test_dgm_005 import DIAGRAMS
from .test_release_03 import StructureCase

LANE = 200, 600


class BehaviorCase(StructureCase):
    api = 8

    def activity(self):
        """Drive: steer (with a pin) in Driver, roll in Car, both in both, and free in neither; "Bystander" is for the command "surprise"."""
        cameo = self.launch()
        m = {"pkg": self.make("Package", "P")}
        m["act"] = self.make("Activity", "Drive", m["pkg"])
        for name in ("Driver", "Car"):
            m[name] = self.make("ActivityPartition", name, m["act"])
        for name, lanes in (("steer", ("Driver",)), ("roll", ("Car",)), ("both", ("Driver", "Car")), ("free", ())):
            m[name] = self.make("OpaqueAction", name, m["act"])
            self.assert_ok(self.set(m[name], properties={"partition_ids": [m[one] for one in lanes]}))
        m["angle"] = self.make("OutputPin", "angle", m["steer"])
        self.make("OpaqueAction", "Bystander", m["act"])
        return cameo, m

    def lanes(self, m, orientation="vertical"):
        """A diagram of Drive with its two lanes."""
        self.dgm = self.diagram("ActivityDiagram", m["act"])
        shapes = self.assert_ok(self.ask(self.dgm, "swimlanes", partition_ids=[m["Driver"], m["Car"]], orientation=orientation))["shapes"]
        self.driver, self.car_lane = (next(s for s in shapes if s["element_id"] == m[name]) for name in ("Driver", "Car"))

    def in_lane(self, lane, x=40, y=100):
        return {"x": lane["x"] + x, "y": lane["y"] + y, "inside": lane["id"]}

    def reparent(self, shape, parent, x, y):
        return self.ask(self.dgm, "shapes/reparent", shape_id=shape, parent_shape_id=parent, x=x, y=y)

    def refers(self, state, element_id, role):
        return sorted(self.element(state, element_id).get("refers", {}).get(role, []))

    def model(self, state):
        """Every element as it is. The order of a node's partitions means nothing."""
        return [{**e, "refers": {role: sorted(ids) for role, ids in e.get("refers", {}).items()}} for e in state["elements"]]


class BehaviorDiagramTests(BehaviorCase):
    def test_t_dgm_013_05_only_the_diagram_is_added(self):
        """B1, B2: one session, nothing made up, and undone when Cameo changed anything else. Refused before any session otherwise."""
        cameo, m = self.activity()
        owners = {"ActivityDiagram": m["act"], "StateMachineDiagram": self.make("StateMachine", "Light", m["pkg"]),
                  "UseCaseDiagram": m["pkg"], "SequenceDiagram": self.make("Interaction", "Talk", m["pkg"])}
        ask = lambda type_, owner: lambda: self.post(DIAGRAMS, {"type": type_, "name": "New one", "parent_id": owner})  # noqa: E731
        for type_, owner in owners.items():
            with self.subTest(type=type_):
                before = cameo.state()
                made = self.assert_ok(ask(type_, owner)())
                after = self.assert_one_step(before)
                self.assertIsNone(after["active_diagram"])
                self.assertEqual({e["id"] for e in after["elements"]} - {e["id"] for e in before["elements"]}
                                 - {e["id"] for e in after["elements"] if e["owner"] == made["id"]}, {made["id"]})
                self.leaves_nothing(ask(type_, owner), 1)
                cameo.command("undo")
        for how in ("adds", "loses", "moves"):
            with self.subTest(surprise=how):
                before = cameo.state()
                cameo.command("surprise", how)
                self.assert_error(ask("ActivityDiagram", m["act"])(), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
        self.refused_quietly([(ask(t, m["steer"]), "INVALID_PARENT_FOR_TYPE", {"type": t, "parent_type": "OpaqueAction"}) for t in owners]
                             + [(ask(t, m["act"]), "INVALID_PARENT_FOR_TYPE", {"type": t, "parent_type": "Activity"}) for t in owners if t != "ActivityDiagram"])

    def test_t_dgm_013_06_sysml_is_not_loaded(self):
        """B1: Cameo would load the profile into the project, for good."""
        self.launch("uml-project")
        pkg = self.make("Package", "P")
        owners = [self.make(type_, type_, pkg) for type_ in ("Activity", "StateMachine", "Interaction")] + [self.cameo.root_id]
        self.refused_quietly([(lambda t=t, p=p: self.post(DIAGRAMS, {"type": t, "name": "d", "parent_id": p}), "REQUIRED_PROFILE_MISSING", {"diagram_type": t})
                              for t in NEW_DIAGRAM_PARENTS_V8 for p in owners])


class InsideTests(BehaviorCase):
    def test_t_dgm_014_06_each_lands_where_asked(self):
        """B1, B5: one shape for each, where it was asked for, and the model as it was; a failure at any step leaves nothing."""
        cameo, m = self.activity()
        shop, buy = self.make("Block", "Shop", m["pkg"]), self.make("UseCase", "Buy", m["pkg"])
        self.assert_ok(self.set(buy, properties={"subject_ids": [shop]}))
        machine = self.make("StateMachine", "Light", m["pkg"])
        region = next(e["id"] for e in cameo.state()["elements"] if e["owner"] == machine)
        on = self.make("State", "On", region)
        dim = self.make("State", "Dim", self.make("Region", "inner", on))
        self.make("UseCase", "Bystander", m["pkg"])
        for type_, owner, outer, inner in (("StateMachineDiagram", machine, on, dim), ("UseCaseDiagram", m["pkg"], shop, buy)):
            with self.subTest(diagram=type_):
                dgm = self.diagram(type_, owner)
                start = self.model(cameo.state())
                box = self.put(dgm, outer, 60, 80, width=500, height=300)
                ask = lambda: self.shape(dgm, inner, 200, 200, box, width=120, height=60)  # noqa: E731,B023
                before = cameo.state()
                made = self.leaves_nothing(ask, 1)
                self.assertEqual(self.assert_told(dgm)[made["id"]], (box, inner, [200, 200, 120, 60]))
                self.assertEqual(self.model(cameo.state()), start)
                cameo.command("undo")
                self.assert_untouched(before, cameo.state())

    def test_t_dgm_014_07_a_changed_lane_or_subject_is_noticed(self):
        """B5: an owner is not all that a write to a drawing could change; undone, whatever the write was."""
        cameo, m = self.activity()
        self.lanes(m)
        steer = self.put(self.dgm, m["steer"], **self.in_lane(self.driver))
        shop, buy = self.make("Block", "Shop", m["pkg"]), self.make("UseCase", "Buy", m["pkg"])
        self.assert_ok(self.set(buy, properties={"subject_ids": [shop]}))
        cases = self.diagram("UseCaseDiagram", m["pkg"])
        case = self.put(cases, buy, 100, 100)
        flow = self.assert_ok(self.relate("ControlFlow", m["steer"], m["roll"]))["id"]
        roll = self.in_lane(self.car_lane)
        self.put(self.dgm, m["roll"], **roll)
        for what, role, ask in (("shape", "inPartition", lambda: self.shape(self.dgm, m["both"], **self.in_lane(self.car_lane, y=300))),
                                ("path", "inPartition", lambda: self.ask(self.dgm, "paths", relationship_id=flow)),
                                ("move", "inPartition", lambda: self.ask(self.dgm, "shapes/move", shapes=[{"id": steer, "x": 90, "y": 260}])),
                                ("move", "subject", lambda: self.ask(cases, "shapes/move", shapes=[{"id": case, "x": 300, "y": 300}])),
                                ("layout", "subject", lambda: self.ask(cases, "layout", allow_write=True)),
                                ("display", "subject", lambda: self.ask(cases, "display", presentation_id=case, values={"LINE_WIDTH": 3}))):
            with self.subTest(what=what, role=role):
                before = cameo.state()
                cameo.command("surprise", role)
                self.assert_error(ask(), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
                self.assert_ok(ask())

    def test_t_dgm_014_08_what_a_person_drew(self):
        """B4 of CL-DGM-011: a node that was moved into a lane is in it too, and a line in a swimlane or a Region is listed, bent and removed."""
        cameo = self.launch()
        state = cameo.command("behavior")
        ids = {e["name"]: e["id"] for e in state["elements"] if e["name"]}
        self.dgm = ids["Drive by hand"]
        told = self.assert_told(self.dgm)
        shape = {element: i for i, (_, element, _) in told.items()}
        self.assertEqual({one: told[shape[ids[one]]][0] for one in ("Driver", "Car", "steer", "both", "angle")},
                         {"Driver": None, "Car": None, "steer": shape[ids["Driver"]], "both": shape[ids["Car"]], "angle": shape[ids["steer"]]})
        self.assertEqual(told[shape[ids["Car"]]][2], [240, 40, *LANE], "a lane is its header and the rest")
        for name, source, target, dgm in (("steer to both", "steer", "both", self.dgm), ("go", "Dim", "Bright", ids["Light by hand"])):
            with self.subTest(line=name):
                shown = self.contents(dgm)
                self.assertEqual(len(shown["paths"]), 1)
                line = shown["paths"][0]
                by_id = {s["id"]: s["element_id"] for s in shown["shapes"]}
                self.assertEqual((line["relationship_id"], by_id[line["source_shape_id"]], by_id[line["target_shape_id"]]), (ids[name], ids[source], ids[target]))
                self.assert_ok(self.ask(dgm, "paths/route", paths=[{"id": line["id"], "points": [{"x": 450, "y": 260}]}]))
                self.assert_error(self.ask(dgm, "paths", relationship_id=ids[name]), "ALREADY_ON_DIAGRAM")
                self.assertEqual(self.assert_ok(self.ask(dgm, "remove", ids=[line["id"]]))["paths"], [])
        self.assertEqual(self.model(cameo.state()), self.model(state))

    def test_t_dgm_014_09_a_state_goes_into_its_state(self):
        """B2: Cameo lets it in only through the shape of its Region, and says nothing otherwise."""
        cameo = self.launch()
        ids = {e["name"]: e["id"] for e in cameo.command("behavior")["elements"] if e["name"]}
        self.dgm = ids["Light by hand"]
        shape = {element: i for i, (_, element, _) in self.assert_told(self.dgm).items()}
        ask = lambda: self.reparent(shape[ids["Bright"]], shape[ids["On"]], 300, 250)  # noqa: E731
        before = cameo.state()
        self.assert_ok(ask())
        self.assertEqual(self.assert_told(self.dgm)[shape[ids["Bright"]]], (shape[ids["On"]], ids["Bright"], [300, 250, 100, 30]))
        self.assertEqual(self.model(self.assert_one_step(before)), self.model(before))
        self.assert_untouched(before, cameo.state())
        self.leaves_nothing(ask, 1)

    def test_t_dgm_014_10_pins_and_lifelines_are_placed_by_cameo(self):
        """B3 and CL-SPC-005 B2: a pin stays on the border and goes along; a lifeline keeps its height, on the grid. Neither is an error."""
        cameo, m = self.activity()
        self.dgm = self.diagram("ActivityDiagram", m["act"])
        steer = self.put(self.dgm, m["steer"], 100, 100, width=120, height=60)
        pin = next(i for i, (_, element, _) in self.assert_told(self.dgm).items() if element == m["angle"])
        for x, y, at in ((60, 120, [88, 120]), (300, 130, [220, 130]), (150, 20, [150, 88])):
            with self.subTest(pin=at):
                self.assert_ok(self.ask(self.dgm, "shapes/move", shapes=[{"id": pin, "x": x, "y": y}]))
                self.assertEqual(self.assert_told(self.dgm)[pin], (steer, m["angle"], [*at, 12, 12]))
        self.assert_ok(self.ask(self.dgm, "shapes/move", shapes=[{"id": steer, "x": 130, "y": 140}]))
        self.assertEqual(self.assert_told(self.dgm)[pin][2], [180, 128, 12, 12])
        talk = self.make("Interaction", "Talk", m["pkg"])
        dgm = self.diagram("SequenceDiagram", talk)
        client = self.put(dgm, self.make("Lifeline", "client", talk), 100, 60, width=100, height=300)
        self.assert_ok(self.ask(dgm, "shapes/move", shapes=[{"id": client, "x": 500, "y": 300}]))
        x, y, *_ = self.assert_told(dgm)[client][2]
        self.assertEqual((x, y), (497, 75))


class SwimlaneTests(BehaviorCase):
    def test_t_dgm_015_07_lanes_are_drawn_at_once(self):
        """B3, B5: in the order given, one below the other or side by side, in one step; a failure or a changed model leaves nothing."""
        cameo, m = self.activity()
        dgm = self.diagram("ActivityDiagram", m["act"])
        for orientation in ("vertical", "horizontal"):
            with self.subTest(orientation=orientation):
                ask = lambda: self.ask(dgm, "swimlanes", partition_ids=[m["Driver"], m["Car"]], orientation=orientation)  # noqa: E731,B023
                before = cameo.state()
                self.leaves_nothing(ask, 1)
                self.assertEqual(cameo.state()["elements"], before["elements"])
                told = {element: place for _, element, place in self.assert_told(dgm).values()}
                (x, y, *size), other = told[m["Driver"]], told[m["Car"]]
                self.assertEqual(other, [x + 200, y, *size] if orientation == "vertical" else [x, y + 200, *size])
                self.assertEqual(size, [*(LANE if orientation == "vertical" else LANE[::-1])])
                cameo.command("undo")
                self.assert_untouched(before, cameo.state())
        for command, how in (("fail-draw", "null"), ("fail-draw", "vanishes"), ("surprise", "adds"), ("surprise", "loses"), ("surprise", "moves")):
            with self.subTest(how=how):
                before = cameo.state()
                cameo.command(command, how)
                self.assert_error(ask(), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())

    def test_t_dgm_015_08_from_lane_to_lane_and_out(self):
        """CL-DGM-014 B5: Cameo takes a node out of the partition whose lane it leaves, unless it is put back; the model stays as it was."""
        cameo, m = self.activity()
        self.lanes(m)
        both = self.put(self.dgm, m["both"], **self.in_lane(self.driver))
        start = self.model(cameo.state())
        for lane, x, y in ((self.car_lane, 260, 200), (self.driver, 60, 300), (None, 700, 200), (self.car_lane, 270, 400)):
            with self.subTest(to=lane and lane["id"]):
                parent = lane and lane["id"]
                ask = lambda: self.reparent(both, parent, x, y)  # noqa: E731,B023
                before = cameo.state()
                self.leaves_nothing(ask, 1)
                found = self.assert_told(self.dgm)[both]
                self.assertEqual((found[0], found[2][:2], self.model(cameo.state())), (parent, [x, y], start))
                cameo.command("undo")
                self.assert_untouched(before, cameo.state())
                self.assert_ok(ask())
        self.assertEqual(self.refers(cameo.state(), m["both"], "inPartition"), sorted((m["Driver"], m["Car"])))
        steer = self.put(self.dgm, m["steer"], **self.in_lane(self.driver, y=400))
        for ask, reason, parent in ((lambda: self.reparent(steer, self.car_lane["id"], 260, 500), "not_inside", self.car_lane["id"]),
                                    (lambda: self.reparent(steer, None, 260, 500), "in_lane", None),
                                    (lambda: self.reparent(both, self.driver["id"], 700, 100), "outside", self.driver["id"])):
            with self.subTest(refused=reason):
                self.refused_quietly([(ask, "INVALID_SHAPE_PARENT", {"parent_shape_id": parent, "reason": reason})])

    def test_t_dgm_015_09_all_lanes_or_none(self):
        """B4: removing one removes all, and an undo brings back every place. A deleted partition takes its lane along."""
        cameo, m = self.activity()
        self.lanes(m)
        steer, roll = self.put(self.dgm, m["steer"], **self.in_lane(self.driver)), self.put(self.dgm, m["roll"], **self.in_lane(self.car_lane))
        flow = self.assert_ok(self.relate("ControlFlow", m["steer"], m["roll"]))["id"]
        self.assert_ok(self.ask(self.dgm, "paths", relationship_id=flow))
        before = cameo.state()
        ask = lambda: self.ask(self.dgm, "remove", ids=[self.driver["id"]])  # noqa: E731
        self.assertEqual(self.leaves_nothing(ask, 1)["shapes"], [])
        self.assertEqual([s for s in self.shown(cameo.state(), self.dgm).values() if s["kind"] != "frame"], [])
        cameo.command("undo")
        self.assert_untouched(before, cameo.state())
        self.assert_ok(self.delete(m["Car"], {"allow_write": True}))
        left = self.assert_told(self.dgm)
        self.assertEqual({i for i, (parent, *_) in left.items() if parent is None}, {self.driver["id"]})
        self.assertIn(steer, left)
        self.assertNotIn(roll, left)


class PropertyTests(BehaviorCase):
    def test_t_spc_005_04_in_the_model(self):
        """One session each, and a failure leaves the old list; Cameo gets elements and not IDs."""
        cameo, m = self.activity()
        talk = self.make("Interaction", "Talk", m["pkg"])
        client, till = self.make("Lifeline", "client", talk), self.make("Property", "till", self.make("Block", "Shop", m["pkg"]))
        for element, role, body, wanted in ((m["steer"], "inPartition", {"partition_ids": [m["Car"], m["Driver"]]}, [m["Car"], m["Driver"]]),
                                            (m["steer"], "inPartition", {"partition_ids": []}, []),
                                            (client, "represents", {"represents_id": till}, [till])):
            with self.subTest(role=role, wanted=len(wanted)):
                ask = lambda: self.set(element, properties=body)  # noqa: E731,B023
                before = cameo.state()
                self.leaves_nothing(ask, 1)
                self.assertEqual(self.refers(cameo.state(), element, role), sorted(wanted))
                cameo.command("undo")
                self.assert_untouched(before, cameo.state())
                self.assert_ok(ask())
