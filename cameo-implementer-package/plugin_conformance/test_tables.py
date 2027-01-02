"""Tables in the fake Cameo (api_version 12, contract 5.14): what a person set up, and what the plugin asks Cameo for."""
from contract_constants import MATRIX_EXPRESSIONS, SWITCH_PROPERTY, TABLE_ELEMENTS_MAX, TABLE_SCRIPTS

from .test_release_05 import CleanupCase

TABLES = "/api/v1/tables"
FIRST = ["_NUMBER_", "QPROP:Element:name", "QPROP:Element:SatisfiedBy"]


class TableCase(CleanupCase):
    api = 12

    def some(self):
        cameo = self.launch()
        self.pkg = self.make("Package", "P")
        self.speed = self.make("Requirement", "Speed", self.pkg)
        return cameo

    def ask(self, **more):
        return self.post(TABLES, {"name": "Overview", "parent_id": self.pkg, "types": ["Requirement", "Block"], "scope_ids": [self.pkg],
                                  "columns": ["id", "text", "owner"], **more})

    def read(self, table, what=""):
        return self.get(f"{TABLES}/{table}{what}")

    def by_hand(self, *words, on=MATRIX_EXPRESSIONS):
        """The table that a person set up so, in a Cameo of its own. The switch for matrices is on, which must not matter here."""
        cameo = self.launch(jvm_args=[f"-D{SWITCH_PROPERTY}{on}=true"])
        return cameo, self.named(cameo.command("table", *words), "By hand")["id"]


class TableTests(TableCase):
    def test_t_tab_001_05_one_session_or_nothing(self):
        """B1, B3: one undo step, the table where it was asked for, and nothing else in the model. What Cameo loses without a word is noticed."""
        cameo = self.some()
        before = cameo.state()
        made = self.assert_ok(self.ask())
        after = self.assert_one_step(before)
        known = {e["id"] for e in before["elements"]}
        (table,) = [e for e in after["elements"] if e["id"] not in known and e["kind"] == "Diagram"]
        self.assertEqual((table["id"], table["owner"], table["name"]), (made["id"], self.pkg, "Overview"))
        self.assertEqual({e["owner"] for e in after["elements"] if e["id"] not in known} - {table["id"]}, {self.pkg})
        self.leaves_nothing(self.ask, 5)
        cameo.command("undo")
        for what in ("types", "scope", "columns"):
            with self.subTest(lost=what):
                before = cameo.state()
                cameo.command("fail-table", what)
                self.assert_error(self.ask(), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
        before = cameo.state()
        cameo.command("surprise", "adds")
        self.assert_error(self.ask(), "INTERNAL_ERROR")
        self.assert_untouched(before, cameo.state())
        made = self.assert_ok(self.ask(parent_id=cameo.root_id, columns=[]))
        self.assertEqual((made["parent_id"], made["columns"]), (cameo.root_id, FIRST[:2]))

    def test_t_tab_001_06_where_one_may_lie(self):
        """B5: not where nothing may be changed."""
        cameo = self.some()
        for command in ("library", "own-rule"):
            cameo.command(command)
        shelf, rule = self.id_of("Library", cameo.root_id), self.id_of("Own rule", cameo.root_id)
        self.refused_quietly((
            (lambda: self.ask(parent_id=shelf, scope_ids=["nothing"]), "ELEMENT_READ_ONLY", {"id": shelf}),
            (lambda: self.ask(parent_id=rule, scope_ids=["nothing"]), "PROTECTED_STEREOTYPE", {"stereotype": "houseRule", "id": rule})))

    def test_t_tab_002_03_what_a_person_set_up(self):
        """CL-TAB-002: from the tags, also of a stereotype that specializes DiagramTable, and without any table call of Cameo's."""
        for words in ((), ("own",), ("hidden",)):
            cameo, table = self.by_hand(*words)
            pkg = self.id_of("Tabled", cameo.root_id)
            self.assertEqual(self.assert_ok(self.read(table)), {"id": table, "name": "By hand", "parent_id": pkg, "types": ["Requirement"],
                                                               "scope_ids": [pkg], "columns": FIRST[:2] if "hidden" in words else FIRST, "readable": True, "reasons": []})
            self.assertEqual(cameo.state()["table_calls"], [])

    def test_t_tab_003_03_what_is_not_read(self):
        """B1: every reason that holds. Cameo is then asked for nothing of the table."""
        for words, reasons in ((("query",), ["query"]), (("smart",), ["query"]), (("smart-inside",), ["query"]), (("smart-own",), ["query"]), (("filter",), ["filter"]), (("custom",), ["custom_column"]),
                               (("script",), ["stored_script"]), (("script", "hidden"), ["stored_script"]), (("library-script",), ["stored_script"]), (("whole",), ["too_large"]), (("rows",), ["too_large"]),
                               (("whole", "script", "custom", "filter", "query"), ["query", "filter", "custom_column", "stored_script", "too_large"])):
            with self.subTest(set_up=words):
                cameo, table = self.by_hand(*words)
                before = cameo.state()
                told = self.assert_ok(self.read(table))
                self.assertEqual((told["readable"], told["reasons"]), (False, reasons))
                self.assert_error(self.read(table, "/rows"), "NOT_READABLE", details={"reasons": reasons})
                after = cameo.state()
                self.assertEqual((after["table_calls"], after["sessions"]), ([], before["sessions"]))
                self.doCleanups()

    def test_t_tab_003_07_switched_on(self):
        """B1: with table_scripts on, what is stored is not in the way, but the size still is."""
        for words, reasons in ((("query",), []), (("smart-inside",), []), (("filter",), []), (("custom",), []), (("script",), []), (("rows",), ["too_large"]),
                               (("whole", "script", "custom", "filter", "query"), ["too_large"])):
            with self.subTest(set_up=words):
                cameo, table = self.by_hand(*words, on=TABLE_SCRIPTS)
                told = self.assert_ok(self.read(table))
                self.assertEqual((told["readable"], told["reasons"]), (not reasons, reasons))
                reply = self.read(table, "/rows")
                if reasons:
                    self.assert_error(reply, "NOT_READABLE", details={"reasons": reasons})
                else:
                    self.assert_ok(reply)
                self.assertEqual(cameo.state()["table_calls"], [] if reasons else ["getCellValues"])
                self.doCleanups()

    def test_t_tab_003_04_one_call_for_all_cells(self):
        """B3: without a session. A derived property that no column shows is not in the way, and neither are those of Cameo."""
        cameo, table = self.by_hand("unused-script")
        before = cameo.state()
        data = self.assert_ok(self.read(table, "/rows"))
        self.assertEqual((data["row_count"], data["columns"]), (1, FIRST))
        after = cameo.state()
        self.assertEqual((after["table_calls"], after["sessions"]), (["getCellValues"], before["sessions"]))
        self.assert_untouched(before, after)

    def test_t_tab_003_05_every_kind_of_cell(self):
        cameo, table = self.by_hand("kinds")
        one = self.id_of("One", self.id_of("Tabled", cameo.root_id))
        data = self.assert_ok(self.read(table, "/rows"))
        (row,) = data["rows"]
        self.assertEqual(row["element_id"], one)
        self.assertEqual(dict(zip(data["columns"], row["cells"])), {
            "_NUMBER_": "1", FIRST[1]: "One", FIRST[2]: {"element_ids": [one, self.id_of("Tabled", cameo.root_id)]}, "made:none": None, "made:number": 3,
            "made:part": 2.5, "made:yes": True, "made:texts": ["a", "b"], "made:list": {"element_ids": [one]}, "made:mixed": {"unread": True},
            "made:font": {"unread": True}, "made:unknown": None})

    def test_t_tab_003_06_how_large_it_may_be(self):
        """B2: everything under the scope counts, at any depth, and an element under two scopes counts once."""
        cameo = self.some()
        cameo.command("many", TABLE_ELEMENTS_MAX - 182)                         # and 182 packages for them
        vast = self.id_of("Vast", cameo.root_id)
        table = self.assert_ok(self.ask(scope_ids=[vast, self.id_of("Box 0", vast)], columns=[]))["id"]
        self.assertEqual(self.assert_ok(self.read(table, "/rows"))["rows"], [])
        last = self.make("Class", "One more", vast)
        self.assert_error(self.read(table, "/rows"), "NOT_READABLE", details={"reasons": ["too_large"]})
        self.assert_ok(self.delete(last, {"allow_write": True}))
        self.assertTrue(self.assert_ok(self.read(table))["readable"])
