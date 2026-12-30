"""CL-DGM-005 to -009, CL-DSP-001 and -002, CL-GUI-001: edit a diagram and look at it (Phase 4a, api_version 4)."""
import base64
import re
import struct
import uuid

from contract_constants import (COLOR_RE, DISPLAY_FIELDS, IMAGE_BYTES_MAX, IMAGE_FIELDS, IMAGE_PIXELS_MAX, LAYOUT_FIELDS,
                                LAYOUT_PREVIEW_FIELDS, REMOVED_FIELDS,
                                SETTING_FIELDS, SETTING_KINDS, UI_FIELDS)

from .base import needs
from .test_dgm import SYSML, DiagramCase

UI = "/api/v1/ui"


class DrawingCase(DiagramCase):
    def edit(self, diagram_id, what, **body):
        return self.post(f"/api/v1/diagrams/{self.quoted(diagram_id)}/{what}", body)

    def edited(self, diagram_id, what, **body):
        """An edit that succeeds; its reply must be exactly what a read then returns (5.6)."""
        data = self.assert_ok(self.edit(diagram_id, what, **body))
        self.assertEqual({k: v for k, v in data.items() if k not in ("removed_ids", "preview")}, self.contents(diagram_id))
        return data

    def drawing(self):
        """A BDD with <vehicle> above <car> and the Generalization between them."""
        pkg, dgm = self.bdd(f"drawing-{uuid.uuid4().hex[:8]}")
        self.pkg, self.vehicle, self.car = pkg, *self.blocks(pkg, "Vehicle", "Car")
        gen = self.assert_ok(self.relate(type="Generalization", source_id=self.car, target_id=self.vehicle))["id"]
        self.top = self.shape_ok(dgm["id"], self.vehicle, x=100, y=50)
        self.bottom = self.shape_ok(dgm["id"], self.car, x=100, y=400)
        self.path = self.assert_ok(self.add_path(dgm["id"], relationship_id=gen))
        return dgm["id"]

    def by_id(self, items):
        return {i["id"]: i for i in items}

    def picture(self, diagram_id, **body):
        data = self.assert_ok(self.edit(diagram_id, "image", **body))
        self.assertEqual(set(data), set(IMAGE_FIELDS))
        png = base64.b64decode(data["data"], validate=True)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", png[16:24]), (data["width"], data["height"]))
        self.assertLessEqual(len(png), IMAGE_BYTES_MAX)
        self.assertEqual((data["id"], data["format"]), (diagram_id, "png"))
        return data

    def invalid(self, what, body, field, reason):
        with self.subTest(what=what, body=str(body)[:120]):
            details = {"reason": reason} if field is None else {"field": field, "reason": reason}
            self.assert_error(self.edit("d", what, **body), "INVALID_REQUEST", details=details)


class ImageTests(DrawingCase):
    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_005_01_a_png_of_the_requested_scale(self):
        dgm = self.drawing()
        before = self.contents(dgm)
        plain, large = self.picture(dgm), self.picture(dgm, scale=200)
        self.assertEqual((plain["scale"], large["scale"]), (100, 200))
        for side in ("width", "height"):
            self.assertAlmostEqual(large[side] / plain[side], 2, delta=0.1)
        self.assertEqual(self.contents(dgm), before)

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_005_02_the_image_shows_the_current_drawing(self):
        dgm = self.drawing()
        before = self.picture(dgm)
        self.edited(dgm, "shapes/move", shapes=[{"id": self.bottom["id"], "x": 1500, "y": 400}])
        self.assertGreater(self.picture(dgm)["width"], before["width"] + 1000)

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_005_03_a_huge_image_is_refused(self):
        dgm = self.drawing()
        self.edited(dgm, "shapes/move", shapes=[{"id": self.bottom["id"], "x": 90000, "y": 90000}])
        self.assert_error(self.edit(dgm, "image"), "IMAGE_TOO_LARGE", details={"reason": "pixels", "limit": IMAGE_PIXELS_MAX})

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_005_05_an_empty_diagram_has_a_picture(self):
        _, dgm = self.bdd()
        data = self.picture(dgm["id"])
        self.assertGreater(min(data["width"], data["height"]), 0)

    @needs(api=4)
    def test_t_dgm_005_04_invalid_requests(self):
        for body, field, reason in (({"format": "png"}, "format", "unknown"), ({"scale": "100"}, "scale", "wrong_type"),
                                    ({"scale": None}, "scale", "wrong_type"), ({"scale": 24}, "scale", "out_of_range"),
                                    ({"scale": 401}, "scale", "out_of_range")):
            self.invalid("image", body, field, reason)


class MoveTests(DrawingCase):
    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_006_01_move_and_resize(self):
        dgm = self.drawing()
        data = self.edited(dgm, "shapes/move", shapes=[{"id": self.top["id"], "x": 700, "y": 90},
                                                       {"id": self.bottom["id"], "x": 0, "y": 600, "width": 420, "height": 310}])
        shapes = self.by_id(data["shapes"])
        self.assertEqual(shapes[self.top["id"]], {**self.top, "x": 700, "y": 90})          # without a size, the size stays
        grown = shapes[self.bottom["id"]]
        self.assertEqual((grown["x"], grown["y"], grown["element_id"]), (0, 600, self.car))
        self.assertGreaterEqual(grown["width"], 420)
        self.assertGreaterEqual(grown["height"], 310)
        self.assertEqual([p["id"] for p in data["paths"]], [self.path["id"]])

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_006_02_other_shapes_stay(self):
        dgm = self.drawing()
        data = self.edited(dgm, "shapes/move", shapes=[{"id": self.bottom["id"], "x": 900, "y": 900}])
        self.assertEqual(self.by_id(data["shapes"])[self.top["id"]], self.top)

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_006_03_all_or_nothing(self):
        dgm = self.drawing()
        before, good = self.contents(dgm), {"id": self.top["id"], "x": 700, "y": 700}
        bad = {"x": 1, "y": 1}
        self.assert_error(self.edit(dgm, "shapes/move", shapes=[good, {"id": "nope", **bad}]), "PRESENTATION_NOT_FOUND",
                          details={"presentation_id": "nope"})
        self.assert_error(self.edit(dgm, "shapes/move", shapes=[good, {"id": self.vehicle, **bad}]), "PRESENTATION_NOT_FOUND",
                          details={"presentation_id": self.vehicle})              # an element ID is no presentation ID
        self.assertEqual(self.contents(dgm), before)

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_006_04_a_path_cannot_be_moved(self):
        dgm = self.drawing()
        self.assert_error(self.edit(dgm, "shapes/move", shapes=[{"id": self.path["id"], "x": 1, "y": 1}]), "NOT_APPLICABLE",
                          details={"type": "path", "name": "bounds"})

    @needs(api=4)
    def test_t_dgm_006_05_invalid_requests(self):
        ok = {"id": "s", "x": 0, "y": 0}
        for body, field, reason in (
                ({}, "shapes", "missing"), ({"shapes": {}}, "shapes", "wrong_type"), ({"shapes": []}, None, "nothing_to_set"),
                ({"shapes": [ok] * 501}, "shapes", "out_of_range"), ({"shapes": ["s"]}, "shapes[0]", "wrong_type"),
                ({"shapes": [ok, {**ok, "z": 1}]}, "shapes[1].z", "unknown"), ({"shapes": [{"x": 0, "y": 0}]}, "shapes[0].id", "missing"),
                ({"shapes": [{**ok, "id": " "}]}, "shapes[0].id", "blank"), ({"shapes": [{"id": "s", "x": 0}]}, "shapes[0].y", "missing"),
                ({"shapes": [{**ok, "x": -1}]}, "shapes[0].x", "out_of_range"), ({"shapes": [{**ok, "x": 1.5}]}, "shapes[0].x", "wrong_type"),
                ({"shapes": [{**ok, "width": 10}]}, "shapes[0].height", "missing"),
                ({"shapes": [{**ok, "id": "a"}, ok, ok]}, "shapes[2].id", "duplicate")):
            self.invalid("shapes/move", body, field, reason)


class RouteTests(DrawingCase):
    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_007_01_bend_a_path_and_straighten_it(self):
        dgm = self.drawing()
        points = [{"x": 500, "y": 420}, {"x": 500, "y": 70}]
        data = self.edited(dgm, "paths/route", paths=[{"id": self.path["id"], "points": points}])
        self.assertEqual(data["paths"], [{**self.path, "points": points}])
        self.assertEqual(self.by_id(data["shapes"]), self.by_id([self.top, self.bottom]))
        data = self.edited(dgm, "paths/route", paths=[{"id": self.path["id"], "points": []}])
        self.assertEqual(data["paths"][0]["points"], [])

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_007_02_a_shape_has_no_points(self):
        dgm = self.drawing()
        self.assert_error(self.edit(dgm, "paths/route", paths=[{"id": self.top["id"], "points": []}]), "NOT_APPLICABLE",
                          details={"type": "shape", "name": "points"})

    @needs(api=4)
    def test_t_dgm_007_03_invalid_requests(self):
        for path, field, reason in (
                ({"id": "p"}, "paths[0].points", "missing"), ({"id": "p", "points": 1}, "paths[0].points", "wrong_type"),
                ({"id": "p", "points": [[1, 2]]}, "paths[0].points[0]", "wrong_type"),
                ({"id": "p", "points": [{"x": 1, "y": 1}, {"x": 1}]}, "paths[0].points[1].y", "missing"),
                ({"id": "p", "points": [{"x": 1, "y": 100001}]}, "paths[0].points[0].y", "out_of_range"),
                ({"id": "p", "points": [{"x": 1, "y": 1}] * 101}, "paths[0].points", "out_of_range")):
            self.invalid("paths/route", {"paths": [path]}, field, reason)


class RemoveTests(DrawingCase):
    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_008_01_removing_a_shape_takes_its_paths_and_keeps_the_model(self):
        dgm = self.drawing()
        data = self.edited(dgm, "remove", ids=[self.bottom["id"]])
        self.assertEqual(set(data), set(REMOVED_FIELDS))
        self.assertEqual((data["shapes"], data["paths"]), ([self.top], []))
        self.assertEqual(data["removed_ids"], sorted([self.bottom["id"], self.path["id"]]))
        self.assertEqual(self.assert_ok(self.get_element(self.car))["name"], "Car")
        related = self.assert_ok(self.post("/api/v1/relationships/query", {"element_id": self.car}))["items"]
        self.assertEqual([r["id"] for r in related], [self.path["relationship_id"]])
        self.shape_ok(dgm, self.car, x=100, y=400)                                # it can be shown again

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_008_02_removing_a_path_keeps_its_shapes(self):
        dgm = self.drawing()
        data = self.edited(dgm, "remove", ids=[self.path["id"]])
        self.assertEqual(self.by_id(data["shapes"]), self.by_id([self.top, self.bottom]))
        self.assertEqual((data["paths"], data["removed_ids"]), ([], [self.path["id"]]))

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_008_03_all_or_nothing(self):
        dgm = self.drawing()
        before = self.contents(dgm)
        self.assert_error(self.edit(dgm, "remove", ids=[self.top["id"], "nope"]), "PRESENTATION_NOT_FOUND",
                          details={"presentation_id": "nope"})
        self.assertEqual(self.contents(dgm), before)

    @needs(api=4)
    def test_t_dgm_008_04_invalid_requests(self):
        for body, field, reason in (({}, "ids", "missing"), ({"ids": "s"}, "ids", "wrong_type"), ({"ids": []}, None, "nothing_to_set"),
                                    ({"ids": ["a", 1]}, "ids[1]", "wrong_type"), ({"ids": [""]}, "ids[0]", "blank"),
                                    ({"ids": ["a", "b", "a"]}, "ids[2]", "duplicate"), ({"ids": ["a"], "force": True}, "force", "unknown")):
            self.invalid("remove", body, field, reason)


class LayoutTests(DrawingCase):
    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_009_01_layout_separates_overlapping_shapes(self):
        dgm = self.drawing()
        self.edited(dgm, "shapes/move", shapes=[{"id": self.bottom["id"], "x": 100, "y": 50}])
        data = self.edited(dgm, "layout", allow_write=True)
        self.assertEqual(set(data), set(LAYOUT_FIELDS))
        self.assertIs(data["preview"], False)
        a, b = data["shapes"]
        self.assertTrue(a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
                        or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"], data["shapes"])
        self.assertEqual({s["id"]: s["element_id"] for s in data["shapes"]},
                         {self.top["id"]: self.vehicle, self.bottom["id"]: self.car})
        self.assertEqual([{**p, "points": 0} for p in data["paths"]], [{**self.path, "points": 0}])

    @needs(api=4)
    def test_t_dgm_009_02_invalid_requests(self):
        self.invalid("layout", {"style": "tree"}, "style", "unknown")
        for value in ("true", 1, None):
            self.invalid("layout", {"allow_write": value}, "allow_write", "wrong_type")

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_009_03_only_a_preview_without_allow_write(self):
        dgm = self.drawing()
        before = self.contents(dgm)
        for body in ({}, {"allow_write": False}):
            with self.subTest(body=body):
                data = self.assert_ok(self.edit(dgm, "layout", **body))
                self.assertEqual(set(data), set(LAYOUT_PREVIEW_FIELDS))
                self.assertEqual(data, {"diagram_id": dgm, "preview": True, "shape_count": 2, "path_count": 1})
                self.assertEqual(self.contents(dgm), before)


class SettingsCase(DrawingCase):
    def settings(self, diagram_id, **body):
        data = self.assert_ok(self.edit(diagram_id, "display/query", **body))
        self.assertEqual(set(data), set(DISPLAY_FIELDS))
        self.assertEqual((data["diagram_id"], data["presentation_id"]), (diagram_id, body.get("presentation_id")))
        return data

    def first(self, data, kind):
        """The first setting of a kind; which settings exist is Cameo's business, so no test names one."""
        found = [s for s in data["settings"] if s["kind"] == kind and s["value"] is not None]
        self.assertTrue(found, f"no {kind} setting in {data}")
        return found[0]


class DisplayTests(SettingsCase):
    @needs(SYSML, mutates=True, api=4)
    def test_t_dsp_001_01_settings_of_a_shape_a_path_and_the_diagram(self):
        dgm = self.drawing()
        python = {"boolean": bool, "integer": int, "text": str, "color": str, "choice": str}
        for body in ({"presentation_id": self.top["id"]}, {"presentation_id": self.path["id"]}, {}):
            settings = self.settings(dgm, **body)["settings"]
            ids = [s["id"] for s in settings]
            self.assertTrue(ids)
            self.assertEqual(ids, sorted(set(ids)))
            for s in settings:
                with self.subTest(setting=s):
                    self.assertEqual(set(s), set(SETTING_FIELDS))
                    self.assertIn(s["kind"], SETTING_KINDS)
                    self.assertTrue(s["id"].strip() and s["name"].strip())
                    self.assertEqual(isinstance(s["choices"], list), s["kind"] == "choice")
                    if s["kind"] == "other":
                        self.assertIsNone(s["value"])
                    elif s["value"] is not None:
                        self.assertIs(type(s["value"]), python[s["kind"]])
                    if s["kind"] == "color" and s["value"] is not None:
                        self.assertRegex(s["value"], re.compile(f"^{COLOR_RE}$"))
                    if s["kind"] == "choice" and s["value"] is not None:
                        self.assertIn(s["value"], s["choices"])

    @needs(SYSML, mutates=True, api=4)
    def test_t_dsp_002_01_set_and_read_back(self):
        dgm = self.drawing()
        shape = {"presentation_id": self.top["id"]}
        before = self.settings(dgm, **shape)
        flag, color = self.first(before, "boolean"), self.first(before, "color")
        values = {flag["id"]: not flag["value"], color["id"]: "#12AB9F"}
        after = self.assert_ok(self.edit(dgm, "display", **shape, values=values))
        self.assertEqual(self.settings(dgm, **shape), after)
        now = {s["id"]: s["value"] for s in after["settings"]}
        self.assertEqual({i: now[i] for i in values}, values)
        self.assertEqual(self.settings(dgm, presentation_id=self.bottom["id"])["settings"], before["settings"])   # this shape only

    @needs(SYSML, mutates=True, api=4)
    def test_t_dsp_002_02_refused_requests_change_nothing(self):
        dgm = self.drawing()
        shape = {"presentation_id": self.top["id"]}
        before = self.settings(dgm, **shape)
        flag, color = self.first(before, "boolean"), self.first(before, "color")
        good = {flag["id"]: not flag["value"]}
        self.assert_error(self.edit(dgm, "display", **shape, values={**good, "no such setting": 1}), "NOT_APPLICABLE",
                          details={"type": "shape", "name": "no such setting"})
        for bad in ("red", "#12ab9f", "#FFF"):
            self.assert_error(self.edit(dgm, "display", **shape, values={**good, color["id"]: bad}), "INVALID_VALUE",
                              details={"name": color["id"], "reason": "not_a_color"})
        for name, bad in ((flag["id"], "true"), (flag["id"], 1), (flag["id"], None), (color["id"], 255)):
            self.assert_error(self.edit(dgm, "display", **shape, values={name: bad}), "INVALID_VALUE",
                              details={"name": name, "reason": "wrong_type"})
        self.assertEqual(self.settings(dgm, **shape), before)

    @needs(SYSML, mutates=True, api=4)
    def test_t_dsp_002_03_unknown_presentation(self):
        dgm = self.drawing()
        for resp in (self.edit(dgm, "display/query", presentation_id="nope"),
                     self.edit(dgm, "display", presentation_id="nope", values={"a": 1})):
            self.assert_error(resp, "PRESENTATION_NOT_FOUND", details={"presentation_id": "nope"})

    @needs(api=4)
    def test_t_dsp_002_04_invalid_requests(self):
        for what, body, field, reason in (
                ("display/query", {"presentation_id": None}, "presentation_id", "wrong_type"),
                ("display/query", {"presentation_id": ""}, "presentation_id", "blank"), ("display/query", {"id": "s"}, "id", "unknown"),
                ("display", {}, "values", "missing"), ("display", {"values": []}, "values", "wrong_type"),
                ("display", {"values": {}}, None, "nothing_to_set"),
                ("display", {"presentation_id": 1, "values": {}}, "presentation_id", "wrong_type")):
            self.invalid(what, body, field, reason)


EDITS = (("image", {}), ("shapes/move", {"shapes": [{"id": "s", "x": 0, "y": 0}]}), ("paths/route", {"paths": [{"id": "p", "points": []}]}),
         ("remove", {"ids": ["s"]}), ("layout", {}), ("display/query", {}), ("display", {"values": {"a": 1}}))


class UiAndPrecedenceTests(DrawingCase):
    @needs(SYSML, "uml-project", api=4)
    def test_t_gui_001_01_schema(self):
        data = self.assert_ok(self.get(UI))
        self.assertEqual(set(data), set(UI_FIELDS))
        active = data["active_diagram"]
        if active is None:
            self.assertEqual(data["selected_presentation_ids"], [])
        else:
            contents = self.contents(active["id"])
            self.assertEqual(active, {k: contents[k] for k in active})
        for field in UI_FIELDS[1:]:
            self.assertEqual(data[field], sorted(set(data[field])))

    @needs(SYSML, mutates=True, api=4)
    def test_t_gui_001_02_the_bridge_leaves_the_screen_alone(self):
        before = self.assert_ok(self.get(UI))
        dgm = self.drawing()
        self.picture(dgm)
        self.edited(dgm, "shapes/move", shapes=[{"id": self.top["id"], "x": 300, "y": 300}])
        self.edited(dgm, "layout", allow_write=True)
        self.edited(dgm, "remove", ids=[self.path["id"]])
        self.assertEqual(self.assert_ok(self.get(UI)), before)

    @needs(SYSML, mutates=True, api=4)
    def test_t_dgm_006_06_unknown_diagram_on_every_route(self):
        pkg = self.fresh_package("dgm")
        for what, body in EDITS:
            with self.subTest(route=what):
                self.assert_error(self.edit(pkg, what, **body), "DIAGRAM_NOT_FOUND", details={"id": pkg})

    @needs("no-project", api=4)
    def test_t_dgm_006_07_no_project(self):
        for what, body in EDITS:
            with self.subTest(route=what):
                self.assert_error(self.edit("d", what, **body), "NO_ACTIVE_PROJECT", details={})
        self.assert_error(self.get(UI), "NO_ACTIVE_PROJECT", details={})


class PhaseFourAEndToEnd(SettingsCase):
    @needs(SYSML, mutates=True, api=4)
    def test_t_ph4a_001_tidy_a_diagram_and_look_at_it(self):
        """The Phase 4a exit scenario (contract 5.6)."""
        dgm = self.drawing()
        self.edited(dgm, "shapes/move", shapes=[{"id": self.top["id"], "x": 40, "y": 40, "width": 300, "height": 200}])
        flag = self.first(self.settings(dgm, presentation_id=self.top["id"]), "boolean")
        self.assert_ok(self.edit(dgm, "display", presentation_id=self.top["id"], values={flag["id"]: not flag["value"]}))
        final = self.edited(dgm, "layout", allow_write=True)
        del final["preview"]
        self.assertEqual(len(final["shapes"]), 2)
        self.picture(dgm)
        self.assertEqual(self.contents(dgm), final)
        self.assert_ok(self.delete(self.pkg, {"allow_write": True}))
        self.assert_error(self.edit(dgm, "image"), "DIAGRAM_NOT_FOUND", details={"id": dgm})
