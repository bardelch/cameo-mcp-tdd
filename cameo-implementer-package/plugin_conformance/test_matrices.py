"""Matrices in the fake Cameo (api_version 12, contract 5.14): what a person set up, and what the plugin lets Cameo evaluate."""
from contract_constants import MATRIX_ELEMENTS_MAX, MATRIX_EXPRESSIONS, MATRIX_KINDS, SWITCH_PROPERTY, TABLE_SCRIPTS

from .base import SWITCHED_ON
from .test_release_05 import CleanupCase

MATRICES = "/api/v1/matrices"
SATISFY = MATRIX_KINDS["satisfy"]["diagram_type"]


class MatrixCase(CleanupCase):
    api = 12

    def some(self):
        cameo = self.launch()
        self.pkg = self.make("Package", "P")
        self.car = self.make("Block", "Car", self.pkg)
        self.speed = self.make("Requirement", "Speed", self.pkg)
        return cameo

    def ask(self, **more):
        return self.post(MATRICES, {"name": "Coverage", "parent_id": self.pkg, "kind": "satisfy", "row_scope_ids": [self.pkg], "column_scope_ids": [self.pkg], **more})

    def read(self, matrix, what=""):
        return self.get(f"{MATRICES}/{matrix}{what}")

    def by_hand(self, *words, switched_on=SWITCHED_ON):
        """The matrix that a person set up so, in a Cameo of its own."""
        cameo = self.launch(jvm_args=switched_on)
        found = self.named(cameo.command("matrix", *words), "By hand")["id"]
        pkg = self.id_of("Crossed", cameo.root_id)
        self.parts, self.needed = self.id_of("Parts", pkg), self.id_of("Needs", pkg)
        self.part, self.need, self.link = self.id_of("Part", self.parts), self.id_of("Need", self.needed), self.id_of("link", pkg)
        self.piece = self.id_of("Piece", self.part)
        return cameo, found


class MatrixTests(MatrixCase):
    def test_t_mtx_001_05_one_session_or_nothing(self):
        """B2 to B4: one undo step, the matrix where it was asked for, and nothing else in the model. What Cameo loses without a word is noticed."""
        cameo = self.some()
        before = cameo.state()
        made = self.assert_ok(self.ask())
        after = self.assert_one_step(before)
        known = {e["id"] for e in before["elements"]}
        (matrix,) = [e for e in after["elements"] if e["id"] not in known and e["kind"] == "Diagram"]
        self.assertEqual((matrix["id"], matrix["owner"], matrix["name"]), (made["id"], self.pkg, "Coverage"))
        self.leaves_nothing(self.ask, 7)
        cameo.command("undo")
        for what in ("rowElementType", "columnElementType", "rowScope", "columnScope", "dependencyCriteria", "direct"):
            with self.subTest(lost=what):
                before = cameo.state()
                cameo.command("fail-matrix", what)
                self.assert_error(self.ask(), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
        before = cameo.state()
        cameo.command("surprise", "adds")
        self.assert_error(self.ask(), "INTERNAL_ERROR")
        self.assert_untouched(before, cameo.state())
        self.assertEqual(self.assert_ok(self.ask(parent_id=cameo.root_id))["parent_id"], cameo.root_id)
        self.assertEqual(cameo.state()["matrix_calls"], [])

    def test_t_mtx_001_06_where_one_may_lie(self):
        """B5: not where nothing may be changed."""
        cameo = self.some()
        for command in ("library", "own-rule"):
            cameo.command(command)
        shelf, rule = self.id_of("Library", cameo.root_id), self.id_of("Own rule", cameo.root_id)
        nowhere = {"row_scope_ids": ["nothing"], "column_scope_ids": ["nothing"]}
        self.refused_quietly((
            (lambda: self.ask(parent_id=shelf, **nowhere), "ELEMENT_READ_ONLY", {"id": shelf}),
            (lambda: self.ask(parent_id=rule, **nowhere), "PROTECTED_STEREOTYPE", {"stereotype": "houseRule", "id": rule})))

    def test_t_mtx_003_03_what_is_not_read(self):
        """B1: every reason that holds, for rows and for columns. Cameo then builds nothing. No switch lifts these."""
        for words, reasons in ((("row-query",), ["query"]), (("column-query",), ["query"]), (("row-smart",), ["query"]), (("column-smart",), ["query"]),
                               (("row-smart-inside",), ["query"]), (("column-smart-inside",), ["query"]),
                               (("row-filter",), ["filter"]), (("column-filter",), ["filter"]), (("script",), ["stored_script"]),
                               (("row-whole",), ["too_large"]), (("column-whole",), ["too_large"]), (("model",), ["too_large"]),
                               (("model", "script", "column-filter", "row-query"), ["query", "filter", "stored_script", "too_large"])):
            with self.subTest(set_up=words):
                cameo, matrix = self.by_hand(*words)
                before = cameo.state()
                told = self.assert_ok(self.read(matrix))
                self.assertEqual((told["readable"], told["reasons"]), (False, reasons))
                self.assert_error(self.read(matrix, "/cells"), "NOT_READABLE", details={"reasons": reasons})
                after = cameo.state()
                self.assertEqual((after["matrix_calls"], after["sessions"]), ([], before["sessions"]))
                self.doCleanups()

    def test_t_mtx_003_04_built_once(self):
        """B4: without a session. Cameo's own criteria may run, also in a matrix of a stereotype that specializes DependencyMatrix; grouping nodes are no rows."""
        for words in ((), ("own",)):
            with self.subTest(set_up=words):
                cameo, matrix = self.by_hand(*words)
                before = cameo.state()
                self.assertEqual(self.assert_ok(self.read(matrix)), {
                    "id": matrix, "name": "By hand", "parent_id": self.id_of("Crossed", cameo.root_id), "type": SATISFY, "row_types": ["Block"],
                    "column_types": ["Requirement"], "row_scope_ids": [self.parts], "column_scope_ids": [self.needed], "readable": True, "reasons": []})
                self.assertEqual(cameo.state()["matrix_calls"], [])
                data = self.assert_ok(self.read(matrix, "/cells"))
                self.assertEqual(data, {"id": matrix, "row_ids": [self.part, self.piece], "column_ids": [self.need], "cell_count": 2, "cells": [
                    {"row_id": self.part, "column_id": self.need, "relationship_ids": sorted([self.piece, self.link])},
                    {"row_id": self.piece, "column_id": self.need, "relationship_ids": [self.link]}]})
                after = cameo.state()
                self.assertEqual((after["matrix_calls"], after["sessions"]), (["buildMatrix"], before["sessions"]))
                self.assert_untouched(before, after)
                self.doCleanups()

    def test_t_mtx_003_05_which_criteria(self):
        """B2: only what is on the list. An element whose expression would run must be there, and must be Cameo's own."""
        for word, safe in (("direct", True), ("none", True), ("deep-script", False), ("house-rule", False), ("no-rule", False), ("word", False), ("doctype", False),
                           ("no-xml", False), ("attribute", False), ("text", False), ("key", False), ("object", False), ("late-object", False)):
            with self.subTest(criteria=word):
                cameo, matrix = self.by_hand(word)
                self.assertEqual(self.assert_ok(self.read(matrix))["reasons"], [] if safe else ["stored_script"])
                reply = self.read(matrix, "/cells")
                if safe:
                    self.assertEqual(len(self.assert_ok(reply)["cells"]), 1 if word == "direct" else 0)
                else:
                    self.assert_error(reply, "NOT_READABLE", details={"reasons": ["stored_script"]})
                self.assertEqual(cameo.state()["matrix_calls"], ["buildMatrix"] if safe else [])
                self.doCleanups()

    def test_t_mtx_003_07_only_direct_unless_switched_on(self):
        """B1, B2: with matrix_expressions off, one relation of SysML's own Satisfy and nothing else. The switch for tables does not help."""
        others = [f"-D{SWITCH_PROPERTY}{TABLE_SCRIPTS}=true"]
        for words, reasons in ((("direct",), []), (("none",), []), ((), ["not_direct"]), (("other",), ["not_direct"]), (("gone",), ["not_direct"]),
                               (("namesake",), ["not_direct"]), (("generalization",), ["not_direct"]), (("two",), ["not_direct"]), (("script",), ["stored_script"]),
                               (("row-query", "column-filter", "model"), ["query", "filter", "not_direct", "too_large"])):
            with self.subTest(set_up=words):
                cameo, matrix = self.by_hand(*words, switched_on=others)
                told = self.assert_ok(self.read(matrix))
                self.assertEqual((told["readable"], told["reasons"]), (not reasons, reasons))
                reply = self.read(matrix, "/cells")
                if reasons:
                    self.assert_error(reply, "NOT_READABLE", details={"reasons": reasons})
                else:
                    self.assertEqual(len(self.assert_ok(reply)["cells"]), 1 if words == ("direct",) else 0)
                self.assertEqual(cameo.state()["matrix_calls"], [] if reasons else ["buildMatrix"])
                self.doCleanups()
        for word in ("other", "gone", "namesake", "generalization", "two"):
            with self.subTest(switched_on=word):
                _, matrix = self.by_hand(word, switched_on=[f"-D{SWITCH_PROPERTY}{MATRIX_EXPRESSIONS}=true"])
                self.assertEqual(self.assert_ok(self.read(matrix))["reasons"], [])
                self.assert_ok(self.read(matrix, "/cells"))
                self.doCleanups()

    def test_t_mtx_003_06_how_large_it_may_be(self):
        """B1, B3: everything under both scopes counts, at any depth, and what is under both counts once. T2: a cell without a relationship."""
        cameo = self.some()
        cameo.command("many", MATRIX_ELEMENTS_MAX - 46)                         # and 46 packages for them
        vast = self.id_of("Vast", cameo.root_id)
        matrix = self.assert_ok(self.ask(row_scope_ids=[vast], column_scope_ids=[vast, self.id_of("Box 0", vast)]))["id"]
        self.assertEqual(self.assert_ok(self.read(matrix, "/cells"))["row_ids"], [])
        both = self.assert_ok(self.ask(row_scope_ids=[vast], column_scope_ids=[self.pkg]))["id"]
        self.assert_error(self.read(both, "/cells"), "NOT_READABLE", details={"reasons": ["too_large"]})
        last = self.make("Class", "One more", vast)
        self.assert_error(self.read(matrix, "/cells"), "NOT_READABLE", details={"reasons": ["too_large"]})
        self.assert_ok(self.delete(last, {"allow_write": True}))
        self.assertTrue(self.assert_ok(self.read(matrix))["readable"])
        self.doCleanups()
        cameo, odd = self.by_hand("odd")
        self.assertEqual([c["relationship_ids"] for c in self.assert_ok(self.read(odd, "/cells"))["cells"]], [[], []])
