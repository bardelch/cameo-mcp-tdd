"""Release 0.6, second part (api_version 12, contract 5.14): matrices. What a person set up in Cameo, and NOT_READABLE, is layer J."""
from contract_constants import MATRIX_CELL_FIELDS, MATRIX_CELLS_FIELDS, MATRIX_FIELDS, MATRIX_KINDS, TABLE_SCOPES_MAX

from .base import needs
from .test_release_03 import SYSML, UML
from .test_release_05 import CleanupCase

MATRICES = "/api/v1/matrices"
SATISFY = MATRIX_KINDS["satisfy"]["diagram_type"]


class MatrixCase(CleanupCase):
    def make(self, **body):
        return self.post(MATRICES, body)

    def made(self, rows, columns, **more):
        return self.assert_ok(self.make(**{"name": "Coverage", "parent_id": self.pkg, "kind": "satisfy", "row_scope_ids": list(rows), "column_scope_ids": list(columns), **more}))

    def matrix(self, matrix_id):
        return self.get(f"{MATRICES}/{self.quoted(matrix_id)}")

    def cells(self, matrix_id):
        """(rows, columns, {(row, column): relationship IDs}), with what T2 says about the whole reply asserted."""
        data = self.assert_ok(self.get(f"{MATRICES}/{self.quoted(matrix_id)}/cells"))
        self.assertEqual(set(data), set(MATRIX_CELLS_FIELDS))
        self.assertEqual((data["id"], data["cell_count"]), (matrix_id, len(data["cells"])))
        for side in ("row_ids", "column_ids"):
            self.assertEqual(len(set(data[side])), len(data[side]), side)
        found = {}
        for cell in data["cells"]:
            self.assertEqual(set(cell), set(MATRIX_CELL_FIELDS))
            self.assertEqual(cell["relationship_ids"], sorted(cell["relationship_ids"]))
            found[cell["row_id"], cell["column_id"]] = cell["relationship_ids"]
        places = [(data["row_ids"].index(r), data["column_ids"].index(c)) for r, c in found]
        self.assertEqual((places, len(found)), (sorted(places), data["cell_count"]), "by row, then by column, each once")
        return set(data["row_ids"]), set(data["column_ids"]), found

    def some(self):
        """Parts: Car with Engine inside it, and Lamp. Needs: Speed with Brakes inside it. More: Range."""
        self.pkg = self.fresh_package("matrices")
        self.parts, self.needed, self.more = (self.create_ok("Package", n, self.pkg)["id"] for n in ("Parts", "Needs", "More"))
        self.car = self.create_ok("Block", "Car", self.parts)["id"]
        self.engine = self.create_ok("Block", "Engine", self.car)["id"]
        self.lamp = self.create_ok("Block", "Lamp", self.parts)["id"]
        self.speed = self.create_ok("Requirement", "Speed", self.needed)["id"]
        self.brakes = self.create_ok("Requirement", "Brakes", self.speed)["id"]
        self.range = self.create_ok("Requirement", "Range", self.more)["id"]

    def satisfy(self, block, requirement):
        return self.assert_ok(self.relate(type="Satisfy", source_id=block, target_id=requirement))["id"]

    def under(self, parent):
        return {i["id"] for i in self.query_all(parent_id=parent)}


class MatrixTests(MatrixCase):
    @needs(SYSML, mutates=True, api=12)
    def test_t_mtx_001_01_a_matrix_as_it_was_asked_for(self):
        self.some()
        self.satisfy(self.car, self.speed)
        before = {i: self.specification(i) for i in (self.parts, self.car, self.speed)}
        root, children = self.root_id(), self.under(self.pkg)
        at_root = self.under(root)
        made = self.made([self.parts, self.more], [self.needed, self.more])
        self.assertEqual(set(made), set(MATRIX_FIELDS))
        self.assertEqual((made["name"], made["parent_id"], made["type"]), ("Coverage", self.pkg, SATISFY))
        self.assertEqual((made["row_types"], made["column_types"]), (["Block"], ["Requirement"]))
        self.assertEqual((made["row_scope_ids"], made["column_scope_ids"]), (sorted([self.parts, self.more]), sorted([self.needed, self.more])))
        self.assertEqual((made["readable"], made["reasons"]), (True, []))
        self.assertEqual(self.assert_ok(self.matrix(made["id"])), made)
        listed = next(d for d in self.pages("/api/v1/diagrams/query", {}) if d["id"] == made["id"])
        self.assertEqual((listed["type"], listed["name"], listed["parent_id"]), (SATISFY, "Coverage", self.pkg))
        self.assertEqual((self.under(self.pkg), self.under(root)), (children | {made["id"]}, at_root))
        self.assertEqual({i: self.specification(i) for i in before}, before)
        again = self.made([self.parts], [self.needed])
        self.assertEqual((again["name"], self.under(self.pkg)), ("Coverage", children | {made["id"], again["id"]}))

    @needs(SYSML, mutates=True, api=12)
    def test_t_mtx_001_02_what_is_refused(self):
        self.some()
        before = self.under(self.pkg)
        body = {"name": "Never", "kind": "satisfy"}
        self.assert_error(self.make(**body, parent_id="nothing", row_scope_ids=["nothing"], column_scope_ids=["nothing"]), "PARENT_NOT_FOUND",
                          details={"parent_id": "nothing"})
        self.assert_error(self.make(**body, parent_id=self.car, row_scope_ids=["nothing"], column_scope_ids=["nothing"]), "INVALID_PARENT_FOR_TYPE",
                          details={"type": "Matrix", "parent_type": "Block"})
        for rows, columns, name in ((["nothing"], ["no more"], "row_scope_ids[0]"), ([self.parts], [self.needed, "nothing"], "column_scope_ids[1]")):
            self.assert_error(self.make(**body, parent_id=self.pkg, row_scope_ids=rows, column_scope_ids=columns), "INVALID_VALUE",
                              details={"name": name, "reason": "not_found"})
        self.assertEqual(self.under(self.pkg), before)

    @needs(SYSML, UML, mutates=True, api=12)
    def test_t_mtx_001_03_invalid_bodies(self):
        """B6. The IDs belong to nothing: the request itself is judged first."""
        good = {"name": "M", "parent_id": "p", "kind": "satisfy", "row_scope_ids": ["s"], "column_scope_ids": ["s"]}
        cases = [({**good, "criteria": ["<x/>"]}, "criteria", "unknown"), ({**good, "kind": 5, "zzz": 1}, "zzz", "unknown"),
                 ({**good, "kind": "allocate"}, "kind", "not_allowed"), ({**good, "kind": SATISFY, "row_scope_ids": 5}, "kind", "not_allowed")]
        for field in ("name", "parent_id", "kind"):
            cases += [({k: v for k, v in good.items() if k != field}, field, "missing"), ({**good, field: 5}, field, "wrong_type"),
                      ({**good, field: " "}, field, "blank")]
        for field in ("row_scope_ids", "column_scope_ids"):
            cases += [({k: v for k, v in good.items() if k != field}, field, "missing"), ({**good, field: "s"}, field, "wrong_type"),
                      ({**good, field: []}, field, "out_of_range"), ({**good, field: [str(i) for i in range(TABLE_SCOPES_MAX + 1)]}, field, "out_of_range"),
                      ({**good, field: [None]}, f"{field}[0]", "wrong_type"), ({**good, field: ["s", " "]}, f"{field}[1]", "blank"),
                      ({**good, field: ["s", "t", "s"]}, f"{field}[2]", "duplicate")]
        for body, field, reason in cases:
            with self.subTest(field=field, reason=reason):
                self.assert_error(self.make(**body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs(UML, mutates=True, api=12)
    def test_t_mtx_001_04_without_sysml(self):
        pkg = self.fresh_package("matrices")
        self.assert_error(self.make(name="Never", parent_id=pkg, kind="satisfy", row_scope_ids=["nothing"], column_scope_ids=["nothing"]),
                          "REQUIRED_PROFILE_MISSING", details={"stereotype": "Block"})
        self.assertEqual(self.under(pkg), set())

    @needs(SYSML, mutates=True, api=12)
    def test_t_mtx_002_01_what_is_no_matrix(self):
        self.some()
        bdd = self.assert_ok(self.post("/api/v1/diagrams", {"type": "BDD", "name": "Drawn", "parent_id": self.pkg}))["id"]
        table = self.assert_ok(self.post("/api/v1/tables", {"name": "T", "parent_id": self.pkg, "types": ["Block"], "scope_ids": [self.parts]}))["id"]
        matrix = self.made([self.parts], [self.needed])["id"]
        for path in ("", "/cells"):
            for one, code, details in (("nothing", "DIAGRAM_NOT_FOUND", {"id": "nothing"}), (self.pkg, "DIAGRAM_NOT_FOUND", {"id": self.pkg}),
                                       (bdd, "UNSUPPORTED_TYPE", {"type": "BDD"}), (table, "UNSUPPORTED_TYPE", {"type": "Generic Table"})):
                with self.subTest(path=path, code=code, details=details):
                    self.assert_error(self.get(f"{MATRICES}/{self.quoted(one)}{path}"), code, details=details)
        self.assert_error(self.get(f"/api/v1/tables/{self.quoted(matrix)}"), "UNSUPPORTED_TYPE", details={"type": SATISFY})

    @needs("no-project", api=12)
    def test_t_mtx_002_02_no_project(self):
        for path in ("/nothing", "/nothing/cells"):
            self.assert_error(self.get(MATRICES + path), "NO_ACTIVE_PROJECT", details={})

    @needs(SYSML, mutates=True, api=12)
    def test_t_mtx_003_01_rows_columns_and_cells(self):
        self.some()
        first = self.satisfy(self.car, self.speed)
        second = self.satisfy(self.car, self.speed)
        inner = self.satisfy(self.engine, self.brakes)
        far = self.satisfy(self.lamp, self.range)
        self.assert_ok(self.relate(type="DeriveReqt", source_id=self.brakes, target_id=self.speed))
        self.assert_ok(self.relate(type="Trace", source_id=self.lamp, target_id=self.speed))
        rows, columns, cells = self.cells(self.made([self.parts], [self.needed, self.more])["id"])
        self.assertEqual((rows, columns), ({self.car, self.engine, self.lamp}, {self.speed, self.brakes, self.range}))
        self.assertEqual(cells, {(self.car, self.speed): sorted([first, second]), (self.engine, self.brakes): [inner], (self.lamp, self.range): [far]})
        for (row, column), ids in cells.items():
            listed = self.pages("/api/v1/relationships/query", {"element_id": row, "direction": "out", "type": "Satisfy"})
            self.assertEqual(ids, sorted(r["id"] for r in listed if r["target_id"] == column))
        rows, columns, cells = self.cells(self.made([self.parts], [self.more])["id"])
        self.assertEqual((columns, set(cells)), ({self.range}, {(self.lamp, self.range)}))
        rows, columns, cells = self.cells(self.made([self.pkg], [self.pkg])["id"])
        self.assertEqual((len(rows), len(columns), len(cells)), (3, 3, 3))

    @needs(SYSML, mutates=True, api=12)
    def test_t_mtx_003_02_a_matrix_follows_the_model(self):
        self.some()
        made = self.made([self.parts], [self.more])
        self.assertEqual(self.cells(made["id"]), ({self.car, self.engine, self.lamp}, {self.range}, {}))
        link = self.satisfy(self.lamp, self.range)
        self.assertEqual(self.cells(made["id"])[2], {(self.lamp, self.range): [link]})
        for one in (self.range, self.lamp, self.car):
            self.assert_ok(self.delete(one, {"allow_write": True}))
        self.assertEqual(self.cells(made["id"]), (set(), set(), {}))
        self.assertEqual(self.assert_ok(self.matrix(made["id"])), made)
