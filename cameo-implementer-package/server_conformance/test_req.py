"""CL-REQ-001 and -002: requirements as a table, and the plan of an import (contract 5.12, version 10 servers)."""
import csv
import io

from contract_constants import (CHECK_ELEMENTS_MAX, CHECK_TIMEOUT_ENV, EXPORT_FIELDS, IMPORT_CHANGES_MAX, IMPORT_PLAN_FIELDS, REQUIREMENT_COLUMNS,
                                TABLE_BYTES_MAX, TABLE_ROWS_MAX)

from .base import needs_api
from .test_ver import CheckCase

EXPORT, PLAN = "cameo_export_requirements", "cameo_plan_requirements_import"
SPEC = "/api/v1/elements/{id}/specification"
HEADER = ",".join(REQUIREMENT_COLUMNS) + "\r\n"


class TableCase(CheckCase):
    def table(self, *requirements, **env):
        """A stub with these requirements in package "p": (ID, Id, name, text) or (…, owner)."""
        elements = [("p", "Package", None), ("g", "Package", "p"), ("b", "Block", "p")]
        elements += [(i, "Requirement", more[0] if more else "p", name) for i, _, name, _, *more in requirements]
        self.big_model(elements, {i: {"Requirement": {"Id": number, "Text": text}} for i, number, _, text, *_ in requirements}, **env)

    def export(self, root_id="p", **args):
        result = self.assert_tool_ok(self.client.call_tool(EXPORT, {"root_id": root_id, **args}))
        self.assertEqual(set(result), set(EXPORT_FIELDS))
        self.assertEqual((result["root_id"], result["format"]), (root_id, args.get("format", "csv")))
        return result

    def plan(self, data, root_id="p", **args):
        args = {"format": "json", **args} if isinstance(data, list) else args
        result = self.assert_tool_ok(self.client.call_tool(PLAN, {"root_id": root_id, "data": data, **args}))
        self.assertEqual(set(result), set(IMPORT_PLAN_FIELDS))
        problems = [(p["row"], p["column"], p["problem"]) for p in result["problems"]]
        self.assertEqual(problems, sorted(problems, key=lambda p: (p[0], p[1] is not None, p[1] or "", p[2])))
        self.assertEqual(len(result["items"]), result["new_count"] + result["changed_count"])
        if problems or not result["complete"]:
            self.assertEqual((result["items"], result["same_count"], result["not_in_table"], result["not_in_table_count"]), ([], 0, [], 0))
        return result

    def assert_problems(self, data, *expected, read=True, **args):
        with self.subTest(data=data, expected=expected):
            result = self.plan(data, **args)
            self.assertEqual([tuple(p.values()) for p in ({k: p[k] for k in ("row", "column", "problem")} for p in result["problems"])], list(expected))
            self.assertEqual((result["problem_count"], result["complete"]), (len(expected), read))

    def assert_same(self, data, count, **args):
        """The table says what the model has."""
        result = self.plan(data, **args)
        self.assertEqual((result["problems"], result["items"], result["complete"], result["same_count"], result["not_in_table"]), ([], [], True, count, []))


class ExportTests(TableCase):
    @needs_api(10)
    def test_t_req_001_01_rows_columns_and_formats(self):
        self.table(("r1", "R-1", "Speed", 'It shall reach "50", or more.\nAlways.'), ("r2", None, "Brakes ", None, "r1"),
                   ("r4", " R-4", None, "a;b\r\nc", "r2"), ("r3", "R-3", "Lamps", "", "g"))
        rows = [["r1", "R-1", "Speed", 'It shall reach "50", or more.\nAlways.', ""], ["r2", "", "Brakes ", "", "r1"],
                ["r4", " R-4", "", "a;b\r\nc", "r2"], ["r3", "R-3", "Lamps", "", ""]]
        order = ["r3", "r1", "r2", "r4"]                                                            # g comes before r1 in the model
        rows.sort(key=lambda r: order.index(r[0]))
        result = self.export()
        self.assertEqual((result["complete"], result["count"]), (True, 4))
        self.assertEqual(result["data"], HEADER + 'r3,R-3,Lamps,,\r\nr1,R-1,Speed,"It shall reach ""50"", or more.\nAlways.",\r\n'
                         'r2,,"Brakes ",,r1\r\nr4," R-4",,"a;b\r\nc",r2\r\n')
        self.assertEqual(list(csv.reader(io.StringIO(result["data"], newline="")))[1:], rows)
        as_json = self.export(format="json")["data"]
        self.assertEqual(as_json, [{k: v or None for k, v in zip(REQUIREMENT_COLUMNS, r)} for r in rows])
        self.assertEqual([r["parent_id"] for r in self.export("r2", format="json")["data"]], [None, "r2"], "what lies above the root is not in the scope")
        self.assertEqual((self.export("b")["data"], self.export("b", format="json")["data"]), (HEADER, []))
        self.big_model([("p", "Package", None), ("r", "Requirement", "p"), ("c", "Class", "r"), ("d", "Requirement", "c")])
        self.assertEqual([r["parent_id"] for r in self.export(format="json")["data"]], [None, "r"], "the nearest Requirement, not the owner")
        many = [(f"c{i}", "Class", "p") for i in range(CHECK_ELEMENTS_MAX - 2)]
        self.big_model([("p", "Package", None), ("r1", "Requirement", "p")] + many + [("r2", "Requirement", "p")])
        result = self.export()
        self.assertEqual((result["complete"], result["count"]), (False, 1))

    @needs_api(10)
    def test_t_req_001_02_cells_that_a_spreadsheet_would_run(self):
        risky = ["=1+1", "+1", "-1", "@SUM(A1)", "\t=1", "\r=1", "\n=1", "\uff1d1", "\uff0b1", "\uff0d1", "\uff201", '=HYPERLINK("http://x","y")', "'=1", "'''-1"]
        plain = ["'a", "''", "' =1", " =1", "a=1", "1-1", "x'=1", "R-1"]
        texts = risky + plain
        self.table(*((f"r{i}", f"N{i}", t, t) for i, t in enumerate(texts)), ("=el", "=1", "named", "x"))
        cells = list(csv.reader(io.StringIO(self.export()["data"], newline="")))[1:]
        self.assertEqual([r[2] for r in cells[:-1]], ["'" + t for t in risky] + plain)
        self.assertEqual([r[3] for r in cells[:-1]], ["'" + t for t in risky] + plain)
        self.assertEqual(cells[-1][:2], ["'=el", "'=1"])
        self.assertEqual([r["name"] for r in self.export(format="json")["data"]][:-1], texts, "JSON is not opened as a spreadsheet")
        self.assert_same(self.export()["data"], len(texts) + 1)
        back = self.plan("name,text\r\n'=1,'''=1\r\n'a,=2\r\n")["items"]
        self.assertEqual([(i["name"], i["text"]) for i in back], [("=1", "''=1"), ("'a", "=2")])
        self.assertEqual(self.plan([{"name": "'=1", "text": "'a"}])["items"][0]["name"], "'=1")


class PlanTests(TableCase):
    @needs_api(10)
    def test_t_req_002_01_a_plan_after_an_export_has_nothing_to_do(self):
        self.table(("r1", "R-1", "Speed", "one\r\ntwo\rthree\n"), ("r2", "R-1", "Speed", None, "r1"), ("r3", None, None, " ", "r2"), ("r4", " R-4 ", " x ", "", "g"))
        for root, count in (("p", 4), ("r1", 3)):
            for form in ("csv", "json"):
                with self.subTest(root=root, format=form):
                    self.assert_same(self.export(root, format=form)["data"], count, root_id=root, format=form)
        self.assert_same("\ufeffparent_id,text,id,element_id,name\none\n".replace("one\n", ',"one\ntwo\nthree\n",R-1,r1,Speed\nr1,,R-1,r2,Speed\nr2,,,r3,\n,,R-4,r4, x '), 4)
        self.assert_same("id,name,text\r\nR-4, x ,\r\n", 1, root_id="g")
        blank = self.plan("element_id,name,text\r\nr2,Speed,\r\n", root_id="r1")                     # no column for the Id: it is not compared
        self.assertEqual((blank["items"], blank["same_count"], blank["not_in_table"], blank["not_in_table_count"]), ([], 1, ["r1", "r3"], 2))

    @needs_api(10)
    def test_t_req_002_02_new_and_changed_rows(self):
        self.table(("r1", "R-1", "Speed", "one\r\ntwo"), ("r2", " R-2", "Range", None, "r1"), ("r3", "R-3", "Lamps", " ", "g"), ("r4", "R-4", "Speed", "x"))
        result = self.plan('id,name,text,parent_number\r\n N-1 ,Child,"a\r\nb",N-2\r\nR-1,Speed,"one\ntwo\r\nthree",\r\nN-2,Speed,,R-3\r\n'
                           'R-2,Far,It shall go far.,R-1\r\n,Loose,,\r\nN-3,Second child,,N-2\r\nR-3,Lamps,,\r\n')
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["items"], [
            {"name": "Speed", "text": None, "id": "N-2", "parent_id": "r3"}, {"name": "Child", "text": "a\nb", "id": "N-1", "parent_item": 0},
            {"element_id": "r1", "values": {"text": "one\ntwo\nthree"}, "expected": {"text": "one\r\ntwo"}},
            {"element_id": "r2", "values": {"name": "Far", "text": "It shall go far."}, "expected": {"name": "Range", "text": None}},
            {"name": "Loose", "text": None, "id": None, "parent_id": "p"}, {"name": "Second child", "text": None, "id": "N-3", "parent_item": 0}])
        self.assertEqual((result["new_count"], result["changed_count"], result["same_count"], result["not_in_table"], result["not_in_table_count"]),
                         (4, 2, 1, ["r4"], 1))
        result = self.plan([{"element_id": "r3", "id": "R-30", "name": "Lamps", "text": "Lit."}, {"name": "New", "text": None, "parent_id": "r1"},
                            {"id": "R-3", "name": "Heir", "text": "", "parent_id": "p", "parent_number": " "}, {"element_id": "r1", "id": "R-1", "name": "Speed", "text": "one\ntwo", "parent_id": "p"}])
        self.assertEqual([(p["row"], p["column"], p["problem"]) for p in result["problems"]], [(3, None, "duplicate")], "R-3 is still r3's")
        result = self.plan([{"element_id": "r3", "id": "R-4", "name": "Lamps", "text": "Lit."}, {"element_id": "r4", "id": "R-3 ", "name": "Speed", "text": "x"},
                            {"name": "New", "text": None, "parent_id": "r1"}])
        self.assertEqual((result["problems"], result["items"]), ([], [
            {"element_id": "r3", "values": {"text": "Lit.", "id": "R-4"}, "expected": {"text": " ", "id": "R-3"}},
            {"element_id": "r4", "values": {"id": "R-3"}, "expected": {"id": "R-4"}}, {"name": "New", "text": None, "id": None, "parent_id": "r1"}]))

    @needs_api(10)
    def test_t_req_002_06_a_text_as_the_plugin_stores_it_is_no_change(self):
        """B3, G-031: otherwise the same table would change the same rows for ever. What a person typed in Cameo is not escaped."""
        self.table(("r1", "R&amp;1", "Pump &lt;big&gt;", "It&#039;s &lt; 5 &quot;kg&quot;"), ("r2", "R&2", "a < b", "<b>x</b> & y"))
        rows = [{"id": "R&1", "name": "Pump <big>", "text": "It's < 5 \"kg\""}, {"id": "R&amp;2", "name": "a &lt; b", "text": "<b>x</b> & y"}]
        self.assert_same(rows, 2, format="json")
        rows[0]["text"] = "It's < 6"
        self.assertEqual(self.plan(rows, format="json")["items"], [
            {"element_id": "r1", "values": {"text": "It's < 6"}, "expected": {"text": "It&#039;s &lt; 5 &quot;kg&quot;"}}])

    @needs_api(10)
    def test_t_req_002_03_every_problem_empties_the_plan(self):
        self.table(("r1", "R-1", "Speed", "one"), ("r2", "R-2", "Range", None, "r1"), ("r3", "R-2", "Lamps", None, "g"), ("r4", None, None, None))
        good = "N-1,Good,x,"
        head = "id,name,text,parent_number\r\n" + good + "\r\n"
        for row, *expected in (
                ("R-2,Range,,", ("id", "ambiguous")), ("R-1,Rush,,", ("text", "value_missing")), ("R-1, ,one,", ("name", "value_missing")),
                ("N-2,,x,", ("name", "value_missing")), ("N-2,Good,x,nope", ("parent_number", "unknown_parent")), ("N-2,Good,x,R-2", ("parent_number", "ambiguous")),
                ("R-1,Speed,one,N-1", ("parent_number", "parent_differs")), ("N-2,Self,x,N-2", ("parent_number", "unknown_parent"))):
            self.assert_problems(head + row + "\r\n", *((3, *e) for e in expected))
        self.assert_problems(head + "N-1,Other,x,\r\n", (2, "id", "duplicate"), (3, "id", "duplicate"))
        self.assert_problems(head + "R-1,Speed,one,\r\nR-1,Speed,one,\r\n", (4, None, "duplicate"))
        self.assert_problems(head + "N-2,a,,N-3\r\nN-3,b,,N-2\r\nN-4,c,,N-3\r\n", (3, "parent_number", "unknown_parent"), (4, "parent_number", "unknown_parent"))
        row = {"element_id": "r1", "name": "Speed", "text": "one"}
        for given, *expected in (
                ({"element_id": "b", "name": None, "text": None}, ("element_id", "unknown_element")), ({**row, "element_id": "no", "parent_id": "no"}, ("element_id", "unknown_element")),
                ({**row, "id": "R-2"}, ("id", "duplicate")), ({**row, "id": None}, ("id", "value_missing")), ({**row, "parent_id": "r4"}, ("parent_id", "parent_differs")),
                ({"element_id": "r2", "name": "Range", "text": None, "parent_id": None, "parent_number": ""}, ("parent_id", "parent_differs")),
                ({"element_id": "r2", "name": "Range", "text": None, "parent_number": ""}, ("parent_number", "parent_differs")),
                ({"name": "a", "text": None, "parent_id": "g"}, ("parent_id", "unknown_parent")),
                ({"name": "a", "text": None, "parent_id": "r1", "parent_number": "R-1"}, ("parent_number", "unknown_parent")),
                ({"name": "", "text": None, "parent_id": "g"}, ("name", "value_missing"), ("parent_id", "unknown_parent"))):
            self.assert_problems([{"name": "Good", "text": "x"}, given], *((2, *e) for e in expected))
        self.assert_problems([{"id": "R-2", "name": "x", "text": None}, {"name": "a", "text": None, "parent_number": "R-2"}], (1, "id", "ambiguous"))
        new = [{"name": f"n{i}", "text": None} for i in range(IMPORT_CHANGES_MAX + 1)]
        self.assertEqual(self.plan(new[1:])["new_count"], IMPORT_CHANGES_MAX)
        self.assert_problems(new, (1, None, "too_many_changes"))
        result = self.plan([{"name": "", "text": None}] * (IMPORT_CHANGES_MAX + 1))
        self.assertEqual((result["problem_count"], len(result["problems"])), (IMPORT_CHANGES_MAX + 1, IMPORT_CHANGES_MAX))

    @needs_api(10)
    def test_t_req_002_04_what_a_table_may_look_like(self):
        self.table(("r1", "R-1", "Speed", "one"))
        for data, *expected in (
                ("", (1, "name", "missing_column"), (1, "text", "missing_column")), ("name;text\r\na;b\r\n", (1, "name", "missing_column"), (1, "name;text", "unknown_column"), (1, "text", "missing_column")),
                ("name,text,Id\r\na,b,c\r\n", (1, "Id", "unknown_column")), ("name,text,name\r\na,b,c\r\n", (1, "name", "unknown_column")),
                ("name,text\r\na\r\na,b,c\r\na,b\r\n\r\n", (2, None, "bad_row"), (3, None, "bad_row"), (5, None, "bad_row")),
                ('name,text\r\na,b\r\na,"b\r\nc,d\r\n', (3, None, "bad_row")), ('name,text\r\na,b"c\r\nd\r\n', (2, None, "bad_row")),
                ('name,text\r\n"a"b,c\r\n', (2, None, "bad_row"))):
            self.assert_problems(data, *expected, read=False)
        for given, *expected in ((7, (None, "bad_row")), ({"name": "a"}, ("text", "missing_column")), ({"name": 5, "text": "b"}, ("name", "bad_row")),
                                 ({"name": "a", "text": None, "note": "x"}, ("note", "unknown_column")), ({"name": "a", "text": None, "id": True}, ("id", "bad_row"))):
            self.assert_problems([{"name": "a", "text": "b"}, given], *((2, *e) for e in expected), read=False)
        self.assertEqual(self.plugin.seen_of(SPEC), 0, "a table with such a mistake is not compared with the model")
        for data in ('text,name\n"a ""b"", c",x', '\ufefftext,name\r\n"a ""b"", c","x"\r\n', '"text","name"\n"a ""b"", c",x\r\n'):
            with self.subTest(data=data):
                self.assertEqual(self.plan(data)["items"], [{"name": "x", "text": 'a "b", c', "id": None, "parent_id": "p"}])
        for data in ("name,text\r\n", []):
            result = self.plan(data)
            self.assertEqual((result["items"], result["complete"], result["not_in_table"]), ([], True, ["r1"]))

    @needs_api(10)
    def test_t_req_002_05_arguments_limits_broken_replies_and_time(self):
        self.table(("r1", "R-1", "Speed", "one"))
        ok = {"root_id": "p", "data": "name,text\r\n"}
        rows = "name,text\r\n" + "a,b\r\n" * (TABLE_ROWS_MAX + 1)
        for tool, args, field, reason in (
                (EXPORT, {}, "root_id", "missing"), (EXPORT, {"root_id": "p", "path": "x.csv"}, "path", "unknown"), (EXPORT, {"root_id": "p", "format": "xlsx"}, "format", "not_allowed"),
                (EXPORT, {"root_id": "p", "format": None}, "format", "wrong_type"), (PLAN, {"root_id": 1}, "root_id", "wrong_type"), (PLAN, {"root_id": "p"}, "data", "missing"),
                (PLAN, {**ok, "format": "tsv"}, "format", "not_allowed"), (PLAN, {**ok, "format": "json"}, "data", "wrong_type"), (PLAN, {**ok, "data": []}, "data", "wrong_type"),
                (PLAN, {**ok, "data": rows}, "data", "out_of_range"), (PLAN, {**ok, "data": [{}] * (TABLE_ROWS_MAX + 1), "format": "json"}, "data", "out_of_range"),
                (PLAN, {**ok, "data": 'name,text\r\na,"' + "\u00e9" * (TABLE_BYTES_MAX // 2) + '"\r\n'}, "data", "out_of_range")):
            with self.subTest(tool=tool, field=field, reason=reason):
                self.assert_tool_error(self.client.call_tool(tool, args), "INVALID_REQUEST", {"field": field, "reason": reason})
        self.assertEqual(self.plugin.seen, [], "nothing is asked of the plugin before the arguments are right")
        self.assert_tool_error(self.client.call_tool(EXPORT, {"root_id": "no"}), "ELEMENT_NOT_FOUND", {"id": "no"})
        good, self.plugin.overrides[SPEC] = self.plugin.overrides[SPEC], lambda seen: (200, {"ok": True, "data": {"properties": {}, "stereotypes": []}}, "application/json")
        for tool, args in ((EXPORT, {"root_id": "p"}), (PLAN, ok)):
            self.assert_tool_error(self.client.call_tool(tool, args), "PLUGIN_PROTOCOL_ERROR", {"http_status": 200})
        self.plugin.overrides[SPEC] = good
        self.table(*((f"r{i}", f"R-{i}", "a", "b") for i in range(9)), **{CHECK_TIMEOUT_ENV: "1"})
        self.plugin.delays[SPEC] = 0.3
        result = self.export()
        self.assertIs(result["complete"], False)
        self.assertTrue(0 < result["count"] < 9, result)
        self.assert_problems("element_id,name,text\r\nr8,c,b\r\nno,c,b\r\n", read=False)
