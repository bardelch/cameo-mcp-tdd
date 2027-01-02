"""CL-GLB-003 A changing request names the project it is meant for (G-023)."""
import json

from contract_constants import ROUTES_BY_API, names_project

from .base import ConformanceCase, declared_api, needs

NO = "no-such-id"
# A body that is right in form for every changing route. The IDs belong to nothing, so that even a plugin that
# forgets the check changes nothing.
BODIES = {
    "/api/v1/elements": {"type": "Class", "name": "Never", "parent_id": NO},
    "/api/v1/elements/{id}/delete": {},
    "/api/v1/relationships": {"type": "Generalization", "source_id": NO, "target_id": NO},
    "/api/v1/diagrams": {"type": "BDD", "name": "Never", "parent_id": NO},
    "/api/v1/diagrams/{id}/shapes": {"element_id": NO, "x": 10, "y": 10},
    "/api/v1/diagrams/{id}/paths": {"relationship_id": NO},
    "/api/v1/elements/{id}/specification": {"name": "Never"},
    "/api/v1/elements/{id}/stereotypes": {"stereotype": "Block"},
    "/api/v1/elements/{id}/profiles": {"profile_id": NO},
    "/api/v1/transitions/{id}": {"guard": None},
    "/api/v1/states/{id}/behaviors": {"entry": None},
    "/api/v1/project/save": {},
    "/api/v1/diagrams/{id}/image": {},
    "/api/v1/diagrams/{id}/shapes/move": {"shapes": [{"id": NO, "x": 10, "y": 10}]},
    "/api/v1/diagrams/{id}/shapes/reparent": {"shape_id": NO, "parent_shape_id": None, "x": 10, "y": 10},
    "/api/v1/diagrams/{id}/swimlanes": {"partition_ids": [NO]},
    "/api/v1/diagrams/{id}/labels/reset": {"path_ids": [NO]},
    "/api/v1/diagrams/{id}/display/batch": {"items": [{"presentation_id": NO, "values": {"SHOW_NAME": True}}]},
    "/api/v1/texts/replace": {"items": [{"element_id": NO, "field": "name", "expected": "Never", "value": "Ever"}], "allow_write": True},
    "/api/v1/requirements/import": {"items": [{"name": NO, "parent_id": NO}], "allow_write": True},
    "/api/v1/tables": {"name": "Never", "parent_id": NO, "types": ["Block"], "scope_ids": [NO]},
    "/api/v1/matrices": {"name": "Never", "parent_id": NO, "kind": "satisfy", "row_scope_ids": [NO], "column_scope_ids": [NO]},
    "/api/v1/diagrams/{id}/paths/route": {"paths": [{"id": NO, "points": []}]},
    "/api/v1/diagrams/{id}/remove": {"ids": [NO]},
    "/api/v1/diagrams/{id}/layout": {},
    "/api/v1/diagrams/{id}/display": {"values": {"SUPPRESS_ATTRIBUTES": True}},
    "/api/v1/validation/run": {"suite_id": NO},
}


class ExpectedProjectTests(ConformanceCase):
    def routes(self):
        """Every changing route of the declared version, with an ID that belongs to nothing."""
        return [(path, path.replace("{id}", NO)) for method, path in ROUTES_BY_API[declared_api()] if names_project(method, path)]

    @needs()
    def test_t_glb_003_01_every_changing_request_must_name_a_project(self):
        """Before any other field, unknown ones included. Reading routes do not know the field."""
        for _, path in self.routes():
            for sent, reason in (({}, "missing"), ({"aaa": 1}, "missing"), ({"project_id": None}, "wrong_type"),
                                 ({"project_id": 5}, "wrong_type"), ({"project_id": " "}, "blank")):
                with self.subTest(route=path, body=sent):
                    self.assert_error(self.post(path, raw=json.dumps(sent).encode()), "INVALID_REQUEST",
                                      details={"field": "project_id", "reason": reason})
        self.assert_error(self.post("/api/v1/elements/query", {"parent_id": NO, "project_id": NO}), "INVALID_REQUEST",
                          details={"field": "project_id", "reason": "unknown"})

    @needs("uml-project", "sysml-project")
    def test_t_glb_003_02_another_project_is_refused_everywhere(self):
        """After the request itself, and before any other check. The details do not give the right ID away."""
        for template, path in self.routes():
            with self.subTest(route=template):
                self.assert_error(self.post(path, {**BODIES[template], "project_id": "another-project"}), "PROJECT_CHANGED", details={})
        self.assert_error(self.post("/api/v1/elements", {"project_id": "another-project"}), "INVALID_REQUEST",
                          details={"field": "type", "reason": "missing"})
        self.assert_error(self.post("/api/v1/elements", {"project_id": "another-project", "type": "Widget", "name": "Never",
                                                         "parent_id": NO}), "PROJECT_CHANGED")

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_glb_003_03_a_refused_request_changes_nothing(self):
        package = self.fresh_package("wrong-project")
        other = {"project_id": "another-project"}
        self.assert_error(self.post("/api/v1/elements", {"type": "Class", "name": "Never", "parent_id": package, **other}), "PROJECT_CHANGED")
        self.assertEqual(self.query_all(parent_id=package), [])
        for body in ({}, {"allow_write": True}):
            self.assert_error(self.delete(package, {**body, **other}), "PROJECT_CHANGED")
            self.assert_ok(self.get_element(package))
        self.assert_ok(self.delete(package, {"allow_write": True}))

    @needs("no-project")
    def test_t_glb_003_04_with_no_project_open_that_is_the_error(self):
        for template, path in self.routes():
            with self.subTest(route=template):
                self.assert_error(self.post(path, {**BODIES[template], "project_id": "another-project"}), "NO_ACTIVE_PROJECT", details={})
