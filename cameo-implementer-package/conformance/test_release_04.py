"""Release 0.4 (api_version 8, contract 5.10): behavior diagrams, shapes inside their shapes, swimlanes, interactions."""
from contract_constants import LANES_MAX, NEW_DIAGRAM_PARENTS_V8, PROPERTIES_V8

from .base import needs
from .test_release_03 import DIAGRAMS, LIST, RELATED, SYSML, UML, StructureCase

ANY = (SYSML, UML)


class BehaviorCase(StructureCase):
    def lanes(self, diagram_id, *partitions, **body):
        return self.post(f"/api/v1/diagrams/{self.quoted(diagram_id)}/swimlanes", {"partition_ids": list(partitions), **body})

    def move(self, diagram_id, *shapes):
        return self.post(f"/api/v1/diagrams/{self.quoted(diagram_id)}/shapes/move", {"shapes": list(shapes)})

    def remove(self, diagram_id, *ids):
        return self.post(f"/api/v1/diagrams/{self.quoted(diagram_id)}/remove", {"ids": list(ids)})

    def make(self, type_, name, parent_id):
        return self.create_ok(type_, name, parent_id)["id"]

    def create(self, type_, name, parent_id):
        return self.post("/api/v1/elements", {"type": type_, "name": name, "parent_id": parent_id})

    def bad_value(self, resp, name, reason):
        self.assert_error(resp, "INVALID_VALUE", details={"name": name, "reason": reason})

    def activity(self):
        """Drive: a start, two actions and an end, in the lanes Driver and Car, with a pin and the flows between them."""
        m = {"pkg": self.fresh_package("behavior")}
        m["act"] = self.make("Activity", "Drive", m["pkg"])
        for type_, name in (("InitialNode", "start"), ("OpaqueAction", "steer"), ("OpaqueAction", "roll"), ("ActivityFinalNode", "end"),
                            ("ActivityPartition", "Driver"), ("ActivityPartition", "Car")):
            m[name] = self.make(type_, name, m["act"])
        m["angle"] = self.make("OutputPin", "angle", m["steer"])
        for node, lane in (("start", "Driver"), ("steer", "Driver"), ("roll", "Car"), ("end", "Car")):
            self.assert_ok(self.set_spec(m[node], properties={"partition_ids": [m[lane]]}))
        m["flows"] = [self.related(type="ControlFlow", source_id=m[a], target_id=m[b])["id"]
                      for a, b in (("start", "steer"), ("steer", "roll"), ("roll", "end"))]
        return m

    def in_lanes(self, m, **body):
        dgm = self.diagram("ActivityDiagram", m["act"], "Drive")
        shapes = self.assert_ok(self.lanes(dgm, m["Driver"], m["Car"], **body))["shapes"]
        return dgm, {s["element_id"]: s for s in shapes}

    def machine(self):
        """Light: Off and On in its region; On is composite, with Dim and Bright in its one region."""
        m = {"pkg": self.fresh_package("behavior")}
        m["machine"] = self.make("StateMachine", "Light", m["pkg"])
        m["region"] = self.query_all(parent_id=m["machine"])[0]["id"]
        for type_, name in (("InitialState", "begin"), ("State", "Off"), ("State", "On")):
            m[name] = self.make(type_, name, m["region"])
        m["inner"] = self.make("Region", "On region", m["On"])
        for name in ("Dim", "Bright"):
            m[name] = self.make("State", name, m["inner"])
        return m


class BehaviorDiagramTests(BehaviorCase):
    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_013_01_every_type_in_a_fitting_owner(self):
        pkg = self.fresh_package("types")
        owners = {t: pkg if "Package" in kinds else self.make(next(iter(kinds)), f"For {t}", pkg) for t, kinds in NEW_DIAGRAM_PARENTS_V8.items()}
        for type_, owner in owners.items():
            with self.subTest(type=type_):
                before = [i["id"] for i in self.query_all(parent_id=owner)]
                made = self.assert_ok(self.post(DIAGRAMS, {"type": type_, "name": f"The {type_}", "parent_id": owner}))
                self.assertEqual((made["type"], made["name"], made["parent_id"]), (type_, f"The {type_}", owner))
                self.assertEqual(self.contents(made["id"]), {**made, "shapes": [], "paths": []})
                self.assertEqual(sorted(i["id"] for i in self.query_all(parent_id=owner)), sorted(before + [made["id"]]), "and nothing else")
                self.assertEqual([d for d in self.pages(LIST, {"type": type_}) if d["id"] == made["id"]], [made])

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_013_02_no_behavior_is_made_up(self):
        """Cameo would make an Activity, a StateMachine, or a Collaboration with an Interaction by itself (P-DGM-017)."""
        pkg = self.fresh_package("types")
        block, act = self.make("Block", "B", pkg), self.make("Activity", "A", pkg)
        for type_, owner, owner_type in (("ActivityDiagram", pkg, "Package"), ("ActivityDiagram", block, "Block"), ("StateMachineDiagram", pkg, "Package"),
                                         ("StateMachineDiagram", act, "Activity"), ("SequenceDiagram", pkg, "Package"),
                                         ("SequenceDiagram", act, "Activity"), ("UseCaseDiagram", act, "Activity")):
            with self.subTest(type=type_, owner=owner_type):
                self.assert_error(self.post(DIAGRAMS, {"type": type_, "name": "d", "parent_id": owner}), "INVALID_PARENT_FOR_TYPE",
                                  details={"type": type_, "parent_type": owner_type})
        self.assertEqual([i["id"] for i in self.query_all(parent_id=pkg)], [block, act])
        self.assertEqual(self.query_all(parent_id=block) + self.query_all(parent_id=act), [])

    @needs(UML, mutates=True, api=8)
    def test_t_dgm_013_03_they_need_sysml(self):
        pkg = self.fresh_package("types")
        for type_ in NEW_DIAGRAM_PARENTS_V8:                    # the profile is what is missing, whatever the owner
            with self.subTest(type=type_):
                self.assert_error(self.post(DIAGRAMS, {"type": type_, "name": "d", "parent_id": pkg}), "REQUIRED_PROFILE_MISSING",
                                  details={"diagram_type": type_})
        self.assert_error(self.create("Block", "b", pkg), "REQUIRED_PROFILE_MISSING", details={"stereotype": "Block"})

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_013_04_only_what_belongs_to_the_owner(self):
        m, s = self.activity(), self.machine()
        other = self.make("OpaqueAction", "elsewhere", self.make("Activity", "Other", m["pkg"]))
        act, states = self.diagram("ActivityDiagram", m["act"]), self.diagram("StateMachineDiagram", s["machine"])
        strange = self.make("State", "strange", self.query_all(parent_id=self.make("StateMachine", "Other", s["pkg"]))[0]["id"])
        for dgm, element, reason in ((act, other, "not_inside"), (act, m["angle"], "type"), (states, strange, "not_inside"), (states, s["Dim"], "not_inside")):
            with self.subTest(reason=reason, element=element):
                self.refused(self.add_shape(dgm, element_id=element, x=50, y=50), reason)
        for dgm, element, type_, kind in ((act, m["act"], "Activity", "ActivityDiagram"), (act, m["Driver"], "ActivityPartition", "ActivityDiagram"),
                                          (states, s["region"], "Region", "StateMachineDiagram")):
            with self.subTest(element=type_):
                self.assert_error(self.add_shape(dgm, element_id=element, x=50, y=50), "ELEMENT_NOT_ALLOWED_ON_DIAGRAM",
                                  details={"element_type": type_, "diagram_type": kind})
        self.assertEqual(self.places(act), {})
        self.assertEqual(self.places(states), {})


class InsideTests(BehaviorCase):
    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_014_01_a_pin_on_its_action(self):
        m = self.activity()
        dgm = self.diagram("ActivityDiagram", m["act"])
        steer, roll = (self.shape(dgm, m[n], x=x, width=200, height=100)["id"] for n, x in (("steer", 50), ("roll", 400)))
        pin = next(s for s in self.places(dgm).values() if s["element_id"] == m["angle"])       # nobody asked for it
        self.refused(self.add_shape(dgm, element_id=m["angle"], x=400, y=120, parent_shape_id=roll), "not_inside", roll)
        self.assert_error(self.add_shape(dgm, element_id=m["angle"], x=250, y=130, parent_shape_id=steer), "ALREADY_ON_DIAGRAM")
        self.assert_error(self.remove(dgm, pin["id"]), "NOT_APPLICABLE", details={"type": "OutputPin", "name": "ids"})
        self.refused(self.add_shape(dgm, element_id=m["roll"], x=60, y=110, parent_shape_id=steer), "type", steer)
        self.assertEqual({i: s["parent_shape_id"] for i, s in self.places(dgm).items()}, {steer: None, roll: None, pin["id"]: steer})
        late = self.make("InputPin", "late", m["roll"])
        self.assertEqual([s["parent_shape_id"] for s in self.places(dgm).values() if s["element_id"] == late], [roll], "a later pin appears too")
        gone = self.assert_ok(self.remove(dgm, steer, pin["id"]))
        self.assertEqual(gone["removed_ids"], sorted((steer, pin["id"])))

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_014_02_states_in_a_state(self):
        s = self.machine()
        dgm = self.diagram("StateMachineDiagram", s["machine"])
        off = self.shape(dgm, s["Off"], x=20, y=100, width=100, height=60)["id"]
        on = self.shape(dgm, s["On"], x=300, y=100, width=400, height=300)["id"]
        dim = self.shape(dgm, s["Dim"], x=320, y=200, inside=on, width=80, height=50)["id"]
        self.refused(self.add_shape(dgm, element_id=s["Bright"], x=30, y=110, parent_shape_id=off), "not_inside", off)
        self.refused(self.add_shape(dgm, element_id=s["begin"], x=320, y=300, parent_shape_id=on), "not_inside", on)
        self.refused(self.add_shape(dgm, element_id=s["Bright"], x=30, y=110, parent_shape_id=on), "outside", on)
        bright = self.shape(dgm, s["Bright"], x=500, y=200, inside=on, width=80, height=50)["id"]
        go = self.related(type="Transition", source_id=s["Dim"], target_id=s["Bright"])["id"]
        path = self.assert_ok(self.add_path(dgm, relationship_id=go))
        self.assertEqual((path["source_shape_id"], path["target_shape_id"]), (dim, bright))
        self.assertEqual({i: x["parent_shape_id"] for i, x in self.places(dgm).items()}, {off: None, on: None, dim: on, bright: on})

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_014_03_a_state_with_two_regions_is_refused(self):
        """Which region a shape falls in would be up to its place, and could move the state in the model (D-113)."""
        s = self.machine()
        dgm = self.diagram("StateMachineDiagram", s["machine"])
        on = self.shape(dgm, s["On"], x=300, y=100, width=400, height=300)["id"]
        self.make("Region", "second", s["On"])
        self.refused(self.add_shape(dgm, element_id=s["Dim"], x=320, y=200, parent_shape_id=on), "several_regions", on)
        self.assertEqual(self.assert_ok(self.get_element(s["Dim"]))["parent_id"], s["inner"])
        self.make("Region", "second", s["machine"])
        self.refused(self.add_shape(dgm, element_id=s["Off"], x=20, y=100), "several_regions")
        self.assertEqual(set(self.places(dgm)), {on})

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_014_04_a_use_case_in_its_subject(self):
        pkg = self.fresh_package("cases")
        shop, bank = (self.make("Block", n, pkg) for n in ("Shop", "Bank"))
        buy, pay = (self.make("UseCase", n, pkg) for n in ("Buy", "Pay"))
        person = self.make("Actor", "Customer", pkg)
        self.assert_ok(self.set_spec(buy, properties={"subject_ids": [shop]}))
        dgm = self.diagram("UseCaseDiagram", pkg)
        outer = self.shape(dgm, shop, x=200, y=50, width=300, height=400)["id"]
        self.refused(self.add_shape(dgm, element_id=pay, x=250, y=100, parent_shape_id=outer), "not_inside", outer)
        self.refused(self.add_shape(dgm, element_id=bank, x=250, y=100, parent_shape_id=outer), "type", outer)
        case = self.shape(dgm, buy, x=250, y=100, inside=outer)["id"]
        actor, other = self.shape(dgm, person, x=20, y=100)["id"], self.shape(dgm, pay, x=700, y=100)["id"]
        line = self.related(type="Association", source_id=person, target_id=buy)["id"]
        path = self.assert_ok(self.add_path(dgm, relationship_id=line))
        self.assertEqual({path["source_shape_id"], path["target_shape_id"]}, {actor, case})
        self.assertEqual({i: s["parent_shape_id"] for i, s in self.places(dgm).items()}, {outer: None, case: outer, actor: None, other: None})
        self.assertEqual(self.properties_of(pay)["subject_ids"], [])
        before = self.contents(dgm)
        self.assert_error(self.reparent(dgm, shape_id=case, parent_shape_id=None, x=700, y=300), "NOT_APPLICABLE", details={"type": "UseCase", "name": "parent_shape_id"})
        self.assertEqual((self.contents(dgm), self.properties_of(buy)["subject_ids"]), (before, [shop]))

    def properties_of(self, element_id):
        return self.specification(element_id)["properties"]

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_014_05_lifelines(self):
        pkg = self.fresh_package("lines")
        talk, other = (self.make("Interaction", n, pkg) for n in ("Talk", "Other"))
        client, server, loose = self.make("Lifeline", "client", talk), self.make("Lifeline", "server", talk), self.make("Lifeline", "loose", other)
        dgm = self.diagram("SequenceDiagram", talk)
        shapes = {self.shape(dgm, one, x=x, y=60)["id"] for one, x in ((client, 100), (server, 400))}
        self.refused(self.add_shape(dgm, element_id=loose, x=700, y=60), "not_inside")
        self.assertEqual(set(self.places(dgm)), shapes)


class SwimlaneTests(BehaviorCase):
    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_015_01_nodes_in_their_lanes(self):
        m = self.activity()
        dgm, lanes = self.in_lanes(m)
        self.assertEqual(set(lanes), {m["Driver"], m["Car"]})
        self.assertLess(lanes[m["Driver"]]["x"], lanes[m["Car"]]["x"], "in the order given, not by name or ID")
        self.assertTrue(all(s["parent_shape_id"] is None and s["width"] > 0 and s["height"] > 0 for s in lanes.values()))
        put = {}
        for node, lane, y in (("start", "Driver", 80), ("steer", "Driver", 180), ("roll", "Car", 180), ("end", "Car", 300)):
            outer = lanes[m[lane]]
            put[node] = self.shape(dgm, m[node], x=outer["x"] + 40, y=outer["y"] + y, inside=outer["id"])["id"]
        self.assertEqual(len([self.assert_ok(self.add_path(dgm, relationship_id=f)) for f in m["flows"]]), 3)
        found = self.places(dgm)
        self.assertEqual({n: found[i]["parent_shape_id"] for n, i in put.items()},
                         {"start": lanes[m["Driver"]]["id"], "steer": lanes[m["Driver"]]["id"], "roll": lanes[m["Car"]]["id"], "end": lanes[m["Car"]]["id"]})
        for node, lane in (("steer", "Driver"), ("roll", "Car")):
            self.assertEqual(self.specification(m[node])["properties"]["partition_ids"], [m[lane]])
        drawn = self.contents(dgm)
        self.assert_ok(self.set_spec(m["steer"], properties={"partition_ids": [m["Car"]]}))
        self.assertEqual(self.contents(dgm), drawn, "CL-DGM-014 B6: a shape stays when the model changes later")

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_015_02_a_lane_never_changes_the_model(self):
        m = self.activity()
        free = self.make("OpaqueAction", "free", m["act"])
        dgm, lanes = self.in_lanes(m)
        car = lanes[m["Car"]]
        x, y = car["x"] + 30, car["y"] + 60
        self.refused(self.add_shape(dgm, element_id=m["steer"], x=x, y=y, parent_shape_id=car["id"]), "not_inside", car["id"])
        self.refused(self.add_shape(dgm, element_id=free, x=x, y=y, parent_shape_id=car["id"]), "not_inside", car["id"])
        self.refused(self.add_shape(dgm, element_id=free, x=x, y=y), "in_lane")
        beside = self.shape(dgm, free, x=car["x"] + car["width"] + 100, y=y)["id"]
        before = self.contents(dgm)
        self.refused(self.move(dgm, {"id": beside, "x": x, "y": y}), "in_lane")
        self.assertEqual(self.contents(dgm), before)
        self.assertEqual(self.specification(free)["properties"]["partition_ids"], [])

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_015_03_what_is_refused(self):
        m = self.activity()
        act = self.diagram("ActivityDiagram", m["act"])
        away = self.make("ActivityPartition", "Away", self.make("Activity", "Other", m["pkg"]))
        below = self.make("ActivityPartition", "Below", m["Car"])
        self.bad_value(self.lanes(act, m["Car"], "nope"), "partition_ids[1]", "not_found")
        self.bad_value(self.lanes(act, m["steer"]), "partition_ids[0]", "wrong_element_type")
        for one in (away, below):
            self.bad_value(self.lanes(act, m["Car"], one), "partition_ids[1]", "other_activity")
        bdd = self.diagram("BDD", m["pkg"])
        self.assert_error(self.lanes(bdd, m["Car"]), "NOT_APPLICABLE", details={"type": "BDD", "name": "swimlanes"})
        self.assert_error(self.lanes("nope", m["Car"]), "DIAGRAM_NOT_FOUND")
        self.shape(act, m["roll"])
        self.assert_error(self.lanes(act, m["Driver"]), "DIAGRAM_NOT_EMPTY", details={"shape_count": 1})
        self.assertEqual(len(self.places(act)), 1)
        again, _ = self.in_lanes(m)
        self.assert_error(self.lanes(again, m["Driver"]), "DIAGRAM_NOT_EMPTY", details={"shape_count": 2})

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_015_04_a_swimlane_is_one_thing(self):
        m = self.activity()
        dgm, lanes = self.in_lanes(m)
        driver, car = lanes[m["Driver"]], lanes[m["Car"]]
        steer = self.shape(dgm, m["steer"], x=driver["x"] + 40, y=driver["y"] + 80, inside=driver["id"])["id"]
        roll = self.shape(dgm, m["roll"], x=car["x"] + 40, y=car["y"] + 80, inside=car["id"])["id"]
        path = self.assert_ok(self.add_path(dgm, relationship_id=m["flows"][1]))["id"]
        pins = [i for i, s in self.places(dgm).items() if s["element_id"] == m["angle"]]
        before = self.contents(dgm)
        self.assert_error(self.move(dgm, {"id": roll, "x": car["x"] + 41, "y": car["y"] + 81}, {"id": car["id"], "x": 0, "y": 0}), "NOT_APPLICABLE",
                          details={"type": "ActivityPartition", "name": "bounds"})
        self.assert_error(self.reparent(dgm, shape_id=car["id"], parent_shape_id=None, x=0, y=0), "NOT_APPLICABLE",
                          details={"type": "ActivityPartition", "name": "parent_shape_id"})
        for body in ({}, {"allow_write": True}):
            self.assert_error(self.post(f"{DIAGRAMS}/{self.quoted(dgm)}/layout", body), "NOT_APPLICABLE", details={"type": "ActivityPartition", "name": "layout"})
        self.assertEqual(self.contents(dgm), before)
        gone = self.assert_ok(self.remove(dgm, car["id"]))
        self.assertEqual(gone["removed_ids"], sorted((driver["id"], car["id"], steer, roll, path, *pins)))
        self.assertEqual((gone["shapes"], gone["paths"]), ([], []))
        self.assert_ok(self.get_element(m["Car"]))                              # only the drawing went

    @needs(SYSML, mutates=True, api=8)
    def test_t_dgm_015_05_lying_down(self):
        m = self.activity()
        _, lanes = self.in_lanes(m, orientation="horizontal")
        driver, car = lanes[m["Driver"]], lanes[m["Car"]]
        self.assertLess(driver["y"], car["y"])
        self.assertGreater(driver["width"], driver["height"])

    @needs(*ANY, api=8)
    def test_t_dgm_015_06_invalid_bodies(self):
        for body, field, reason in (({}, "partition_ids", "missing"), ({"partition_ids": "p"}, "partition_ids", "wrong_type"),
                                    ({"partition_ids": None}, "partition_ids", "wrong_type"), ({"partition_ids": []}, "partition_ids", "out_of_range"),
                                    ({"partition_ids": [str(i) for i in range(LANES_MAX + 1)]}, "partition_ids", "out_of_range"),
                                    ({"partition_ids": ["a", 1]}, "partition_ids[1]", "wrong_type"), ({"partition_ids": [" "]}, "partition_ids[0]", "blank"),
                                    ({"partition_ids": ["a", "b", "a"]}, "partition_ids[2]", "duplicate"),
                                    ({"partition_ids": ["a"], "orientation": 1}, "orientation", "wrong_type"),
                                    ({"partition_ids": ["a"], "orientation": "upright"}, "orientation", "not_allowed"),
                                    ({"partition_ids": ["a"], "x": 1}, "x", "unknown")):
            with self.subTest(body=body):
                self.assert_error(self.post(f"{DIAGRAMS}/nope/swimlanes", body), "INVALID_REQUEST", details={"field": field, "reason": reason})


class NewElementTests(BehaviorCase):
    @needs(*ANY, mutates=True, api=8)
    def test_t_elm_005_01_interactions_and_lifelines(self):
        pkg = self.fresh_package("lines")
        talk = self.create_ok("Interaction", "Talk", pkg)
        client = self.create_ok("Lifeline", "client", talk["id"])
        self.assertEqual((talk["type"], client["type"], client["parent_id"]), ("Interaction", "Lifeline", talk["id"]))
        self.assertEqual([i["id"] for i in self.query_all(parent_id=talk["id"])], [client["id"]])
        for owner, type_ in ((pkg, "Package"), (self.make("Activity", "A", pkg), "Activity")):
            self.assert_error(self.create("Lifeline", "lost", owner), "INVALID_PARENT_FOR_TYPE", details={"type": "Lifeline", "parent_type": type_})

    @needs(*ANY, mutates=True, api=8)
    def test_t_spc_005_01_what_a_lifeline_stands_for(self):
        pkg = self.fresh_package("lines")
        line = self.make("Lifeline", "client", self.make("Interaction", "Talk", pkg))
        owner = self.make("Class", "Shop", pkg)
        till = self.make("Property", "till", owner)
        self.assertEqual(self.specification(line)["properties"], {"represents_id": None})
        self.assertEqual(self.assert_ok(self.set_spec(line, properties={"represents_id": till}))["properties"], {"represents_id": till})
        self.bad_value(self.set_spec(line, properties={"represents_id": owner}), "represents_id", "wrong_element_type")
        self.bad_value(self.set_spec(line, properties={"represents_id": "nope"}), "represents_id", "not_found")
        self.assertEqual(self.specification(line)["properties"], {"represents_id": till})
        self.assertEqual(self.assert_ok(self.set_spec(line, properties={"represents_id": None}))["properties"], {"represents_id": None})

    @needs(*ANY, mutates=True, api=8)
    def test_t_spc_005_02_the_lanes_of_a_node(self):
        pkg = self.fresh_package("lanes")
        act, other = (self.make("Activity", n, pkg) for n in ("A", "B"))
        lane, away = self.make("ActivityPartition", "L", act), self.make("ActivityPartition", "M", other)
        below = self.make("ActivityPartition", "K", lane)
        for type_ in sorted(PROPERTIES_V8["partition_ids"][1]):
            with self.subTest(type=type_):
                node = self.make(type_, type_, act)
                self.assertEqual(self.specification(node)["properties"]["partition_ids"], [])
                got = self.assert_ok(self.set_spec(node, properties={"partition_ids": [lane, below, lane]}))
                self.assertEqual(got["properties"]["partition_ids"], sorted((lane, below)))
        self.bad_value(self.set_spec(node, properties={"partition_ids": [lane, away]}), "partition_ids", "other_activity")
        self.bad_value(self.set_spec(node, properties={"partition_ids": [act]}), "partition_ids", "wrong_element_type")
        self.assertEqual(self.specification(node)["properties"]["partition_ids"], sorted((lane, below)))
        self.assertEqual(self.assert_ok(self.set_spec(node, properties={"partition_ids": []}))["properties"]["partition_ids"], [])

    @needs(SYSML, mutates=True, api=8)
    def test_t_spc_005_03_a_node_goes_with_its_last_partition(self):
        """CL-ELM-003 B3: also from an inner one, with its flows; a node that is in another partition too stays, and is no longer in this one."""
        pkg = self.fresh_package("last lane")
        act = self.make("Activity", "A", pkg)
        mine, yours = (self.make("ActivityPartition", n, act) for n in ("Mine", "Yours"))
        inner = self.make("ActivityPartition", "Inner", yours)
        nodes = {}
        for name, lanes in (("ask", [mine]), ("answer", [yours]), ("look", [inner]), ("both", [mine, yours]), ("free", [])):
            nodes[name] = self.make("OpaqueAction", name, act)
            self.assert_ok(self.set_spec(nodes[name], properties={"partition_ids": lanes}))
        flow = self.related(type="ControlFlow", source_id=nodes["ask"], target_id=nodes["answer"])["id"]
        preview = self.assert_ok(self.delete(yours, {}))
        self.assertEqual([i["id"] for i in preview["would_delete"]], [yours, inner] + sorted((nodes["answer"], nodes["look"], flow)))
        self.assertEqual(self.assert_ok(self.delete(yours, {"allow_write": True}))["deleted_count"], 5)
        self.assertEqual(self.specification(nodes["both"])["properties"]["partition_ids"], [mine])
        for left in ("ask", "free"):
            self.specification(nodes[left])


class ExitScenarioTests(BehaviorCase):
    @needs(SYSML, mutates=True, api=8)
    def test_t_ph8_001_an_activity_and_a_state_machine_drawn(self):
        """5.10 exit scenario: drawn, laid out, exported and read back; the model stays as it was."""
        m, s = self.activity(), self.machine()
        before = {i: self.specification(i) for i in (m["start"], m["steer"], m["roll"], m["end"], s["Off"], s["On"], s["Dim"])}
        act, lanes = self.in_lanes(m)
        for node, lane in (("start", "Driver"), ("steer", "Driver"), ("roll", "Car"), ("end", "Car")):
            outer = lanes[m[lane]]
            self.shape(act, m[node], x=outer["x"] + 30, y=outer["y"] + 60 + 100 * ("start", "steer", "roll", "end").index(node), inside=outer["id"])
        for flow in m["flows"]:
            self.assert_ok(self.add_path(act, relationship_id=flow))
        states = self.diagram("StateMachineDiagram", s["machine"], "Light")
        self.shape(states, s["begin"], x=20, y=20)
        self.shape(states, s["Off"], x=20, y=200, width=100, height=60)
        on = self.shape(states, s["On"], x=300, y=100, width=400, height=300)["id"]
        self.shape(states, s["Dim"], x=340, y=200, inside=on, width=80, height=50)
        for a, b in (("begin", "Off"), ("Off", "On")):
            self.assert_ok(self.add_path(states, relationship_id=self.related(type="Transition", source_id=s[a], target_id=s[b])["id"]))
        for dgm, count in ((act, 7), (states, 4)):
            shown = {(x["element_id"], x["parent_shape_id"]) for x in self.contents(dgm)["shapes"]}
            self.assertEqual(len(shown), count)
            if dgm == states:                                                   # not with lanes (CL-DGM-015 B4)
                laid = self.assert_ok(self.post(f"{DIAGRAMS}/{self.quoted(dgm)}/layout", {"allow_write": True}))
                self.assertEqual({(x["element_id"], x["parent_shape_id"]) for x in laid["shapes"]}, shown, "a layout leaves everything in its place")
            self.assertGreater(self.assert_ok(self.post(f"{DIAGRAMS}/{self.quoted(dgm)}/image", {}))["width"], 0)
        self.assertEqual({i: self.specification(i) for i in before}, before)
        for pkg in (m["pkg"], s["pkg"]):
            self.assert_ok(self.delete(pkg, {"allow_write": True}))
        self.assert_error(self.get_diagram(act), "DIAGRAM_NOT_FOUND")
