"""Release 0.5 in the fake Cameo (api_version 9, contract 5.11): what the black-box suite cannot see."""
import time

from .test_dgm_005 import LIST
from .test_release_04 import BehaviorCase

REPLACE = "/api/v1/texts/replace"
OFF, ON = {"SHOW_NAME": False}, {"SHOW_NAME": True}


class CleanupCase(BehaviorCase):
    api = 9

    def relation(self, type_, source, target, **more):
        return self.assert_ok(self.post("/api/v1/relationships", {"type": type_, "source_id": source, "target_id": target, **more}))["id"]

    def path(self, relationship):
        return self.assert_ok(self.ask(self.dgm, "paths", relationship_id=relationship))["id"]

    def scene(self):
        """Pump and Tank with three named lines between them; the user has dragged the labels of the first and the third."""
        cameo = self.launch()
        self.pkg = self.make("Package", "P")
        self.pump, self.tank = self.make("Block", "Pump", self.pkg), self.make("Block", "Tank", self.pkg)
        self.make("Block", "Bystander", self.pkg)
        self.dgm = self.diagram("BDD", self.pkg)
        self.top = self.put(self.dgm, self.pump, 60, 80)
        self.put(self.dgm, self.tank, 600, 80)
        self.lines = [self.path(self.relation("Allocate", self.pump, self.tank, name=n)) for n in ("feeds", "drains", "cools")]
        for line in self.lines[::2]:
            cameo.command("drag-labels", self.dgm, line, 40, 90)
        return cameo

    def drawn_labels(self, state):
        """What the fake has: path -> its labels."""
        return {i: s["labels"] for i, s in self.shown(state, self.dgm).items() if s["kind"] == "path"}

    def told(self, **body):
        return {p["id"]: p for p in self.assert_ok(self.ask(self.dgm, "labels/query", **body))["paths"]}

    def reset(self, *lines):
        return self.ask(self.dgm, "labels/reset", path_ids=list(lines))

    def batch(self, *items):
        return self.ask(self.dgm, "display/batch", items=[dict(zip(("presentation_id", "values", "expected"), i)) for i in items])

    @staticmethod
    def texts(*items, **body):
        return {"items": [dict(zip(("element_id", "field", "expected", "value"), i)) for i in items], **body}

    def replace(self, *items, **body):
        return self.post(REPLACE, self.texts(*items, **body))

    def held(self, path, body):
        """A write that waits for its turn. Whatever is started after it waits behind it."""
        if self.cameo.state()["held"] != "edt":
            self.cameo.command("hold-edt")
            self.wait_until_held("edt")
        late = self.start(path, body)
        time.sleep(1)                              # nothing shows from outside that it has arrived and waits
        self.assertFalse(late.done, "it did not wait for the user interface thread")
        return late


class LabelTests(CleanupCase):
    def test_t_lbl_001_05_what_a_label_is(self):
        """B1: names and stereotypes. Not the empty box of a Connector, nor the parts that stand for its ends."""
        cameo, m = self.full()
        self.path(self.relation("Connector", m["front"], m["rear"], name="pipe", context_id=m["Car"]))
        line, = self.told().values()
        self.assertEqual((line["name"], line["name_shown"], [x["text"] for x in line["labels"]]), ("pipe", True, ["pipe"]))
        buy, pay = self.make("UseCase", "Buy", m["pkg"]), self.make("UseCase", "Pay", m["pkg"])
        self.dgm = self.diagram("UseCaseDiagram", m["pkg"], "Shop")
        self.put(self.dgm, buy, 60, 80)
        self.put(self.dgm, pay, 600, 80)
        self.path(self.relation("Include", buy, pay, name="needs"))
        line, = self.told().values()
        self.assertEqual({x["text"] for x in line["labels"]}, {"needs", "\u00abinclude\u00bb"})
        fake, = self.drawn_labels(cameo.state()).values()
        self.assertEqual({x["id"]: (x["text"], [x["x"], x["y"], x["width"], x["height"]]) for x in line["labels"]},
                         {x["id"]: (x["text"], x["bounds"]) for x in fake})

    def test_t_lbl_001_06_reading_is_a_read(self):
        """No session; a diagram that nobody has opened yet shows its labels too (CL-DGM-004 B5)."""
        cameo = self.scene()
        every = self.told()
        before = cameo.command("unload")
        self.assertEqual(self.told(), every)
        self.assertEqual({len(p["labels"]) for p in every.values()}, {1})
        after = cameo.state()
        self.assertEqual(after["sessions"], before["sessions"])
        self.assert_untouched(before, after)

    def test_t_lbl_002_02_one_session_for_all_lines(self):
        """B2, B3: only the labels of these lines move, and one undo puts them back. A failure at any step leaves nothing."""
        cameo = self.scene()
        feeds, drains, cools = self.lines
        ask = lambda: self.reset(drains, feeds)  # noqa: E731
        self.leaves_nothing(ask, 2)
        cameo.command("undo")
        before = cameo.state()
        self.assertEqual([p["id"] for p in self.assert_ok(ask())["paths"]], sorted([drains, feeds]))
        after = self.assert_one_step(before)
        old, new = self.drawn_labels(before), self.drawn_labels(after)
        self.assertEqual((new[drains], new[cools]), (old[drains], old[cools]))
        (was,), (now,) = old[feeds], new[feeds]
        self.assertEqual(now["bounds"], [was["bounds"][0] - 40, was["bounds"][1] - 90, *was["bounds"][2:]])
        self.assertEqual(cameo.state()["diagrams"], before["diagrams"])

    def test_t_lbl_002_03_only_labels_or_nothing_happens(self):
        """B2: undone when Cameo changed the line or the model as well; somebody else's session is left alone."""
        cameo = self.scene()
        for command in (("fail-canvas", "elsewhere"), ("surprise", "adds"), ("surprise", "moves")):
            with self.subTest(command=command):
                before = cameo.state()
                cameo.command(*command)
                self.assert_error(self.reset(*self.lines), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
        cameo.command("open-session")
        self.assert_error(self.reset(*self.lines), "SESSION_CONFLICT")


class BatchTests(CleanupCase):
    def test_t_dsp_003_05_one_session_for_all(self):
        """B1, B3: a shape, two lines and the diagram. A failure at any step leaves nothing; what is there already opens no session."""
        cameo = self.scene()
        items = [(self.top, {"AUTOSIZE": True, "LINE_WIDTH": 3}, {"LINE_WIDTH": 1}), (self.lines[0], OFF, ON), (None, {"SHOW_GRID": True}), (self.lines[1], OFF)]
        ask = lambda: self.batch(*items)  # noqa: E731
        self.leaves_nothing(ask, 4)
        cameo.command("undo")
        before = cameo.state()
        self.assertEqual(self.assert_ok(ask())["items"], [{"presentation_id": i[0], "values": i[1]} for i in items])
        self.assert_one_step(before)
        self.assertEqual(cameo.state()["diagrams"], before["diagrams"])
        self.assert_ok(ask())
        before = cameo.state()
        self.assert_ok(self.batch(*[(i, values, values) for i, values, *_ in items]))
        after = cameo.state()
        self.assertEqual(after["sessions"], before["sessions"])
        self.assert_untouched(before, after)

    def test_t_dsp_003_06_what_changed_while_it_waited(self):
        """G-028: "expected" is compared when the write has its turn. The order of B2 on a read-only diagram."""
        cameo = self.scene()
        route = f"/api/v1/diagrams/{self.dgm}/display/batch"
        self.held(route, {"items": [{"presentation_id": self.lines[0], "values": OFF}]})
        second = self.held(route, {"items": [{"presentation_id": self.lines[1], "values": OFF}, {"presentation_id": self.lines[0], "values": OFF, "expected": ON}]})
        cameo.command("release")
        self.assert_error(second.result(), "VALUE_CHANGED", details={"index": 1, "name": "SHOW_NAME"})
        self.assertEqual([p["name_shown"] for p in map(self.told().get, self.lines)], [False, True, True])
        cameo.command("library")
        self.dgm = next(d["id"] for d in self.assert_ok(self.post(LIST, {}))["items"] if d["name"] == "Library diagram")
        self.refused_quietly((
            (lambda: self.batch((None, {"SHOW_GRID": True}, {"SHOW_GRID": True})), "ELEMENT_READ_ONLY", {"id": self.dgm}),
            (lambda: self.batch((None, {"NOPE": True})), "NOT_APPLICABLE", {"type": "diagram", "name": "NOPE"})))


class TextTests(CleanupCase):
    def two(self):
        """A Class and a Requirement with a text in every field, and the items that change them all."""
        cameo = self.launch()
        cls, req = self.make("Class", "the  car"), self.make("Requirement", "Weight")
        self.assert_ok(self.set(cls, documentation="It is  red."))
        self.assert_ok(self.apply(req, "Requirement", values={"Text": "Below  900 kg."}))
        return cameo, cls, req, ((cls, "documentation", "It is  red.", "It is red."), (cls, "name", "the  car", "the car"),
                                 (req, "requirement_text", "Below  900 kg.", "Below 900 kg."))

    def test_t_txt_001_05_one_session_for_all(self):
        """B3, B4: a preview, and texts that are right already, open none. A failure at any step leaves nothing."""
        cameo, cls, req, items = self.two()
        before = cameo.state()
        self.assertEqual(self.assert_ok(self.replace(*items)), {"preview": True, "count": 3})
        self.assert_ok(self.replace(*[(e, f, old, old) for e, f, old, _ in items], allow_write=True))
        self.assertEqual(cameo.state()["sessions"], before["sessions"])
        self.assert_untouched(before, cameo.state())
        self.leaves_nothing(lambda: self.replace(*items, allow_write=True), 3)
        cameo.command("undo")
        before = cameo.state()
        self.assertEqual(self.assert_ok(self.replace(*items, allow_write=True)), {"preview": False, "count": 3})
        after = self.assert_one_step(before)
        self.assertEqual(len(after["elements"]), len(before["elements"]))
        self.assert_ok(self.replace(*items, allow_write=True))
        self.assertEqual((self.spec(cls)["name"], self.spec(cls)["documentation"], self.values(req, "Requirement")["Text"]),
                         ("the car", "It is red.", "Below 900 kg."))

    def test_t_txt_001_06_whose_texts(self):
        """T2, B2 and B6: a stereotype that specializes Requirement counts; what is read-only or protected does not; no text equals nothing."""
        cameo, cls, req, items = self.two()
        for command in ("own-requirement", "library", "own-rule"):
            cameo.command(command)
        own = self.make("Class", "Own")
        self.assert_ok(self.apply(own, "houseRequirement", values={"Text": "a  b"}))
        self.assert_ok(self.replace((own, "requirement_text", "a  b", "a b"), allow_write=True))
        self.assertEqual(self.values(own, "houseRequirement")["Text"], "a b")
        library, rule = self.library_class(), self.id_of("Own rule", cameo.root_id)
        for allowed in (False, True):
            ask = lambda *all_: lambda: self.replace(*all_, allow_write=allowed)  # noqa: E731, B023
            self.refused_quietly((
                (ask(items[0], (library, "name", "Library base", "Mine")), "ELEMENT_READ_ONLY", {"id": library}),
                (ask(items[0], (rule, "name", "Own rule", "Mine")), "PROTECTED_STEREOTYPE", {"stereotype": "houseRule", "id": rule}),
                (ask((cls, "name", "another", "x"), (cls, "requirement_text", "a", "b")), "NOT_APPLICABLE", {"type": "Class", "name": "requirement_text"}),
                (ask(items[0], (own, "documentation", "", "x")), "VALUE_CHANGED", {"index": 1, "name": "documentation"})))

    def test_t_txt_001_07_what_the_user_changed_while_it_waited(self):
        """B2: compared when the write has its turn, not only when the request arrives."""
        cameo, cls, req, items = self.two()
        late = self.held(REPLACE, self.texts(*items, allow_write=True))
        before = cameo.command("rename", cls, "their-car")
        cameo.command("release")
        self.assert_error(late.result(), "VALUE_CHANGED", details={"index": 1, "name": "name"})
        self.assert_untouched(before, cameo.command("sync"))
