"""CL-DGM-005 to -009, CL-DSP and CL-GUI-001 in the fake Cameo (Phase 4a, api_version 4): what the black-box suite cannot see."""
import time

from conformance.base import declared_api

from .base import PluginCase

DIAGRAMS, LIST, UI = "/api/v1/diagrams", "/api/v1/diagrams/query", "/api/v1/ui"


class DrawingCase(PluginCase):
    api = 4

    def ask(self, diagram_id, what, **body):
        return self.post(f"{DIAGRAMS}/{diagram_id}/{what}", body)

    def contents(self, diagram_id):
        return self.assert_ok(self.get(f"{DIAGRAMS}/{diagram_id}"))

    def shown(self, state, diagram_id):
        """What the fake has on this diagram, by presentation ID."""
        return {s["id"]: s for s in next(d for d in state["diagrams"] if d["id"] == diagram_id)["shown"]}

    def by_hand(self):
        """The diagram "By hand": two shapes of Machine, one of Lathe with one of Motor inside, one of Motor, and a text box."""
        cameo = self.launch()
        parent = self.named(cameo.command("drawings"), "Drawn")["id"]
        self.assert_ok(self.create("Block", "Bystander", parent))          # the first close also gives the parts there their stereotype
        state = cameo.state()
        self.dgm = self.named(state, "By hand")["id"]
        shown = self.shown(state, self.dgm).values()
        self.at = {tuple(s["bounds"][:2]): s["id"] for s in shown if s["kind"] == "shape"}
        self.lines = {next((e["name"] for e in state["elements"] if e["id"] == s["element"]), None): s["id"]
                      for s in shown if s["kind"] == "path"}
        self.nested, = (i for s in shown for i in s["inside"])
        self.contents(self.dgm)                                # so that it is loaded from here on
        self.edits = {
            "move": lambda: self.ask(self.dgm, "shapes/move", shapes=[{"id": self.at[100, 50], "x": 10, "y": 20, "width": 200, "height": 90},
                                                                      {"id": self.at[700, 300], "x": 900, "y": 20}]),
            "route": lambda: self.ask(self.dgm, "paths/route", paths=[{"id": self.lines["motor association"], "points": [{"x": 300, "y": 500}, {"x": 600, "y": 500}]}]),
            "remove": lambda: self.ask(self.dgm, "remove", ids=[self.at[700, 50]]),
            "layout": lambda: self.ask(self.dgm, "layout", allow_write=True),
            "display": lambda: self.ask(self.dgm, "display", presentation_id=self.at[100, 50], values={"AUTOSIZE": True, "LINE_WIDTH": 3}),
        }
        return cameo


class EditingTests(DrawingCase):
    """What the five routes that change a drawing have in common (5.6, shared rules)."""

    def test_t_dgm_006_08_one_session_and_one_undo_step(self):
        """G-004: each edit is one session, and undoing it restores the drawing too."""
        cameo = self.by_hand()
        for what, ask in self.edits.items():
            with self.subTest(what=what):
                before = cameo.state()
                self.assert_ok(ask())
                after = self.assert_one_step(before)
                self.assertNotEqual(after["diagrams"], before["diagrams"])
                self.assertEqual(after["elements"], before["elements"], "the model is untouched")
                self.assertIsNone(after["active_diagram"])
                self.assertEqual(cameo.state()["diagrams"], before["diagrams"])

    def test_t_dgm_006_09_a_failure_at_any_step_leaves_nothing(self):
        """G-006: a cancelled session keeps moves, routes and layouts, so a failed edit is closed and then undone."""
        cameo = self.by_hand()
        start = cameo.state()
        for what, least in (("move", 2), ("route", 2), ("remove", 1), ("layout", 1), ("display", 1)):
            with self.subTest(what=what):
                self.leaves_nothing(self.edits[what], least)
                cameo.command("undo")
                self.assert_untouched(start, cameo.state())

    def test_t_dgm_006_10_the_model_is_untouched_or_nothing_happens(self):
        """D-089: an edit that adds, loses or moves a model element is undone. Cameo's notes on a diagram do not count."""
        cameo = self.by_hand()
        before = cameo.state()
        for what, ask in self.edits.items():
            for how in ("adds", "loses", "moves"):
                with self.subTest(what=what, how=how):
                    cameo.command("surprise", how)
                    self.assert_error(ask(), "INTERNAL_ERROR")
                    self.assert_untouched(before, cameo.state())
            with self.subTest(what=what, how="bookkeeping"):
                cameo.command("surprise", "bookkeeping")
                self.assert_ok(ask())
                cameo.command("undo")

    def test_t_dgm_006_11_every_type_of_diagram(self):
        """D-089: unlike drawing something new, editing works on every type."""
        cameo = self.by_hand()
        dgm = self.named(cameo.state(), "Overview")["id"]
        shape = self.contents(dgm)["shapes"][0]["id"]
        self.assert_ok(self.ask(dgm, "image"))
        moved = self.assert_ok(self.ask(dgm, "shapes/move", shapes=[{"id": shape, "x": 7, "y": 9}]))
        self.assertEqual([(s["x"], s["y"]) for s in moved["shapes"]], [(7, 9)])
        self.assert_ok(self.ask(dgm, "display", presentation_id=shape, values={"LINE_WIDTH": 2}))
        self.assert_ok(self.ask(dgm, "layout", allow_write=True))
        self.assertEqual(self.assert_ok(self.ask(dgm, "remove", ids=[shape]))["removed_ids"], [shape])

    def test_t_dgm_006_12_refused_before_any_session(self):
        """A read-only diagram, and somebody else's session."""
        cameo = self.by_hand()
        before = cameo.command("library")
        library = next(d["id"] for d in self.assert_ok(self.post(LIST, {}))["items"] if d["name"] == "Library diagram")
        for what, body in (("layout", {}), ("layout", {"allow_write": True}), ("display", {"values": {"SHOW_GRID": True}})):
            with self.subTest(what=what, body=body):
                self.assert_error(self.ask(library, what, **body), "ELEMENT_READ_ONLY", details={"id": library})
        self.assert_ok(self.ask(library, "image"))
        self.assert_ok(self.ask(library, "display/query"))
        self.assertEqual(cameo.state()["sessions"], before["sessions"])
        self.assert_untouched(before, cameo.state())
        before = cameo.command("open-session")
        for what, ask in self.edits.items():
            with self.subTest(theirs=what):
                self.assert_error(ask(), "SESSION_CONFLICT")
                self.assert_untouched(before, cameo.state())
        self.assert_ok(self.ask(self.dgm, "layout"))

    def test_t_dgm_006_13_only_what_the_diagram_lists(self):
        """PRESENTATION_NOT_FOUND for a shape inside another, a tree and something on another diagram; a text box can be moved."""
        cameo = self.by_hand()
        state = cameo.state()
        tree = next(s["id"] for s in self.shown(state, self.dgm).values() if s["kind"] == "tree")
        elsewhere = self.contents(self.named(state, "Overview")["id"])["shapes"][0]["id"]
        for one in (self.nested, tree, elsewhere):
            for what, body in (("shapes/move", {"shapes": [{"id": one, "x": 1, "y": 1}]}), ("remove", {"ids": [one]}),
                               ("paths/route", {"paths": [{"id": one, "points": []}]}), ("display/query", {"presentation_id": one})):
                with self.subTest(what=what):
                    self.assert_error(self.ask(self.dgm, what, **body), "PRESENTATION_NOT_FOUND", details={"presentation_id": one})
        self.assert_untouched(state, cameo.state())
        text = self.at[700, 300]
        self.assert_ok(self.ask(self.dgm, "shapes/move", shapes=[{"id": text, "x": 50, "y": 700}]))
        self.assertEqual(self.shown(cameo.state(), self.dgm)[text]["bounds"], [50, 700, 90, 20])


class LineTests(DrawingCase):
    def route(self, path, *points):
        return self.ask(self.dgm, "paths/route", paths=[{"id": path, "points": [{"x": x, "y": y} for x, y in points]}])

    def points(self, data, path):
        return [(p["x"], p["y"]) for p in next(p for p in data["paths"] if p["id"] == path)["points"]]

    def test_t_dgm_007_04_points_run_from_source_to_target(self):
        """B1: Cameo's own order is from supplier to client. The client is a Generalization's source, but the part of a Composition made here."""
        cameo = self.by_hand()
        machine, bolt = (self.named(cameo.state(), n)["id"] for n in ("Machine", "Bolt"))
        self.assert_ok(self.ask(self.dgm, "shapes", element_id=bolt, x=100, y=600))
        ours = self.assert_ok(self.post("/api/v1/relationships", {"type": "Composition", "source_id": machine, "target_id": bolt, "part_name": "bolt"}))
        which = {"source_shape_id": self.at[100, 50]} if declared_api() >= 7 else {}      # Machine is shown twice
        ours = self.assert_ok(self.ask(self.dgm, "paths", relationship_id=ours["id"], **which))["id"]
        for path, bends, reverse in ((ours, [(300, 250), (320, 560)], False), (self.lines[""], [(380, 280), (330, 90)], True),
                                     (self.lines["motor association"], [(200, 400), (650, 450)], True)):
            with self.subTest(reverse=reverse):
                self.assertEqual(self.points(self.contents(self.dgm), path), [])
                data = self.assert_ok(self.route(path, *bends))
                self.assertEqual(self.points(data, path), bends)
                self.assertEqual(self.points(self.contents(self.dgm), path), bends)
                in_cameo = self.shown(cameo.state(), self.dgm)[path]
                self.assertEqual([tuple(p) for p in in_cameo["bends"]], bends[::-1] if reverse else bends)
                self.assertEqual(in_cameo["settings"]["LINK_LINE_STYLE"], "OBLIQUE", "the default style moves bends")
                self.assertEqual(self.points(self.assert_ok(self.route(path)), path), [])

    def test_t_dgm_007_05_the_line_is_what_counts(self):
        """B1, D-066: bends that Cameo merges are fine; a line that goes elsewhere is undone."""
        cameo = self.by_hand()
        path = self.lines["motor association"]
        data = self.assert_ok(self.route(path, (200, 400), (300, 400), (400, 400), (401, 401)))
        self.assertEqual(self.points(data, path), [(200, 400), (401, 401)])
        before = cameo.state()
        cameo.command("fail-canvas", "elsewhere")
        self.assert_error(self.route(path, (200, 600), (400, 700)), "INTERNAL_ERROR")
        self.assert_untouched(before, cameo.state())

    def test_t_dgm_007_06_a_style_that_keeps_bends_stays(self):
        """B1: only a style that would move the bends is replaced."""
        cameo = self.by_hand()
        path = self.lines["motor association"]
        self.assert_ok(self.ask(self.dgm, "display", presentation_id=path, values={"LINK_LINE_STYLE": "BEZIER"}))
        self.assert_ok(self.route(path, (200, 400)))
        self.assertEqual(self.shown(cameo.state(), self.dgm)[path]["settings"]["LINK_LINE_STYLE"], "BEZIER")

    def test_t_dgm_008_05_a_shape_and_its_path_in_one_request(self):
        """B1: the path is gone with the shape when its turn comes. Paths of a shape inside it go too."""
        cameo = self.by_hand()
        lathe, uses = self.at[400, 300], self.lines["motor association"]
        attached = [i for i, s in self.shown(cameo.state(), self.dgm).items() if s["kind"] == "path" and i != uses]
        for ids in ([lathe, *attached], [attached[0], lathe]):
            reply = self.assert_ok(self.ask(self.dgm, "remove", ids=ids))
            self.assertEqual(reply["removed_ids"], sorted([lathe, *attached]))
            self.assertEqual([p["id"] for p in reply["paths"]], [uses])
            cameo.command("undo")


class LayoutTests(DrawingCase):
    def test_t_dgm_009_04_a_preview_is_a_read(self):
        """B4, G-005: no session, and it does not wait for the user interface thread. It counts what CL-DGM-004 lists."""
        cameo = self.by_hand()
        cameo.command("hold-edt")
        before = self.wait_until_held("edt")
        self.assertEqual(self.assert_ok(self.ask(self.dgm, "layout")),
                         {"diagram_id": self.dgm, "preview": True, "shape_count": 5, "path_count": 4})
        self.assertEqual(cameo.state()["sessions"], before["sessions"])

    def test_t_dgm_009_05_too_much_to_lay_out(self):
        """B3: refused before anything changes, for a preview too."""
        for count in (500, 501):
            with self.subTest(count=count):
                cameo = self.launch()
                before = cameo.command("crowd", count)
                dgm = self.named(before, "Crowded")["id"]
                for body in ({}, {"allow_write": True}):
                    reply = self.ask(dgm, "layout", **body)
                    if count > 500:
                        self.assert_error(reply, "DIAGRAM_TOO_LARGE", details={"limit": 500, "count": count})
                    else:
                        self.assert_ok(reply)
                if count > 500:
                    self.assertEqual(cameo.state()["sessions"], before["sessions"])
                    self.assert_untouched(before, cameo.state())

    def test_t_dgm_009_06_cameo_says_it_did_not(self):
        """B2"""
        cameo = self.by_hand()
        before = cameo.state()
        cameo.command("fail-canvas", "false")
        self.assert_error(self.edits["layout"](), "INTERNAL_ERROR")
        self.assert_untouched(before, cameo.state())

    def test_t_dgm_009_07_the_whole_diagram_whatever_is_selected(self):
        """B5: Cameo lays out only what is selected, if anything is. The user's selection is there afterwards."""
        cameo = self.by_hand()
        everything = [s["id"] for s in self.assert_ok(self.edits["layout"]())["shapes"]]
        places = self.contents(self.dgm)["shapes"]
        cameo.command("undo")
        before = cameo.command("show", self.dgm, self.at[100, 50], self.nested)
        self.assertEqual(self.assert_ok(self.edits["layout"]())["shapes"], places)
        after = cameo.state()
        self.assertEqual((after["active_diagram"], sorted(after["selected"])), (self.dgm, sorted(before["selected"])))
        self.assertEqual(len(everything), 5)
        cameo.command("fail-canvas", "false")
        self.assert_error(self.edits["layout"](), "INTERNAL_ERROR")
        self.assertEqual(sorted(cameo.state()["selected"]), sorted(before["selected"]))


class PictureTests(DrawingCase):
    def test_t_dgm_005_06_a_picture_is_no_session(self):
        """B1, B4: also of a diagram that was never loaded; nothing opens and nothing changes."""
        cameo = self.launch()
        before = cameo.command("drawings")
        for name in ("By hand", "Overview"):
            self.assert_ok(self.ask(self.named(before, name)["id"], "image", scale=50))
        after = cameo.state()
        self.assertEqual(after["sessions"], before["sessions"])
        self.assertIsNone(after["active_diagram"])
        self.assertEqual((after["elements"], after["undo_steps"]), (before["elements"], before["undo_steps"]))

    def test_t_dgm_005_07_a_picture_that_is_too_large_or_missing(self):
        """B3: pixels are counted before Cameo draws anything, bytes after compressing."""
        cameo = self.by_hand()
        far = lambda x, y: self.assert_ok(self.ask(self.dgm, "shapes/move", shapes=[{"id": self.at[700, 300], "x": x, "y": y}]))  # noqa: E731
        far(20000, 20000)
        self.assert_error(self.ask(self.dgm, "image"), "IMAGE_TOO_LARGE", details={"reason": "pixels", "limit": 25_000_000})
        far(5000, 1000)
        self.assert_ok(self.ask(self.dgm, "image"))
        cameo.command("fail-canvas", "noisy")
        self.assert_error(self.ask(self.dgm, "image"), "IMAGE_TOO_LARGE", details={"reason": "bytes", "limit": 3_500_000})
        cameo.command("fail-canvas", "null")
        self.assert_error(self.ask(self.dgm, "image"), "INTERNAL_ERROR")


class SettingTests(DrawingCase):
    def settings(self, **which):
        return {s["id"]: s for s in self.assert_ok(self.ask(self.dgm, "display/query", **which))["settings"]}

    def test_t_dsp_001_02_what_cameo_has(self):
        """B1, B2: every kind, a color that is not set, and a font, which is only listed."""
        self.by_hand()
        shape = self.settings(presentation_id=self.at[100, 50])
        self.assertEqual(list(shape), sorted(shape))
        self.assertEqual({i: (s["kind"], s["value"]) for i, s in shape.items()}, {
            "AUTOSIZE": ("boolean", False), "FILL_COLOR": ("color", "#DDCD9E"), "FONT": ("other", None), "LINE_WIDTH": ("integer", 1),
            "PEN_COLOR": ("color", None), "STEREOTYPES_DISPLAY_MODE": ("choice", "STEREOTYPE_DISPLAY_MODE_TEXT"),
            "SUPPRESS_CLASS_OPERATIONS": ("boolean", True)})
        self.assertEqual(self.settings(presentation_id=self.lines[""])["LINK_LINE_STYLE"], {
            "id": "LINK_LINE_STYLE", "name": "Path Style", "kind": "choice", "value": "RECTILINEAR", "choices": ["RECTILINEAR", "OBLIQUE", "BEZIER"]})
        self.assertEqual(sorted(self.settings()), ["DIAGRAM_BACKGROUND_COLOR", "GRID_SIZE", "SHOW_GRID"])

    def test_t_dsp_002_05_cameo_would_store_anything(self):
        """B4: Cameo takes a wrong value without a word, so the plugin must refuse it."""
        cameo = self.by_hand()
        shape = self.at[100, 50]
        before = cameo.state()
        for name, value, reason in (
                ("AUTOSIZE", "yes", "wrong_type"), ("AUTOSIZE", None, "wrong_type"), ("FILL_COLOR", None, "wrong_type"),
                ("FILL_COLOR", "red", "not_a_color"), ("FILL_COLOR", "#ffffff", "not_a_color"), ("FONT", "Arial", "read_only"),
                ("LINE_WIDTH", "3", "wrong_type"), ("LINE_WIDTH", True, "wrong_type"), ("LINE_WIDTH", -1, "out_of_range"),
                ("LINE_WIDTH", 2 ** 31, "out_of_range"), ("STEREOTYPES_DISPLAY_MODE", "ICON", "unknown_choice")):
            with self.subTest(name=name, value=value):
                self.assert_error(self.ask(self.dgm, "display", presentation_id=shape, values={name: value}),
                                  "INVALID_VALUE", details={"name": name, "reason": reason})
        self.assert_untouched(before, cameo.state())
        reply = self.assert_ok(self.ask(self.dgm, "display", presentation_id=shape, values={"PEN_COLOR": "#0000FF", "LINE_WIDTH": 0}))
        self.assertEqual(reply["settings"], list(self.settings(presentation_id=shape).values()))
        after = self.shown(cameo.state(), self.dgm)
        self.assertEqual(after[shape]["settings"], {**self.shown(before, self.dgm)[shape]["settings"],
                                                    "PEN_COLOR": "java.awt.Color[r=0,g=0,b=255]", "LINE_WIDTH": "0"})


class ScreenTests(DrawingCase):
    def test_t_gui_001_03_what_the_user_selected(self):
        """B3, T2: parts of shapes by their own ID; lines of the tree that stand for no element are left out."""
        cameo = self.by_hand()
        machine, lathe = (self.named(cameo.state(), n)["id"] for n in ("Machine", "Lathe"))
        self.assertEqual(self.assert_ok(self.get(UI)), {"active_diagram": None, "selected_presentation_ids": [], "selected_element_ids": []})
        cameo.command("show", self.dgm, self.at[700, 50], self.nested)
        before = cameo.command("select-tree", machine, "-", lathe)
        data = self.assert_ok(self.get(UI))
        self.assertEqual(data["active_diagram"], {k: v for k, v in self.contents(self.dgm).items() if k not in ("shapes", "paths")})
        self.assertEqual(data["selected_presentation_ids"], sorted([self.at[700, 50], self.nested]))
        self.assertEqual(data["selected_element_ids"], sorted([machine, lathe]))
        self.assertEqual(cameo.state()["sessions"], before["sessions"])

    def test_t_gui_001_04_it_gives_up_before_the_client_does(self):
        """B1: 8 s, because the server waits only 10 s for a read."""
        cameo = self.by_hand()
        cameo.command("hold-edt")
        self.wait_until_held("edt")
        begin = time.monotonic()
        self.assert_error(self.get(UI), "TIMEOUT")
        self.assertLess(time.monotonic() - begin, 9.5)
