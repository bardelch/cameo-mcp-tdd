"""CL-VER-007 to -009: labels, texts and display presets (contract 5.11.4, version 9 servers)."""
from contract_constants import CHECK_FINDINGS_MAX, CHECK_TIMEOUT_ENV, DISPLAY_PRESETS, LABEL_FAR, PLAN_FIELDS

from .base import needs_api
from .stub_plugin import DIAGRAM
from .test_ver import CheckCase

D = "/api/v1/diagrams/{id}"
OK = lambda data: lambda seen: (200, {"ok": True, "data": data}, "application/json")  # noqa: E731


def shape(id_, x, y, width=100, height=50, inside=None):
    return {"id": id_, "element_id": "e-" + id_, "x": x, "y": y, "width": width, "height": height, "parent_shape_id": inside}


def path(id_, source, target, *points):
    return {"id": id_, "relationship_id": "r-" + id_, "source_shape_id": source, "target_shape_id": target,
            "points": [{"x": x, "y": y} for x, y in points]}


def line(id_, *labels, name="feeds", shown=True):
    return {"id": id_, "name": name, "name_shown": shown, "labels": [
        {"id": i, "text": "feeds", "x": x, "y": y, "width": w, "height": h} for i, x, y, w, h in labels]}


class DrawnCase(CheckCase):
    def drawn(self, shapes, paths, lines=(), settings=None, **env):
        """A stub with one drawing, and a server on it. settings: presentation ID -> (id, kind, value) of each."""
        self.plugin = self.stub()
        self.plugin.overrides.update({D: OK({**DIAGRAM, "shapes": shapes, "paths": paths}),
                                      D + "/labels/query": OK({"diagram_id": "d-1", "paths": list(lines)})})
        if settings is not None:
            self.plugin.overrides[D + "/display/query"] = lambda seen: OK({"diagram_id": "d-1", "presentation_id": None, "settings": [
                {"id": i, "name": i, "kind": k, "value": v, "choices": None} for i, k, v in settings[seen.body["presentation_id"]]]})(seen)
        self.client = self.server(self.plugin.port, **env)

    def plan(self, preset, diagram_id="d-1"):
        result = self.assert_tool_ok(self.client.call_tool("cameo_plan_display", {"diagram_id": diagram_id, "preset": preset}))
        self.assertEqual((set(result), result["preset"], result["diagram_id"]), (set(PLAN_FIELDS), preset, diagram_id))
        ids = [c["presentation_id"] for c in result["changes"]]
        self.assertEqual(ids, sorted(ids))
        return result


class LabelCheckTests(DrawnCase):
    @needs_api(9)
    def test_t_ver_008_01_one_defect_per_rule(self):
        # a and b, 600 apart; the line between their centers runs at y = 125. c lies in the box, which holds both.
        shapes = [shape("a", 0, 100), shape("b", 600, 100), shape("box", 500, 0, 300, 300), shape("c", 300, 300)]
        shapes[1]["parent_shape_id"] = "box"
        paths = [path("p", "a", "b"), path("q", "a", "b", (50, 500), (650, 500)), path("lost", "a", None)]
        clean = [line("p", ("p1", 200, 125 + LABEL_FAR, 40, 15), ("p2", 240, 125 + LABEL_FAR, 40, 15), ("p3", 520, 130, 40, 15)),    # touching, and exactly at the limit
                 line("q", ("q1", 250, 510, 40, 15)), line("lost", ("l1", 900, 900, 40, 15), name=None)]
        self.drawn(shapes, paths, clean + [line("bare", name=" ", shown=False), line("other", name=None, shown=False), line("unset", shown=None)])
        result = self.check("labels", diagram_id="d-1")
        self.assertEqual((result["findings"], result["checked_count"], result["passed"]), ([], 6, True))
        broken = [line("p", ("p1", 200, 126 + LABEL_FAR, 40, 15), ("p2", 239, 126 + LABEL_FAR, 40, 15), name="feeds", shown=False),
                  line("q", ("q1", 290, 340, 40, 15), name="drives")]
        self.drawn(shapes, paths[:2], broken)
        result = self.check("labels", diagram_id="d-1")
        self.assert_findings(result, ("name_hidden", "r-p", {"path_id": "p"}),
                             ("label_far", "r-p", {"path_id": "p", "label_id": "p1", "distance": LABEL_FAR + 1}),
                             ("label_far", "r-p", {"path_id": "p", "label_id": "p2", "distance": LABEL_FAR + 1}),
                             ("label_far", "r-q", {"path_id": "q", "label_id": "q1", "distance": 145}),
                             ("label_on_shape", "r-q", {"path_id": "q", "label_id": "q1", "shape_id": "c"}),
                             ("labels_overlap", "r-p", {"label_ids": ["p1", "p2"]}))
        self.assertEqual({f["element_name"] for f in result["findings"]}, {"feeds", "drives"})
        self.assertTrue(result["passed"], "warnings do not fail a check")
        self.drawn(shapes, [], [])
        self.assert_findings(self.check("labels", diagram_id="d-1"), ("nothing_to_check", "d-1"))


class TextCheckTests(DrawnCase):
    def rename(self, element, **body):
        self.post(f"/api/v1/elements/{element}/specification", body)

    @needs_api(9)
    def test_t_ver_008_02_one_defect_per_rule_in_every_field(self):
        self.model()
        good = self.make("Class", "a : Car")
        self.rename(good, documentation="It is (very) fast, e.g. 1.5 m/s. That .NET part... Yes!\n\n  An indented line;\nand so  \non: \u00e9t\u00e9 t\u00e9. No, no.")
        self.requirement("Speed", "R-1", "The car shall reach 50 km/h.")
        result = self.check("text", root_id=self.pkg)
        self.assertEqual((result["findings"], result["checked_count"], result["passed"]), ([], 3, True))
        bad = self.make("Class", "the  car")
        self.rename(bad, documentation="It is is  red , or [blue ; \n")
        req = self.requirement("Weight", "R-2", " Below 900 kg . ")
        found = lambda rule, element, field, text, better: (rule, element, {"field": field, "expected": text, "suggestion": better})  # noqa: E731
        doc, fixed = "It is is  red , or [blue ; \n", "It is is red, or [blue;"
        self.assert_findings(
            self.check("text", root_id=self.pkg), found("double_space", bad, "name", "the  car", "the car"),
            *(found(r, bad, "documentation", doc, fixed) for r in ("edge_space", "double_space", "space_before_mark")),
            *(found(r, bad, "documentation", doc, None) for r in ("repeated_word", "unbalanced")),
            *(found(r, req, "requirement_text", " Below 900 kg . ", "Below 900 kg.") for r in ("edge_space", "space_before_mark")))
        self.plugin.model.documentation[good] = " \n"                    # only a person can make one: the bridge refuses
        self.assertIn(found("edge_space", good, "documentation", " \n", None), [
            (f["rule"], f["element_id"], f["details"]) for f in self.check("text", root_id=good)["findings"]])

    @needs_api(9)
    def test_t_ver_008_07_a_long_run_of_spaces(self):
        """B4: the time goes with the length of a text. Somebody else's model must not be able to stop the server."""
        self.model()
        self.plugin.model.documentation[self.pkg] = "a" + " " * 100000 + "b"
        (found,) = self.check("text", root_id=self.pkg)["findings"]
        self.assertEqual((found["rule"], found["details"]["suggestion"]), ("double_space", "a b"))

    @needs_api(9)
    def test_t_ver_008_06_no_suggestion_for_a_formatted_text(self):
        """B2: its links and formatting are a person's, and a request could not store them all again (G-031)."""
        self.model()
        made = self.make("Class", "c")
        self.rename(made, documentation="<html><b>It  has</b> wheels . Four.</html>")
        plain = self.make("Class", "d")
        self.rename(plain, documentation="a < b  c")
        found = {(f["element_id"], f["rule"]): f["details"]["suggestion"] for f in self.check("text", root_id=self.pkg)["findings"]}
        self.assertEqual(found, {(made, "double_space"): None, (made, "space_before_mark"): None, (plain, "double_space"): "a < b c"})

    @needs_api(9)
    def test_t_ver_008_03_a_suggestion_repairs_the_text(self):
        self.model()
        for i in range(3):
            self.rename(self.make("Class", f"c {i} ."), documentation=f" It  has {i} wheels . ")
        self.requirement("Weight", "R-2", "Below  900 kg.")
        found = self.check("text", root_id=self.pkg)["findings"]
        items = {(f["element_id"], f["details"]["field"]): f["details"] for f in found}
        meant = {"project_id": self.plugin.model.project_id, "allow_write": True}
        self.assertEqual(self.assert_tool_ok(self.client.call_tool("cameo_replace_texts", {**meant, "items": [
            {"element_id": e, "field": field, "expected": d["expected"], "value": d["suggestion"]} for (e, field), d in items.items()]})),
            {"preview": False, "count": 7})
        self.assertEqual(self.check("text", root_id=self.pkg)["findings"], [])


class PlanTests(DrawnCase):
    @needs_api(9)
    def test_t_ver_008_04_each_preset(self):
        shapes, paths = [shape("b", 0, 0), shape("a", 300, 0), shape("c", 600, 0)], [path("q", "a", "b"), path("p", "b", "a")]
        own = {"a": [("SUPPRESS_A", "boolean", False), ("SUPPRESS_B", "boolean", True), ("SUPPRESSED", "boolean", False), ("SUPPRESS_MODE", "choice", "x")],
               "b": [("SUPPRESS_A", "boolean", True)], "c": [("FILL", "color", "#FFFFFF")],
               "p": [("SHOW_NAME", "boolean", True), ("SHOW_NAME_OF_INFORMATION_FLOW", "boolean", False)],
               "q": [("SHOW_NAME", "boolean", False), ("SHOW_NAME_X", "boolean", False)]}
        self.drawn(shapes, paths, settings=own)
        for preset, count, *expected in (("line_names_shown", 2, ("q", "SHOW_NAME")), ("flow_names_shown", 2, ("p", "SHOW_NAME_OF_INFORMATION_FLOW")),
                                         ("compartments_hidden", 3, ("a", "SUPPRESS_A")), ("compartments_shown", 3, ("a", "SUPPRESS_B"), ("b", "SUPPRESS_A"))):
            with self.subTest(preset=preset):
                value = DISPLAY_PRESETS[preset][2]
                self.assertEqual(self.plan(preset), {
                    "diagram_id": "d-1", "preset": preset, "complete": True, "checked_count": count, "change_count": len(expected),
                    "changes": [{"presentation_id": i, "values": {s: value}, "expected": {s: not value}} for i, s in expected]})
        many = [f"s{i:04}" for i in range(CHECK_FINDINGS_MAX + 1)]
        self.drawn([shape(i, 0, 0) for i in many], [], settings={i: [("SUPPRESS_A", "boolean", False)] for i in many})
        result = self.plan("compartments_hidden")
        self.assertEqual((result["change_count"], [c["presentation_id"] for c in result["changes"]]), (len(many), many[:-1]))

    @needs_api(9)
    def test_t_ver_008_05_arguments_broken_replies_and_time(self):
        self.drawn([shape("a", 0, 0)], [path("p", "a", "a")], [line("p", ("x", 0, 0, 9, 9))], settings={"p": [("SHOW_NAME", "boolean", True)]})
        plan = "cameo_plan_display"
        for tool, args, field, reason in (
                ("cameo_check_labels", {}, "diagram_id", "missing"), ("cameo_check_text", {"root_id": " "}, "root_id", "blank"),
                ("cameo_check_labels", {"diagram_id": "d", "path_ids": []}, "path_ids", "unknown"), (plan, {"preset": 1}, "diagram_id", "missing"),
                (plan, {"diagram_id": "d"}, "preset", "missing"), (plan, {"diagram_id": "d", "preset": 1}, "preset", "wrong_type"),
                (plan, {"diagram_id": "d", "preset": "names"}, "preset", "not_allowed")):
            with self.subTest(tool=tool, field=field, reason=reason):
                self.assert_tool_error(self.client.call_tool(tool, args), "INVALID_REQUEST", {"field": field, "reason": reason})
        self.assertEqual(self.plugin.seen, [], "nothing is asked of the plugin before the arguments are right")
        labels, args = D + "/labels/query", {"diagram_id": "d-1", "preset": "line_names_shown"}
        for template, tool, data in ((labels, "cameo_check_labels", {"diagram_id": "d-1"}), (labels, "cameo_check_labels", {"paths": [{"id": "p", "labels": []}]}),
                                     (labels, "cameo_check_labels", {"paths": [{**line("p"), "labels": [{"id": "x"}]}]}),
                                     (D + "/display/query", plan, {"settings": [{"id": "SHOW_NAME"}]})):
            good, self.plugin.overrides[template] = self.plugin.overrides[template], OK(data)
            with self.subTest(template=template, data=data):
                self.assert_tool_error(self.client.call_tool(tool, args if tool == plan else {"diagram_id": "d-1"}), "PLUGIN_PROTOCOL_ERROR", {"http_status": 200})
            self.plugin.overrides[template] = good
        ids = [f"p{i}" for i in range(9)]
        self.drawn([shape("a", 0, 0)], [path(i, "a", "a") for i in ids], settings={i: [("SHOW_NAME", "boolean", False)] for i in ids}, **{CHECK_TIMEOUT_ENV: "1"})
        self.plugin.delays[D + "/display/query"] = 0.3
        result = self.plan("line_names_shown")
        self.assertIs(result["complete"], False)
        self.assertTrue(0 < result["checked_count"] < 9 and result["change_count"] == result["checked_count"], result)
