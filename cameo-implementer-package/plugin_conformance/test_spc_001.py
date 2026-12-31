"""CL-SPC-001 to CL-STR-002 in the fake Cameo (Phase 3, api_version 3): what the black-box suite cannot see."""
from .base import ELEMENTS, SWITCHED_ON, PluginCase


class EditingCase(PluginCase):
    api = 3

    def make(self, type_, name, parent_id=None):
        return self.assert_ok(self.create(type_, name, parent_id))["id"]

    def on(self, element_id, what, body=None):
        path = f"{ELEMENTS}/{self.quoted(element_id)}/{what}"
        return self.get(path) if body is None else self.post(path, body)

    def spec(self, element_id):
        return self.assert_ok(self.on(element_id, "specification"))

    def set(self, element_id, **body):
        return self.on(element_id, "specification", body)

    def apply(self, element_id, stereotype, **body):
        return self.on(element_id, "stereotypes", {"stereotype": stereotype, **body})

    def values(self, element_id, stereotype):
        (one,) = [s for s in self.spec(element_id)["stereotypes"] if s["name"] == stereotype]
        return one["values"]

    def refused_quietly(self, cases):
        """Each request is refused with this code and these details, before a session is opened."""
        before = self.cameo.state()
        for ask, code, details in cases:
            with self.subTest(code=code, details=details):
                self.assert_error(ask(), code, details=details)
        after = self.cameo.state()
        self.assertEqual(after["sessions"], before["sessions"])
        self.assert_untouched(before, after)

    def library_class(self):
        return self.id_of("Library base", self.id_of("Library", self.cameo.root_id))

    def id_of(self, name, parent_id):
        items = self.assert_ok(self.post(ELEMENTS + "/query", {"parent_id": parent_id, "name": name}))["items"]
        self.assertEqual(len(items), 1, name)
        return items[0]["id"]


class SpecificationTests(EditingCase):
    def scene(self):
        cls = self.make("Class", "C")
        return cls, self.make("Property", "p", cls)

    def test_t_spc_002_09_one_session_and_one_undo_step(self):
        """G-004: however much one request sets."""
        cameo = self.launch(jvm_args=SWITCHED_ON)
        cls, prop = self.scene()
        rule = self.make("Constraint", "R", cls)
        for element, body in ((prop, {"name": "speed", "documentation": "In m/s.", "properties": {
                "type_id": cls, "lower": 0, "upper": "*", "aggregation": "composite", "is_derived": True, "is_read_only": True}}),
                              (rule, {"properties": {"expression": "p > 0"}})):
            before = cameo.state()
            self.assert_ok(self.set(element, **body))
            self.assert_one_step(before)

    def test_t_spc_002_10_a_failure_at_any_step_leaves_nothing(self):
        """G-006, with something to replace, something to add and something to clear."""
        self.launch(jvm_args=SWITCHED_ON)
        cls, prop = self.scene()
        self.assert_ok(self.set(prop, documentation="Old.", properties={"type_id": cls, "lower": 2, "upper": 5}))
        self.leaves_nothing(lambda: self.set(prop, name="q", documentation=None, properties={"type_id": None, "lower": 0, "upper": "*"}), 4)
        self.assertEqual(self.spec(prop)["properties"]["lower"], 0)
        case, other = self.make("UseCase", "U"), self.make("Class", "D")
        self.assert_ok(self.set(case, properties={"subject_ids": [cls]}))
        self.leaves_nothing(lambda: self.set(case, documentation="New.", properties={"subject_ids": [other]}), 2)

    def test_t_spc_002_11_refused_before_any_session(self):
        """The shared rules: protected (G-019), read only, and what only a look at the model shows."""
        cameo = self.launch()
        cls, prop = self.scene()
        cameo.command("library")
        library = self.library_class()
        self.refused_quietly((
            (lambda: self.set(cameo.suite_id, name="x"), "PROTECTED_STEREOTYPE", {"stereotype": "validationSuite", "id": cameo.suite_id}),
            (lambda: self.set(library, name="x"), "ELEMENT_READ_ONLY", {"id": library}),
            (lambda: self.set(library, properties={"lower": 1}), "NOT_APPLICABLE", {"type": "Class", "name": "lower"}),
            (lambda: self.set(prop, properties={"lower": 2}), "INVALID_VALUE", {"name": "lower", "reason": "above_upper"}),
            (lambda: self.apply(library, "Block"), "ELEMENT_READ_ONLY", {"id": library}),
            (lambda: self.apply(cameo.suite_id, "Block"), "PROTECTED_STEREOTYPE", {"stereotype": "validationSuite", "id": cameo.suite_id}),
            (lambda: self.on(cameo.suite_id, "profiles", {"profile_id": cls}), "PROTECTED_STEREOTYPE",
             {"stereotype": "validationSuite", "id": cameo.suite_id})))
        self.assertEqual(self.spec(library)["name"], "Library base", "it can still be read")

    def test_t_spc_001_04_what_somebody_wrote_by_hand(self):
        """B3 and B5: documentation is not any comment, and an expression may hold several texts, or none. Reading needs no
        switch (G-025)."""
        cameo = self.launch()
        cameo.command("relations")
        cameo.command("machine")
        noted = self.id_of("Noted", self.id_of("Wired", cameo.root_id))
        self.assertEqual(self.spec(noted)["documentation"], "Same text.")
        plain = self.make("Class", "Plain")
        self.make("Comment", "Only a note", plain)
        self.assertIsNone(self.spec(plain)["documentation"])
        pkg = self.id_of("Handmade", cameo.root_id)
        self.assertEqual(self.spec(self.id_of("two languages", pkg))["properties"], {"expression": "a > 0"})
        self.assertEqual(self.spec(self.id_of("empty rule", pkg))["properties"], {"expression": None})

    def test_t_elm_001_24_metaclasses_come_in_the_same_session(self):
        """CL-ELM-001 B13, at version 3."""
        cameo = self.launch()
        profile = self.make("Profile", "P")
        ask = lambda: self.post(ELEMENTS, {"type": "Stereotype", "name": "S", "parent_id": profile, "metaclasses": ["Property", "Class", "Class"]})  # noqa: E731
        before = cameo.state()
        self.assert_ok(ask())
        self.assert_one_step(before)
        made = self.leaves_nothing(ask, 2)
        self.assertEqual(self.spec(made["id"])["properties"], {"metaclasses": ["Class", "Property"]})
        self.refused_quietly([(lambda: self.post(ELEMENTS, {"type": "Stereotype", "name": "T", "parent_id": profile, "metaclasses": ["Class", "Gadget"]}),
                               "INVALID_VALUE", {"name": "metaclasses", "reason": "not_found"})])


class StereotypeTests(EditingCase):
    def test_t_str_001_11_a_new_requirements_id_takes_two_sessions(self):
        """B6: both or none; and only a new Requirement needs the second."""
        cameo = self.launch()
        cls = self.make("Class", "Stop")
        before = cameo.state()
        ask = lambda **values: self.apply(cls, "Requirement", values=values)  # noqa: E731
        self.assert_ok(ask(Id="R-1", Text="It shall stop."))
        self.assertEqual(self.values(cls, "Requirement"), {"Id": "R-1", "Text": "It shall stop."})
        self.assert_one_step(before, sessions=2)
        self.leaves_nothing(lambda: ask(Id="R-1", Text="It shall stop."), 3, sessions=2)
        before = cameo.state()
        self.assert_ok(ask(Id="R-2"))
        self.assertEqual(self.values(cls, "Requirement"), {"Id": "R-2", "Text": "It shall stop."})
        self.assert_one_step(before)

    def test_t_str_001_12_a_stereotype_of_the_users_own(self):
        """B3 and B5: tags of every kind, as JSON in both directions."""
        cameo = self.launch()
        cameo.command("labels")
        pkg = self.id_of("Labelled", cameo.root_id)
        plain, tagged = self.id_of("Plain", pkg), self.id_of("Tagged", pkg)
        every = ("about", "checked", "colour", "count", "note", "notes", "untyped", "weight")
        self.assertEqual(self.values(tagged, "label"), dict.fromkeys(every))
        given = {"about": plain, "checked": True, "colour": "blue", "count": 3, "note": "one", "notes": ["a", "b"], "weight": 2.5}
        before = cameo.state()
        self.assert_ok(self.apply(plain, "label", profile="Labels", values=given))
        self.assertEqual(self.values(plain, "label"), {**given, "untyped": None})
        self.assert_one_step(before)
        self.assert_ok(self.apply(plain, "label", profile="Labels", values=given))
        self.assert_ok(self.apply(plain, "label", profile="Labels", values={"notes": ["c"], "count": None}))
        self.assertEqual(self.values(plain, "label"), {**given, "untyped": None, "notes": ["c"], "count": None})
        label = lambda **values: lambda: self.apply(plain, "label", profile="Labels", values=values)  # noqa: E731
        bad = [(label(**{tag: value}), "INVALID_VALUE", {"name": tag, "reason": reason}) for tag, value, reason in (
            ("about", "nope", "not_found"), ("about", pkg, "wrong_element_type"), ("checked", "true", "wrong_type"), ("colour", "green", "unknown_literal"),
            ("colour", 1, "wrong_type"), ("count", 2.5, "wrong_type"), ("count", 2 ** 40, "wrong_type"), ("note", 5, "wrong_type"),
            ("note", ["a"], "wrong_type"), ("notes", "a", "wrong_type"), ("notes", ["a", 1], "wrong_type"), ("weight", "2", "wrong_type"),
            ("untyped", "x", "wrong_type"), ("base_Class", plain, "unknown_tag"))]
        self.refused_quietly(bad)

    def test_t_str_001_13_which_stereotype_is_meant(self):
        """B2 and G-019: two of one name, one that is computed, and one of the user's own that specializes a protected one."""
        cameo = self.launch()
        for command in ("labels", "own-rule", "own-stereotype Block"):
            cameo.command(*command.split())
        cls = self.make("Class", "C")
        req = self.make("Requirement", "R")
        self.refused_quietly((
            (lambda: self.apply(cls, "label"), "AMBIGUOUS_STEREOTYPE", {"stereotype": "label", "profiles": ["Labels", "Other labels"]}),
            (lambda: self.apply(cls, "Block"), "AMBIGUOUS_STEREOTYPE", {"stereotype": "Block", "profiles": ["House profile", "SysML"]}),
            (lambda: self.apply(cls, "houseRule"), "PROTECTED_STEREOTYPE", {"stereotype": "houseRule", "id": None}),
            (lambda: self.apply(cls, "label", profile="Other labels"), "NOT_APPLICABLE", {"type": "Class", "name": "label"}),
            (lambda: self.apply(req, "Requirement", values={"SatisfiedBy": cls}), "INVALID_VALUE", {"name": "SatisfiedBy", "reason": "unknown_tag"})))
        self.assertEqual(self.assert_ok(self.apply(cls, "Block", profile="SysML"))["type"], "Block")

    def test_t_str_001_14_nothing_to_do(self):
        """B7: no session, so nothing to undo; and CL-ELM-002 B7: names are sorted, whatever was applied first."""
        cameo = self.launch()
        cameo.command("labels")
        plain = self.id_of("Plain", self.id_of("Labelled", cameo.root_id))
        self.assert_ok(self.apply(plain, "label", profile="Labels"))
        self.assert_ok(self.apply(plain, "Block"))
        before = cameo.state()
        for again in ({}, {"values": {}}):
            made = self.assert_ok(self.apply(plain, "label", profile="Labels", **again))
            self.assertEqual([s["name"] for s in made["stereotypes"]], ["Block", "label"])
        self.assertEqual(self.new_sessions(before, cameo.state()), [])
        self.assertEqual(self.assert_ok(self.get(f"{ELEMENTS}/{self.quoted(plain)}"))["applied_stereotypes"], ["Block", "label"])

    def test_t_str_002_03_a_profile_is_applied_once(self):
        """B1: applying it again opens no session."""
        cameo = self.launch()
        profile, pkg = self.make("Profile", "P"), self.make("Package", "User")
        ask = lambda: self.on(pkg, "profiles", {"profile_id": profile})  # noqa: E731
        before = cameo.state()
        self.assert_ok(ask())
        self.assert_one_step(before)
        self.assertEqual(self.leaves_nothing(ask, 2), {"id": pkg, "applied_profile_ids": [profile]})
        before = cameo.state()
        self.assertEqual(self.assert_ok(ask())["applied_profile_ids"], [profile])
        self.assertEqual(cameo.state()["sessions"], before["sessions"])
