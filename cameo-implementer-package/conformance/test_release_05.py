"""Release 0.5 (api_version 9, contract 5.11): labels of lines, many settings at once, and texts."""
from contract_constants import ITEMS_MAX, LABEL_FIELDS, LABEL_PATH_FIELDS

from .base import needs
from .test_drawing import SettingsCase
from .test_release_03 import SYSML, UML

ANY = (SYSML, UML)
REPLACE = "/api/v1/texts/replace"
NOTHING = {"reason": "nothing_to_set"}


class CleanupCase(SettingsCase):
    def lines(self):
        """The drawing of 5.6, and Car "feeds" Vehicle as a second line."""
        dgm = self.drawing()
        self.feeds = self.assert_ok(self.relate(type="Dependency", source_id=self.car, target_id=self.vehicle, name="feeds"))["id"]
        self.line = self.assert_ok(self.add_path(dgm, relationship_id=self.feeds))
        return dgm

    def labels(self, diagram_id, **body):
        data = self.assert_ok(self.edit(diagram_id, "labels/query", **body))
        self.assertEqual((set(data), data["diagram_id"]), ({"diagram_id", "paths"}, diagram_id))
        self.assertEqual([p["id"] for p in data["paths"]], sorted(p["id"] for p in data["paths"]))
        return self.by_id(data["paths"])

    def batch(self, diagram_id, *items):
        return self.edit(diagram_id, "display/batch", items=list(items))

    def replace(self, *items, **body):
        return self.post(REPLACE, {"items": [dict(zip(("element_id", "field", "expected", "value"), i)) for i in items], **body})

    def invalid(self, resp, field, reason):
        self.assert_error(resp, "INVALID_REQUEST", details={"field": field, "reason": reason} if field else {"reason": reason})


class LabelTests(CleanupCase):
    @needs(SYSML, mutates=True, api=9)
    def test_t_lbl_001_01_every_line_with_its_labels(self):
        dgm = self.lines()
        paths = self.labels(dgm)
        self.assertEqual(set(paths), {p["id"] for p in self.contents(dgm)["paths"]})
        for path in paths.values():
            self.assertEqual(set(path), set(LABEL_PATH_FIELDS))
            self.assertIn(path["name_shown"], (True, False, None))
            self.assertEqual([x["id"] for x in path["labels"]], sorted({x["id"] for x in path["labels"]}))
            for label in path["labels"]:
                self.assertEqual(set(label), set(LABEL_FIELDS))
                self.assertIsInstance(label["text"], str)
                for field in LABEL_FIELDS[2:]:
                    self.assertIs(type(label[field]), int)
                self.assertGreater(label["width"] * label["height"], 0)
        self.assertIsNone(paths[self.path["id"]]["name"], "a Generalization has no name")
        for shown in (False, True):
            self.assert_ok(self.batch(dgm, {"presentation_id": self.line["id"], "values": {"SHOW_NAME": shown}}))
            line = self.labels(dgm)[self.line["id"]]
            self.assertEqual((line["name"], line["name_shown"]), ("feeds", shown))
            self.assertEqual(sum("feeds" in x["text"] for x in line["labels"]), int(shown))

    @needs(SYSML, mutates=True, api=9)
    def test_t_lbl_001_02_only_the_lines_named(self):
        dgm = self.lines()
        every = self.labels(dgm)
        for body in ([self.line["id"]], [self.line["id"], self.path["id"]]):
            self.assertEqual(self.labels(dgm, path_ids=body), {i: every[i] for i in body})
        for route in ("labels/query", "labels/reset"):
            self.assert_error(self.edit(dgm, route, path_ids=[self.line["id"], self.top["id"]]), "NOT_APPLICABLE",
                              details={"type": "shape", "name": "labels"})
            self.assert_error(self.edit(dgm, route, path_ids=[self.top["id"], "nope"]), "PRESENTATION_NOT_FOUND", details={"presentation_id": "nope"})

    @needs(SYSML, mutates=True, api=9)
    def test_t_lbl_001_03_invalid_requests(self):
        dgm = self.lines()
        ids = [self.line["id"]]
        for route in ("labels/query", "labels/reset"):
            for body, field, reason in (
                    ({"path_ids": ids, "zoom": 1}, "zoom", "unknown"), ({"path_ids": None}, "path_ids", "wrong_type"),
                    ({"path_ids": ids[0]}, "path_ids", "wrong_type"), ({"path_ids": []}, None, "nothing_to_set"),
                    ({"path_ids": [str(i) for i in range(ITEMS_MAX + 1)]}, "path_ids", "out_of_range"),
                    ({"path_ids": ids + [7]}, "path_ids[1]", "wrong_type"), ({"path_ids": [" "] + ids}, "path_ids[0]", "blank"),
                    ({"path_ids": ids + ids}, "path_ids[1]", "duplicate")):
                with self.subTest(route=route, field=field, reason=reason):
                    self.invalid(self.edit(dgm, route, **body), field, reason)
        self.invalid(self.edit(dgm, "labels/reset"), "path_ids", "missing")
        for route, body in (("labels/query", {}), ("labels/reset", {"path_ids": ids}), ("display/batch", {"items": [{"presentation_id": None, "values": {"X": 1}}]})):
            self.assert_error(self.edit("no-such-diagram", route, **body), "DIAGRAM_NOT_FOUND", details={"id": "no-such-diagram"})

    @needs(SYSML, mutates=True, api=9)
    def test_t_lbl_002_01_a_reset_touches_only_labels(self):
        dgm = self.lines()
        self.assert_ok(self.edit(dgm, "paths/route", paths=[{"id": self.path["id"], "points": [{"x": 700, "y": 300}]}]))
        self.assert_ok(self.batch(dgm, {"presentation_id": self.line["id"], "values": {"SHOW_NAME": False}}))
        drawing, labels = self.contents(dgm), self.labels(dgm)
        for ids in ([self.line["id"]], [self.path["id"], self.line["id"]]) * 2:
            data = self.assert_ok(self.edit(dgm, "labels/reset", path_ids=ids))
            self.assertEqual(self.by_id(data["paths"]), {i: labels[i] for i in ids}, "a hidden name stays hidden")
        self.assertEqual((self.contents(dgm), self.labels(dgm)), (drawing, labels))

    @needs("no-project", api=9)
    def test_t_lbl_001_04_no_project_open(self):
        for route, body in (("labels/query", {}), ("labels/reset", {"path_ids": ["p"]}),
                            ("display/batch", {"items": [{"presentation_id": None, "values": {"X": 1}}]})):
            with self.subTest(route=route):
                self.assert_error(self.edit("d", route, **body), "NO_ACTIVE_PROJECT", details={})
        self.assert_error(self.replace(("e", "name", "a", "b")), "NO_ACTIVE_PROJECT", details={})


class BatchTests(CleanupCase):
    def three(self, dgm):
        """One flag each of a shape, a line and the diagram, turned round, as items; and what there is before."""
        ids = (self.top["id"], self.line["id"], None)
        before = {i: {s["id"]: s["value"] for s in self.now(dgm, i)["settings"]} for i in ids + (self.bottom["id"], self.path["id"])}
        flags = {i: self.first(self.now(dgm, i), "boolean") for i in ids}
        return before, [{"presentation_id": i, "values": {f["id"]: not f["value"]}, "expected": {f["id"]: f["value"]}} for i, f in flags.items()]

    def now(self, dgm, presentation_id):
        return self.settings(dgm, **({"presentation_id": presentation_id} if presentation_id else {}))

    def assert_same(self, dgm, before):
        self.assertEqual({i: {s["id"]: s["value"] for s in self.now(dgm, i)["settings"]} for i in before}, before)

    @needs(SYSML, mutates=True, api=9)
    def test_t_dsp_003_01_three_things_at_once(self):
        dgm = self.lines()
        before, items = self.three(dgm)
        for _ in range(2):                                                  # the second time there is nothing left to do
            data = self.assert_ok(self.batch(dgm, *({k: v for k, v in i.items() if k != "expected"} for i in items)))
            self.assertEqual(data, {"diagram_id": dgm, "items": [{k: v for k, v in i.items() if k != "expected"} for i in items]})
        self.assert_error(self.batch(dgm, *items), "VALUE_CHANGED", details={"index": 0, "name": next(iter(items[0]["values"]))})
        back = [{"presentation_id": i["presentation_id"], "values": i["expected"], "expected": i["values"]} for i in items]
        self.assert_ok(self.batch(dgm, *back))
        self.assert_same(dgm, before)

    @needs(SYSML, mutates=True, api=9)
    def test_t_dsp_003_02_one_bad_item_and_nothing_changes(self):
        dgm = self.lines()
        before, (shape, line, own) = self.three(dgm)
        color = self.first(self.now(dgm, self.bottom["id"]), "color")["id"]
        bottom = lambda **values: {"presentation_id": self.bottom["id"], "values": values}  # noqa: E731
        unknown = {"presentation_id": "nope", "values": {"X": 1}}
        for items, code, details in (
                ((shape, line, unknown), "PRESENTATION_NOT_FOUND", {"presentation_id": "nope"}),
                ((shape, bottom(NO_SUCH_SETTING=1), unknown), "PRESENTATION_NOT_FOUND", {"presentation_id": "nope"}),
                ((shape, bottom(NO_SUCH_SETTING=1)), "NOT_APPLICABLE", {"type": "shape", "name": "NO_SUCH_SETTING"}),
                ((own, bottom(**{color: "red"})), "INVALID_VALUE", {"name": color, "reason": "not_a_color"}),
                (({**shape, "expected": shape["values"]}, bottom(**{color: 1})), "INVALID_VALUE", {"name": color, "reason": "wrong_type"})):
            with self.subTest(code=code, details=details):
                self.assert_error(self.batch(dgm, *items), code, details=details)
                self.assert_same(dgm, before)

    @needs(SYSML, mutates=True, api=9)
    def test_t_dsp_003_03_what_is_no_longer_as_expected(self):
        dgm = self.lines()
        before, (shape, line, own) = self.three(dgm)
        for wrong in ({**line, "expected": line["values"]}, {**line, "expected": {i: int(v) for i, v in line["expected"].items()}}):
            self.assert_error(self.batch(dgm, shape, own, wrong), "VALUE_CHANGED", details={"index": 2, "name": next(iter(line["values"]))})
            self.assert_same(dgm, before)
        self.assert_ok(self.batch(dgm, shape, own, line))

    @needs(SYSML, mutates=True, api=9)
    def test_t_dsp_003_04_invalid_requests(self):
        dgm = self.lines()
        good = {"presentation_id": self.top["id"], "values": {"X": 1}}
        for body, field, reason in (
                ({}, "items", "missing"), ({"items": good}, "items", "wrong_type"), ({"items": []}, None, "nothing_to_set"),
                ({"items": [good], "allow_write": True}, "allow_write", "unknown"),
                ({"items": [good, {**good, "zoom": 1}]}, "items[1].zoom", "unknown"),
                ({"items": [{"values": {"X": 1}}]}, "items[0].presentation_id", "missing"),
                ({"items": [{**good, "presentation_id": " "}]}, "items[0].presentation_id", "blank"),
                ({"items": [{"presentation_id": None}]}, "items[0].values", "missing"),
                ({"items": [{**good, "values": {}}]}, "items[0].values", "nothing_to_set"),
                ({"items": [{**good, "expected": {"X": 1, "Y": 2}}]}, "items[0].expected.Y", "not_allowed"),
                ({"items": [good, good]}, "items[1].presentation_id", "duplicate")):
            with self.subTest(field=field, reason=reason):
                self.invalid(self.edit(dgm, "display/batch", **body), field, reason)


class TextTests(CleanupCase):
    def texts(self):
        """A package with a class in it, both of one name, documented; and a requirement with a text."""
        pkg = self.fresh_package("texts")
        self.outer = self.create_ok("Package", "the  car", pkg)["id"]
        self.inner = self.create_ok("Class", "the  car", self.outer)["id"]
        self.assert_ok(self.set_spec(self.outer, documentation="It is red ."))
        return pkg

    def needed(self):
        self.pkg = self.texts()
        self.req = self.create_ok("Requirement", "Speed", self.pkg)["id"]
        self.assert_ok(self.stereotype(self.req, stereotype="Requirement", values={"Text": "It shall  move."}))
        self.items = [(self.outer, "name", "the  car", "the car"), (self.outer, "documentation", "It is red .", "It is red."),
                      (self.req, "requirement_text", "It shall  move.", "It shall move.")]
        return {i: self.specification(i) for i in (self.outer, self.inner, self.req)}

    @needs(SYSML, mutates=True, api=9)
    def test_t_txt_001_01_a_preview_and_then_the_change(self):
        before = self.needed()
        for body in ({}, {"allow_write": False}):
            self.assertEqual(self.assert_ok(self.replace(*self.items, **body)), {"preview": True, "count": 3})
            self.assertEqual({i: self.specification(i) for i in before}, before)
        self.assertEqual(self.assert_ok(self.replace(*self.items, allow_write=True)), {"preview": False, "count": 3})
        self.assertEqual(self.specification(self.inner), before[self.inner], "what has the same name keeps it")
        self.assertEqual(self.specification(self.outer), {**before[self.outer], "name": "the car", "documentation": "It is red."})
        after = self.specification(self.req)
        self.assertEqual([s["values"]["Text"] for s in after["stereotypes"] if s["name"] == "Requirement"], ["It shall move."])
        self.assertEqual({k: v for k, v in after.items() if k != "stereotypes"}, {k: v for k, v in before[self.req].items() if k != "stereotypes"})

    @needs(SYSML, mutates=True, api=9)
    def test_t_txt_001_02_a_text_that_has_changed(self):
        before = self.needed()
        good = self.items[0]
        for index, field, item in ((1, "requirement_text", (self.req, "requirement_text", "It shall move.", "x")),
                                   (1, "documentation", (self.outer, "documentation", "it is red .", "x")),
                                   (1, "documentation", (self.inner, "documentation", "", "x"))):
            for body in ({"allow_write": True}, {}):
                with self.subTest(item=item, **body):
                    self.assert_error(self.replace(good, item, **body), "VALUE_CHANGED", details={"index": index, "name": field})
        self.assertEqual({i: self.specification(i) for i in before}, before)

    @needs(SYSML, mutates=True, api=9)
    def test_t_txt_001_03_elements_that_do_not_fit(self):
        before = self.needed()
        note = self.create_ok("Comment", "a note", self.pkg)["id"]
        good, stale = self.items[0], (self.outer, "name", "nobody has this", "x")
        for items, code, details in (
                ((stale, (note, "name", "x", "y"), ("nope", "name", "x", "y")), "ELEMENT_NOT_FOUND", {"id": "nope"}),
                ((stale, (note, "name", "x", "y")), "NOT_APPLICABLE", {"type": "Comment", "name": "name"}),
                ((good, (self.inner, "requirement_text", "x", "y")), "NOT_APPLICABLE", {"type": "Class", "name": "requirement_text"})):
            with self.subTest(code=code, details=details):
                self.assert_error(self.replace(*items, allow_write=True), code, details=details)
        self.assertEqual({i: self.specification(i) for i in before}, before)

    @needs(*ANY, mutates=True, api=9)
    def test_t_txt_001_04_invalid_requests(self):
        self.texts()
        good = {"element_id": self.outer, "field": "name", "expected": "the  car", "value": "x"}
        less = lambda field: {k: v for k, v in good.items() if k != field}  # noqa: E731
        for body, field, reason in (
                ({}, "items", "missing"), ({"items": {}}, "items", "wrong_type"), ({"items": []}, None, "nothing_to_set"),
                ({"items": [good], "force": True}, "force", "unknown"), ({"items": [], "allow_write": 1}, "allow_write", "wrong_type"),
                ({"items": [good, {**good, "old": "x"}]}, "items[1].old", "unknown"), ({"items": [less("element_id")]}, "items[0].element_id", "missing"),
                ({"items": [{**good, "field": "guard"}]}, "items[0].field", "not_allowed"), ({"items": [{**good, "field": 1}]}, "items[0].field", "wrong_type"),
                ({"items": [less("expected")]}, "items[0].expected", "missing"), ({"items": [{**good, "expected": None}]}, "items[0].expected", "wrong_type"),
                ({"items": [less("value")]}, "items[0].value", "missing"), ({"items": [{**good, "value": " "}]}, "items[0].value", "blank"),
                ({"items": [good, {**good, "value": "y"}]}, "items[1].field", "duplicate")):
            with self.subTest(field=field, reason=reason):
                self.invalid(self.post(REPLACE, body), field, reason)
        self.assertEqual(self.specification(self.outer)["name"], "the  car")


class ExitScenarioTests(CleanupCase):
    @needs(SYSML, mutates=True, api=9)
    def test_t_ph9_001_hidden_reported_and_repaired(self):
        """5.11 exit scenario, but for the checks, which the server makes (T-MCP-002-24)."""
        dgm = self.lines()
        self.assert_ok(self.set_spec(self.car, documentation="It  moves."))
        self.assert_ok(self.batch(dgm, {"presentation_id": self.line["id"], "values": {"SHOW_NAME": False}}))
        drawing = self.contents(dgm)
        self.assert_ok(self.batch(dgm, {"presentation_id": self.line["id"], "values": {"SHOW_NAME": True}, "expected": {"SHOW_NAME": False}}))
        self.assert_ok(self.edit(dgm, "labels/reset", path_ids=[self.line["id"]]))
        self.assert_ok(self.replace((self.car, "documentation", "It  moves.", "It moves."), allow_write=True))
        line = self.labels(dgm)[self.line["id"]]
        self.assertTrue(line["name_shown"] and any("feeds" in x["text"] for x in line["labels"]))
        self.assertEqual(self.contents(dgm)["shapes"], drawing["shapes"])
        self.assertEqual(self.specification(self.car)["documentation"], "It moves.")
        self.assert_ok(self.delete(self.pkg, {"allow_write": True}))
        self.assert_error(self.get_diagram(dgm), "DIAGRAM_NOT_FOUND")
