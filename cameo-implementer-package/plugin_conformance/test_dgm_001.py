"""CL-DGM-001 to CL-DGM-004 in the fake Cameo (Phase 2, api_version 2): what the black-box suite cannot see."""
import time

from conformance.base import declared_api
from conformance.runner import run_against

from .base import ELEMENTS, Pending, PluginCase

DIAGRAMS, LIST, RELATIONSHIPS = "/api/v1/diagrams", "/api/v1/diagrams/query", "/api/v1/relationships"


class DiagramTests(PluginCase):
    api = 2

    def make(self, type_, name, parent_id=None):
        return self.assert_ok(self.create(type_, name, parent_id))["id"]

    def draw(self, parent_id, name="Structure"):
        return self.post(DIAGRAMS, {"type": "BDD", "name": name, "parent_id": parent_id})

    def shape(self, diagram_id, element_id, x=100, y=50, **size):
        return self.post(f"{DIAGRAMS}/{diagram_id}/shapes", {"element_id": element_id, "x": x, "y": y, **size})

    def path(self, diagram_id, relationship_id, **ends):
        return self.post(f"{DIAGRAMS}/{diagram_id}/paths", {"relationship_id": relationship_id, **ends})

    def generalize(self, source, target):
        return self.assert_ok(self.post(RELATIONSHIPS, {"type": "Generalization", "source_id": source, "target_id": target}))["id"]

    def contents(self, diagram_id):
        return self.assert_ok(self.get(f"{DIAGRAMS}/{diagram_id}"))

    def scene(self, cameo):
        """A BDD, and two Blocks with a Generalization that are not on it yet."""
        pkg = self.make("Package", "P")
        car, vehicle = (self.make("Block", n, pkg) for n in ("Car", "Vehicle"))
        return self.assert_ok(self.draw(pkg))["id"], car, vehicle, self.generalize(car, vehicle)

    def drawn(self, state, diagram_id):
        """What the fake has on this diagram, by element."""
        one = next(d for d in state["diagrams"] if d["id"] == diagram_id)
        return {s["element"]: s for s in one["shown"] if s["kind"] in ("shape", "path")}

    # ---- CL-DGM-001
    def test_t_dgm_001_08_one_session_and_the_screen_stays(self):
        """B4, G-004: one session, one undo step, and the diagram is not opened."""
        cameo = self.launch()
        pkg = self.make("Package", "P")
        before = cameo.state()
        made = self.assert_ok(self.draw(pkg))
        after = cameo.state()
        self.assertEqual(after["undo_steps"], before["undo_steps"] + 1)
        self.assertEqual([(s["outcome"], s["all_on_edt"]) for s in after["sessions"][len(before["sessions"]):]], [("closed", True)])
        self.assertEqual(self.named(after, "Structure")["id"], made["id"])
        self.assertIsNone(after["active_diagram"], "a new diagram must not come to the front")
        self.assertEqual(cameo.command("undo")["elements"], before["elements"])
        self.leaves_nothing( lambda: self.draw(pkg), 1)

    def test_t_dgm_001_09_refused_before_any_session(self):
        """B3 and the shared rules: a parent that cannot hold a diagram, a protected one and a read-only one."""
        cameo = self.launch()
        property_ = self.make("Property", "size", self.make("Block", "B"))
        state = cameo.command("library")
        library = next(i["id"] for i in self.assert_ok(self.post(ELEMENTS + "/query", {"parent_id": cameo.root_id, "limit": 500}))["items"]
                       if i["name"] == "Library")
        for parent, code, details in (
                (property_, "INVALID_PARENT_FOR_TYPE", {"type": "BDD", "parent_type": "Property"}),
                (cameo.suite_id, "PROTECTED_STEREOTYPE", {"stereotype": "validationSuite", "id": cameo.suite_id}),
                (library, "ELEMENT_READ_ONLY", {"id": library})):
            with self.subTest(code=code):
                self.assert_error(self.draw(parent), code, details=details)
        self.assertEqual(cameo.state()["sessions"], state["sessions"])
        self.assert_untouched(state, cameo.state())

    # ---- CL-DGM-002
    def test_t_dgm_002_07_a_shape_lands_where_asked(self):
        """B2: closing the session moves the first shape on a diagram; the plugin moves it back in the same turn."""
        cameo = self.launch()
        dgm, car, vehicle, _ = self.scene(cameo)
        for element, place, sessions in ((car, (100, 50, 300, 200), 2), (vehicle, (0, 0, 60, 60), 1)):
            with self.subTest(sessions=sessions):
                before = cameo.state()
                x, y, width, height = place
                reply = self.assert_ok(self.shape(dgm, element, x, y, width=width, height=height))
                self.assertEqual((reply["x"], reply["y"], reply["width"], reply["height"]), place)
                after = cameo.state()
                self.assertEqual(self.drawn(after, dgm)[element]["bounds"], list(place))
                self.assertEqual(self.drawn(after, dgm)[element]["id"], reply["id"])
                new = after["sessions"][len(before["sessions"]):]
                self.assertEqual([(s["outcome"], s["all_on_edt"]) for s in new], [("closed", True)] * sessions)
        self.assertEqual(self.drawn(cameo.state(), dgm)[car]["bounds"], [100, 50, 300, 200], "the first one stays")

    def test_t_dgm_002_08_what_cameo_did_not_draw_is_a_failure(self):
        """B7: Cameo's calls can give null, or something that is gone when the session closes."""
        cameo = self.launch()
        dgm, car, vehicle, gen = self.scene(cameo)
        for ask in (lambda: self.shape(dgm, car), lambda: self.shape(dgm, vehicle, 100, 300), lambda: self.path(dgm, gen)):
            for how in ("null", "vanishes"):
                with self.subTest(how=how):
                    before = cameo.state()
                    cameo.command("fail-draw", how)
                    self.assert_error(ask(), "INTERNAL_ERROR")
                    self.assert_untouched(before, cameo.state())
            self.assert_ok(ask())

    def test_t_dgm_002_09_a_failure_at_any_step_leaves_nothing(self):
        """G-006, also when only the second session fails, which puts the first shape in its place."""
        cameo = self.launch()
        dgm, car, vehicle, _ = self.scene(cameo)
        before = cameo.state()
        self.leaves_nothing( lambda: self.shape(dgm, car, width=300, height=200), 2)
        while cameo.state()["undo_steps"] > before["undo_steps"]:
            cameo.command("undo")
        self.assert_untouched(before, cameo.state())
        for how in ("open", "closed", "rolled-back"):
            with self.subTest(second_close=how):
                cameo.command("fail-close", how, 2)
                self.assert_error(self.shape(dgm, car), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
        self.assert_ok(self.shape(dgm, car))
        self.assert_ok(self.shape(dgm, vehicle, 100, 300))

    def test_t_dgm_002_10_a_read_only_diagram(self):
        """5.4, shared rules: what a used project brings along can be shown, but not drawn on."""
        cameo = self.launch()
        block = self.make("Block", "B")
        cameo.command("library")
        dgm = next(d["id"] for d in self.assert_ok(self.post(LIST, {}))["items"] if d["name"] == "Library diagram")
        before = cameo.state()
        self.assert_error(self.shape(dgm, block), "ELEMENT_READ_ONLY", details={"id": dgm})
        self.assertEqual(cameo.state()["sessions"], before["sessions"])
        self.assertEqual(self.contents(dgm)["shapes"], [])

    def test_t_dgm_002_11_a_failed_delete_keeps_the_drawing(self):
        """G-006, D-092: a cancelled delete loses shapes, so a session that did not close is closed again and undone."""
        cameo = self.launch()
        dgm, car, vehicle, gen = self.scene(cameo)
        self.assert_ok(self.shape(dgm, car))
        self.assert_ok(self.shape(dgm, vehicle, 100, 300))
        self.assert_ok(self.path(dgm, gen))
        for how in ("open", "closed", "rolled-back"):
            with self.subTest(close=how):
                before = cameo.state()
                token = self.assert_ok(self.post(self.delete_path(car), {}))["preview_token"]
                cameo.command("fail-close", how)
                self.assert_error(self.post(self.delete_path(car), {"allow_write": True, "preview_token": token}), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())

    # ---- CL-DGM-003
    def test_t_dgm_003_06_a_path_starts_where_cameo_wants_it(self):
        """B1: Cameo starts a Composition's line at the type of its second end, which is the part or the whole."""
        cameo = self.launch()
        pkg = self.make("Package", "P")
        whole, part = (self.make("Block", n, pkg) for n in ("Vehicle", "Engine"))
        ours = self.assert_ok(self.post(RELATIONSHIPS, {"type": "Composition", "source_id": whole, "target_id": part, "part_name": "engine"}))
        drawn = cameo.command("drawings")
        theirs = self.named(drawn, "motor association")["id"]
        machine, motor = (self.named(drawn, n)["id"] for n in ("Machine", "Motor"))
        dgm = self.assert_ok(self.draw(pkg))["id"]
        shapes = {e: self.assert_ok(self.shape(dgm, e, 300 * i, 0))["id"] for i, e in enumerate((whole, part, machine, motor))}
        for relationship, source, target in ((ours["id"], whole, part), (theirs, machine, motor)):
            with self.subTest(ours=relationship == ours["id"]):
                before = cameo.state()
                path = self.assert_ok(self.path(dgm, relationship))
                self.assertEqual((path["source_shape_id"], path["target_shape_id"]), (shapes[source], shapes[target]))
                self.assertIn(path, self.contents(dgm)["paths"])
                after = cameo.state()
                self.assertEqual(after["elements"], before["elements"], "drawing does not change the model")
                self.assertEqual(after["undo_steps"], before["undo_steps"] + 1)

    def test_t_dgm_003_07_a_failure_at_any_step_leaves_nothing(self):
        """G-006 for a path."""
        cameo = self.launch()
        dgm, car, vehicle, gen = self.scene(cameo)
        self.assert_ok(self.shape(dgm, car))
        self.assert_ok(self.shape(dgm, vehicle, 100, 300))
        self.leaves_nothing( lambda: self.path(dgm, gen), 1)

    # ---- CL-DGM-004
    def test_t_dgm_004_05_a_drawing_that_somebody_made(self):
        """B1, B5: loaded first; no frame, tree or nested shape; null for what stands for no element or has no listed end."""
        cameo = self.launch()
        state = cameo.command("drawings")
        element = lambda n: self.named(state, n)["id"]  # noqa: E731
        machine, lathe, motor, dgm = (element(n) for n in ("Machine", "Lathe", "Motor", "By hand"))
        special = next(e["id"] for e in state["elements"] if e["kind"] == "Generalization" and e["owner"] == lathe)
        data = self.contents(dgm)
        shown = next(d for d in state["diagrams"] if d["id"] == dgm)["shown"]
        shapes = [s for s in shown if s["kind"] == "shape"]
        outer = {"parent_shape_id": None} if declared_api() >= 7 else {}
        self.assertEqual(data["shapes"], sorted(({"id": s["id"], "element_id": s["element"], **dict(zip(("x", "y", "width", "height"), s["bounds"])), **outer}
                                                 for s in shapes), key=lambda s: s["id"]))
        self.assertEqual(len(shapes), 5)
        at = {tuple(s["bounds"][:2]): s["id"] for s in shapes}
        self.assertEqual(data["paths"], sorted(data["paths"], key=lambda p: p["id"]))
        self.assertEqual({p["relationship_id"]: (p["source_shape_id"], p["target_shape_id"]) for p in data["paths"]}, {
            special: (at[400, 300], at[400, 50]), element("motor association"): (at[100, 50], at[700, 50]),
            None: (at[700, 300], at[400, 300]), element("loose"): (None, at[700, 50])})
        # Of several shapes of one element, the first by ID is the one reported and joined; from version 7 on the client says which to join.
        first = min(at[100, 50], at[400, 50])
        self.assert_error(self.shape(dgm, machine), "ALREADY_ON_DIAGRAM", details={"element_id": machine, "presentation_id": first})
        joining = self.generalize(motor, machine)
        if declared_api() >= 7:
            self.assert_error(self.path(dgm, joining), "AMBIGUOUS_SHAPE",
                              details={"field": "target_shape_id", "shape_ids": sorted((at[100, 50], at[400, 50]))})
            path = self.assert_ok(self.path(dgm, joining, target_shape_id=first))
        else:
            path = self.assert_ok(self.path(dgm, joining))
        self.assertEqual((path["source_shape_id"], path["target_shape_id"]), (at[700, 50], first))
        self.assert_ok(self.shape(dgm, element("Bolt"), 0, 600))

    def test_t_dgm_004_06_other_kinds_and_unloaded_diagrams(self):
        """CL-DGM-001 B5 and CL-DGM-002 B5: any diagram is listed and read; before version 7 only a BDD can be drawn on. Cameo loads diagrams late."""
        cameo = self.launch()
        dgm, car, vehicle, gen = self.scene(cameo)
        for element, y in ((car, 300), (vehicle, 50)):
            self.assert_ok(self.shape(dgm, element, 100, y))
        self.assert_ok(self.path(dgm, gen))
        ours = self.contents(dgm)
        cameo.command("unload")                            # as when the project is opened again
        self.assertEqual(self.contents(dgm), ours)
        state = cameo.command("drawings")
        overview, kind = self.named(state, "Overview")["id"], "PackageDiagram" if declared_api() >= 7 else "SysML Package Diagram"
        self.assertEqual([d["id"] for d in self.assert_ok(self.post(LIST, {"type": kind}))["items"]], [overview])
        self.assertEqual({d["name"]: d["type"] for d in self.assert_ok(self.post(LIST, {}))["items"]},
                         {"Structure": "BDD", "By hand": "BDD", "Overview": kind})
        self.assertEqual([s["element_id"] for s in self.contents(overview)["shapes"]], [self.named(state, "Machine")["id"]])
        if declared_api() >= 7:
            self.assert_ok(self.shape(overview, car, 500, 500))
        else:
            self.assert_error(self.shape(overview, car), "UNSUPPORTED_TYPE", details={"type": kind})
            self.assert_error(self.path(overview, gen), "UNSUPPORTED_TYPE", details={"type": kind})
        cameo.command("unload")
        extra = self.make("Block", "Extra")
        self.assert_ok(self.shape(dgm, extra, 500, 50))
        self.assertEqual(len(self.contents(dgm)["shapes"]), 3)

    def test_t_dgm_004_07_reads_do_not_wait_for_the_edt(self):
        """G-005: listing and reading a diagram, and the ID of a shape is not the ID of an element."""
        cameo = self.launch()
        dgm, car, _, _ = self.scene(cameo)
        shape = self.assert_ok(self.shape(dgm, car))
        cameo.command("hold-edt")
        before = self.wait_until_held("edt")
        self.assertEqual(self.contents(dgm)["shapes"], [shape])
        self.assertEqual([d["id"] for d in self.assert_ok(self.post(LIST, {}))["items"]], [dgm])
        self.assert_error(self.get(f"{ELEMENTS}/{shape['id']}"), "ELEMENT_NOT_FOUND", details={"id": shape["id"]})
        self.assertEqual(cameo.state()["sessions"], before["sessions"])

    def test_t_dgm_004_08_a_diagram_that_is_not_loaded_waits_for_the_edt(self):
        """B5: Cameo loads it on the EDT, after a write that is running; a read waits no longer than 8 s, and then changes nothing."""
        cameo = self.launch()
        dgm, car, _, _ = self.scene(cameo)
        shape = self.assert_ok(self.shape(dgm, car))
        read = lambda: Pending(cameo.url, "GET", f"{DIAGRAMS}/{dgm}", None)  # noqa: E731
        asked = [read]
        if declared_api() >= 4:                                      # the other two routes that read a drawing
            asked += [lambda: self.start(f"{DIAGRAMS}/{dgm}/display/query", {}), lambda: self.start(f"{DIAGRAMS}/{dgm}/layout", {})]
        cameo.command("unload")
        cameo.command("hold-edt")
        before = self.wait_until_held("edt")
        waiting = [ask() for ask in asked]
        time.sleep(1)
        self.assertEqual([p.done for p in waiting], [False] * len(asked), "a diagram was loaded while the EDT was busy")
        self.assertEqual([d["id"] for d in self.assert_ok(self.post(LIST, {}))["items"]], [dgm], "the list needs no diagram loaded")
        cameo.command("release")
        replies = [self.assert_ok(p.result()) for p in waiting]
        self.assertEqual(replies[0]["shapes"], [shape])
        self.assertEqual(replies[0], self.contents(dgm))
        cameo.command("unload")
        cameo.command("hold-edt")
        self.wait_until_held("edt")
        late = read()
        self.assert_error(late.result(), "TIMEOUT", details={"started": False})
        self.assertTrue(7 <= late.seconds <= 10, f"after {late.seconds:.1f} s")
        cameo.command("release")
        self.assertEqual(self.contents(dgm), replies[0])
        self.assertEqual(cameo.state()["sessions"], before["sessions"])

    def test_the_black_box_tests_of_diagrams(self):
        for scenario in ("no-project", "uml-project", "sysml-project"):
            with self.subTest(scenario=scenario):
                cameo = self.launch(scenario)
                result = run_against(cameo.url, scenario, declared_api(), pattern="test_dgm.py")
                self.assertGreater(len(result.passed), 0)
                problems = "\n".join(f"{t.id()}\n{trace}" for t, trace in result.failures + result.errors)
                self.assertEqual(problems, "", f"\n{problems}")
