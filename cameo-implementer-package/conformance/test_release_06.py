"""Release 0.6 (api_version 10, contract 5.12): importing requirements. Export and plan run in the Python server."""
from contract_constants import ITEMS_MAX

from .base import needs
from .test_release_03 import SYSML, UML
from .test_release_05 import CleanupCase

IMPORT = "/api/v1/requirements/import"
RESULT = {"preview", "created_count", "changed_count", "created_ids", "undo_steps"}


def change(element, values, expected):
    return {"element_id": element, "values": values, "expected": expected}


class ImportCase(CleanupCase):
    def import_(self, *items, **body):
        return self.post(IMPORT, {"items": list(items), **body})

    def done(self, *items, **body):
        data = self.assert_ok(self.import_(*items, **body))
        self.assertEqual(set(data), RESULT)
        self.assertEqual((data["preview"], data["changed_count"]), (not body.get("allow_write", False), sum("element_id" in i for i in items)))
        self.assertEqual(data["created_count"], len(items) - data["changed_count"])
        self.assertEqual(len(set(data["created_ids"])), 0 if data["preview"] else data["created_count"])
        return data

    def tags(self, element):
        return next(s["values"] for s in self.specification(element)["stereotypes"] if s["name"] == "Requirement")

    def listed(self, parent):
        items = self.assert_ok(self.post("/api/v1/elements/query", {"parent_id": parent, "limit": 500}))["items"]
        return {i["id"]: (i["type"], i["name"]) for i in items}

    def some(self):
        """Speed, with an Id and a text, and Range, which has only its name and the Id Cameo gave it."""
        self.pkg = self.fresh_package("import")
        self.speed, self.range = (self.create_ok("Requirement", n, self.pkg)["id"] for n in ("Speed", "Range"))
        self.assert_ok(self.stereotype(self.speed, stereotype="Requirement", values={"Text": "It shall move."}))
        self.assert_ok(self.stereotype(self.speed, stereotype="Requirement", values={"Id": "R-1"}))
        self.block = self.create_ok("Block", "Car", self.pkg)["id"]
        return {i: self.specification(i) for i in (self.pkg, self.speed, self.range, self.block)}

    def assert_nothing_changed(self, before):
        self.assertEqual({i: self.specification(i) for i in before}, before)
        self.assertEqual(set(self.listed(self.pkg)), {self.speed, self.range, self.block})


class ImportTests(ImportCase):
    @needs(SYSML, mutates=True, api=10)
    def test_t_req_003_01_a_preview_and_then_the_import(self):
        before = self.some()
        items = [{"name": "Safety", "text": "It shall stop.\nAlways.", "id": "S-1", "parent_id": self.pkg},
                 change(self.speed, {"name": "Top speed", "text": "=It shall race.", "id": "R-9"}, {"name": "Speed", "text": "It shall move.", "id": "R-1"}),
                 {"name": "Brakes", "text": None, "id": None, "parent_item": 0}, {"name": "Lamps", "parent_id": self.range, "id": "R-1"},
                 change(self.range, {"text": "Far."}, {"text": None})]
        for body in ({}, {"allow_write": False}):
            self.assertEqual(self.done(*items, **body)["undo_steps"], 0)
            self.assert_nothing_changed(before)
        data = self.done(*items, allow_write=True)
        self.assertEqual(data["undo_steps"], 2)
        safety, brakes, lamps = data["created_ids"]
        self.assertEqual(self.listed(self.pkg)[safety], ("Requirement", "Safety"))
        self.assertEqual((self.listed(safety), self.listed(self.range)), ({brakes: ("Requirement", "Brakes")}, {lamps: ("Requirement", "Lamps")}))
        tags = {n: self.tags(e) for n, e in (("Safety", safety), ("Brakes", brakes), ("Lamps", lamps), ("Speed", self.speed), ("Range", self.range))}
        self.assertEqual({n: (t["Id"], t["Text"] or None) for n, t in tags.items() if n not in ("Brakes", "Range")},
                         {"Safety": ("S-1", "It shall stop.\nAlways."), "Lamps": ("R-1", None), "Speed": ("R-9", "=It shall race.")})
        self.assertTrue(tags["Brakes"]["Id"], "Cameo numbers it")
        self.assertFalse(tags["Brakes"]["Text"])
        self.assertEqual(tags["Range"]["Text"], "Far.")
        self.assertEqual(tags["Range"]["Id"], next(s["values"]["Id"] for s in before[self.range]["stereotypes"]))
        self.assertEqual((self.specification(self.speed)["name"], self.specification(self.range)["name"]), ("Top speed", "Range"))
        for untouched in (self.pkg, self.block):
            self.assertEqual(self.specification(untouched), before[untouched])
        self.assertEqual(self.done(change(self.range, {"text": "Far."}, {"text": "Far."}), allow_write=True)["undo_steps"], 0)
        self.assertEqual(self.done({"name": "Doors", "parent_id": self.pkg}, allow_write=True)["undo_steps"], 1)

    @needs(SYSML, mutates=True, api=10)
    def test_t_req_003_02_values_that_have_changed(self):
        before = self.some()
        new, good = {"name": "Safety", "parent_id": self.pkg}, change(self.speed, {"name": "x"}, {"name": "Speed"})
        for field, stale in (("name", {"name": "speed"}), ("text", {"text": None}), ("text", {"text": "It shall move. "}), ("id", {"id": "R-2"})):
            for body in ({"allow_write": True}, {}):
                with self.subTest(stale=stale, **body):
                    item = change(self.speed, {field: "x"}, stale)
                    self.assert_error(self.import_(new, item, **body), "VALUE_CHANGED", details={"index": 1, "name": field})
        self.assert_error(self.import_(good, change(self.range, {"text": "x"}, {"text": ""}), allow_write=True),
                          "VALUE_CHANGED", details={"index": 1, "name": "text"})
        self.assert_nothing_changed(before)

    @needs(SYSML, mutates=True, api=10)
    def test_t_req_003_03_elements_and_parents_that_do_not_fit(self):
        before = self.some()
        new = {"name": "Safety", "parent_id": self.pkg}
        stale, wrong = change(self.speed, {"name": "x"}, {"name": "nobody"}), change(self.block, {"name": "x"}, {"name": "Car"})
        inside = {"name": "Safety", "parent_id": self.block}
        for items, code, details in (
                ((new, stale, wrong, {"name": "a", "parent_id": "nope"}, change("no", {"name": "x"}, {"name": "y"})), "PARENT_NOT_FOUND", {"parent_id": "nope"}),
                ((new, stale, wrong, change("no", {"name": "x"}, {"name": "y"}), {"name": "a", "parent_id": "nope"}), "ELEMENT_NOT_FOUND", {"id": "no"}),
                ((new, stale, wrong, inside), "NOT_APPLICABLE", {"type": "Block", "name": "Requirement"}),
                ((new, stale, inside, wrong), "INVALID_PARENT_FOR_TYPE", {"type": "Requirement", "parent_type": "Block"})):
            for body in ({"allow_write": True}, {}):
                with self.subTest(code=code, **body):
                    self.assert_error(self.import_(*items, **body), code, details=details)
        self.assert_nothing_changed(before)

    @needs(UML, mutates=True, api=10)
    def test_t_req_003_03_no_sysml_no_requirement(self):
        pkg = self.fresh_package("import")
        for body in ({"allow_write": True}, {}):
            self.assert_error(self.import_({"name": "Safety", "parent_id": pkg}, **body), "REQUIRED_PROFILE_MISSING", details={"stereotype": "Requirement"})
        self.assertEqual(self.listed(pkg), {})

    @needs(SYSML, UML, mutates=True, api=10)
    def test_t_req_003_04_invalid_bodies(self):
        pkg = self.fresh_package("import")
        new, good = {"name": "Safety", "parent_id": pkg}, change(pkg, {"name": "x"}, {"name": "import"})
        less = lambda item, field: {k: v for k, v in item.items() if k != field}  # noqa: E731
        values = lambda **v: {**good, "values": v}  # noqa: E731
        for item, field, reason in (
                (7, "items[1]", "wrong_type"), ({**good, "name": "x"}, "items[1].name", "unknown"), ({**good, "element_id": 1}, "items[1].element_id", "wrong_type"),
                ({**good, "element_id": " "}, "items[1].element_id", "blank"), (less(good, "values"), "items[1].values", "missing"),
                ({**good, "values": []}, "items[1].values", "wrong_type"), (values(), "items[1].values", "nothing_to_set"),
                (values(name="x", Text="x"), "items[1].values.Text", "unknown"), (values(name=None), "items[1].values.name", "wrong_type"),
                (values(id="", text=1), "items[1].values.text", "wrong_type"), (values(id=" "), "items[1].values.id", "blank"),
                (less(good, "expected"), "items[1].expected", "missing"), ({**good, "expected": "import"}, "items[1].expected", "wrong_type"),
                ({**good, "expected": {"id": "1"}}, "items[1].expected.id", "not_allowed"), ({**good, "expected": {}}, "items[1].expected.name", "missing"),
                ({**good, "expected": {"name": 1}}, "items[1].expected.name", "wrong_type"),
                ({**new, "values": {}}, "items[1].values", "unknown"), (less(new, "name"), "items[1].name", "missing"), ({**new, "name": None}, "items[1].name", "wrong_type"),
                ({**new, "name": " "}, "items[1].name", "blank"), ({**new, "text": 1}, "items[1].text", "wrong_type"), ({**new, "id": ""}, "items[1].id", "blank"),
                (less(new, "parent_id"), "items[1].parent_id", "missing"), ({**new, "parent_id": None}, "items[1].parent_id", "wrong_type"),
                ({**new, "parent_id": " "}, "items[1].parent_id", "blank"), ({**new, "parent_item": 0}, "items[1].parent_item", "not_allowed"),
                ({"name": "a", "parent_item": "0"}, "items[1].parent_item", "wrong_type"), ({"name": "a", "parent_item": True}, "items[1].parent_item", "wrong_type"),
                ({"name": "a", "parent_item": 1}, "items[1].parent_item", "out_of_range"), ({"name": "a", "parent_item": -1}, "items[1].parent_item", "out_of_range")):
            with self.subTest(field=field, reason=reason):
                self.invalid(self.import_(new, item, allow_write=True), field, reason)
        for body, field, reason in (
                ({}, "items", "missing"), ({"items": {}}, "items", "wrong_type"), ({"items": []}, None, "nothing_to_set"),
                ({"items": [new], "root_id": pkg}, "root_id", "unknown"), ({"items": [], "allow_write": "yes"}, "allow_write", "wrong_type"),
                ({"items": [new] * (ITEMS_MAX + 1)}, "items", "out_of_range"), ({"items": [good, {"name": "a", "parent_item": 0}]}, "items[1].parent_item", "not_allowed"),
                ({"items": [good, new, good]}, "items[2].element_id", "duplicate")):
            with self.subTest(field=field, reason=reason):
                self.invalid(self.post(IMPORT, body), field, reason)
        self.assertEqual(self.listed(pkg), {})


class ExitScenarioTests(ImportCase):
    @needs(SYSML, mutates=True, api=10)
    def test_t_ph10_001_requirements_edited_and_added(self):
        """5.12 exit scenario, but for export and plan, which the server makes (T-MCP-002-25)."""
        pkg = self.fresh_package("exchange")
        outer = self.create_ok("Requirement", "Speed", pkg)["id"]
        inner = self.create_ok("Requirement", "Top speed", outer)["id"]
        edited, added = change(inner, {"text": "It shall reach 50 km/h."}, {"text": None}), {"name": "Brakes", "text": "It shall stop.", "id": "B-1", "parent_id": outer}
        self.done(edited, added, allow_write=True)
        rows = {self.specification(i)["name"]: self.tags(i)["Text"] for i in self.listed(outer)}
        self.assertEqual(rows, {"Top speed": "It shall reach 50 km/h.", "Brakes": "It shall stop."})
        self.assert_error(self.import_(edited, allow_write=True), "VALUE_CHANGED", details={"index": 0, "name": "text"})
        self.assert_ok(self.delete(pkg, {"allow_write": True}))
        self.assert_error(self.get_element(inner), "ELEMENT_NOT_FOUND")
