"""Release 0.6 in the fake Cameo (api_version 10, contract 5.12): what the black-box suite cannot see."""
from .test_release_05 import CleanupCase

IMPORT = "/api/v1/requirements/import"


def change(element, values, expected):
    return {"element_id": element, "values": values, "expected": expected}


class ImportTests(CleanupCase):
    api = 10

    def some(self):
        """Package P with the requirement Speed, and one new requirement inside another, both with an Id."""
        cameo = self.launch()
        self.pkg = self.make("Package", "P")
        self.speed = self.make("Requirement", "Speed", self.pkg)
        self.assert_ok(self.apply(self.speed, "Requirement", values={"Text": "It shall move.", "Id": "R-1"}))
        self.items = [change(self.speed, {"name": "Top speed", "id": "R-9"}, {"name": "Speed", "id": "R-1"}),
                      {"name": "Safety", "text": "It shall stop.", "id": "S-1", "parent_id": self.pkg}, {"name": "Brakes", "id": "S-2", "parent_item": 1}]
        return cameo

    def import_(self, *items, **body):
        return self.post(IMPORT, {"items": list(items), **body})

    def test_t_req_003_05_one_or_two_sessions(self):
        """B3, B4: a second one only for the Ids of new ones; none if nothing is to do. A failure at any step of either leaves nothing."""
        cameo = self.some()
        before = cameo.state()
        self.assertEqual(self.assert_ok(self.import_(*self.items)),
                         {"preview": True, "created_count": 2, "changed_count": 1, "created_ids": [], "undo_steps": 0})
        same = change(self.speed, {"text": "It shall move."}, {"text": "It shall move."})
        self.assertEqual(self.assert_ok(self.import_(same, allow_write=True))["undo_steps"], 0)
        self.assertEqual(cameo.state()["sessions"], before["sessions"])
        self.assert_untouched(before, cameo.state())
        ask = lambda: self.import_(*self.items, allow_write=True)  # noqa: E731
        reply = self.leaves_nothing(ask, 7, sessions=2)
        safety, brakes = reply["created_ids"]
        self.assertEqual((reply["undo_steps"], self.values(safety, "Requirement")["Id"], self.values(brakes, "Requirement")["Id"]), (2, "S-1", "S-2"))
        self.assertEqual((self.spec(self.speed)["name"], self.values(self.speed, "Requirement")), ("Top speed", {"Id": "R-9", "Text": "It shall move."}))
        cameo.command("undo")
        self.assertEqual(cameo.command("undo")["elements"], before["elements"])
        before = cameo.state()
        self.assert_ok(ask())
        self.assert_one_step(before, sessions=2)
        before = cameo.state()
        reply = self.assert_ok(self.import_({"name": "Range", "parent_id": self.pkg}, change(self.speed, {"id": "R-9"}, {"id": "R-1"}), allow_write=True))
        self.assertEqual(reply["undo_steps"], 1)
        self.assertEqual(self.values(self.speed, "Requirement")["Id"], "R-9")
        self.assertTrue(self.values(reply["created_ids"][0], "Requirement")["Id"], "Cameo numbers it")
        self.assert_one_step(before)

    def test_t_req_003_08_an_id_that_cameo_gave_by_itself(self):
        """B4: no second session for it, or the user would undo a step of their own."""
        cameo = self.some()
        new = lambda number: {"name": "New", "id": str(number), "parent_id": self.pkg}  # noqa: E731
        last = int(self.values(self.assert_ok(self.import_({"name": "Range", "parent_id": self.pkg}, allow_write=True))["created_ids"][0], "Requirement")["Id"])
        for items, steps in (([new(last + 1)], 1), ([new(last + 2), new("S-1")], 2)):
            before = cameo.state()
            reply = self.assert_ok(self.import_(*items, allow_write=True))
            self.assertEqual(reply["undo_steps"], steps)
            self.assertEqual([self.values(i, "Requirement")["Id"] for i in reply["created_ids"]], [i["id"] for i in items])
            self.assert_one_step(before, sessions=steps)

    def test_t_req_003_06_whose_requirements(self):
        """B5 to B7: a stereotype that specializes Requirement counts; what is read-only or protected does not, in a preview either."""
        cameo = self.some()
        for command in ("own-requirement", "library", "own-rule"):
            cameo.command(command)
        own = self.make("Class", "Own", self.pkg)
        self.assert_ok(self.apply(own, "houseRequirement", values={"Text": "a"}))
        reply = self.assert_ok(self.import_(change(own, {"text": "b"}, {"text": "a"}), {"name": "Inside", "parent_id": own}, allow_write=True))
        self.assertEqual(self.values(own, "houseRequirement")["Text"], "b")
        self.assertEqual(self.id_of("Inside", own), reply["created_ids"][0])
        plain, library, rule = self.make("Class", "Plain", self.pkg), self.library_class(), self.id_of("Own rule", cameo.root_id)
        shelf = self.id_of("Library", cameo.root_id)
        about = lambda element: change(element, {"name": "x"}, {"name": "nobody"})  # noqa: E731
        under = lambda element: {"name": "New", "parent_id": element}  # noqa: E731
        for allowed in (False, True):
            ask = lambda *items: lambda: self.import_(about(self.speed), *items, allow_write=allowed)  # noqa: E731, B023
            self.refused_quietly((
                (ask(about(library)), "ELEMENT_READ_ONLY", {"id": library}), (ask(under(shelf)), "ELEMENT_READ_ONLY", {"id": shelf}),
                (ask(about(rule)), "PROTECTED_STEREOTYPE", {"stereotype": "houseRule", "id": rule}),
                (ask(under(rule)), "PROTECTED_STEREOTYPE", {"stereotype": "houseRule", "id": rule}),
                (ask(about(plain)), "NOT_APPLICABLE", {"type": "Class", "name": "Requirement"}),
                (ask(under(plain)), "INVALID_PARENT_FOR_TYPE", {"type": "Requirement", "parent_type": "Class"}),
                (ask(), "VALUE_CHANGED", {"index": 0, "name": "name"})))

    def test_t_req_003_07_what_the_user_changed_while_it_waited(self):
        """B2: compared when the write has its turn, not only when the request arrives."""
        cameo = self.some()
        speed, safety, brakes = self.items
        late = self.held(IMPORT, {"items": [safety, {**brakes, "parent_item": 0}, speed], "allow_write": True})
        before = cameo.command("rename", self.speed, "their-speed")
        cameo.command("release")
        self.assert_error(late.result(), "VALUE_CHANGED", details={"index": 2, "name": "name"})
        self.assert_untouched(before, cameo.command("sync"))
