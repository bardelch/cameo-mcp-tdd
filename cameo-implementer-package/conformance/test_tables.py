"""Release 0.6, second part (api_version 12, contract 5.14): tables. What a person set up in Cameo, and NOT_READABLE, is layer J."""
from contract_constants import (TABLE_COLUMNS, TABLE_DIAGRAM_TYPE, TABLE_FIELDS, TABLE_FIRST_COLUMNS, TABLE_ROW_FIELDS, TABLE_ROWS_FIELDS,
                                TABLE_SCOPES_MAX)

from .base import needs
from .test_release_03 import SYSML, UML
from .test_release_05 import CleanupCase

TABLES = "/api/v1/tables"
NUMBER, NAME = TABLE_FIRST_COLUMNS
OWNER, ID, TEXT = (TABLE_COLUMNS[c] for c in ("owner", "id", "text"))


class TableCase(CleanupCase):
    def make(self, **body):
        return self.post(TABLES, body)

    def made(self, parent, scope, types=("Requirement",), **more):
        return self.assert_ok(self.make(name="Overview", parent_id=parent, types=list(types), scope_ids=list(scope), **more))

    def table(self, table_id):
        return self.get(f"{TABLES}/{self.quoted(table_id)}")

    def rows(self, table_id):
        """element ID -> column -> cell, with what T2 says about the whole reply asserted."""
        data = self.assert_ok(self.get(f"{TABLES}/{self.quoted(table_id)}/rows"))
        self.assertEqual(set(data), set(TABLE_ROWS_FIELDS))
        self.assertEqual((data["id"], data["row_count"]), (table_id, len(data["rows"])))
        for row in data["rows"]:
            self.assertEqual((set(row), len(row["cells"])), (set(TABLE_ROW_FIELDS), len(data["columns"])))
        found = {row["element_id"]: dict(zip(data["columns"], row["cells"])) for row in data["rows"]}
        self.assertEqual(len(found), data["row_count"], "an element has one row")
        self.assertEqual(sorted(int(r[NUMBER]) for r in found.values()), list(range(1, len(found) + 1)))
        return found

    def some(self):
        """Left: Speed with a text and an Id, Brakes inside it, and a Block. Right: Range, which has neither text nor an Id of ours."""
        self.pkg = self.fresh_package("tables")
        self.left, self.right = (self.create_ok("Package", n, self.pkg)["id"] for n in ("Left", "Right"))
        self.speed = self.create_ok("Requirement", "Speed", self.left)["id"]
        self.brakes = self.create_ok("Requirement", "Brakes", self.speed)["id"]
        self.range = self.create_ok("Requirement", "Range", self.right)["id"]
        self.car = self.create_ok("Block", "Car", self.left)["id"]
        self.assert_ok(self.stereotype(self.speed, stereotype="Requirement", values={"Text": "It shall move."}))
        self.assert_ok(self.stereotype(self.speed, stereotype="Requirement", values={"Id": "R-1"}))

    def under(self, parent):
        return {i["id"] for i in self.query_all(parent_id=parent)}


class TableTests(TableCase):
    @needs(SYSML, mutates=True, api=12)
    def test_t_tab_001_01_a_table_as_it_was_asked_for(self):
        self.some()
        before = {i: self.specification(i) for i in (self.left, self.speed, self.car)}
        root, children = self.root_id(), self.under(self.pkg)
        at_root = self.under(root)
        made = self.made(self.pkg, [self.left, self.right], ("Requirement", "Block"), columns=["text", "id", "owner"])
        self.assertEqual(set(made), set(TABLE_FIELDS))
        self.assertEqual((made["name"], made["parent_id"], made["types"]), ("Overview", self.pkg, ["Block", "Requirement"]))
        self.assertEqual(made["scope_ids"], sorted([self.left, self.right]))
        self.assertEqual(made["columns"], [NUMBER, NAME, TEXT, ID, OWNER])
        self.assertEqual((made["readable"], made["reasons"]), (True, []))
        self.assertEqual(self.assert_ok(self.table(made["id"])), made)
        listed = next(d for d in self.pages("/api/v1/diagrams/query", {}) if d["id"] == made["id"])
        self.assertEqual((listed["type"], listed["name"], listed["parent_id"]), (TABLE_DIAGRAM_TYPE, "Overview", self.pkg))
        self.assertEqual((self.under(self.pkg), self.under(root)), (children | {made["id"]}, at_root))
        self.assertEqual({i: self.specification(i) for i in before}, before)
        plain = self.made(self.pkg, [self.left], ("Block",))
        self.assertEqual((plain["columns"], plain["types"]), ([NUMBER, NAME], ["Block"]))

    @needs(SYSML, mutates=True, api=12)
    def test_t_tab_001_02_what_is_refused(self):
        self.some()
        before = self.under(self.pkg)
        body = {"name": "Never", "types": ["Requirement"]}
        self.assert_error(self.make(**body, parent_id="nothing", scope_ids=["nothing"]), "PARENT_NOT_FOUND", details={"parent_id": "nothing"})
        self.assert_error(self.make(**body, parent_id=self.car, scope_ids=["nothing"]), "INVALID_PARENT_FOR_TYPE",
                          details={"type": "Table", "parent_type": "Block"})
        self.assert_error(self.make(**body, parent_id=self.pkg, scope_ids=[self.left, "nothing"]), "INVALID_VALUE",
                          details={"name": "scope_ids[1]", "reason": "not_found"})
        self.assertEqual(self.under(self.pkg), before)

    @needs(SYSML, UML, mutates=True, api=12)
    def test_t_tab_001_03_invalid_bodies(self):
        """B6. The IDs belong to nothing: the request itself is judged first."""
        good = {"name": "T", "parent_id": "p", "types": ["Requirement"], "scope_ids": ["s"]}
        cases = [({**good, "query": "x"}, "query", "unknown"), ({**good, "columns": 5, "zzz": 1}, "zzz", "unknown")]
        for field in ("name", "parent_id"):
            cases += [({k: v for k, v in good.items() if k != field}, field, "missing"), ({**good, field: 5}, field, "wrong_type"),
                      ({**good, field: " "}, field, "blank")]
        for field, many in (("types", ["Requirement", "Block", "Block"]), ("scope_ids", [str(i) for i in range(TABLE_SCOPES_MAX + 1)])):
            cases += [({k: v for k, v in good.items() if k != field}, field, "missing"), ({**good, field: "Block"}, field, "wrong_type"),
                      ({**good, field: []}, field, "out_of_range"), ({**good, field: many}, field, "out_of_range"),
                      ({**good, field: [None]}, f"{field}[0]", "wrong_type")]
        cases += [({**good, "types": ["Class"]}, "types[0]", "not_allowed"), ({**good, "types": ["Block", "Block"]}, "types[1]", "duplicate"),
                  ({**good, "scope_ids": ["s", " "]}, "scope_ids[1]", "blank"), ({**good, "scope_ids": ["s", "t", "s"]}, "scope_ids[2]", "duplicate"),
                  ({**good, "columns": None}, "columns", "wrong_type"), ({**good, "columns": ["id", "text", "owner", "id"]}, "columns", "out_of_range"),
                  ({**good, "columns": ["id", 5]}, "columns[1]", "wrong_type"), ({**good, "columns": [NAME]}, "columns[0]", "not_allowed"),
                  ({**good, "columns": ["SatisfiedBy"]}, "columns[0]", "not_allowed"), ({**good, "columns": ["id", "id"]}, "columns[1]", "duplicate"),
                  ({**good, "types": ["Block"], "columns": ["owner", "text"]}, "columns[1]", "not_allowed")]
        for body, field, reason in cases:
            with self.subTest(field=field, reason=reason):
                self.assert_error(self.make(**body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs(UML, mutates=True, api=12)
    def test_t_tab_001_04_without_sysml(self):
        pkg = self.fresh_package("tables")
        self.assert_error(self.make(name="Never", parent_id=pkg, types=["Block", "Requirement"], scope_ids=["nothing"]), "REQUIRED_PROFILE_MISSING",
                          details={"stereotype": "Block"})
        self.assertEqual(self.under(pkg), set())

    @needs(SYSML, mutates=True, api=12)
    def test_t_tab_002_01_what_is_no_table(self):
        pkg = self.fresh_package("tables")
        bdd = self.assert_ok(self.post("/api/v1/diagrams", {"type": "BDD", "name": "Drawn", "parent_id": pkg}))["id"]
        for path in ("", "/rows"):
            for one, code, details in (("nothing", "DIAGRAM_NOT_FOUND", {"id": "nothing"}), (pkg, "DIAGRAM_NOT_FOUND", {"id": pkg}),
                                       (bdd, "UNSUPPORTED_TYPE", {"type": "BDD"})):
                with self.subTest(path=path, code=code):
                    self.assert_error(self.get(f"{TABLES}/{self.quoted(one)}{path}"), code, details=details)

    @needs("no-project", api=12)
    def test_t_tab_002_02_no_project(self):
        for path in ("/nothing", "/nothing/rows"):
            self.assert_error(self.get(TABLES + path), "NO_ACTIVE_PROJECT", details={})

    @needs(SYSML, mutates=True, api=12)
    def test_t_tab_003_01_rows_and_cells(self):
        self.some()
        made = self.made(self.pkg, [self.left, self.right], ("Requirement", "Block"), columns=["id", "text", "owner"])
        rows = self.rows(made["id"])
        self.assertEqual({i: r[NAME] for i, r in rows.items()}, {self.speed: "Speed", self.brakes: "Brakes", self.range: "Range", self.car: "Car"})
        self.assertEqual((rows[self.speed][ID], rows[self.speed][TEXT]), ("R-1", "It shall move."))
        self.assertEqual({i: r[OWNER] for i, r in rows.items()}, {self.speed: {"element_ids": [self.left]}, self.brakes: {"element_ids": [self.speed]},
                                                                  self.range: {"element_ids": [self.right]}, self.car: {"element_ids": [self.left]}})
        self.assertIsNone(rows[self.range][TEXT])
        self.assertTrue(rows[self.range][ID], "Cameo numbers it")
        self.assertEqual((rows[self.car][ID], rows[self.car][TEXT]), (None, None))
        self.assertEqual(set(self.rows(self.made(self.pkg, [self.right])["id"])), {self.range})
        self.assertEqual(set(self.rows(self.made(self.pkg, [self.left], ("Block",))["id"])), {self.car})

    @needs(SYSML, mutates=True, api=12)
    def test_t_tab_003_02_a_table_follows_the_model(self):
        self.some()
        made = self.made(self.pkg, [self.right], columns=["text"])
        self.assert_ok(self.stereotype(self.range, stereotype="Requirement", values={"Text": "Far."}))
        lamps = self.create_ok("Requirement", "Lamps", self.right)["id"]
        self.assertEqual({i: (r[NAME], r[TEXT]) for i, r in self.rows(made["id"]).items()}, {self.range: ("Range", "Far."), lamps: ("Lamps", None)})
        for one in (self.range, lamps):
            self.assert_ok(self.delete(one, {"allow_write": True}))
        self.assertEqual(self.rows(made["id"]), {})
        self.assertEqual(self.assert_ok(self.table(made["id"])), made)
