"""Release 0.2 in the fake Cameo (api_version 6, contract 5.8): what the black-box suite cannot see."""
from .base import ELEMENTS, SWITCHED_ON
from .test_spc_001 import EditingCase

REL, QUERY = "/api/v1/relationships", "/api/v1/relationships/query"
SEARCH, STEREOTYPES = ELEMENTS + "/search/query", "/api/v1/stereotypes/query"


class Release02Case(EditingCase):
    api = 6

    def relate(self, type_, source, target, **more):
        return self.post(REL, {"type": type_, "source_id": source, "target_id": target, **more})

    def page(self, **body):
        return self.assert_ok(self.post(SEARCH, body))

    def element(self, state, element_id):
        return next(e for e in state["elements"] if e["id"] == element_id)


class SearchTests(Release02Case):
    def found(self, **body):
        page = self.page(**body)
        self.assertIsNone(page["next_cursor"])
        return [i["name"] for i in page["items"]]

    def test_t_elm_004_08_used_projects_stay_out(self):
        """B2: unless asked for, or searched from inside. An element shows how many children it has, whatever is searched."""
        cameo = self.launch()
        cameo.command("library")
        self.make("Class", "Library of ours")
        library = self.id_of("Library", cameo.root_id)
        before = cameo.state()
        self.assertEqual(self.found(name_contains="library"), ["Library of ours"])
        self.assertEqual(self.found(name_contains="library", type="Class", include_used=True),
                         ["Library base", "Library part", "Library of ours"])
        self.assertEqual(self.found(name_contains="library", root_id=library),
                         ["Library", "Library base", "Library part", "Library diagram"])
        self.assertEqual(self.found(type="Stereotype"), [])
        self.assertIn("Block", self.found(type="Stereotype", include_used=True))
        children = self.assert_ok(self.post(ELEMENTS + "/query", {"parent_id": cameo.root_id, "limit": 500}))["items"]
        (root,) = [i for i in self.page(type="Model")["items"] if i["id"] == cameo.root_id]
        self.assertEqual(root["child_count"], len(children))
        self.assertEqual(cameo.state()["sessions"], before["sessions"], "a search is a read")

    def test_t_elm_004_09_a_page_ends_after_20000_elements(self):
        """B5 and G-005: the last of 20,500 Classes is on the second page; no session, and not on the user interface thread."""
        cameo = self.launch("uml-project")
        cameo.command("many", 20500)
        before = cameo.state()
        cameo.command("hold-edt")
        self.wait_until_held("edt")
        first = self.page(name_contains="thing 20499")
        self.assertEqual(first["items"], [])
        self.assertIsNotNone(first["next_cursor"], "it is not finished")
        second = self.page(name_contains="thing 20499", cursor=first["next_cursor"])
        self.assertEqual(([i["name"] for i in second["items"]], second["next_cursor"]), (["Thing 20499"], None))
        cameo.command("release")
        self.assertEqual(cameo.state()["sessions"], before["sessions"])

    def test_t_elm_004_10_changes_between_two_pages(self):
        """B4: the search goes on after the last element it looked at, wherever that is by now."""
        cameo = self.launch()
        pkg, other = self.make("Package", "P"), self.make("Package", "Other")
        ids = [self.make("Class", n, pkg) for n in "ABCD"]

        def pages(change):
            first = self.page(root_id=pkg, type="Class", limit=2)
            self.assertEqual([i["name"] for i in first["items"]], ["A", "B"])
            change()
            return self.post(SEARCH, {"root_id": pkg, "type": "Class", "limit": 100, "cursor": first["next_cursor"]})

        names = lambda reply: [i["name"] for i in self.assert_ok(reply)["items"]]  # noqa: E731
        self.assertEqual(names(pages(lambda: self.make("Property", "p", ids[1]))), ["C", "D"])
        self.assertEqual(names(pages(lambda: self.make("Class", "E", pkg))), ["C", "D", "E"])
        self.assertEqual(names(pages(lambda: cameo.command("rename", ids[0], "Z"))), ["C", "D", "E"])
        cameo.command("rename", ids[0], "A")
        self.assert_error(pages(lambda: cameo.command("move", ids[1], other)), "INVALID_REQUEST",
                          details={"field": "cursor", "reason": "invalid"})
        self.assertEqual([i["name"] for i in self.page(root_id=pkg, type="Class")["items"]], ["A", "C", "D", "E"])
        cursor = self.page(root_id=pkg, type="Class", limit=2)["next_cursor"]                    # after C
        cameo.command("move", ids[2], pkg)                                                      # now the last one
        self.assertEqual(self.page(root_id=pkg, type="Class", limit=2, cursor=cursor), {"items": [], "next_cursor": None})
        cursor = self.page(root_id=pkg, type="Class", limit=1)["next_cursor"]                    # after A
        preview = self.assert_ok(self.post(self.delete_path(ids[0]), {}))
        self.assert_ok(self.post(self.delete_path(ids[0]), {"allow_write": True, "preview_token": preview["preview_token"]}))
        self.assert_error(self.post(SEARCH, {"root_id": pkg, "type": "Class", "limit": 1, "cursor": cursor}), "INVALID_REQUEST",
                          details={"field": "cursor", "reason": "invalid"})


class RelationshipTests(Release02Case):
    def scene(self):
        pkg = self.make("Package", "P")
        return pkg, self.make("Block", "Home", pkg), self.make("Block", "Street", pkg)

    def added(self, before, after):
        old = {e["id"] for e in before["elements"]}
        return [e for e in after["elements"] if e["id"] not in old]

    def test_t_rel_005_07_what_they_are_in_the_model(self):
        """B1, B2 and G-006. A Block inside a Block: the relationship lies in the package around both."""
        cameo = self.launch()
        pkg, home, street = self.scene()
        inner = self.make("Block", "Inner", home)
        for kind in ("Association", "DirectedAssociation"):
            with self.subTest(type=kind):
                before = cameo.state()
                made = self.assert_ok(self.relate(kind, inner, street, end_name="outside", name="lies at"))
                pieces = self.added(before, self.assert_one_step(before))
                self.assertEqual(sorted(p["kind"] for p in pieces), ["Association", "Property", "Property"])
                line, near, far = (next(p for p in pieces if p["name"] == n) for n in ("lies at", "inner", "outside"))
                self.assertEqual((line["id"], line["owner"], line["memberEnd"]), (made["id"], pkg, [near["id"], far["id"]]))
                self.assertEqual((near["typed_by"], far["typed_by"]), (inner, street))
                self.assertEqual((near["aggregation"], far["aggregation"]), ("none", "none"))
                self.assertEqual((near["owner"], far["owner"]), (line["id"], line["id"] if kind == "Association" else inner))
                self.assertEqual((made["type"], far["id"]), (kind, made["target_end_id"]))
        before = cameo.state()
        made = self.assert_ok(self.relate("Dependency", inner, pkg))
        (line,) = self.added(before, self.assert_one_step(before))
        self.assertEqual((line["id"], line["kind"], line["name"], line["owner"], line["source"], line["target"]),
                         (made["id"], "Dependency", "Inner to P", pkg, [inner], [pkg]))
        self.leaves_nothing(lambda: self.relate("Dependency", home, street, name="needs"), 4)
        self.leaves_nothing(lambda: self.relate("Association", home, street), 6)
        self.leaves_nothing(lambda: self.relate("DirectedAssociation", home, street), 7)

    def test_t_rel_005_08_associations_that_somebody_drew(self):
        """B7: which end is the target's depends on where one can navigate to, not on the order of the ends."""
        cameo = self.launch()
        cameo.command("uses")
        state = cameo.command("relations")
        here, there = (self.named(state, n)["id"] for n in ("Here", "There"))
        listed = {r["name"]: r for r in self.assert_ok(self.post(QUERY, {"element_id": here}))["items"]}
        expected = {"both own": ("Association", here, " 2"), "each other's": ("Association", here, " 2"),
                    "both navigable": ("Association", here, " 2"), "far navigable": ("DirectedAssociation", here, " 2"),
                    "far of here": ("DirectedAssociation", here, " 2"), "near navigable": ("DirectedAssociation", there, " 1"),
                    "near of there": ("DirectedAssociation", there, " 1"), "one client": ("Dependency", here, None)}
        self.assertEqual(set(listed), set(expected))
        for name, (kind, source, end) in expected.items():
            with self.subTest(name=name):
                rel = listed[name]
                self.assertEqual((rel["type"], rel["source_id"], rel["target_id"]), (kind, source, there if source == here else here))
                self.assertEqual(rel["target_end_id"], self.named(state, name + end)["id"] if end else None)
                self.assertIsNone(rel["part_property_id"])
        near = {r["name"]: r["type"] for r in self.assert_ok(self.post(QUERY, {"element_id": self.named(state, "Near")["id"]}))["items"]}
        self.assertEqual(near, {"no whole": "Association", "shared": "Association", "part first": "Composition"})
        self.assertEqual(self.assert_ok(self.post(QUERY, {"element_id": self.named(state, "mark")["id"]}))["items"], [], "an Extension is none")

    def test_t_rel_005_09_what_must_be_editable(self):
        """CL-REL-001 B9: the source and where the relationship goes, but not the target. Refused before any session."""
        cameo = self.launch()
        pkg, home, street = self.scene()
        case, other = self.make("UseCase", "U", pkg), self.make("UseCase", "V", pkg)
        cameo.command("library")
        base = self.library_class()
        for kind in ("Association", "DirectedAssociation", "Dependency"):
            self.assert_ok(self.relate(kind, self.make("Class", "User of the library", pkg), base))
        kinds = ("Association", "DirectedAssociation", "Dependency")
        self.refused_quietly([(lambda k=k: self.relate(k, base, home), "ELEMENT_READ_ONLY", {"id": base}) for k in kinds])
        cameo.command("lock", pkg)
        self.refused_quietly([(lambda k=k: self.relate(k, home, street), "ELEMENT_READ_ONLY", {"id": pkg}) for k in kinds])
        self.assert_ok(self.relate("Include", case, other))                                      # it lies in its source
        cameo.command("lock", case)
        self.refused_quietly([(lambda k=k: self.relate(k, case, other), "ELEMENT_READ_ONLY", {"id": case}) for k in ("Include", "Extend")])

    def test_t_rel_006_03_use_cases_in_the_model(self):
        """CL-REL-006 B1 to B3: each lies in its source. A circle over three steps is found, one of Extends is none."""
        cameo = self.launch("uml-project")
        one, two, three = (self.make("UseCase", n) for n in ("One", "Two", "Three"))
        for kind in ("Include", "Extend"):
            with self.subTest(type=kind):
                before = cameo.state()
                made = self.assert_ok(self.relate(kind, one, two))
                (line,) = self.added(before, self.assert_one_step(before))
                self.assertEqual((line["id"], line["kind"], line["owner"], line["source"], line["target"]), (made["id"], kind, one, [one], [two]))
                self.leaves_nothing(lambda: self.relate(kind, one, two), 3)  # noqa: B023
        self.assert_ok(self.relate("Include", two, three))
        self.assert_ok(self.relate("Extend", three, one))
        self.refused_quietly([(lambda: self.relate("Include", three, one), "INVALID_ENDPOINTS",
                               {"type": "Include", "source_type": "UseCase", "target_type": "UseCase", "reason": "cycle"})])

    def test_t_rel_007_02_a_guard_in_the_model(self):
        """CL-REL-007 B4: a text in the flow itself, made, replaced and cleared in one session each, with nothing left over."""
        cameo = self.launch("uml-project", jvm_args=SWITCHED_ON)
        activity = self.make("Activity", "Drive")
        choice, step = self.make("DecisionNode", "ready?", activity), self.make("OpaqueAction", "Go", activity)
        before = cameo.state()
        self.assert_ok(self.relate("ControlFlow", choice, step, guard="speed > 0"))
        flow, text = self.added(before, self.assert_one_step(before))
        self.assertEqual((flow["kind"], text["kind"], text["owner"], text["values"]),
                         ("ControlFlow", "LiteralString", flow["id"], {"value": "speed > 0"}))
        flow = self.leaves_nothing(lambda: self.relate("ControlFlow", choice, step, guard="speed > 0", name="go"), 5)["id"]
        for guard in ("speed > 1", None):
            before = cameo.state()
            self.assert_ok(self.set(flow, properties={"guard": guard}))
            after = self.assert_one_step(before)
            self.assertEqual(sum(e["owner"] == flow for e in after["elements"]), 0 if guard is None else 1)


class PropertyTests(Release02Case):
    def test_t_spc_003_06_one_session_and_one_undo_step(self):
        """CL-SPC-002 B8 and G-006, also for the Constraints that a use case gets."""
        cameo = self.launch(jvm_args=SWITCHED_ON)
        block, case = self.make("Block", "B"), self.make("UseCase", "U")
        port = self.make("Port", "p", block)
        wanted = {"visibility": "protected", "is_ordered": True, "is_unique": False, "is_service": False, "is_behavior": True}
        conditions = {"pre_condition": "The tank is full.", "goal": "Arrive."}
        for element, properties in ((port, wanted), (case, conditions)):
            before = cameo.state()
            self.assert_ok(self.set(element, properties=properties))
            after = self.assert_one_step(before)
        texts = {e["name"]: [t["values"]["value"] for t in after["elements"] if t["owner"] == e["id"]]
                 for e in after["elements"] if e["owner"] == case}
        self.assertEqual(texts, {"Pre Condition": ["The tank is full."], "Goal": ["Arrive."]})
        self.leaves_nothing(lambda: self.set(port, properties=wanted), 5)
        self.assert_ok(self.set(case, properties=conditions))
        self.leaves_nothing(lambda: self.set(case, properties={"pre_condition": None, "goal": "Arrive early.", "assumption": "It rains."}), 5)

    def test_t_spc_003_07_conditions_that_somebody_wrote(self):
        """B3 and B6: the first of a name counts, the first of several languages is read, and what holds the text must be free."""
        cameo = self.launch(jvm_args=SWITCHED_ON)
        state = cameo.command("uses")
        two, checked = self.named(state, "Two goals")["id"], self.named(state, "Checked")["id"]
        read = lambda i: self.spec(i)["properties"]  # noqa: E731
        self.assertEqual((read(two)["goal"], read(two)["assumption"], read(two)["pre_condition"]), ("First goal.", "One language.", None))
        self.assertEqual(read(checked)["pre_condition"], "It runs a script.", "it can still be read")
        self.assert_ok(self.set(two, properties={"goal": "New goal."}))
        first, second = [e["id"] for e in state["elements"] if e["owner"] == two and e["name"] == "Goal"]
        self.assertEqual((read(first)["expression"], read(second)["expression"]), ("New goal.", "Second goal."))
        (rule,) = [e["id"] for e in state["elements"] if e["owner"] == checked]
        cameo.command("lock", first)
        self.refused_quietly((
            (lambda: self.set(checked, properties={"pre_condition": "x"}), "PROTECTED_STEREOTYPE", {"stereotype": "validationRule", "id": rule}),
            (lambda: self.set(checked, properties={"pre_condition": None}), "PROTECTED_STEREOTYPE", {"stereotype": "validationRule", "id": rule}),
            (lambda: self.set(two, properties={"goal": "x"}), "ELEMENT_READ_ONLY", {"id": first})))
        self.assert_ok(self.set(checked, properties={"goal": "Another one is free."}))

    def test_t_spc_004_03_what_the_details_leave_out(self):
        """B1 to B5: what is derived, owned or internal, what the bridge does not show, too many values, and one that fails."""
        cameo = self.launch()
        state = cameo.command("uses")
        details = lambda i: {d["name"]: d for d in self.assert_ok(self.on(i, "details"))["details"]}  # noqa: E731
        near, line = self.named(state, "Here")["id"], self.named(state, "both own")
        self.assertEqual(details(near), {"name": {"name": "name", "kind": "value", "values": ["Here"], "truncated": False}})
        self.assertEqual(details(line["id"])["memberEnd"]["values"], line["memberEnd"])
        (note,) = [e for e in state["elements"] if e["kind"] == "Comment" and len(e["body"]) == 3000]
        found = details(note["id"])
        self.assertEqual((found["body"]["kind"], found["body"]["values"], found["body"]["truncated"]), ("value", ["x" * 2000], True))
        self.assertEqual(found["annotatedElement"]["kind"], "reference")
        self.assertEqual((found["annotatedElement"]["values"][0], len(found["annotatedElement"]["values"])), (near, 2), "not the text")
        case, box = self.make("UseCase", "Many"), self.make("Package", "Subjects")
        subjects = [self.make("Class", f"S{n}", box) for n in range(101)]
        self.assert_ok(self.set(case, properties={"subject_ids": subjects[:100]}))
        self.assertEqual((len(details(case)["subject"]["values"]), details(case)["subject"]["truncated"]), (100, False))
        self.assert_ok(self.set(case, properties={"subject_ids": subjects}))
        before = cameo.command("fail-feature", "visibility")
        self.assertEqual((len(details(case)["subject"]["values"]), details(case)["subject"]["truncated"]), (100, True))
        cameo.command("fail-feature", "subject")
        self.assertEqual(sorted(details(case)), ["name"])
        self.assertEqual(cameo.state()["sessions"], before["sessions"])


class CatalogueTests(Release02Case):
    def test_t_str_003_05_stereotypes_of_the_users_own(self):
        """B1 to B3: tags of every kind, two stereotypes of one name, and one that specializes a protected one."""
        cameo = self.launch()
        for command in ("labels", "own-rule"):
            cameo.command(command)
        items = self.assert_ok(self.post(STEREOTYPES, {"limit": 500}))["items"]
        self.assertEqual([i["id"] for i in items], sorted(i["id"] for i in items))
        by = {(i["profile"], i["name"]): i for i in items}
        label = by["Labels", "label"]
        self.assertEqual((label["metaclasses"], label["protected"], by["Other labels", "label"]["tags"]), (["Class"], False, []))
        self.assertEqual({t["name"]: (t["kind"], t["type"], t["choices"], t["several"]) for t in label["tags"]}, {
            "about": ("element", "Class", None, False), "checked": ("boolean", "Boolean", None, False),
            "colour": ("choice", "Colour", ["red", "blue"], False), "count": ("integer", "Integer", None, False),
            "note": ("text", "String", None, False), "notes": ("text", "String", None, True),
            "untyped": ("other", None, None, False), "weight": ("number", "Real", None, False)})
        self.assertEqual([t["name"] for t in label["tags"]], sorted(t["name"] for t in label["tags"]))
        self.assertEqual({t["name"] for t in by["SysML", "Requirement"]["tags"]}, {"Id", "Text"}, "neither computed nor internal ones")
        self.assertEqual([i["name"] for i in items if i["protected"] and i["profile"] == "House profile"], ["houseBase", "houseRule"])
        held = {i["id"]: i for i in self.assert_ok(self.post("/api/v1/profiles/query", {"limit": 500}))["items"]}
        for profile in held.values():
            of = self.assert_ok(self.post(STEREOTYPES, {"profile_id": profile["id"], "limit": 500}))["items"]
            self.assertEqual((len(of), {i["profile"] for i in of} <= {profile["name"]}), (profile["stereotype_count"], True), profile["name"])
        self.assertIn("SysML", [p["name"] for p in held.values()])

    def test_t_str_004_03_a_check_opens_no_session(self):
        """CL-STR-004: whether or not it would change something, and also while somebody else has a session open."""
        cameo = self.launch()
        cls, pkg, profile = self.make("Class", "C"), self.make("Package", "P"), self.make("Profile", "House")
        self.assert_ok(self.apply(cls, "Block"))
        for theirs in (False, True):
            if theirs:
                cameo.command("open-session")
            before = cameo.state()
            for what, body, would in (("stereotypes", {"stereotype": "Block"}, False), ("profiles", {"profile_id": profile}, True),
                                      ("stereotypes", {"stereotype": "Block", "values": {"isEncapsulated": True}}, True)):
                with self.subTest(what=what, theirs=theirs):
                    element = cls if what == "stereotypes" else pkg
                    self.assertEqual(self.assert_ok(self.on(element, what, {**body, "check_only": True})),
                                     {"id": element, "check_only": True, "would_change": would})
            after = cameo.state()
            self.assertEqual(after["sessions"], before["sessions"])
            self.assert_untouched(before, after)
        cameo.command("close-session")
        self.refused_quietly((
            (lambda: self.on(cameo.suite_id, "stereotypes", {"stereotype": "Block", "check_only": True}), "PROTECTED_STEREOTYPE",
             {"stereotype": "validationSuite", "id": cameo.suite_id}),
            (lambda: self.on(cls, "profiles", {"profile_id": profile, "check_only": True}), "NOT_APPLICABLE", {"type": "Block", "name": "profile_id"})))
