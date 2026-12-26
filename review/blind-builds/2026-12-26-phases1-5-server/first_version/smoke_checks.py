"""My own smoke test of the checks against a small in-memory reader. Run: PYTHONPATH=server python3 -S server/smoke_checks.py"""
from cameo_mcp_server import catalogue as cat, checks
from cameo_mcp_server.errors import ToolError


class Model:
    def __init__(self):
        self.kids, self.info, self.rels, self.specs, self.calls = {None: []}, {}, [], {}, 0

    def add(self, id, type, parent, name=None, **spec):
        self.info[id] = dict(id=id, type=type, name=id if name is None else name, parent_id=parent, applied_stereotypes=[])
        self.kids[id] = []; self.kids[parent].append(id); self.specs[id] = spec
        return id

    def rel(self, type, a, b):
        self.rels.append(dict(id="r%04d" % len(self.rels), type=type, name="", parent_id="p", source_id=a, target_id=b, part_property_id=None))

    def read(self, route, element_id=None, body=None):
        self.calls += 1
        if route == cat.TREE:
            out, cut = [], []
            def walk(i, d):
                if len(out) >= body["limit"]:
                    cut.append(1); return
                out.append(dict(self.info[i], depth=d, child_count=len(self.kids[i])))
                if d < body["depth"]:
                    for k in self.kids[i]: walk(k, d + 1)
            walk(body["root_id"], 0)
            return {"items": out, "truncated": bool(cut)}
        if route in (cat.QUERY, cat.RELATED):
            if route == cat.QUERY: all_ = [self.info[k] for k in self.kids[body["parent_id"]]]
            else:
                e, d = body["element_id"], body["direction"]
                all_ = [r for r in self.rels if (d != "in" and r["source_id"] == e or d != "out" and r["target_id"] == e) and body.get("type", r["type"]) == r["type"]]
            at = int(body.get("cursor", 0)); end = at + body["limit"]
            return {"items": all_[at:end], "next_cursor": str(end) if end < len(all_) else None}
        if route == cat.SPECIFICATION:
            s = self.specs[element_id]
            tag = {"Requirement": {"Id": s.get("Id"), "Text": s.get("Text")}, "FlowProperty": {"direction": s.get("direction")}}
            t = self.info[element_id]["type"]
            return dict(self.info[element_id], properties={"type_id": s.get("type_id")}, stereotypes=[dict(name=t, profile="SysML", values=tag[t])])
        if route == cat.ELEMENT: return self.info[element_id]
        if route == cat.DIAGRAM: return self.diagram


def rules(result): return [(f["rule"], f["element_id"]) for f in result["findings"]]
def show(label, r): print(label, r["passed"], r["complete"], r["checked_count"], r["finding_count"], rules(r)[:14])


m = Model(); m.add("p", "Package", None)
m.add("a", "Requirement", "p", Id="1", Text="It shall start in 5 s."); m.add("b", "Requirement", "p", Id=" 1 ", Text="Etching, TBC and/or User-Friendly; as\npossible")
m.add("c", "Requirement", "p", Id=" ", Text=None); m.add("c1", "Requirement", "c", Id="2", Text="must 1")
show("req", checks.requirements(m.read, {"root_id": "p"}))
m.rel("Satisfy", "p", "a"); m.rel("DeriveReqt", "c1", "b"); m.rel("Verify", "p", "a")
show("trace", checks.traceability(m.read, {"root_id": "p"}))
show("empty", checks.traceability(m.read, {"root_id": m.add("q", "Package", "p")}))
print([(n["id"], n["distance"]) for n in checks.trace_graph(m.read, {"element_id": "a"})["nodes"]], checks.trace_graph(m.read, {"element_id": "a", "limit": 1})["truncated"], checks.trace_graph(m.read, {"element_id": "a", "limit": 2})["truncated"])

for total in (520, 4999, 5000):  # requirements besides the package; 4999 fills the scope exactly
    for deep in (False, True):
        m = Model(); m.add("p", "Package", None)
        for i in range(total):
            m.add("e%05d" % i, "Requirement", ("e%05d" % (i - 1) if deep and i % 60 else "p"), Id=str(i), Text="shall 1")
        m.calls = 0; r = checks.requirements(m.read, {"root_id": "p"}); show("%d deep=%s calls=%d" % (total, deep, m.calls), r)
        show("   traceability", dict(checks.traceability(m.read, {"root_id": "p"}), findings=[]))

m = Model(); m.add("act", "Activity", None)
for i, t in (("i", "InitialNode"), ("s", "OpaqueAction"), ("t", "OpaqueAction"), ("f", "ActivityFinalNode"), ("lone", "ForkNode"), ("dead", "OpaqueAction"), ("un", "MergeNode")): m.add(i, t, "act")
m.add("out", "OutputPin", "s"); m.add("in", "InputPin", "t"); m.add("nest", "Activity", "act"); m.add("n1", "OpaqueAction", "nest")
for a, b, t in (("i", "s", "ControlFlow"), ("out", "in", "ObjectFlow"), ("t", "f", "ControlFlow"), ("t", "s", "ControlFlow"), ("s", "dead", "ControlFlow"), ("un", "f", "ControlFlow")): m.rel(t, a, b)
show("act", checks.activity(m.read, {"activity_id": "act"})); show("act empty", checks.activity(m.read, {"activity_id": m.add("e", "Activity", "act")}))
try: checks.activity(m.read, {"activity_id": "i"})
except ToolError as e: print(e.error)

m = Model(); m.add("ib", "InterfaceBlock", None); m.add("ib2", "InterfaceBlock", "ib")
m.add("f1", "FlowProperty", "ib", "x", direction="in", type_id="q"); m.add("f2", "FlowProperty", "ib", "x"); m.add("f3", "FlowProperty", "ib", " ", direction="in")
show("if", checks.interfaces(m.read, {"root_id": "ib"}))
m.add("A", "Block", "ib"); m.add("B", "Block", "ib"); m.rel("Generalization", "A", "B")
box = lambda i, e, x: dict(id=i, element_id=e, x=x, y=0, width=10, height=10)
m.diagram = dict(shapes=[box("s2", "A", 0), box("s1", "B", 5), box("s3", None, 15)], paths=[])
show("dgm", checks.diagram(m.read, {"diagram_id": "d", "expected_element_ids": ["A", "Z", "Z"]}))
