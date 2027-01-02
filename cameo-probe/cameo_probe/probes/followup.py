"""Follow-up probes, written 2026-12-27 after the first long live session. Each asks one question that session raised
or left open. As in diagrams.py, calls under test go through `attempt` or `read`, so a wrong API name is an observation.

Cameo numbers new requirements from a counter, so Ids are recorded as "kept" or "changed", never as values.
Speed is read from the report's timings_ms; no snippet returns a time.
"""
from ..model import Probe, Step
from .common import CLEANUP
from .checks import VALIDATION
from .diagrams import COMPOSE, NEEDS_SYSML
from .drawing import SCENE

TOOLS = SCENE + COMPOSE + r"""
def P = { int x, int y -> new java.awt.Point(x, y) }
def R = { int x, int y, int w, int h -> new java.awt.Rectangle(x, y, w, h) }
def add = { String type, String n, Object owner -> def e = ef."create${type}Instance"(); if (named.isInstance(e)) { e.setName(n) }; mem.addElement(e, owner); return e }
def package_ = { String n -> def p = null; sm.createSession(project, "probe package"); p = add("Package", n, primaryModel); sm.closeSession(project); return p }
def find = { String n -> primaryModel.getOwnedElement().find { named.isInstance(it) && it.getName() == n } }
def setting = { Object pe, String id -> pe.getPropertyManager().getProperties().find { String.valueOf(it.getID()) == id } }
def set = { Object pe, String id, Object v ->
  def m = pe.getPropertyManager().clone(); m.getProperties().find { String.valueOf(it.getID()) == id }.setValue(v); pem.setPresentationElementProperties(pe, m) }
// The whole line, ends included, from the supplier to the client (seen live 2026-12-27).
def route = { Object p, List via -> pem.changePathBreakPoints(p, [p.getSupplierPoint()] + via + [p.getClientPoint()]) }
def isLine = { Object pe -> !pe.getClass().getMethods().findAll { it.getName() == "getSupplierPoint" }.isEmpty() }
def line = { Object p -> read { points(p.getAllBreakPoints()) } }
def shown = { Object dpe -> read { dpe.getPresentationElements().collect { show(it) }.sort() } }
def diff = { List a, List b -> def x = new ArrayList(a); b.each { x.remove((Object) it) }; def y = new ArrayList(b); a.each { y.remove((Object) it) }; return [gone: x, added: y] }
def cancelled = { Closure work -> sm.createSession(project, "probe cancelled"); try { return attempt(work) } finally { sm.cancelSession(project) } }
def undo = { read { project.getCommandHistory().undo(); "ok" } }
def st = { String n -> helper.getStereotype(project, n, "SysML") }
// The cases of P-VAL-005: a suite each, and the marker its script sets.
def SCRIPTS = ["groovy", "rhino", "nashorn", "javascript", "beanshell", "jython", "noLanguage", "literal", "noTarget", "noStereotype"]
def ran = { String n -> System.getProperty("cameo.probe.val005." + n) != null }
"""

# What a user sees of a drawing: places, lines, line style, contents.
DRAWING_STATE = r"""
def state = { Object s -> [places: s.dpe.getPresentationElements().findAll { !isLine(it) }.collect { [show(it), bounds(it)] }.sort { String.valueOf(it) },
  lines: s.dpe.getPresentationElements().findAll { isLine(it) }.collect { l -> [show(l), line(l), read { String.valueOf(setting(l, "LINK_LINE_STYLE").getValue()) }] }.sort { String.valueOf(it) }] }
def edits = { Object s -> [
  move: { pem.reshapeShapeElement(s.bottom, R(600, 300, 200, 90)) },
  route: { route(s.path, [P(300, 100), P(300, 350)]) },
  style: { set(s.path, "LINK_LINE_STYLE", "OBLIQUE") },
  setting: { set(s.top, "SUPPRESS_CLASS_OPERATIONS", false) },
  addShape: { pem.createShapeElement(s.extra, s.dpe, true, P(800, 50)) },
  layout: { s.dpe.layout(true) },
  removePath: { pem.deletePresentationElement(s.path) },
  removeShape: { pem.deletePresentationElement(s.bottom) }] }
def sceneWithExtra = { String n -> def s = scene(n); inSession { s.extra = makeBlock("Extra", s.pkg) }; return s }
"""


# Release 0.3: a block Car with two Axles, each with a Wheel; ports hub, mount and socket; a package with a block in it.
# `nest` lists what lies in a shape or diagram, at any depth, with the view's class, element, bounds and outer shape.
INSIDE = r"""
def nest; nest = { Object pe -> read { pe.getPresentationElements().collect { c -> [show(c), c.getClass().getSimpleName(), isLine(c) ? "line" : bounds(c), nest(c)] }.sort { String.valueOf(it) } } }
def car = { String n -> def m = [:]
  m.result = inSession { m.pkg = add("Package", n, primaryModel); ["Car", "Axle", "Wheel"].each { m[it] = makeBlock(it, m.pkg) }
    def part = { String name, Object owner, Object type -> def p = add("Property", name, owner); p.setType(type); p.setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.COMPOSITE); return p }
    m.front = part("front", m.Car, m.Axle); m.rear = part("rear", m.Car, m.Axle); m.left = part("left", m.Axle, m.Wheel)
    m.hub = add("Port", "hub", m.Wheel); m.mount = add("Port", "mount", m.Axle); m.socket = add("Port", "socket", m.Car); m.inner = add("Package", "Inner", m.pkg); m.deep = makeBlock("Deep", m.inner) }
  return m }
"""


# Release 0.4: an activity with two partitions, a state machine with composite states of one and of two regions, use cases
# with a subject, and an interaction. `facts` lists what a drop in Cameo might change: owners, partitions, subjects, represents.
BEHAVIOR = INSIDE + r"""
def behavior = { String n -> def m = [nodes: [:], states: [:], cases: [:], lines: [:]]
  m.result = inSession { m.pkg = add("Package", n, primaryModel); m.act = add("Activity", "Drive", m.pkg)
    ["Driver", "Car"].each { m[it] = add("ActivityPartition", it, m.act) }
    [start: "InitialNode", steer: "OpaqueAction", roll: "OpaqueAction", free: "OpaqueAction", call: "CallBehaviorAction", choice: "DecisionNode", merged: "MergeNode", forked: "ForkNode", joined: "JoinNode", flowEnd: "FlowFinalNode", done: "ActivityFinalNode"].each { k, type -> m.nodes[k] = add(type, k, m.act) }
    [start: m.Driver, steer: m.Driver, roll: m.Car].each { k, p -> m.nodes[k].getInPartition().add(p) }
    m.pin = add("OutputPin", "angle", m.nodes.steer); m.flow = ef.createControlFlowInstance(); mem.addElement(m.flow, m.act); m.flow.setSource(m.nodes.start); m.flow.setTarget(m.nodes.steer)
    m.machine = add("StateMachine", "Light", m.pkg); def r = m.machine.getRegion().isEmpty() ? add("Region", "main", m.machine) : m.machine.getRegion().iterator().next()
    m.states.begin = add("Pseudostate", "begin", r); ["Off", "On", "Twin"].each { m.states[it] = add("State", it, r) }
    def one = add("Region", "inner", m.states.On); m.dim = add("State", "Dim", one); m.bright = add("State", "Bright", one)
    m.fast = add("State", "Fast", add("Region", "first", m.states.Twin)); m.slow = add("State", "Slow", add("Region", "second", m.states.Twin))
    m.cases.Shop = makeBlock("Shop", m.pkg); m.cases.Customer = add("Actor", "Customer", m.pkg); ["Buy", "Pay"].each { m.cases[it] = add("UseCase", it, m.pkg) }; m.cases.Buy.getSubject().add(m.cases.Shop)
    m.talk = add("Interaction", "Talk", m.pkg); ["client", "server"].each { m.lines[it] = add("Lifeline", it, m.talk) }; m.till = add("Property", "till", m.cases.Shop); m.lines.client.setRepresents(m.till) }
  return m }
def facts = { Object m -> [owners: (m.nodes + m.states + m.cases + m.lines + [dim: m.dim, bright: m.bright, fast: m.fast, slow: m.slow]).collect { k, e -> [k, read { label(e.getOwner()) }] },
  partitions: m.nodes.collect { k, e -> [k, read { e.getInPartition().collect { label(it) }.sort() }] }, subjects: ["Buy", "Pay"].collect { k -> [k, read { m.cases[k].getSubject().collect { label(it) }.sort() }] },
  represents: m.lines.collect { k, e -> [k, read { e.getRepresents() == null ? "none" : label(e.getRepresents()) }] }] }
"""


# One line per shape: `flat` has every shape with its place, `things` only those of an element, `over` the shapes around one.
FLAT = BEHAVIOR + r"""
def flat = { Object dpe -> def l = []; def w; w = { Object pe, String at -> pe.getPresentationElements().each { c -> l.add(at + show(c) + " " + c.getClass().getSimpleName() + (isLine(c) ? "" : " " + bounds(c))); w(c, at + ".") } }; read { w(dpe, "") }; return l.sort() }
def things = { Object dpe -> flat(dpe).findAll { it.contains(":") && !it.contains("Compartment") && !it.contains("Diagram:") && !it.contains(" HeaderView") && !it.contains("LabelsInside") && !(it =~ /(Action|State|Class|Package|Block)HeaderView/) } }
def over = { Object pe -> read { def l = []; def p = pe.getParent(); while (p != null && l.size() < 6) { l.add(show(p) + " " + p.getClass().getSimpleName()); p = p.getParent() }; l } }
"""


def _layout(blocks):
    return r"""
def dpe = open(find("__probe_dgm025_big__").getOwnedElement().find { it.eClass().getName() == "Diagram" && it.getName() == "D%d" })
out.shown = dpe.getPresentationElements().size(); out.layout = inSession { out.returned = dpe.layout(true) }; out.undo = undo()""" % blocks


# Reviewed against live evidence (review/live-evidence/README.md); P-ELM-018, P-REL-007, P-DGM-014 and P-DGM-022 in part.
REVIEWED = ("P-DGM-049", "P-DGM-050", "P-DGM-009", "P-DGM-010", "P-DGM-011", "P-DGM-015", "P-ELM-018", "P-ELM-019", "P-STR-003",
            "P-REL-005", "P-REL-006", "P-REL-007", "P-STM-002", "P-STR-004", "P-STR-005",
            "P-ELM-015", "P-ELM-016", "P-ELM-017",
            "P-DGM-012", "P-DGM-013", "P-DGM-014", "P-DGM-016",
            "P-DGM-017", "P-DGM-019", "P-DGM-020", "P-DGM-021", "P-DGM-022", "P-DSP-002",
            "P-VAL-003", "P-VAL-004", "P-THR-003",
            "P-DGM-018", "P-DGM-023", "P-ELM-022", "P-GUI-002", "P-REL-008", "P-REL-009", "P-VAL-005",
            "P-REL-010", "P-REL-011", "P-DGM-024", "P-SPC-002", "P-DGM-025", "P-VAL-006", "P-REL-012", "P-SPC-003", "P-STR-006",
            "P-DGM-026", "P-DGM-027", "P-DGM-028", "P-DGM-029", "P-DGM-030", "P-DGM-031", "P-DGM-032", "P-DGM-033",
            "P-REL-013", "P-REL-014", "P-REL-015",
            "P-DGM-034", "P-DGM-035", "P-DGM-036", "P-DGM-037", "P-DGM-038", "P-DGM-039", "P-DGM-040", "P-DGM-041", "P-DGM-042", "P-DGM-043", "P-DGM-044", "P-DGM-045", "P-DGM-046", "P-DGM-047", "P-DGM-048",
            # 2026-12-31 and 2027-01-01, some in part: the contract's section 8 says which.
            "P-SPC-004", "P-REQ-001", "P-TAB-001", "P-TAB-002", "P-TAB-003", "P-MTX-001", "P-MTX-002", "P-RPT-001", "P-MAP-001", "P-GUI-003", "P-GUI-004", "P-SPC-005",
            "P-TAB-004", "P-TAB-006", "P-TAB-007", "P-MTX-003", "P-MAP-002")


def _probe(probe_id, clauses, hypothesis, body, *, sysml=True, setup=(), observe=()):
    """A probe whose steps all share TOOLS and turn an escaped exception into a probe failure."""
    def step(name, code):
        return Step(name, TOOLS + DRAWING_STATE + VALIDATION + "\ntry {\n" + code + "\n} catch (Throwable t) { return fail(t) }\nreturn __json(out)\n")
    return Probe(id=probe_id, family="followup", status="reviewed" if probe_id in REVIEWED else "draft", hypothesis=hypothesis, clauses=clauses,
                 precondition=NEEDS_SYSML if sysml else None,
                 setup=tuple(step(n, c) for n, c in setup), action=step("try", body),
                 observe=tuple(step(n, c) for n, c in observe), teardown=(CLEANUP,))


def _suite(name):
    return 'def suite = finder("' + name + '")\n' + r"""
if (suite == null) { out.suite = "not in this project"; return __json(out) }
def pkg = find("__probe_val004__"); def before = tree(pkg)
def d = new com.nomagic.magicdraw.validation.ValidationRunData(suite, false, [pkg], null, true); d.setEnableSettingsDialog(false); d.setAddElementsRecursively(true)
def res = com.nomagic.magicdraw.validation.ValidationHelper.validate(d, "probe P-VAL-004", null); out.count = res.size()
out.first = res.collect { r -> [severity: read { r.getAnnotation().getSeverity().getName() }, rule: read { r.getRule().getName() }, message: read { r.getErrorMessage() ?: r.getAnnotation().getText() }, element: read { label(r.getElement()) }] }.sort { String.valueOf(it) }.take(12)
if (!res.isEmpty()) { out.resultMethods = read { res.iterator().next().getClass().getMethods().collect { it.getName() }.findAll { n -> n.startsWith("get") }.unique().sort() } }
out.modelUnchanged = tree(pkg) == before; out.sessionOpenAfter = sm.isSessionCreated(project)"""


PROBES = (
    # ---- restoring a drawing after a failed write (contract G-006) ----
    _probe("P-DGM-009", ("CL-DGM-006", "CL-DGM-007", "CL-DGM-008", "CL-DGM-009", "CL-DSP-002"),
           "cancelSession does not restore a drawing. Records for each kind of drawing edit whether a cancel restores it.", r"""
def names = ["move", "route", "style", "setting", "addShape", "layout", "removePath", "removeShape"]
names.each { n ->
  def s = sceneWithExtra("__probe_dgm009_" + n + "__")
  def before = state(s); def flag = read { setting(s.top, "SUPPRESS_CLASS_OPERATIONS").getValue() }
  def r = cancelled(edits(s)[n])
  out[n] = [edit: r, restored: state(s) == before, settingRestored: read { setting(s.top, "SUPPRESS_CLASS_OPERATIONS").getValue() } == flag, left: diff(before.places + before.lines, state(s).places + state(s).lines)]
}"""),
    _probe("P-DGM-010", ("CL-DGM-006", "CL-DGM-007", "CL-DGM-008", "CL-DGM-009", "CL-DSP-002"),
           "Closing the session and then undoing it does restore a drawing, for each kind of drawing edit. If so, a plugin can "
           "commit and undo instead of cancelling.", r"""
["move", "route", "style", "setting", "addShape", "layout", "removePath", "removeShape"].each { n ->
  def s = sceneWithExtra("__probe_dgm010_" + n + "__")
  def before = state(s); def flag = read { setting(s.top, "SUPPRESS_CLASS_OPERATIONS").getValue() }
  def r = inSession(edits(s)[n]); def changed = state(s) != before
  out[n] = [edit: r, changed: changed, undo: r == "ok" ? undo() : "not run", restored: state(s) == before,
            settingRestored: read { setting(s.top, "SUPPRESS_CLASS_OPERATIONS").getValue() } == flag]
}"""),
    _probe("P-DGM-011", ("CL-DGM-006", "CL-DGM-007"),
           "A plugin can put a drawing back itself: by reversing the edit before the cancel, or in a session of its own afterwards.", r"""
def s = scene("__probe_dgm011__"); def before = state(s); def b = s.bottom.getBounds(); def old = R(b.x as int, b.y as int, b.width as int, b.height as int)
out.reversedThenCancelled = [cancelled { pem.reshapeShapeElement(s.bottom, R(600, 300, 200, 90)); pem.reshapeShapeElement(s.bottom, old) }, state(s) == before]
out.cancelledThenRepaired = [cancelled { pem.reshapeShapeElement(s.bottom, R(600, 300, 200, 90)) }, inSession { pem.reshapeShapeElement(s.bottom, old) }, state(s) == before, bounds(s.bottom)]
out.lineAfterRepair = [before.lines, state(s).lines]
out.modelAndDrawing = [cancelled { s.car.setName("Changed"); pem.reshapeShapeElement(s.bottom, R(600, 300, 200, 90)) }, s.car.getName(), bounds(s.bottom)]"""),
    # ---- lines ----
    _probe("P-DGM-012", ("CL-DGM-007",),
           "changePathBreakPoints keeps the bends when it is given the whole line, from the supplier to the client, in every line "
           "style; the same line in the other order, or without its ends, loses them.", r"""
def s = scene("__probe_dgm012__"); def via = [P(300, 100), P(300, 350)]
["RECTILINEAR", "OBLIQUE", "BEZIER"].each { style ->
  def r = [:]
  r.style = inSession { set(s.path, "LINK_LINE_STYLE", style) }
  r.whole = [inSession { route(s.path, via) }, line(s.path)]
  r.reversed = [inSession { pem.changePathBreakPoints(s.path, [s.path.getClientPoint()] + via.reverse() + [s.path.getSupplierPoint()]) }, line(s.path)]
  r.bendsOnly = [inSession { pem.changePathBreakPoints(s.path, via) }, line(s.path)]
  r.diagonal = [inSession { route(s.path, [P(333, 222)]) }, line(s.path)]
  r.straight = [inSession { route(s.path, []) }, line(s.path)]
  r.manyBends = [inSession { route(s.path, (1..20).collect { P(200 + 20 * it, it % 2 == 0 ? 150 : 250) }) }, read { s.path.getAllBreakPoints().size() }]
  out[style] = r
}
out.keptWhenAShapeMoves = [inSession { route(s.path, via) }, inSession { pem.reshapeShapeElement(s.bottom, R(100, 500, 120, 60)) }, line(s.path)]"""),
    _probe("P-DGM-013", ("CL-DGM-002", "CL-DGM-003"),
           "Records when Cameo draws relationships by itself (in the session or at its close), whether the third argument of "
           "createShapeElement prevents it, whether a removed line comes back, and whether a relationship added later is drawn.", r"""
def build = { String n, boolean flag ->
  def r = [:]; sm.createSession(project, "probe auto"); def pkg = add("Package", n, primaryModel)
  def a = makeBlock("A", pkg); def b = makeBlock("B", pkg); def c = makeBlock("C", pkg); def g = generalize(b, a)
  def d = mem.createDiagram(BDD, pkg); d.setName("D"); def dpe = open(d)
  pem.createShapeElement(a, dpe, flag, P(100, 50)); pem.createShapeElement(b, dpe, flag, P(100, 300))
  r.inSession = shown(dpe); sm.closeSession(project); r.afterClose = shown(dpe)
  return [r: r, pkg: pkg, a: a, b: b, c: c, g: g, dpe: dpe]
}
def one = build("__probe_dgm013_true__", true); out.flagTrue = one.r
out.flagFalse = build("__probe_dgm013_false__", false).r
def auto = one.dpe.getPresentationElements().find { it.getElement() == one.g }
out.removeLine = auto == null ? "nothing drawn" : [inSession { pem.deletePresentationElement(auto) }, shown(one.dpe)]
out.thirdShape = [inSession { pem.createShapeElement(one.c, one.dpe, true, P(500, 50)) }, shown(one.dpe)]
out.laterRelationship = [inSession { generalize(one.c, one.a) }, shown(one.dpe)]
out.explicitAndAuto = { def s = scene("__probe_dgm013_both__"); shown(s.dpe) }.call()""",
           observe=(("later", r"""out.later = shown(open(find("__probe_dgm013_true__").getOwnedElement().find { it.eClass().getName() == "Diagram" }))"""),)),
    _probe("P-DGM-014", ("CL-DGM-003",),
           "Records which end Cameo calls client and supplier on the line of a Composition, and in which order createPathElement accepts them.", r"""
def pkg = null; def c = null; def dpe = null; def w = null; def p = null
sm.createSession(project, "probe"); pkg = add("Package", "__probe_dgm014__", primaryModel)
def whole = makeBlock("Whole", pkg); def part = makeBlock("Part", pkg); c = compose(whole, part, pkg)
dpe = open(mem.createDiagram(BDD, pkg)); w = pem.createShapeElement(whole, dpe, true, P(100, 50)); p = pem.createShapeElement(part, dpe, true, P(100, 300))
sm.closeSession(project)
def lines = { dpe.getPresentationElements().findAll { it.getElement() == c.association } }
def ends = { lines().collect { l -> [client: read { label(l.getClient().getElement()) }, supplier: read { label(l.getSupplier().getElement()) }] } }
out.automatic = ends()
out.memberEnds = read { c.association.getMemberEnd().collect { label(it) } }
out.cleared = inSession { lines().each { pem.deletePresentationElement(it) } }
out.wholeToPart = [inSession { pem.createPathElement(c.association, w, p) }, ends()]
out.cleared2 = inSession { lines().each { pem.deletePresentationElement(it) } }
out.partToWhole = [inSession { pem.createPathElement(c.association, p, w) }, ends()]"""),
    # ---- places and sizes ----
    _probe("P-DGM-015", ("CL-DGM-002", "CL-DGM-006"),
           "Records when Cameo shifts shapes by 5: only when the first session closes, for every new shape, or because of the "
           "diagram's frame; and whether moving a shape again in a second session puts it exactly.", r"""
def go = { String n, boolean frame ->
  def r = [:]; sm.createSession(project, "probe"); def pkg = add("Package", n, primaryModel); def a = makeBlock("A", pkg); def b = makeBlock("B", pkg); def c = makeBlock("C", pkg)
  def dpe = open(mem.createDiagram(BDD, pkg))
  if (!frame) { r.frameOff = attempt { set(dpe, "SHOW_DIAGRAM_FRAME", false) } }
  def sa = pem.createShapeElement(a, dpe, true, P(100, 50)); r.firstInSession = bounds(sa); sm.closeSession(project); r.first = bounds(sa)
  def sb = null; r.addSecond = inSession { sb = pem.createShapeElement(b, dpe, true, P(300, 200)) }; r.second = bounds(sb); r.firstAfterSecond = bounds(sa)
  def sc = null; r.addAtOrigin = inSession { sc = pem.createShapeElement(c, dpe, true, P(0, 0)) }; r.origin = bounds(sc); r.othersAfterOrigin = [bounds(sa), bounds(sb)]
  r.moveExact = [inSession { pem.reshapeShapeElement(sa, R(100, 50, 120, 60)) }, bounds(sa), bounds(sb), bounds(sc)]
  r.moveToOrigin = [inSession { pem.reshapeShapeElement(sa, R(0, 0, 120, 60)) }, bounds(sa)]
  return r
}
out.withFrame = go("__probe_dgm015_frame__", true); out.withoutFrame = go("__probe_dgm015_plain__", false)"""),
    _probe("P-DGM-016", ("CL-DGM-009",),
           "Automatic layout keeps the same shapes and lines. Records exactly what it adds or removes, how sizes change, and "
           "whether a second layout changes anything.", r"""
def s = sceneWithExtra("__probe_dgm016__"); inSession { pem.createShapeElement(s.extra, s.dpe, true, P(110, 60)) }
def before = shown(s.dpe); def places = state(s).places
out.first = inSession { out.returned = s.dpe.layout(true) }; out.contents = diff(before, shown(s.dpe)); out.places = [places, state(s).places]
def once = state(s); out.second = inSession { s.dpe.layout(true) }; out.secondChangesNothing = state(s) == once"""),
    _probe("P-DGM-023", ("CL-DGM-002", "CL-DGM-003", "CL-DGM-007"),
           "Working as the plugin does, one session per request: the first shape on a new diagram lands exactly; createShapeElement "
           "with false draws no line of any relationship kind; and an oblique line keeps every bend, unless bends are close together. "
           "Records which end a Satisfy line and a Composition start at, also when the part is the Composition's first member end.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_dgm023__", primaryModel); def a = makeBlock("A", pkg); def b = makeBlock("B", pkg); def r = makeClass("R", pkg); helper.addStereotype(r, st("Requirement"))
compose(a, b, pkg); generalize(b, a); def t = ef.createAbstractionInstance(); t.setName("t"); t.getClient().add(a); t.getSupplier().add(r); mem.addElement(t, pkg); helper.addStereotype(t, st("Satisfy")); sm.closeSession(project)
def d = null; inSession { d = mem.createDiagram(BDD, pkg); d.setName("D") }; def dpe = open(d); def v = [:]
[[a, 100, 50], [b, 400, 300], [r, 700, 50]].each { e, x, y -> out["place " + e.getName()] = [inSession { v[e] = pem.createShapeElement(e, dpe, false, P(x, y)) }, bounds(v[e])] }
out.firstAgain = bounds(v[a]); out.shown = shown(dpe)
def p = null; out.path = [inSession { p = pem.createPathElement(b.getGeneralization().iterator().next(), v[b], v[a]) }, shown(dpe)]
out.oblique = inSession { set(p, "LINK_LINE_STYLE", "OBLIQUE") }
[wideZigzag: (1..20).collect { P(200 + 60 * it, it % 2 == 0 ? 500 : 800) }, narrowZigzag: (1..20).collect { P(200 + 20 * it, it % 2 == 0 ? 150 : 250) }, stairs: (1..20).collect { P(200 + 50 * (int) (it / 2), 400 + 50 * (int) ((it + 1) / 2)) },
 straightRow: (1..5).collect { P(200 + 50 * it, 600) }, closeTogether: [P(300, 600), P(303, 603), P(306, 600)], samePoint: [P(300, 600), P(300, 600)], hundred: (1..100).collect { P(200 + 40 * it, it % 2 == 0 ? 1000 : 1400) }].each { n, via ->
  def x = inSession { route(p, via) }; def now = line(p); def want = via.collect { [it.x as int, it.y as int] }
  def kept = now instanceof List ? now.subList(1, now.size() - 1) : []; out[n] = [x, want.size() + " asked", kept.size() + " kept", kept == want ? "exact" : [missing: diff(want, kept).gone.take(12), added: diff(want, kept).added.take(6)]] }
// Which end a line starts at. compose() makes the whole's end the first member end; here the part's end is the first.
def usual = null; def swapped = null
out.build = inSession { usual = compose(a, b, pkg).association; swapped = ef.createAssociationInstance(); def ends = new ArrayList(swapped.getMemberEnd()); while (ends.size() < 2) { def q = ef.createPropertyInstance(); swapped.getOwnedEnd().add(q); ends << q }
  ends[0].setType(b); ends[0].setName("part"); ends[0].setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.COMPOSITE); ends[1].setType(a); ends[1].setName("whole"); swapped.setName("swapped"); mem.addElement(swapped, pkg); mem.addElement(ends[0], a) }
def mh = com.nomagic.uml2.ext.jmi.helpers.ModelHelper
[usual: [usual, b, a], swapped: [swapped, b, a], satisfy: [t, a, r]].each { n, c -> def (rel, first, second) = c
  def tryLine = { x, y -> def q = null; def res = inSession { q = pem.createPathElement(rel, v[x], v[y]) }; if (res != "ok" || q == null) { return res }
    def e = [client: read { label(q.getClient().getElement()) }, supplier: read { label(q.getSupplier().getElement()) }]; inSession { pem.deletePresentationElement(q) }; return e }
  out["line " + n] = [memberEnds: n == "satisfy" ? null : read { rel.getMemberEnd().collect { label(it) } }, helper: [client: read { label(mh.getClientElement(rel)) }, supplier: read { label(mh.getSupplierElement(rel)) }],
    (first.getName() + " first"): tryLine(first, second), (second.getName() + " first"): tryLine(second, first)] }"""),
    _probe("P-DGM-020", ("CL-DGM-002", "CL-DGM-006", "CL-DSP-002"),
           "Records the smallest size of a block with properties and operations, before and after its compartments are shown, and what "
           "the setting AUTOSIZE does to a requested size.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_dgm020__", primaryModel); def b = makeBlock("Block with members", pkg)
(1..5).each { add("Property", "property" + it, b); add("Operation", "operation" + it, b) }
def dpe = open(mem.createDiagram(BDD, pkg)); def s = pem.createShapeElement(b, dpe, true, P(100, 100)); sm.closeSession(project)
out.fresh = bounds(s)
out.tiny = [inSession { pem.reshapeShapeElement(s, R(100, 100, 5, 5)) }, bounds(s)]
["SUPPRESS_CLASS_OPERATIONS", "SUPPRESS_CLASS_ATTRIBUTES"].each { n -> out["show " + n] = [read { setting(s, n) == null ? "no such setting" : "found" }, inSession { set(s, n, false) }, bounds(s)] }
out.tinyWithMembers = [inSession { pem.reshapeShapeElement(s, R(100, 100, 5, 5)) }, bounds(s)]
out.large = [inSession { pem.reshapeShapeElement(s, R(100, 100, 500, 400)) }, bounds(s)]
out.autosize = [read { setting(s, "AUTOSIZE").getValue() }, inSession { set(s, "AUTOSIZE", true) }, bounds(s)]
out.largeWithAutosize = [inSession { pem.reshapeShapeElement(s, R(100, 100, 500, 400)) }, bounds(s)]"""),
    # ---- other kinds of diagram ----
    _probe("P-DGM-017", ("CL-DGM-001",),
           "Records for each kind of diagram the exact type name Cameo accepts, and what else it creates (an owner, a frame "
           "element) when the parent is a Package.", r"""
def pkg = package_("__probe_dgm017__")
["SysML Package Diagram", "Package Diagram", "SysML Block Definition Diagram", "SysML Internal Block Diagram", "Requirement Diagram", "SysML Requirement Diagram", "SysML Parametric Diagram",
 "SysML Use Case Diagram", "Use Case Diagram", "SysML Activity Diagram", "Activity Diagram", "SysML State Machine Diagram", "State Machine Diagram", "SysML Sequence Diagram", "Sequence Diagram",
 "Class Diagram", "Content Diagram", "Relation Map Diagram", "Generic Table", "Requirement Table", "Satisfy Requirement Matrix"].each { type ->
  def made = null; def r = cancelled { made = mem.createDiagram(type, pkg); out[type] = [name: made.getName(), type: read { project.getDiagram(made).getDiagramType().getType() }, tree: tree(pkg).findAll { !it.startsWith("StringTaggedValue") }] }
  if (r != "ok") { out[type] = r }
}
out.left = tree(pkg)"""),
    _probe("P-DGM-018", ("CL-DGM-001",),
           "Records which owners each SysML diagram accepts, and where the diagram ends up. Since r2 the owner is compared by identity and "
           "named, because r1 (with ==) and P-DGM-017 disagree, and a diagram of each type is also made under a Package for real.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_dgm018__", primaryModel)
def owners = [Package: pkg, Block: makeBlock("B", pkg), Class: makeClass("C", pkg), Activity: add("Activity", "A", pkg), StateMachine: add("StateMachine", "M", pkg), Interaction: add("Interaction", "I", pkg), UseCase: add("UseCase", "U", pkg)]
sm.closeSession(project)
["SysML Package Diagram", "SysML Internal Block Diagram", "Requirement Diagram", "SysML Parametric Diagram", "SysML Use Case Diagram", "SysML Activity Diagram", "SysML State Machine Diagram", "SysML Sequence Diagram"].each { type ->
  out[type] = owners.collectEntries { k, o -> def d = null; def where = null; def r = cancelled { d = mem.createDiagram(type, o); where = d.getOwner().is(o) ? "there" : label(d.getOwner()) + (d.getOwner() == o ? ", == the parent" : "") }; [(k): r == "ok" ? where : r] }
  def made = null; def r = inSession { made = mem.createDiagram(type, pkg) }
  out[type]["Package, closed"] = r == "ok" ? read { def chain = []; def x = made.getOwner(); while (x != null && !x.is(pkg) && chain.size() < 5) { chain << x.eClass().getName(); x = x.getOwner() }; [ownersBelowThePackage: chain, reachesThePackage: x.is(pkg)] } : r
}"""),
    _probe("P-DGM-019", ("CL-DGM-002",),
           "Records which element types a BDD, a package, a use case and a requirement diagram show as a shape, and the class of the shape.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_dgm019__", primaryModel)
def things = ["Package", "Class", "Interface", "DataType", "Enumeration", "Signal", "Actor", "UseCase", "Activity", "StateMachine", "Component", "Constraint", "Comment"].collectEntries { [(it): add(it, "a " + it, pkg)] }
["Block", "InterfaceBlock", "ConstraintBlock", "Requirement"].each { def c = makeClass("a " + it, pkg); helper.addStereotype(c, st(it)); things[it] = c }
def vt = add("DataType", "a ValueType", pkg); helper.addStereotype(vt, st("ValueType")); things.ValueType = vt
things.Property = add("Property", "a property", things.Block); things.Operation = add("Operation", "an operation", things.Block)
sm.closeSession(project)
[BDD, "SysML Package Diagram", "SysML Use Case Diagram", "Requirement Diagram"].each { type ->
  def dpe = null; def r = [:]; r.diagram = inSession { dpe = open(mem.createDiagram(type, pkg)) }; int i = 0
  if (dpe != null) { things.each { k, e -> def s = null; int x = 50 + 200 * (i % 6); int y = 80 + 150 * (int) (i / 6); i++
    def a = inSession { s = pem.createShapeElement(e, dpe, true, P(x, y)) }; r[k] = a == "ok" ? (s == null ? "null" : s.getClass().getSimpleName()) : a } }
  out[type] = r
}"""),
    _probe("P-DGM-022", ("CL-DGM-001", "CL-DGM-002"),
           "Lifelines and a message can be made and drawn on a sequence diagram through the Open API.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_dgm022__", primaryModel); def it1 = add("Interaction", "I", pkg)
def l1 = add("Lifeline", "client", it1); def l2 = add("Lifeline", "server", it1); sm.closeSession(project)
def dpe = null; def v1 = null; def v2 = null; def m = null
out.diagram = inSession { dpe = open(mem.createDiagram("SysML Sequence Diagram", it1)) }
out.lifelines = dpe == null ? "no diagram" : inSession { v1 = pem.createShapeElement(l1, dpe, true, P(100, 60)); v2 = pem.createShapeElement(l2, dpe, true, P(400, 60)) }
out.message = inSession { m = ef.createMessageInstance(); m.setName("call")
  def s = ef.createMessageOccurrenceSpecificationInstance(); def r = ef.createMessageOccurrenceSpecificationInstance(); s.setName("send"); r.setName("receive")
  mem.addElement(s, it1); mem.addElement(r, it1); s.getCovered().add(l1); r.getCovered().add(l2); mem.addElement(m, it1); m.setSendEvent(s); m.setReceiveEvent(r) }
out.path = m == null || v1 == null || v2 == null ? "no message or lifeline" : inSession { pem.createPathElement(m, v1, v2) }
out.shown = dpe == null ? null : shown(dpe); out.tree = tree(it1)
out.managerMethods = read { pem.getClass().getMethods().collect { it.getName() }.findAll { it.toLowerCase().contains("message") || it.toLowerCase().contains("lifeline") }.unique().sort() }"""),
    # ---- pictures ----
    _probe("P-DGM-021", ("CL-DGM-005",),
           "The picture of a diagram with 60 blocks is made well within 25 s at 100 and 400 percent (see timings_ms), and its size "
           "can be worked out from the diagram's bounds before rendering.", r"""
def dpe = open(find("__probe_dgm021__").getOwnedElement().find { it.eClass().getName() == "Diagram" }); def b = bounds(dpe); out.bounds = b
def i = com.nomagic.magicdraw.export.image.ImageExporter.export(dpe, false, 100); out.size = [i.getWidth(), i.getHeight()]
def o = new java.io.ByteArrayOutputStream(); javax.imageio.ImageIO.write(i, "png", o); out.pngUnder3500000 = o.size() < 3500000""",
           setup=(("sixty-blocks", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_dgm021__", primaryModel); def dpe = open(mem.createDiagram(BDD, pkg))
(0..<60).each { int n -> pem.createShapeElement(makeBlock("Block " + n, pkg), dpe, true, P(50 + 220 * (n % 10), 80 + 130 * (int) (n / 10))) }
sm.closeSession(project); out.shapes = dpe.getPresentationElements().size()"""),),
           observe=(("at-400", r"""
def dpe = open(find("__probe_dgm021__").getOwnedElement().find { it.eClass().getName() == "Diagram" })
def i = com.nomagic.magicdraw.export.image.ImageExporter.export(dpe, false, 400); out.size = [i.getWidth(), i.getHeight()]
def o = new java.io.ByteArrayOutputStream(); javax.imageio.ImageIO.write(i, "png", o); out.pngUnder3500000 = o.size() < 3500000"""),)),
    # ---- display settings ----
    _probe("P-DSP-002", ("CL-DSP-001", "CL-DSP-002"),
           "Records what each kind of display setting accepts (a number, a choice, an unknown choice, a wrong type), and whether a "
           "diagram's setting changes the shapes on it.", r"""
def s = scene("__probe_dsp002__"); def value = { pe, id -> read { String.valueOf(setting(pe, id).getValue()) } }
[["LINE_WIDTH", 3], ["LINE_WIDTH", "3"], ["LINE_WIDTH", -1], ["STEREOTYPES_DISPLAY_MODE", "STEREOTYPE_DISPLAY_MODE_DO_NOT_DISPLAY_STEREOTYPES"], ["STEREOTYPES_DISPLAY_MODE", "NO_SUCH_CHOICE"],
 ["SUPPRESS_CLASS_OPERATIONS", false], ["SUPPRESS_CLASS_OPERATIONS", "yes"], ["FILL_COLOR", "red"], ["FILL_COLOR", null]].each { id, v -> out[id + " = " + v] = [before: value(s.top, id), set: inSession { set(s.top, id, v) }, after: value(s.top, id)] }
out.diagramToShape = [before: value(s.bottom, "LINE_WIDTH"), set: inSession { set(s.dpe, "LINE_WIDTH", 4) }, diagram: value(s.dpe, "LINE_WIDTH"), shape: value(s.bottom, "LINE_WIDTH")]
out.otherShapeUnchanged = value(s.bottom, "STEREOTYPES_DISPLAY_MODE")"""),
    # ---- requirement Ids, tags and stereotypes ----
    _probe("P-STR-003", ("CL-STR-001", "CL-ELM-001"),
           "Cameo replaces a requirement's Id when the session that applied Requirement closes; an Id set in a later session stays, "
           "also after a rename, a move, a second stereotype and an undo of something else. Text is never replaced.", r"""
def pkg = package_("__probe_str003__"); def req = st("Requirement")
def tag = { e, n -> read { helper.getStereotypePropertyValue(e, req, n).collect { String.valueOf(it) } } }
def verdict = { e, String want -> def v = tag(e, "Id"); v == [want] ? "kept" : (v == [] ? "empty" : "changed") }
def fresh = { String n, String id -> def c = makeClass(n, pkg); helper.addStereotype(c, req); if (id != null) { helper.setStereotypePropertyValue(c, req, "Id", id) }; helper.setStereotypePropertyValue(c, req, "Text", "text of " + n); return c }
def a = null; def b = null; def c = null
out.sameSession = [inSession { a = fresh("a", "X-1") }, verdict(a, "X-1"), tag(a, "Text")]
out.noIdGiven = [inSession { b = fresh("b", null) }, verdict(b, "")]
out.laterSession = [inSession { helper.setStereotypePropertyValue(a, req, "Id", "X-1") }, verdict(a, "X-1")]
out.duplicateId = [inSession { helper.setStereotypePropertyValue(b, req, "Id", "X-1") }, verdict(b, "X-1"), verdict(a, "X-1")]
out.rename = [inSession { a.setName("renamed") }, verdict(a, "X-1")]
out.move = [inSession { mem.addElement(a, add("Package", "inner", pkg)) }, verdict(a, "X-1")]
out.moreText = [inSession { helper.setStereotypePropertyValue(a, req, "Text", "new") }, verdict(a, "X-1")]
out.unrelatedUndo = [inSession { makeClass("other", pkg) }, undo(), verdict(a, "X-1")]
out.cleared = [inSession { helper.clearStereotypeProperty(a, req, "Id") }, verdict(a, "")]
out.emptyText = [inSession { helper.setStereotypePropertyValue(a, req, "Id", "") }, verdict(a, "")]
out.existingClass = [inSession { c = makeClass("c", pkg) }, inSession { helper.addStereotype(c, req) }, verdict(c, ""), inSession { helper.setStereotypePropertyValue(c, req, "Id", "X-3") }, verdict(c, "X-3")]""",
           observe=(("later", r"""
def r = find("__probe_str003__").getOwnedElement().find { named.isInstance(it) && it.getName() == "c" }
out.stillKept = read { helper.getStereotypePropertyValue(r, st("Requirement"), "Id").collect { String.valueOf(it) } } == ["X-3"]"""),)),
    _probe("P-STR-004", ("CL-STR-001", "CL-SPC-001"),
           "Records how to tell a stereotype's real tags from Cameo's internal ones (base_Class) and its computed ones (SatisfiedBy), "
           "and how boolean, number, element and many-valued tags are written and read back.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_str004__", primaryModel); def profile = add("Profile", "P", pkg); def s = add("Stereotype", "S", profile)
helper.setBaseClasses(s, [helper.getMetaClassByName(project, "Class")])
def type = { String n -> read { com.nomagic.magicdraw.uml.Finder.byQualifiedName().find(project, "UML Standard Profile::UML2 Metamodel::PrimitiveTypes::" + n) } }
["String", "Integer", "Boolean", "Real"].each { n -> def t = type(n); out["type " + n] = t instanceof String ? t : label(t); if (t != null && !(t instanceof String)) { def p = add("Property", "tag" + n, s); p.setType(t) } }
def many = add("Property", "tagMany", s); out.manySetup = attempt { many.setType(type("String")); com.nomagic.uml2.ext.jmi.helpers.ModelHelper.setMultiplicity("0..*", many) }
def element = add("Property", "tagElement", s); element.setType(helper.getMetaClassByName(project, "Class"))
def c = makeClass("C", pkg); def other = makeClass("Other", pkg); helper.addStereotype(c, s); sm.closeSession(project)
def back = { n -> read { helper.getStereotypePropertyValue(c, s, n).collect { it.getClass().getSimpleName() + ":" + (named.isInstance(it) ? it.getName() : it) } } }
[tagString: "text", tagInteger: 7, tagBoolean: true, tagReal: 1.5d, tagMany: ["a", "b"], tagElement: other].each { n, v -> out[n] = [inSession { helper.setStereotypePropertyValue(c, s, n, v) }, back(n)] }
out.wrong = [inSession { helper.setStereotypePropertyValue(c, s, "tagInteger", "seven") }, back("tagInteger")]
out.tagsOf = ["Requirement", "Block", "FlowProperty"].collectEntries { n -> [(n): read { helper.getPropertiesWithDerived(st(n)).collect { p -> [p.getName(), "derived " + p.isDerived(), "extension end " + (p.getAssociation() != null && p.getAssociation().eClass().getName() == "Extension")] }.sort { it[0] } }] }
out.children = c.getOwnedElement().collect { label(it) }"""),
    _probe("P-STR-005", ("CL-STR-001",),
           "canApplyStereotype tells for each SysML type which metaclasses fit. Records it, and what removing a stereotype with set "
           "tags leaves behind.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_str005__", primaryModel)
def e = ["Class", "DataType", "Package", "Interface", "Activity", "Signal", "Enumeration"].collectEntries { [(it): add(it, "a " + it, pkg)] }; e.Property = add("Property", "p", e.Class); e.Port = add("Port", "q", e.Class); sm.closeSession(project)
out.fits = ["Block", "Requirement", "InterfaceBlock", "ConstraintBlock", "ValueType", "FlowProperty", "TestCase"].collectEntries { n -> [(n): e.findAll { k, v -> read { helper.canApplyStereotype(v, st(n)) } == true }.keySet() as List] }
def r = e.Class; out.apply = inSession { helper.addStereotype(r, st("Requirement")); helper.setStereotypePropertyValue(r, st("Requirement"), "Text", "t") }
out.remove = [inSession { helper.removeStereotype(r, st("Requirement")) }, read { helper.getStereotypes(r).collect { it.getName() } }, r.getHumanType(), r.getOwnedElement().collect { label(it) }]
out.interfaceBlockStereotypes = [inSession { helper.addStereotype(r, st("InterfaceBlock")) }, read { helper.getStereotypes(r).collect { it.getName() } }, r.getHumanType(), read { helper.hasStereotypeOrDerived(r, st("Block")) }]"""),
    # ---- what Cameo adds by itself ----
    _probe("P-ELM-015", ("CL-ELM-001", "CL-ELM-002", "CL-TRE-001"),
           "Records which child elements Cameo adds by itself, for every type the bridge creates and for common edits, and that they "
           "are all tagged values or value specifications, so that one rule can leave them out of child lists.", r"""
def pkg = package_("__probe_elm015__"); def inner = { e -> tree(e).drop(1) }
def sampleTagged = null; inSession { sampleTagged = makeClass("sample", pkg); helper.addStereotype(sampleTagged, st("Requirement")); helper.setStereotypePropertyValue(sampleTagged, st("Requirement"), "Text", "t") }
def tv = read { def todo = [helper.getTaggedValue(sampleTagged, sampleTagged == null ? null : st("Requirement"), "Text").getClass()] as LinkedList; def hit = null; while (todo && hit == null) { def c = todo.poll(); if (c.getSimpleName() == "TaggedValue") { hit = c }; todo.addAll(c.getInterfaces() as List); if (c.getSuperclass() != null) { todo << c.getSuperclass() } }; hit }
def vs = read { java.lang.Class.forName("com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification", false, pem.getClass().getClassLoader()) }
out.classes = [String.valueOf(tv), String.valueOf(vs)]
["Package", "Profile", "Class", "Interface", "Activity", "UseCase", "Actor", "StateMachine", "DataType", "Signal", "Enumeration", "Component", "Comment", "Constraint"].each { t -> def e = null; out[t] = [inSession { e = add(t, "x", pkg) }, e == null ? null : inner(e)] }
["Block", "Requirement", "InterfaceBlock", "ConstraintBlock"].each { t -> def e = null; out[t] = [inSession { e = makeClass("x", pkg); helper.addStereotype(e, st(t)) }, e == null ? null : inner(e)] }
def act = null; def c = null; inSession { act = add("Activity", "act", pkg); c = makeClass("c", pkg) }
["CallBehaviorAction", "OpaqueAction", "ActivityPartition", "InitialNode", "ActivityFinalNode", "FlowFinalNode", "DecisionNode", "MergeNode", "ForkNode", "JoinNode"].each { t -> def e = null; out[t] = [inSession { e = add(t, "x", act) }, e == null ? null : inner(e)] }
["Property", "Port", "Operation"].each { t -> def e = null; out[t] = [inSession { e = add(t, "x", c) }, e == null ? null : inner(e)] }
def d = null; out.Diagram = [inSession { d = mem.createDiagram(BDD, pkg); d.setName("D") }, d == null ? null : inner(d)]
def all = []; def walk; walk = { x -> x.getOwnedElement().each { all << it; walk(it) } }; walk(pkg)
def odd = all.findAll { !named.isInstance(it) || !it.getName() }
out.unnamedKinds = odd.collect { it.eClass().getName() }.unique().sort()
out.unnamedOutsideTheRule = read { odd.findAll { x -> !tv.isInstance(x) && !vs.isInstance(x) }.collect { it.eClass().getName() }.unique().sort() }"""),
    _probe("P-ELM-016", ("CL-ELM-001", "CL-SPC-002"),
           "The unnamed elements Cameo adds (tagged values, multiplicity bounds, flow weights) can be given a name and keep it.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_elm016__", primaryModel); def c = makeClass("c", pkg); def p = add("Property", "p", c)
com.nomagic.uml2.ext.jmi.helpers.ModelHelper.setMultiplicity("2..5", p)
def r = makeClass("r", pkg); helper.addStereotype(r, st("Requirement")); helper.setStereotypePropertyValue(r, st("Requirement"), "Text", "t")
def act = add("Activity", "act", pkg); def n1 = add("InitialNode", "a", act); def n2 = add("ActivityFinalNode", "b", act); def f = ef.createControlFlowInstance(); f.setName("f"); f.setSource(n1); f.setTarget(n2); mem.addElement(f, act)
sm.closeSession(project)
def name = { String k, Object owner -> new ArrayList(owner.getOwnedElement()).eachWithIndex { e, i -> def r2 = inSession { e.setName(k + " " + i) }; out[k + " " + i] = [e.eClass().getName(), r2, read { e.getName() }] } }
name("bound", p); name("tag", r); name("flow part", f)
out.stillWorks = [read { [p.getLower(), p.getUpper()] }, read { helper.getStereotypePropertyValue(r, st("Requirement"), "Text").collect { String.valueOf(it) } }]"""),
    _probe("P-ELM-017", ("CL-ELM-001",),
           "Records what Cameo accepts under the parents not probed so far (Enumeration, Signal, DataType, Actor, Property, actions, State).", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_elm017__", primaryModel); def act = add("Activity", "act", pkg); def m = add("StateMachine", "m", pkg)
def region = m.getRegion().isEmpty() ? add("Region", "r", m) : m.getRegion().iterator().next(); def cls = makeClass("c", pkg)
def parents = [Enumeration: add("Enumeration", "e", pkg), Signal: add("Signal", "s", pkg), DataType: add("DataType", "d", pkg), Actor: add("Actor", "a", pkg), Property: add("Property", "p", cls), Operation: add("Operation", "o", cls),
  CallBehaviorAction: add("CallBehaviorAction", "cb", act), ActivityPartition: add("ActivityPartition", "ap", act), State: add("State", "st", region), Diagram: mem.createDiagram(BDD, pkg), Comment: add("Comment", "", pkg), Constraint: add("Constraint", "k", pkg)]
sm.closeSession(project)
def types = ["Package", "Class", "Property", "Port", "Operation", "Activity", "StateMachine", "Region", "State", "Pseudostate", "Comment", "Constraint", "OpaqueAction", "ActivityPartition", "InputPin", "OutputPin", "EnumerationLiteral"]
parents.each { k, parent -> out[k] = types.findAll { t -> cancelled { add(t, "x", parent) } == "ok" } }"""),
    _probe("P-ELM-022", ("CL-ELM-002", "CL-SPC-001"),
           "The comment that holds an element's documentation can be told from an ordinary one with the same text, and the other elements "
           "CL-ELM-002 B13 hides can be recognized by their metaclass. Records how, and which unnamed elements are left.", r"""
def ch = com.nomagic.uml2.ext.jmi.helpers.CoreHelper; def mh = com.nomagic.uml2.ext.jmi.helpers.ModelHelper; def pkg = package_("__probe_elm022__")
def noteOn = { c, String body, boolean annotates -> def n = ef.createCommentInstance(); n.setBody(body); mem.addElement(n, c); if (annotates) { n.getAnnotatedElement().add(c) }; return n }
def look = { c, note -> read { c.getOwnedComment().collect { k -> [ordinary: k.is(note), body: read { k.getBody() }, annotatesOwner: read { k.getAnnotatedElement().any { it.is(c) } }, stereotypes: read { helper.getStereotypes(k).collect { it.getName() } }] } } }
// The same text twice, the documentation written through CoreHelper alone; clearing it shows which comment it was.
["note first": [true, false], "note last": [false, false], "note annotates owner": [true, true]].each { k, v -> def c = null; def note = null; def r = [:]
  inSession { c = makeClass(k, pkg); if (v[0]) { note = noteOn(c, "same", v[1]) } }; r.documentationBefore = read { ch.getComment(c) }
  r.set = inSession { ch.setComment(c, "same") }; if (!v[0]) { inSession { note = noteOn(c, "same", v[1]) } }; r.comments = look(c, note)
  r.clear = inSession { ch.setComment(c, null) }; r.left = look(c, note); r.documentationAfter = read { ch.getComment(c) }; out[k] = r }
out.helperMethods = [CoreHelper: ch, ModelHelper: mh].collectEntries { n, h -> [(n): read { h.getMethods().collect { it.getName() }.findAll { it =~ /(?i)comment|documentation/ }.unique().sort() }] }
// One of each hidden kind, and ordinary neighbours that must stay visible.
def profile = null; def s = null; def ext = null
out.build = inSession { profile = add("Profile", "P", pkg); s = add("Stereotype", "S", profile); add("Property", "tag", s); helper.setBaseClasses(s, [helper.getMetaClassByName(project, "Class")])
  def user = add("Package", "User", pkg); def pa = ef.createProfileApplicationInstance(); pa.setAppliedProfile(profile); pa.setApplyingPackage(user); mem.addElement(pa, user)
  def sys = makeClass("Sys", user); def t = makeClass("T", user); generalize(sys, t); compose(sys, t, user); def parts = ["left", "right"].collect { n -> def p = add("Property", n, sys); p.setType(t); return p }
  def k = ef.createConnectorInstance(); k.setName("link"); mem.addElement(k, sys); def ends = k.getEnd(); while (ends.size() < 2) { ends.add(ef.createConnectorEndInstance()) }; ends[0].setRole(parts[0]); ends[1].setRole(parts[1]) }
def KINDS = ["Extension", "ExtensionEnd", "PackageImport", "ProfileApplication", "ConnectorEnd"]
def hiddenByRule = { x -> x.eClass().getName() in KINDS || (x.eClass().getName() == "Property" && read { x.getAssociation() != null && x.getAssociation().eClass().getName() == "Extension" } == true) }
def all = []; def walk; walk = { x -> x.getOwnedElement().each { all << it; walk(it) } }; [profile, pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == "User" }].each { if (it != null) { walk(it) } }
out.hidden = all.findAll { hiddenByRule(it) }.collect { label(it) }.sort(); out.visible = all.findAll { !hiddenByRule(it) }.collect { label(it) }.sort()
out.unnamedVisible = all.findAll { !hiddenByRule(it) && (!named.isInstance(it) || !it.getName()) }.collect { it.eClass().getName() }.unique().sort()"""),
    _probe("P-ELM-019", ("CL-ELM-003", "CL-ELM-001", "CL-DGM-006"),
           "Closing the session and undoing it restores the model AND the drawing exactly, IDs included, for a delete (a preview) and "
           "for a write that failed half-way. Cancelling a delete loses the element's shapes (P-ELM-018).", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_elm019__", primaryModel)
def engine = makeBlock("Engine", pkg); def car = makeBlock("Car", pkg); def fast = makeBlock("Fast", pkg); compose(car, engine, pkg); generalize(fast, engine); def spare = add("Property", "spare", fast); spare.setType(engine)
def dpe = open(mem.createDiagram(BDD, pkg)); [[engine, 100, 80], [car, 400, 80], [fast, 100, 300]].each { e, x, y -> pem.createShapeElement(e, dpe, true, P(x, y)) }
sm.closeSession(project)
def ids; ids = { e -> def l = [e.getID() + label(e)]; e.getOwnedElement().each { l.addAll(ids(it)) }; return l }
def shapes = { [dpe: dpe, x: 0].dpe.getPresentationElements().collect { [it.getID(), show(it), bounds(it), isLine(it) ? line(it) : null] }.sort { String.valueOf(it) } }
def before = ids(pkg); def drawn = shapes(); def history = project.getCommandHistory()
def same = { [model: ids(pkg) == before, modelUnordered: ids(pkg).sort() == new ArrayList(before).sort(), drawing: shapes() == drawn, type: read { label(spare.getType()) }, redoWaiting: read { history.getCommandForRedo() != null }] }
out.delete = [inSession { mem.removeElement(engine) }, ids(pkg).size() - before.size(), shapes().size() - drawn.size()]
out.afterUndo = [undo(), same()]
sm.createSession(project, "probe failed write")
try { car.setName("Changed"); makeBlock("New", pkg); pem.reshapeShapeElement(dpe.getPresentationElements().find { it.getElement() == car }, R(700, 300, 200, 90)); mem.removeElement(fast); throw new IllegalStateException("half-way") } catch (IllegalStateException e) { sm.closeSession(project) }
out.failedWrite = [undo(), same(), car.getName()]
// Undo after a session that changed nothing would undo the step before it, perhaps the user's own.
def last = { read { history.getCommandForUndo() } }
def step = { Closure work -> def a = last(); def x = inSession(work); [result: x, newUndoStep: !a.is(last())] }
out.edit = step { car.setName("Later") }; out.redoGoneAfterEdit = read { history.getCommandForRedo() == null }
out.emptySession = step { }
out.sameValue = step { car.setName(car.getName()) }
out.sameBounds = step { def v = dpe.getPresentationElements().find { it.getElement() == car }; pem.reshapeShapeElement(v, v.getBounds()) }
out.moveOnly = step { pem.reshapeShapeElement(dpe.getPresentationElements().find { it.getElement() == car }, R(650, 300, 200, 90)) }
def held = last(); out.cancelledSession = [cancelled { car.setName("Never") }, "new undo step", !held.is(last())]
out.undoOfEmptyKeepsTheEditBefore = [inSession { car.setName("Kept") }, inSession { }, undo(), car.getName()]
out.commandClass = read { last().getClass().getSimpleName() }
out.historyMethods = read { history.getClass().getMethods().collect { it.getName() }.findAll { n -> ["undo", "redo", "clear", "remove"].any { w -> n.toLowerCase().contains(w) } }.unique().sort() }""",
           observe=(("later", r"""out.shown = shown(open(find("__probe_elm019__").getOwnedElement().find { it.eClass().getName() == "Diagram" }))"""),)),
    _probe("P-ELM-018", ("CL-ELM-003", "CL-DGM-004"),
           "Deleting in a session that is then cancelled is a true preview: it lists what a real delete removes and leaves the model "
           "AND every diagram as they were. (The drawing half is doubtful, because a cancel does not restore moved shapes.)", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_elm018__", primaryModel)
def engine = makeBlock("Engine", pkg); def car = makeBlock("Car", pkg); def fast = makeBlock("Fast", pkg); def c = compose(car, engine, pkg); generalize(fast, engine)
def user = add("Property", "spare", fast); user.setType(engine)
def r = makeClass("Req", pkg); helper.addStereotype(r, st("Requirement")); def sat = ef.createAbstractionInstance(); sat.setName("sat"); sat.getClient().add(engine); sat.getSupplier().add(r); mem.addElement(sat, pkg); helper.addStereotype(sat, st("Satisfy"))
def dpe = open(mem.createDiagram(BDD, pkg)); [[engine, 100, 80], [car, 400, 80], [fast, 100, 300]].each { e, x, y -> pem.createShapeElement(e, dpe, true, P(x, y)) }
sm.closeSession(project)
def before = tree(pkg); def drawn = shown(dpe)
sm.createSession(project, "probe preview"); mem.removeElement(engine); def after = tree(pkg); sm.cancelSession(project)
out.previewModel = diff(before, after); out.modelRestored = tree(pkg) == before; out.drawingRestored = shown(dpe) == drawn; out.drawingDiff = diff(drawn, shown(dpe))
out.typeOfSpare = read { label(user.getType()) }
def drawnNow = shown(dpe); out.commit = inSession { mem.removeElement(engine) }
out.sameAsPreview = diff(before, tree(pkg)) == out.previewModel; out.drawingAfterCommit = diff(drawnNow, shown(dpe)); out.typeOfSpareAfter = read { label(user.getType()) }
out.undo = [undo(), tree(pkg) == before, shown(dpe) == drawn]""",
           observe=(("later", r"""out.shown = shown(open(find("__probe_elm018__").getOwnedElement().find { it.eClass().getName() == "Diagram" }))"""),)),
    # ---- relationships ----
    _probe("P-REL-005", ("CL-REL-001",),
           "A Composition between two Blocks keeps its names and ends. Records the stereotypes Cameo adds to its part property and "
           "whether they arrive only when the session closes.", r"""
def c = null; def inS = null; def pkg = null
def names = { e -> read { helper.getStereotypes(e).collect { it.getName() }.sort() } }
out.compose = inSession { pkg = add("Package", "__probe_rel005__", primaryModel); c = compose(makeBlock("Vehicle", pkg), makeBlock("Engine", pkg), pkg); inS = names(c.partEnd) }
out.partStereotypes = [inSession: inS, afterClose: names(c.partEnd)]; out.partHumanType = read { c.partEnd.getHumanType() }; out.associationStereotypes = names(c.association)
out.names = [c.association, c.partEnd, c.wholeEnd].collect { label(it) }; out.owners = [c.association, c.partEnd, c.wholeEnd].collect { label(it.getOwner()) }; out.tree = tree(pkg)
def v = null; out.valueProperty = [inSession { v = add("Property", "mass", c.partEnd.getOwner()); def t = add("DataType", "Kg", pkg); helper.addStereotype(t, st("ValueType")); v.setType(t) }, names(v), read { v.getHumanType() }]"""),
    _probe("P-REL-006", ("CL-REL-002",),
           "Every relationship kind of the bridge can be found from either end with a few calls. Records which calls find which kind.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_rel006__", primaryModel); def a = makeBlock("A", pkg); def b = makeBlock("B", pkg); def r = makeClass("R", pkg); helper.addStereotype(r, st("Requirement"))
generalize(a, b); compose(a, b, pkg); def t = ef.createAbstractionInstance(); t.setName("t"); t.getClient().add(a); t.getSupplier().add(r); mem.addElement(t, pkg); helper.addStereotype(t, st("Satisfy"))
def m = add("StateMachine", "M", pkg); def region = m.getRegion().isEmpty() ? add("Region", "x", m) : m.getRegion().iterator().next(); def s1 = add("State", "S1", region); def s2 = add("State", "S2", region)
def tr = ef.createTransitionInstance(); tr.setName("tr"); mem.addElement(tr, region); tr.setSource(s1); tr.setTarget(s2); sm.closeSession(project)
def calls = [get_relationshipOfRelatedElement: { it.get_relationshipOfRelatedElement() }, get_directedRelationshipOfSource: { it.get_directedRelationshipOfSource() }, get_directedRelationshipOfTarget: { it.get_directedRelationshipOfTarget() },
  getClientDependency: { it.getClientDependency() }, getSupplierDependency: { it.getSupplierDependency() }, getGeneralization: { it.getGeneralization() }, get_generalizationOfGeneral: { it.get_generalizationOfGeneral() },
  get_typedElementOfType: { it.get_typedElementOfType() }, getOutgoing: { it.getOutgoing() }, getIncoming: { it.getIncoming() }]
[A: a, B: b, R: r, S1: s1, S2: s2].each { k, e -> out[k] = calls.collectEntries { n, f -> [(n): read { f(e).collect { label(it) }.sort() }] } }"""),
    _probe("P-REL-007", ("CL-REL-001",),
           "A Connector between two parts is owned by the block and is drawn on an internal block diagram. Records what deleting a "
           "part does to it.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_rel007__", primaryModel); def sys = makeBlock("Sys", pkg); def t = makeBlock("T", pkg)
def parts = ["left", "right"].collect { n -> def p = add("Property", n, sys); p.setType(t); p.setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.COMPOSITE); return p }; sm.closeSession(project)
def k = null; out.endsFromFactory = read { ef.createConnectorInstance().getEnd().size() }
out.connect = inSession { k = ef.createConnectorInstance(); k.setName("link"); mem.addElement(k, sys); def ends = k.getEnd(); while (ends.size() < 2) { ends.add(ef.createConnectorEndInstance()) }; ends[0].setRole(parts[0]); ends[1].setRole(parts[1]) }
out.owner = read { label(k.getOwner()) }; out.roles = read { k.getEnd().collect { label(it.getRole()) } }; out.tree = tree(sys)
def dpe = null; out.diagram = inSession { dpe = open(mem.createDiagram("SysML Internal Block Diagram", sys)); pem.createShapeElement(parts[0], dpe, true, P(80, 80)); pem.createShapeElement(parts[1], dpe, true, P(400, 80)) }
out.shown = dpe == null ? null : shown(dpe)
out.deletePart = [cancelled { mem.removeElement(parts[0]); out.treeAfterDelete = tree(sys) }, tree(sys).size()]"""),
    _probe("P-REL-008", ("CL-ELM-003", "CL-REL-001"),
           "Records what goes with each piece of a Composition: between plain Classes and between Blocks, shown on a diagram or not, "
           "while the session is open and after it closes. P-REL-002 (Classes) and P-ELM-018 (Blocks) disagreed about the part property.", r"""
[[false, false], [true, false], [false, true], [true, true]].each { blocks, drawn ->
  def n = (blocks ? "Blocks" : "Classes") + (drawn ? " drawn" : ""); def r = [:]
  ["part", "whole", "association", "part property"].each { piece ->
    def pkg = null; def c = null; def e = [:]
    inSession { pkg = add("Package", "__probe_rel008__", primaryModel); e.whole = blocks ? makeBlock("Whole", pkg) : makeClass("Whole", pkg); e.part = blocks ? makeBlock("Part", pkg) : makeClass("Part", pkg); c = compose(e.whole, e.part, pkg) }
    e.association = c.association; e["part property"] = c.partEnd
    if (drawn) { inSession { def dpe = open(mem.createDiagram(BDD, pkg)); pem.createShapeElement(e.whole, dpe, true, P(100, 50)); pem.createShapeElement(e.part, dpe, true, P(100, 300)) } }
    def before = tree(pkg); def during = null
    def x = inSession { mem.removeElement(e[piece]); during = diff(before, tree(pkg)).gone }
    r[piece] = [result: x, during: during, after: diff(before, tree(pkg)).gone, partPropertyType: read { label(c.partEnd.getType()) }, undo: undo(), restored: tree(pkg) == before]
    inSession { mem.removeElement(pkg) }
  }
  out[n] = r
}"""),
    _probe("P-REL-009", ("CL-ELM-003", "CL-DGM-004", "CL-REL-003", "CL-REL-004", "CL-STM-001"),
           "A real delete takes the same elements as the cancelled deletes of P-REL-003, P-REL-004, P-REL-007 and P-STM-001 showed: the traces "
           "of either end, the flows of an action or a pin, the Connector of a part, the Transitions of a State; a Signal's trigger stays. An element shown on two diagrams goes from both. Records what is "
           "gone during the session and after it, and which profile each trace stereotype comes from.", r"""
def kinds = ["Satisfy", "Verify", "DeriveReqt", "Refine", "Trace", "Allocate"]
out.stereotypes = kinds.collectEntries { k -> [(k): read { def any = helper.getStereotype(project, k); def sys = st(k); def none = helper.getStereotype(project, k, "No Such Profile")
  [any: any == null ? null : path(any), sysml: sys == null ? null : path(sys), same: any.is(sys), wrongProfile: none == null ? null : path(none)] }] }
// Every case builds its own package, deletes one element for real, undoes that, and removes the package.
def real = { Closure build ->
  def pkg = null; def victim = null; def views = []
  def made = inSession { pkg = add("Package", "__probe_rel009__", primaryModel); victim = build(pkg, views) }
  if (made != "ok") { return [build: made] }
  def before = tree(pkg); def drawn = views.collect { shown(it) }; def during = null
  def x = inSession { mem.removeElement(victim); during = diff(before, tree(pkg)) }
  def after = diff(before, tree(pkg)); def r = [result: x, during: during, after: after, sameAsDuring: after == during]
  if (views) { r.drawnBefore = drawn; r.drawnAfter = views.collect { shown(it) } }
  r.undo = undo(); r.restored = tree(pkg) == before; if (views) { r.drawingRestored = views.collect { shown(it) } == drawn }
  inSession { mem.removeElement(pkg) }
  return r
}
def traces = { pkg -> def b = makeBlock("Engine", pkg); def q = makeClass("Start", pkg); helper.addStereotype(q, st("Requirement"))
  kinds.each { k -> def a = ef.createAbstractionInstance(); a.setName(k); a.getClient().add(b); a.getSupplier().add(q); mem.addElement(a, pkg); helper.addStereotype(a, st(k)) }; return [b, q] }
out.traceSource = real { pkg, views -> traces(pkg)[0] }
out.traceTarget = real { pkg, views -> traces(pkg)[1] }
def flows = { pkg -> def act = add("Activity", "Drive", pkg); def s = add("InitialNode", "start", act); def a = add("OpaqueAction", "read", act); def b = add("OpaqueAction", "write", act)
  def o = add("OutputPin", "data out", a); def i = add("InputPin", "data in", b)
  [["ControlFlow", s, a], ["ControlFlow", a, b], ["ObjectFlow", o, i]].each { t, from, to -> def f = ef."create${t}Instance"(); f.setName(label(from) + " to " + label(to)); f.setSource(from); f.setTarget(to); mem.addElement(f, act) }
  return [action: a, source: o, target: i] }
out.flowAction = real { pkg, views -> flows(pkg).action }
out.flowSourcePin = real { pkg, views -> flows(pkg).source }
out.flowTargetPin = real { pkg, views -> flows(pkg).target }
out.connectedPart = real { pkg, views -> def sys = makeBlock("Sys", pkg); def t = makeBlock("T", pkg)
  def parts = ["left", "right"].collect { n -> def p = add("Property", n, sys); p.setType(t); p.setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.COMPOSITE); return p }
  def k = ef.createConnectorInstance(); k.setName("link"); mem.addElement(k, sys); def ends = k.getEnd(); while (ends.size() < 2) { ends.add(ef.createConnectorEndInstance()) }; ends[0].setRole(parts[0]); ends[1].setRole(parts[1])
  return parts[0] }
def machine = { pkg -> def m = add("StateMachine", "M", pkg); def r = m.getRegion().isEmpty() ? add("Region", "M region", m) : m.getRegion().iterator().next(); r.setName("M region")
  def a = add("State", "Off", r); def b = add("State", "On", r); def sig = add("Signal", "Go", pkg)
  def t = ef.createTransitionInstance(); t.setName("Off to On"); mem.addElement(t, r); t.setSource(a); t.setTarget(b)
  def e = add("SignalEvent", "Go event", pkg); e.setSignal(sig); def g = ef.createTriggerInstance(); g.setName("Go"); g.setEvent(e); mem.addElement(g, t)
  return [state: b, signal: sig] }
out.stateOfTransition = real { pkg, views -> machine(pkg).state }
out.signalOfTrigger = real { pkg, views -> machine(pkg).signal }
out.onTwoDiagrams = real { pkg, views -> def a = makeBlock("Vehicle", pkg); def b = makeBlock("Car", pkg); generalize(b, a)
  ["D1", "D2"].each { n -> def d = mem.createDiagram(BDD, pkg); d.setName(n); def dpe = open(d); views << dpe
    pem.createShapeElement(a, dpe, true, P(100, 50)); pem.createShapeElement(b, dpe, true, P(100, 300)) }
  return a }"""),
    # ---- state machines ----
    _probe("P-STM-002", ("CL-STM-001", "CL-STM-002"),
           "Removing a trigger removes its event, but not one that another trigger uses. Setting a guard, effect or state behaviour to "
           "null, or to a new one, leaves no orphan behind.", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_stm002__", primaryModel); def m = add("StateMachine", "M", pkg); def region = m.getRegion().isEmpty() ? add("Region", "x", m) : m.getRegion().iterator().next()
def a = add("State", "A", region); def b = add("State", "B", region); def sig = add("Signal", "Go", pkg)
def trans = { String n -> def t = ef.createTransitionInstance(); t.setName(n); mem.addElement(t, region); t.setSource(a); t.setTarget(b); return t }; def t1 = trans("t1"); def t2 = trans("t2")
def shared = add("SignalEvent", "shared event", pkg); shared.setSignal(sig); def own = add("SignalEvent", "own event", pkg); own.setSignal(sig)
def trig = { t, String n, e -> def g = ef.createTriggerInstance(); g.setName(n); g.setEvent(e); mem.addElement(g, t); return g }; def g1 = trig(t1, "g1", shared); def g2 = trig(t2, "g2", shared); def g3 = trig(t2, "g3", own); sm.closeSession(project)
def has = { String n -> tree(pkg).any { it.endsWith(":" + n) } }; def opaque = { String n -> def o = ef.createOpaqueBehaviorInstance(); o.setName(n); o.getBody().add("x"); return o }
out.removeOwn = [inSession { mem.removeElement(g3) }, "event left", has("own event")]
out.removeFirstShared = [inSession { mem.removeElement(g1) }, "event left", has("shared event")]
out.removeLastShared = [inSession { mem.removeElement(g2) }, "event left", has("shared event")]
out.guard = [inSession { def k = ef.createConstraintInstance(); k.setName("k1"); def l = ef.createLiteralStringInstance(); l.setValue("x > 0"); k.setSpecification(l); t1.setGuard(k) }, has("k1")]
out.replaceGuard = [inSession { def k = ef.createConstraintInstance(); k.setName("k2"); t1.setGuard(k) }, has("k1"), has("k2")]
out.clearGuard = [inSession { t1.setGuard(null) }, has("k2")]
out.effect = [inSession { t1.setEffect(opaque("e1")) }, inSession { t1.setEffect(opaque("e2")) }, has("e1"), has("e2"), inSession { t1.setEffect(null) }, has("e2")]
out.entry = [inSession { a.setEntry(opaque("n1")) }, inSession { a.setEntry(opaque("n2")) }, has("n1"), has("n2"), inSession { a.setEntry(null) }, has("n2")]
out.deleteSignal = [cancelled { mem.removeElement(sig) }, has("Go")]"""),
    _probe("P-SPC-002", ("CL-SPC-002", "CL-STR-001", "CL-STM-001", "CL-STM-002", "CL-PRJ-002"),
           "Undoing a replaced or cleared guard, state behaviour, trigger or expression brings the old one back whole. A replaced do and exit "
           "behaviour leaves no orphan. What does a tag for one kind of element do with another kind? Is the file name an absolute path?", r"""
def pkg = null; def m = null; def region = null; def a = null; def b = null; def t = null; def sig = null; def rule = null; def c = null
def text = { v -> v == null ? null : v.getValue() }; def literal = { String s -> def l = ef.createLiteralStringInstance(); l.setValue(s); return l }
def guard = { String s -> def k = ef.createConstraintInstance(); k.setName(s); k.setSpecification(literal(s)); return k }
def opaque = { String n -> def o = ef.createOpaqueBehaviorInstance(); o.setName(n); o.getLanguage().add("Groovy"); o.getBody().add(n); return o }
def trigger = { String n -> def e = ef.createSignalEventInstance(); e.setName(n + " event"); e.setSignal(sig); mem.addElement(e, pkg)
  def g = ef.createTriggerInstance(); g.setName(n); g.setEvent(e); mem.addElement(g, t); return g }
out.build = inSession { pkg = add("Package", "__probe_spc002__", primaryModel); m = add("StateMachine", "M", pkg)
  region = m.getRegion().isEmpty() ? add("Region", "x", m) : m.getRegion().iterator().next(); a = add("State", "A", region); b = add("State", "B", region)
  sig = add("Signal", "Go", pkg); t = ef.createTransitionInstance(); t.setName("t"); mem.addElement(t, region); t.setSource(a); t.setTarget(b)
  rule = add("Constraint", "C", pkg); rule.setSpecification(literal("old")); c = add("Class", "K", pkg)
  t.setGuard(guard("old guard")); a.setEntry(opaque("old entry")); a.setDoActivity(opaque("old do")); a.setExit(opaque("old exit")); trigger("old") }
def now = { read { [guard: t.getGuard() == null ? null : text(t.getGuard().getSpecification()), triggers: t.getTrigger().collect { [label(it), label(it.getEvent())] },
  behaviors: [a.getEntry(), a.getDoActivity(), a.getExit()].collect { it == null ? null : [label(it), it.getBody().toString()] }, expression: text(rule.getSpecification()), tree: tree(pkg).sort()] } }
def before = now(); out.before = before
// As the plugin does it: one closed session, then an undo.
def there = { String n, Closure work -> def r = [change: inSession(work), after: now()]; r.undo = undo(); r.sameAsBefore = now() == before; out[n] = r }
there("replaceGuard") { def old = t.getGuard(); t.setGuard(guard("new guard")); mem.removeElement(old) }
there("clearGuard") { def old = t.getGuard(); t.setGuard(null); mem.removeElement(old) }
there("replaceBehaviors") { a.setEntry(opaque("new entry")); a.setDoActivity(opaque("new do")); a.setExit(opaque("new exit")) }
there("clearBehaviors") { a.setEntry(null); a.setDoActivity(null); a.setExit(null) }
there("replaceTrigger") { new ArrayList(t.getTrigger()).each { mem.removeElement(it) }; trigger("new") }
there("replaceExpression") { rule.setSpecification(literal("new")) }
there("clearExpression") { rule.setSpecification(null) }
out.tag = read { def r = [:]; def s = null
  r.build = inSession { def p = add("Profile", "P", pkg); s = add("Stereotype", "S", p); helper.setBaseClasses(s, [helper.getMetaClassByName(project, "Class")])
    def tag = add("Property", "where", s); tag.setType(helper.getMetaClassByName(project, "Package")); tag = add("Property", "any", s); tag.setType(helper.getMetaClassByName(project, "NamedElement")) }
  r.apply = inSession { helper.addStereotype(c, s) }; def value = { String n -> read { helper.getStereotypePropertyValue(c, s, n).collect { label(it) } } }
  r.fits = [inSession { helper.setStereotypePropertyValue(c, s, "where", pkg) }, value("where")]
  r.wrongKind = [inSession { helper.setStereotypePropertyValue(c, s, "where", a) }, value("where")]
  r.general = [inSession { helper.setStereotypePropertyValue(c, s, "any", a) }, value("any")]; return r }
out.superTypes = read { a.eClass().getEAllSuperTypes().collect { it.getName() }.sort() }
out.file = read { [absolute: java.nio.file.Path.of(project.getFileName()).isAbsolute(), remote: project.isRemote()] }"""),
    # ---- speed (read timings_ms) ----
    _probe("P-THR-003", ("CL-ELM-002", "CL-TRE-001", "CL-VER-001"),
           "Reading 2,000 elements with name, type, owner and stereotypes takes well under a second, and finding 2,000 by ID too. The "
           "50 s limit of a whole check (contract D-051) rests on this; see timings_ms.", r"""
int n = 0; def pkg = find("__probe_thr003__"); def walk; walk = { e -> e.getOwnedElement().each { x -> n++; x.eClass().getName(); if (named.isInstance(x)) { x.getName() }; x.getOwner(); helper.getStereotypes(x).size(); walk(x) } }; walk(pkg); out.read = n""",
           setup=(("make-2000", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_thr003__", primaryModel); def block = st("Block")
(1..40).each { int i -> def p = add("Package", "p" + i, pkg); (1..49).each { int j -> def c = makeClass("c" + j, p); if (j % 5 == 0) { helper.addStereotype(c, block) } } }
sm.closeSession(project); out.made = 2000"""),),
           observe=(("find-by-id", r"""
def ids = []; def walk; walk = { e -> e.getOwnedElement().each { ids << it.getID(); walk(it) } }; walk(find("__probe_thr003__")); out.found = ids.count { project.getElementByID(it) != null }"""),
                    ("tags-of-200", r"""
int n = 0; find("__probe_thr003__").getOwnedElement().take(5).each { p -> p.getOwnedElement().each { c -> helper.getStereotypes(c).each { s -> helper.getPropertiesWithDerived(s).each { t -> helper.getStereotypePropertyValue(c, s, t.getName()); n++ } } } }; out.tagsRead = n"""))),
    # ---- Cameo's own validation ----
    _probe("P-VAL-003", ("CL-VAL-001",),
           "Validation suites are packages whose stereotype is validationSuite or a specialisation of it (such as activeValidationSuite). "
           "Records every stereotype with 'validation' in its name and the packages that have one.", r"""
def found = read { helper.getAllStereotypes(project).findAll { it.getName() != null && it.getName().toLowerCase().contains("validation") } }
out.stereotypes = found instanceof String ? found : found.collect { s -> [s.getName(), path(s), read { s.getGeneral().collect { it.getName() }.sort() }] }.sort { it[1] }
if (!(found instanceof String)) { out.packages = found.collectEntries { s -> [(path(s)): read { helper.getExtendedElements(s).collect { it.eClass().getName() + " " + path(it) }.sort().take(60) }] } }
out.lookup = ["validationSuite", "ValidationSuite", "activeValidationSuite"].collectEntries { n -> [(n): read { def s = helper.getStereotype(project, n); s == null ? "null" : path(s) }] }""", sysml=False),
    _probe("P-VAL-004", ("CL-VAL-002",),
           "Native suites report real mistakes. Runs four suites, one per step, on a package with deliberate ones, and records severity, "
           "rule, message and element of the first findings. timings_ms shows how long each takes (39 suites together passed 25 s).",
           _suite("UML Standard Profile::Validation Profile::Active Validation::UML Correctness"), sysml=False,
           setup=(("mistakes", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_val004__", primaryModel); def a = makeClass("Same", pkg); makeClass("Same", pkg); makeClass("", pkg); def b = makeClass("B", pkg)
generalize(a, b); generalize(b, a); add("Property", "", a); add("Property", "twice", b); add("Property", "twice", b); def m = add("StateMachine", "M", pkg)
def region = m.getRegion().isEmpty() ? add("Region", "x", m) : m.getRegion().iterator().next(); def t = ef.createTransitionInstance(); t.setName("t"); mem.addElement(t, region); def s = add("State", "S", region); t.setSource(s); t.setTarget(s)
if (st("Requirement") != null) { def r = makeClass("Empty requirement", pkg); helper.addStereotype(r, st("Requirement")) }
sm.closeSession(project)"""),),
           observe=(("completeness", _suite("UML Standard Profile::Validation Profile::UML completeness constraints")),
                    ("requirements", _suite("MD Customization for Requirements::Requirement constraints::ValSuite - Requirements")),
                    ("sysml-blocks", _suite("MD Customization for SysML::SysML constraints::SysML ValSuite::SysML ValSuite - Blocks")))),
    _probe("P-VAL-005", ("CL-VAL-002", "CL-STR-001", "CL-SPC-002"),
           "Cameo runs script text in a validation rule when its suite runs (contract G-019, D-061). Each script only sets a Java system "
           "property as a marker. Records per language whether it ran on creation, in a run, without validationRule, or in plain text.", r"""
out.onCreation = SCRIPTS.findAll { ran(it) }
def run = { Object suite, Object scope -> read { def d = new com.nomagic.magicdraw.validation.ValidationRunData(suite, false, [scope], null, true); d.setEnableSettingsDialog(false); d.setAddElementsRecursively(true); com.nomagic.magicdraw.validation.ValidationHelper.validate(d, "probe P-VAL-005", null).size() } }
def pkg = find("__probe_val005__"); def target = pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == "target" }
def before = tree(pkg)
out.cases = SCRIPTS.collectEntries { n -> def suite = pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == n }
  [(n): suite == null ? "not made" : [findings: run(suite, target), ran: ran(n)]] }
def native_ = read { finder("UML Standard Profile::Validation Profile::Active Validation::UML Correctness") }
SCRIPTS.each { System.clearProperty("cameo.probe.val005." + it) }
out.builtInSuite = native_ == null || native_ instanceof String ? "not found: " + native_ : [findings: run(native_, pkg), ran: SCRIPTS.findAll { ran(it) }]
out.modelUnchanged = tree(pkg) == before; out.sessionOpenAfter = sm.isSessionCreated(project)""", sysml=False,
           setup=(("rules", r"""
def groovy_ = { String n -> 'System.setProperty("cameo.probe.val005.' + n + '", "ran"); return true' }
def java_ = { String n -> 'java.lang.System.setProperty("cameo.probe.val005.' + n + '", "ran"); true;' }
def jython_ = { String n -> 'from java.lang import System\nSystem.setProperty("cameo.probe.val005.' + n + '", "ran")' }
SCRIPTS.each { System.clearProperty("cameo.probe.val005." + it) }
def suiteType = helper.getStereotype(project, "validationSuite"); def ruleType = helper.getStereotype(project, "validationRule")
if (suiteType == null || ruleType == null) { out.ok = false; out.error = "no validation stereotypes"; return __json(out) }
def meta = read { helper.getMetaClassByName(project, "Class") }
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_val005__", primaryModel); makeClass("target", pkg)
def one = { String n, String language, String body, boolean rule, boolean constrained ->
  def suite = add("Package", n, pkg); helper.addStereotype(suite, suiteType)
  def k = add("Constraint", n + " rule", suite)
  if (language == null) { def l = ef.createLiteralStringInstance(); l.setValue(body); k.setSpecification(l) }
  else { def x = ef.createOpaqueExpressionInstance(); if (language != "") { x.getLanguage().add(language) }; x.getBody().add(body); k.setSpecification(x) }
  if (constrained && meta != null && !(meta instanceof String)) { k.getConstrainedElement().add(meta) }
  if (rule) { helper.addStereotype(k, ruleType) }
}
out.made = [
  groovy: attempt { one("groovy", "Groovy", groovy_("groovy"), true, true) },
  rhino: attempt { one("rhino", "JavaScript Rhino", java_("rhino"), true, true) },
  nashorn: attempt { one("nashorn", "JavaScript Nashorn", java_("nashorn"), true, true) },
  javascript: attempt { one("javascript", "JavaScript", java_("javascript"), true, true) },
  beanshell: attempt { one("beanshell", "BeanShell", java_("beanshell"), true, true) },
  jython: attempt { one("jython", "Jython", jython_("jython"), true, true) },
  noLanguage: attempt { one("noLanguage", "", groovy_("noLanguage"), true, true) },
  literal: attempt { one("literal", null, groovy_("literal"), true, true) },
  noTarget: attempt { one("noTarget", "Groovy", groovy_("noTarget"), true, false) },
  noStereotype: attempt { one("noStereotype", "Groovy", groovy_("noStereotype"), false, true) }]
sm.closeSession(project); out.metaclass = meta == null ? "null" : meta instanceof String ? meta : meta.getName()"""),),
           observe=(("later", r"""
out.ranLater = SCRIPTS.findAll { ran(it) }; SCRIPTS.each { System.clearProperty("cameo.probe.val005." + it) }"""),
                    ("inventory", r"""
def all = read { helper.getAllStereotypes(project) }
def roots = ["UML Standard Profile::Validation Profile::", "UML Standard Profile::MagicDraw Profile::DSL Customization::"]
def guarded = { Object s -> def todo = [s]; def seen = []; while (!todo.isEmpty()) { def x = todo.remove(0); if (seen.contains(x)) { continue }; seen << x; if (roots.any { path(x).startsWith(it) }) { return true }; todo.addAll(x.getGeneral()) }; return false }
if (all instanceof String) { out.stereotypes = all } else {
  out.guarded = read { all.findAll { guarded(it) }.collect { path(it) }.sort() }
  out.codeTagsElsewhere = read { all.findAll { !guarded(it) }.collectMany { s -> s.getOwnedAttribute().findAll { t -> def n = String.valueOf(t.getName()).toLowerCase(); ["script", "expression", "language", "implementation", "body", "code", "macro"].any { n.contains(it) } }.collect { path(s) + " / " + it.getName() } }.sort() }
  def rule = helper.getStereotype(project, "validationRule")
  out.ruleLanguages = read { helper.getExtendedElements(rule).findAll { !path(it).contains("__probe_") }.collectMany { k -> def x = k.getSpecification(); x == null ? ["no text"] : x.eClass().getName() == "OpaqueExpression" ? x.getLanguage().collect { String.valueOf(it) } : [x.eClass().getName()] }.countBy { it }.sort() }
}"""))),
    _probe("P-REL-010", ("CL-ELM-003",),
           "Real deletes that no earlier probe tried: Compositions between a Block and a plain Class and with other SysML types, plain "
           "Associations, a Transition, a Trigger, one of two triggers of an event, one of two clients of a Dependency. Also whether the calls "
           "of CL-ELM-003 B12 find what goes, and whether a deleted element's ID still finds it.", r"""
def typed = { String kind, String n, Object pkg -> if (kind == "Class") { return makeClass(n, pkg) }; def c = makeClass(n, pkg); helper.addStereotype(c, st(kind)); return c }
def real = { Closure build ->
  def pkg = null; def victim = null
  def made = inSession { pkg = add("Package", "__probe_rel010__", primaryModel); victim = build(pkg) }
  if (made != "ok") { inSession { if (pkg != null) { mem.removeElement(pkg) } }; return [build: made] }
  def id = victim.getID(); def before = tree(pkg); def r = [target: label(victim)]
  r.result = inSession { mem.removeElement(victim) }; r.gone = diff(before, tree(pkg)).gone; r.stillFound = read { project.getElementByID(id) != null }
  r.undo = undo(); r.restored = tree(pkg) == before; r.foundAfterUndo = read { project.getElementByID(id) != null }
  inSession { mem.removeElement(pkg) }; return r }
def pieces = ["whole", "part", "association", "part property"]
def piece = { Object c, Object w, Object p, String which -> [whole: w, part: p, association: c.association, "part property": c.partEnd][which] }
[["Block", "Class"], ["Class", "Block"], ["Block", "InterfaceBlock"], ["Block", "ConstraintBlock"], ["ConstraintBlock", "ConstraintBlock"], ["Block", "Requirement"]].each { w, p ->
  out["composition " + w + " of " + p] = pieces.collectEntries { which -> [(which): real { pkg -> def a = typed(w, "Whole", pkg); def b = typed(p, "Part", pkg); piece(compose(a, b, pkg), a, b, which) }] } }
// The part property keeps its type but not its aggregation: an ordinary, one-way Association.
["Class", "Block"].each { k -> out["association between two " + k] = pieces.collectEntries { which -> [(which): real { pkg -> def a = typed(k, "Whole", pkg); def b = typed(k, "Part", pkg); def c = compose(a, b, pkg)
  c.partEnd.setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.NONE); piece(c, a, b, which) }] } }
def machine = { pkg, int triggers -> def m = add("StateMachine", "M", pkg); def r = m.getRegion().isEmpty() ? add("Region", "x", m) : m.getRegion().iterator().next(); r.setName("M region")
  def a = add("State", "Off", r); def b = add("State", "On", r); def e = add("SignalEvent", "Go event", pkg); e.setSignal(add("Signal", "Go", pkg)); def made = [event: e, triggers: [], transitions: []]
  (1..triggers).each { i -> def t = ef.createTransitionInstance(); t.setName("t" + i); mem.addElement(t, r); t.setSource(a); t.setTarget(b); def g = ef.createTriggerInstance(); g.setName("g" + i); g.setEvent(e); mem.addElement(g, t); made.triggers << g; made.transitions << t }
  return made }
out.transition = real { pkg -> machine(pkg, 1).transitions[0] }; out.trigger = real { pkg -> machine(pkg, 1).triggers[0] }
out.oneOfTwoTriggers = real { pkg -> machine(pkg, 2).triggers[0] }; out.event = real { pkg -> machine(pkg, 1).event }
def dependency = { pkg -> def a = makeClass("A", pkg); def b = makeClass("B", pkg); def c = makeClass("C", pkg); def d = ef.createDependencyInstance(); d.setName("needs"); d.getClient().add(a); d.getClient().add(b); d.getSupplier().add(c); mem.addElement(d, pkg); return [a, c] }
out.oneOfTwoClients = real { pkg -> dependency(pkg)[0] }; out.onlySupplier = real { pkg -> dependency(pkg)[1] }
// The calls of B12 that P-REL-006 did not try.
def m = null; def c = null; def k = null; def l = null; def n = []; def note = null
out.build = inSession { def pkg = add("Package", "__probe_rel010_calls__", primaryModel); m = machine(pkg, 1); def a = makeBlock("A", pkg); def b = makeBlock("B", pkg); c = compose(a, b, pkg); generalize(a, b); k = a
  l = add("Property", "left", a); l.setType(b); def r = add("Property", "right", a); r.setType(b); def j = ef.createConnectorInstance(); j.setName("link"); mem.addElement(j, a); def ends = j.getEnd(); while (ends.size() < 2) { ends.add(ef.createConnectorEndInstance()) }; ends[0].setRole(l); ends[1].setRole(r)
  def y = add("Activity", "Y", pkg); n = [add("OpaqueAction", "first", y), add("OpaqueAction", "second", y)]; def f = ef.createControlFlowInstance(); f.setName("flow"); f.setSource(n[0]); f.setTarget(n[1]); mem.addElement(f, y)
  note = ef.createCommentInstance(); note.setBody("a text"); mem.addElement(note, pkg) }
out.calls = [nodeOutgoing: read { n[0].getOutgoing().collect { label(it) } }, nodeIncoming: read { n[1].getIncoming().collect { label(it) } }, commentBody: read { note.getBody() }, getEvent: read { label(m.triggers[0].getEvent()) }, get_triggerOfEvent: read { m.event.get_triggerOfEvent().collect { label(it) } }, getTrigger: read { m.transitions[0].getTrigger().collect { label(it) } },
  getAssociation: read { label(c.partEnd.getAssociation()) }, getMemberEnd: read { c.association.getMemberEnd().collect { label(it) } }, getEnd: read { l.getEnd().collect { label(it.getOwner()) } }, getGeneral: read { k.getGeneral().collect { label(it) } }]"""),
    _probe("P-REL-011", ("CL-REL-001",),
           "Two parts of the same name in one whole: does moving the end of an Association there with addElement work, and does moveElement "
           "refuse it, as documented? Can a Composition's Association lie in the root model and in a Profile? What do setters accept, and "
           "is a relationship to a type of a used project possible?", r"""
def composed = { Object whole, Object part, Object owner, String n, Closure move ->
  def a = ef.createAssociationInstance(); a.setName("A_" + n); def e = new ArrayList(a.getMemberEnd()); e[0].setName("whole"); e[0].setType(whole); e[1].setName(n); e[1].setType(part)
  e[1].setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.COMPOSITE); mem.addElement(a, owner); move(e[1], whole); return a }
def byAdd = { e, w -> mem.addElement(e, w) }; def byMove = { e, w -> mem.moveElement(e, w) }
def pkg = null; def whole = null; def part = null
out.build = inSession { pkg = add("Package", "__probe_rel011__", primaryModel); whole = makeBlock("Whole", pkg); part = makeBlock("Part", pkg) }
[addElement: byAdd, moveElement: byMove].each { n, move ->
  def r = [first: inSession { composed(whole, part, pkg, n, move) }]; r.sameName = inSession { composed(whole, part, pkg, n, move) }
  r.parts = read { whole.getOwnedElement().findAll { label(it) == "Property:" + n }.size() }; out[n] = r }
out.inProfile = inSession { def p = add("Profile", "Prof", pkg); composed(whole, part, p, "inProfile", byAdd) }
// Undone at once: this one lies directly in the root model.
out.inRoot = inSession { composed(whole, part, primaryModel, "inRoot", byAdd) }; if (out.inRoot == "ok") { out.inRootUndone = undo() }
def standard = helper.getProfile(project, "UML Standard Profile") ?: helper.getProfile(project, "StandardProfile"); def used = null
def walk; walk = { e, int depth -> if (used == null && depth < 6) { if (com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.isInstance(e) && !e.isEditable() && e.eClass().getName() == "Class") { used = e } else { new ArrayList(e.getOwnedElement()).each { walk(it, depth + 1) } } } }
primaryModel.getOwnedElement().findAll { !it.isEditable() }.each { walk(it, 0) }; if (standard != null) { walk(standard, 0) }
out.usedClass = used == null ? "none found" : [label: label(used), specialize: cancelled { generalize(whole, used) }, asPart: cancelled { composed(whole, used, pkg, "used", byAdd) },
  asSpecific: cancelled { generalize(used, whole) }, asWhole: cancelled { composed(used, part, pkg, "inUsed", byAdd) }]"""),
    _probe("P-DGM-024", ("CL-DGM-001", "CL-DGM-002", "CL-DGM-004"),
           "Diagrams can be listed, loaded and read on a thread that is not the EDT, also while the EDT is busy; getElementByID of a "
           "shape's ID gives the shape, which is not an Element. Records whether anything drawn has no bounds.", r"""
def s = scene("__probe_dgm024__")
// The EDT waits here, as in a write that takes long: a call that needs it does not come back in time.
def elsewhere = { Closure work -> def r = new java.util.concurrent.atomic.AtomicReference("needs the EDT")
  def t = new Thread({ r.set(read(work)) } as Runnable, "probe-dgm024"); t.setDaemon(true); t.start(); t.join(5000); return r.get() }
out.onEdt = javax.swing.SwingUtilities.isEventDispatchThread()
out.listed = elsewhere { project.getDiagrams().any { it.is(s.dpe) } }; out.found = elsewhere { project.getDiagram(s.diagram).is(s.dpe) }
out.type = elsewhere { s.dpe.getDiagramType().getType() }; out.loadAgain = elsewhere { s.dpe.ensureLoaded(); "ok" }
out.same = elsewhere { shown(s.dpe) } == shown(s.dpe); out.bounds = [elsewhere { bounds(s.top) }, bounds(s.top)]
out.ends = elsewhere { [label(s.path.getClient().getElement()), label(s.path.getSupplier().getElement())] }
def element = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
out.byId = read { def x = project.getElementByID(s.top.getID()); x == null ? "null" : [isTheShape: x.is(s.top), isAnElement: element.isInstance(x)] }
out.withoutBounds = read { s.dpe.getPresentationElements().findAll { !(bounds(it) instanceof List) }.collect { it.getClass().getSimpleName() }.sort() }
// Loading a diagram nobody has opened is not tried here: on 2026-12-30 it did not finish while the EDT waited, and until it did
// Cameo refused every session ("Command history does not allow new commands"), also this probe's own cleanup."""),
    _probe("P-DGM-025", ("CL-DGM-009", "CL-DGM-006", "CL-DGM-008"),
           "Automatic layout moves only what is selected on the diagram, and everything when nothing is; clearing and restoring the selection "
           "works on a diagram that is not open. Moving, laying out and removing on other kinds of diagram change no model element. "
           "timings_ms shows how long a layout of 239 and of 499 shapes and lines takes (contract D-088).", r"""
def s = sceneWithExtra("__probe_dgm025__"); def third = null; inSession { third = pem.createShapeElement(s.extra, s.dpe, false, P(600, 60)) }
def selected = { read { s.dpe.getSelected().collect { show(it) }.sort() } }; def places = { [Vehicle: bounds(s.top), Car: bounds(s.bottom), Extra: bounds(third)] }
def layoutWith = { List wanted -> def r = [select: attempt { s.dpe.setSelected(wanted) }, selected: selected()]; def was = places()
  r.layout = inSession { r.returned = s.dpe.layout(true) }; def now = places(); r.moved = now.keySet().findAll { now[it] != was[it] }.sort(); r.selectedAfter = selected(); r.undo = undo(); r.restored = places() == was; r.selectedAfterUndo = selected(); return r }
out.closed = [nothing: layoutWith([]), one: layoutWith([s.top]), two: layoutWith([s.top, third])]
out.open = attempt { s.dpe.open() }; out.opened = [nothing: layoutWith([]), one: layoutWith([s.top])]
out.clear = attempt { s.dpe.setSelected([]) }; out.close = attempt { s.dpe.close() }
// Elements with their owners, as the plugin compares them after an edit (contract D-089).
def owned = { def all = []; def walk; walk = { e -> e.getOwnedElement().each { all << [it.eClass().getName(), it.getID(), e.getID()]; walk(it) } }; walk(primaryModel); return all }
def edited = { Object dpe, Object shape -> [move: { pem.reshapeShapeElement(shape, R(500, 400, 150, 90)) }, layout: { dpe.layout(true) }, setting: { set(shape, "LINE_WIDTH", 3) }, remove: { pem.deletePresentationElement(shape) }].collectEntries { n, work ->
  def before = owned(); def r = [inSession(work)]; def d = diff(before, owned()); r << [added: d.added.collect { it[0] }.sort(), gone: d.gone.collect { it[0] }.sort()]; if (r[0] == "ok") { undo() }; [(n): r] } }
def whole = makeBlockLater(s.pkg); def machine = null; inSession { machine = add("StateMachine", "M", s.pkg) }; def activity = null; inSession { activity = add("Activity", "A", s.pkg) }
def region = read { machine.getRegion().iterator().next() }; def state_ = null; inSession { state_ = add("State", "Off", region) }; def action = null; inSession { action = add("CallBehaviorAction", "Do", activity) }
def useCase = null; inSession { useCase = add("UseCase", "Use", s.pkg) }
out.kinds = [["SysML Package Diagram", s.pkg, whole.block], ["Class Diagram", s.pkg, whole.block], ["SysML Internal Block Diagram", whole.block, whole.part], ["SysML State Machine Diagram", machine, state_], ["SysML Activity Diagram", activity, action],
  ["SysML Use Case Diagram", s.pkg, useCase]].collectEntries { type, owner, element -> def dpe = null; def shape = null
  def made = inSession { dpe = open(mem.createDiagram(type, owner)); shape = pem.createShapeElement(element, dpe, false, P(100, 100)) }
  [(type): made != "ok" || shape == null ? [made, shape == null ? "no shape" : "shape"] : edited(dpe, shape)] }""".replace("makeBlockLater(s.pkg)", """{ Object owner -> def r = [:]; inSession { r.block = makeBlock("Whole", owner); def p = makeBlock("Piece", owner); r.part = compose(r.block, p, owner).partEnd }; return r }(s.pkg)"""),
           setup=(("chains", r"""
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_dgm025_big__", primaryModel)
[120, 250].each { int count -> def dpe = open(mem.createDiagram(BDD, pkg)); dpe.getDiagram().setName("D" + count); def last = null; def lastShape = null
  (0..<count).each { int n -> def b = makeBlock("B" + count + "_" + n, pkg); def v = pem.createShapeElement(b, dpe, false, P(50 + 220 * (n % 20), 80 + 130 * (int) (n / 20)))
    if (last != null) { generalize(b, last); pem.createPathElement(b.getGeneralization().iterator().next(), v, lastShape) }; last = b; lastShape = v } }
sm.closeSession(project); out.made = pkg.getOwnedElement().size()"""),),
           observe=(("layout-239", _layout(120)), ("layout-499", _layout(250)))),
    _probe("P-VAL-006", ("CL-VAL-001", "CL-VAL-002"),
           "Every suite that comes with Cameo lies in a project that isStandardSystemProfile calls standard, and a suite in the open model "
           "does not, so the bridge can tell them apart (contract D-093). getStereotypedElements finds the same suites as the "
           "deprecated getExtendedElements. Runs no suite.", r"""
def utilities = com.nomagic.magicdraw.core.ProjectUtilities; def pkg = find("__probe_val006__")
def standard = { Object e -> read { def p = utilities.getProject(e); p == null ? "no project" : [utilities.isStandardSystemProfile(p), p.getName()] } }
def kinds = helper.getAllStereotypes(project).findAll { path(it) == "UML Standard Profile::Validation Profile::validationSuite" }
for (int i = 0; i < 5; i++) { helper.getAllStereotypes(project).each { s -> if (!kinds.any { it.is(s) } && s.getGeneral().any { g -> kinds.any { it.is(g) } }) { kinds << s } } }
out.kinds = kinds.collect { path(it) }.sort(); def suites = kinds.collectMany { helper.getStereotypedElements(it) }
out.suites = suites.collect { [path(it), standard(it), read { utilities.isElementInAttachedProject(it) }] }.sort { it[0] }
out.sameAsBefore = read { kinds.collectMany { helper.getExtendedElements(it) }.collect { it.getID() }.toSet() == suites.collect { it.getID() }.toSet() }
out.ours = [found: suites.any { it.is(pkg) }, standard: standard(pkg), root: standard(primaryModel)]
def fatal = read { com.nomagic.magicdraw.annotation.Annotation.getSeverityLevel(project, "fatal") }; out.sysml = read { standard(helper.getStereotype(project, "Block", "SysML")) }
out.fatal = fatal instanceof String || fatal == null ? fatal : fatal.getName()""", sysml=False,
           setup=(("suite", r"""
def kind = helper.getStereotype(project, "validationSuite"); if (kind == null) { out.setup = "no such stereotype"; return __json(out) }
sm.createSession(project, "probe"); def pkg = add("Package", "__probe_val006__", primaryModel); helper.addStereotype(pkg, kind); sm.closeSession(project)"""),)),
    # ---- release 0.2 ----
    _probe("P-REL-012", ("CL-REL-005", "CL-REL-006", "CL-ELM-003"),
           "An Association with both ends its own, one with a reference property at the source, a Dependency, an Include and an Extend without "
           "extension point stay as they were made after the session. Which calls find each of them from either end, whether Cameo calls an "
           "end navigable, and what a real delete of either end or of the relationship takes.", r"""
def named_ = { String kind, String n, Object pkg -> kind == "Block" ? makeBlock(n, pkg) : add(kind, n, pkg) }
def associate = { Object a, Object b, Object pkg, boolean directed -> def x = ef.createAssociationInstance(); x.setName("A_a_b"); def e = new ArrayList(x.getMemberEnd()); e[0].setName("a"); e[0].setType(a); e[1].setName("b"); e[1].setType(b)
  mem.addElement(x, pkg); if (directed) { mem.addElement(e[1], a) }; return x }
def depend = { Object a, Object b, Object pkg -> def d = ef.createDependencyInstance(); d.setName("a to b"); d.getClient().add(a); d.getSupplier().add(b); mem.addElement(d, pkg); return d }
def include = { Object a, Object b, Object pkg -> def i = ef.createIncludeInstance(); i.setName("a to b"); i.setIncludingCase(a); i.setAddition(b); mem.addElement(i, a); return i }
def extend = { Object a, Object b, Object pkg -> def x = ef.createExtendInstance(); x.setName("a to b"); x.setExtension(a); x.setExtendedCase(b); mem.addElement(x, a); return x }
def ends = { Object x -> read { new ArrayList(x.getMemberEnd()).collect { [label(it), label(it.getOwner()), String.valueOf(it.getAggregation()), [ownedEnd: x.getOwnedEnd().any { o -> o.is(it) }, navigable: x.getNavigableOwnedEnd().any { o -> o.is(it) }, isNavigable: read { it.isNavigable() }]] } } }
def looks = { String kind, Object x -> kind == "association" || kind == "directed" ? ends(x) : kind == "dependency" ? read { [x.getClient().collect { label(it) }, x.getSupplier().collect { label(it) }] }
  : kind == "include" ? read { [label(x.getIncludingCase()), label(x.getAddition())] } : read { [label(x.getExtension()), label(x.getExtendedCase()), x.getExtensionLocation().size(), x.getCondition() == null] } }
def one = { String kind, String from, String to, Closure make, String victim ->
  def pkg = null; def m = [:]; def r = [make: inSession { pkg = add("Package", "__probe_rel012__", primaryModel); m.source = named_(from, "Source", pkg); m.target = named_(to, "Target", pkg); m.relationship = make(m.source, m.target, pkg) }]
  if (r.make != "ok") { inSession { if (pkg != null) { mem.removeElement(pkg) } }; return r }
  def found = { Object e -> ["get_relationshipOfRelatedElement", "get_directedRelationshipOfSource", "get_directedRelationshipOfTarget"].findAll { c -> def l = read { e."$c"() }; !(l instanceof String) && l != null && l.any { it.is(m.relationship) } } }
  if (victim == "relationship") { r.foundBy = [source: found(m.source), target: found(m.target)]; r.owner = read { label(m.relationship.getOwner()) }; r.after = looks(kind, m.relationship); r.valid = read { m.relationship.isInvalid() } }
  def before = tree(pkg); r.delete = inSession { mem.removeElement(m[victim]) }; r.gone = diff(before, tree(pkg)).gone; r.undo = undo(); r.restored = tree(pkg) == before
  inSession { mem.removeElement(pkg) }; return r }
[["association", "Actor", "UseCase", { a, b, p -> associate(a, b, p, false) }], ["association", "Class", "Class", { a, b, p -> associate(a, b, p, false) }], ["association", "Block", "Block", { a, b, p -> associate(a, b, p, false) }],
 ["directed", "Class", "Class", { a, b, p -> associate(a, b, p, true) }], ["directed", "Block", "Block", { a, b, p -> associate(a, b, p, true) }], ["directed", "Block", "Actor", { a, b, p -> associate(a, b, p, true) }],
 ["directed", "DataType", "Class", { a, b, p -> associate(a, b, p, true) }], ["directed", "Signal", "Class", { a, b, p -> associate(a, b, p, true) }],
 ["directed", "Interface", "Class", { a, b, p -> associate(a, b, p, true) }], ["directed", "Component", "Class", { a, b, p -> associate(a, b, p, true) }],
 ["dependency", "Class", "Package", depend], ["include", "UseCase", "UseCase", include], ["extend", "UseCase", "UseCase", extend]].each { kind, from, to, make ->
  out[kind + " " + from + " " + to] = ["relationship", "source", "target"].collectEntries { v -> [(v): one(kind, from, to, make, v)] } }"""),
    _probe("P-SPC-003", ("CL-SPC-003", "CL-SPC-004", "CL-REL-007"),
           "New elements are public or have no visibility; a use case's conditions are Constraints named as in Cameo's own description; a "
           "LiteralString as a flow's guard is replaced and undone without leaving anything. Records which features of eight kinds of "
           "element are set, how their values read as text, which of them are derived or hold owned elements, and any that cannot be read.", r"""
def kinds_ = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKindEnum; def m = [:]
out.build = inSession { def pkg = add("Package", "__probe_spc003__", primaryModel); m.Package = pkg; m.Block = makeBlock("B", pkg); m.Property = add("Property", "p", m.Block); m.Port = add("Port", "q", m.Block); m.Operation = add("Operation", "o", m.Block)
  m.Class = makeClass("C", pkg); m.UseCase = add("UseCase", "U", pkg); m.Activity = add("Activity", "Y", pkg); def a = add("OpaqueAction", "a", m.Activity); def b = add("OpaqueAction", "b", m.Activity)
  def f = ef.createControlFlowInstance(); f.setName("flow"); f.setSource(a); f.setTarget(b); mem.addElement(f, m.Activity); m.ControlFlow = f }
if (out.build != "ok") { return __json(out) }
out.visibility = m.collectEntries { k, e -> [(k): read { String.valueOf(e.getVisibility()) }] }
out.defaults = [Property: read { [m.Property.isOrdered(), m.Property.isUnique()] }, Port: read { [m.Port.isOrdered(), m.Port.isUnique(), m.Port.isService(), m.Port.isBehavior()] }]
def tried = { Object e, Object v -> def r = [set: inSession { e.setVisibility(v) }]; r.now = read { String.valueOf(e.getVisibility()) }; if (r.set == "ok") { r.undo = undo() }; r.back = read { String.valueOf(e.getVisibility()) }; return r }
out.setVisibility = [inClass: tried(m.Property, kinds_.PROTECTED), inPackage: tried(m.Class, kinds_.PROTECTED), packageInPackage: tried(m.Class, kinds_.PACKAGE), same: tried(m.Class, m.Class.getVisibility())]
// Conditions as the bridge stores them. Whether Cameo's own description shows them is for a person to see: look at U in a kept copy.
def literal = { String t -> def l = ef.createLiteralStringInstance(); l.setValue(t); return l }
out.condition = inSession { ["Pre Condition", "Goal"].each { n -> def c = add("Constraint", n, m.UseCase); c.setSpecification(literal("text of " + n)); c.getConstrainedElement().add(m.UseCase) } }
out.conditions = tree(m.UseCase); out.derivedConditions = read { m.UseCase.eClass().getEAllStructuralFeatures().collect { it.getName() }.findAll { it =~ /(?i)condition|goal|assumption/ }.sort() }
// Cameo's own place for them, if it has stereotypes or tags of these names.
out.ownPlaces = read { helper.getAllStereotypes(project).collectMany { s -> s.getOwnedAttribute().findAll { it.getName() =~ /(?i)^(pre|post) ?condition|^goal|^assumption/ }.collect { path(s) + "." + it.getName() } }.sort() }
def flow = m.ControlFlow; def text = { read { flow.getGuard() == null ? "none" : [flow.getGuard().eClass().getName(), String.valueOf(flow.getGuard().hasProperty("value") ? flow.getGuard().getValue() : "?")] } }
out.guard = [atFirst: text()]; out.guard.set = [inSession { flow.setGuard(literal("one")) }, text()]; def was = tree(m.Activity)
out.guard.replaced = [inSession { flow.setGuard(literal("two")) }, text(), tree(m.Activity).size() == was.size()]; out.guard.undone = [undo(), text()]
out.guard.cleared = [inSession { flow.setGuard(null) }, text()]; out.guard.undoneAgain = [undo(), text()]
out.features = m.collectEntries { k, e -> [(k): read { e.eClass().getEAllStructuralFeatures().findAll { f -> def x = read { e.eIsSet(f) }; x instanceof String || x }.collect { f ->
  def v = read { e.eGet(f) }; def isRef = f instanceof org.eclipse.emf.ecore.EReference; [f.getName(), f.isDerived() ? "derived" : "", isRef && f.isContainment() ? "holds" : "", isRef && f.isContainer() ? "owner" : "", v instanceof Collection ? v.size() : v == null ? "null" : [v.getClass().getSimpleName(), isRef ? "" : String.valueOf(v).take(40)]] }.sort { it[0] } }] }"""),
    _probe("P-STR-006", ("CL-STR-003", "CL-ELM-004"),
           "getAllProfiles and getAllStereotypes also list those of used projects and a profile just made, each once; every stereotype has a "
           "profile. timings_ms shows how long it takes to look at the first 20,000 elements of the project, used projects included.", r"""
def utilities = com.nomagic.magicdraw.core.ProjectUtilities; def ours = null
out.build = inSession { def pkg = add("Package", "__probe_str006__", primaryModel); def p = add("Profile", "ProbeProfile", pkg); ours = add("Stereotype", "ProbeKind", p) }
def profiles = new ArrayList(helper.getAllProfiles(project)); def all = new ArrayList(helper.getAllStereotypes(project))
out.profiles = profiles.collect { p -> [path(p), read { utilities.isElementInAttachedProject(p) }, all.count { s -> def q = helper.getProfileForStereotype(s); q != null && q.is(p) }] }.sort { it[0] }
out.eachOnce = [profiles: profiles.collect { it.getID() }.toSet().size() == profiles.size(), stereotypes: all.collect { it.getID() }.toSet().size() == all.size()]
out.ours = all.any { it.is(ours) }; out.withoutProfile = all.findAll { helper.getProfileForStereotype(it) == null }.collect { path(it) }.sort()
out.unlisted = all.collect { helper.getProfileForStereotype(it) }.findAll { q -> q != null && !profiles.any { it.is(q) } }.collect { path(it) }.unique().sort()
out.tagTypes = read { all.collectMany { helper.getPropertiesWithDerivedOrdered(it) }.collect { it.getType() == null ? "none" : it.getType().eClass().getName() }.countBy { it }.keySet().sort() }""",
           observe=(("search-20000", r"""
def utilities = com.nomagic.magicdraw.core.ProjectUtilities; int seen = 0; int used = 0; def todo = new ArrayDeque([primaryModel])
while (!todo.isEmpty() && seen < 20000) { def e = todo.pop(); seen++; if (utilities.isElementInAttachedProject(e)) { used++ }; if (named.isInstance(e)) { e.getName()?.toLowerCase() }
  new ArrayList(e.getOwnedElement()).reverse().each { todo.push(it) } }
out.reachedTheLimit = seen == 20000; out.anyUsed = used > 0"""),)),
    # ---- the user interface, without needing the user ----
    # ---- release 0.3 ----
    _probe("P-DGM-026", ("CL-DGM-010",),
           "The five structure diagram types not tried before exist under the names the contract assumes. Each new diagram stays in the owner "
           "it was given, is empty, and brings nothing else into the model, for every owner the contract allows. Records what Cameo does "
           "with owners it refuses, and whether a SysML diagram in a UML project loads SysML.", INSIDE + r"""
out.sysmlBefore = read { st("Block") != null }; def m = [:]
out.build = inSession { def pkg = add("Package", "__probe_dgm026__", primaryModel); m.Package = pkg; m.Profile = add("Profile", "House", pkg); m.Class = makeClass("C", pkg); m.Component = add("Component", "K", pkg)
  if (out.sysmlBefore == true) { m.Block = makeBlock("B", pkg); def cb = makeClass("Law", pkg); helper.addStereotype(cb, st("ConstraintBlock")); m.ConstraintBlock = cb } }
if (out.build != "ok") { return __json(out) }
// Our package at every depth, and what lies directly in the root: a whole model is too slow to walk this often.
def owned = { def all = primaryModel.getOwnedElement().collect { [it.eClass().getName(), label(it), it.getID()] }; def walk; walk = { e -> e.getOwnedElement().each { all << [it.eClass().getName(), label(it), it.getID()]; walk(it) } }; walk(m.Package); return all }
def one = { String type, Object owner -> def before = owned(); def d = null; def r = [:]
  r.make = inSession { d = mem.createDiagram(type, owner); d.setName("d") }
  if (r.make == "ok") { r.type = read { project.getDiagram(d).getDiagramType().getType() }; r.owner = read { d.getOwner().is(owner) ? "as asked" : label(d.getOwner()) }
    r.onIt = read { open(d).getPresentationElements().collect { show(it) } }
    r.added = diff(before, owned()).added.collect { it.take(2) }.sort { String.valueOf(it) }; r.undo = undo(); r.restored = owned() == before }
  return r }
["SysML Internal Block Diagram", "SysML Parametric Diagram", "Requirement Diagram", "SysML Package Diagram", "Class Diagram", "Component Diagram", "Composite Structure Diagram",
 "Deployment Diagram", "Object Diagram", "Profile Diagram"].each { type -> out[type] = m.collectEntries { k, owner -> [(k): one(type, owner)] } }
out.sysmlAfter = read { helper.getStereotype(project, "Block", "SysML") != null }""", sysml=False),
    _probe("P-DGM-027", ("CL-DGM-011",),
           "A part goes inside a part, a port on a part and on the diagram's frame, a port on a block and a block in a package. Each reads back "
           "as an own view whose parent is the outer shape, with bounds counted from the diagram's corner, and a port lies on the border. "
           "Records what tells such a view from a row in a compartment, and whether one part can be shown in two places.", INSIDE + r"""
def m = car("__probe_dgm027__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def before = tree(m.pkg); def d = null; def v = [:]
out.ibd = inSession { d = open(mem.createDiagram("SysML Internal Block Diagram", m.Car)) }; out.atFirst = nest(d)
def put = { String key, Object element, Object outer, int x, int y, int w = 0, int h = 0 -> def r = [inSession { v[key] = pem.createShapeElement(element, outer, false, P(x, y)); if (w > 0) { pem.reshapeShapeElement(v[key], R(x, y, w, h)) } }]
  r << read { v[key] == null ? "nothing" : [v[key].getClass().getSimpleName(), bounds(v[key]), v[key].getParent().is(outer) ? "in the outer shape" : show(v[key].getParent())] }; return r }
out.front = put("front", m.front, d, 60, 80, 420, 320); out.rear = put("rear", m.rear, d, 600, 80, 420, 320)
out.left = put("left", m.left, v.front, 120, 180, 160, 120); out.leftAgain = put("leftAgain", m.left, v.rear, 660, 180, 160, 120); out.leftTwice = put("leftTwice", m.left, v.front, 300, 180)
out.hub = put("hub", m.hub, v.left, 200, 240); out.mount = put("mount", m.mount, v.front, 60, 200); out.socket = put("socket", m.socket, d, 0, 300)
out.outside = put("outside", m.left, v.front, 900, 600)
out.nested = nest(d); out.frame = read { d.getDiagramFrame() == null ? "none" : [show(d.getDiagramFrame()), bounds(d.getDiagramFrame()), nest(d.getDiagramFrame())] }
out.partShape = inSession { v.byPart = pem.createPartShape(m.left, v.rear, [], false, P(840, 180)) }; out.partShapeIs = read { [v.byPart.getClass().getSimpleName(), bounds(v.byPart), show(v.byPart.getParent())] }
def bdd = null; out.bddMade = inSession { bdd = open(mem.createDiagram(BDD, m.pkg)) }
out.wheel = put("wheel", m.Wheel, bdd, 60, 60, 200, 140); out.portOnBlock = put("portOnBlock", m.hub, v.wheel, 60, 120); out.axle = put("axle", m.Axle, bdd, 400, 60, 240, 200); out.bddNested = nest(bdd)
def pd = null; out.packageMade = inSession { pd = open(mem.createDiagram("SysML Package Diagram", m.pkg)) }
out.inner = put("inner", m.inner, pd, 60, 60, 400, 300); out.deep = put("deep", m.deep, v.inner, 120, 160); out.stranger = put("stranger", m.Wheel, v.inner, 300, 160); out.packageNested = nest(pd)
out.modelChanges = diff(before, tree(m.pkg))"""),
    _probe("P-DGM-028", ("CL-DGM-011", "CL-DGM-012"),
           "Moving a shape carries what lies in it by the same distance, and removing it takes that off the diagram too. "
           "movePresentationElement with false gives a shape another outer shape and leaves the element's owner alone; without it the owner may "
           "change. Both can be undone as one step, and a cancelled session leaves nothing.", INSIDE + r"""
def m = car("__probe_dgm028__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def d = null; def pd = null; def v = [:]
out.draw = inSession { d = open(mem.createDiagram("SysML Internal Block Diagram", m.Car)); v.front = pem.createShapeElement(m.front, d, false, P(60, 80)); pem.reshapeShapeElement(v.front, R(60, 80, 420, 320))
  v.rear = pem.createShapeElement(m.rear, d, false, P(600, 80)); pem.reshapeShapeElement(v.rear, R(600, 80, 420, 320)); v.left = pem.createShapeElement(m.left, v.front, false, P(120, 180)); pem.reshapeShapeElement(v.left, R(120, 180, 160, 120))
  v.hub = pem.createShapeElement(m.hub, v.left, false, P(200, 240)) }
out.drawPackage = inSession { pd = open(mem.createDiagram("SysML Package Diagram", m.pkg)); v.inner = pem.createShapeElement(m.inner, pd, false, P(60, 60)); pem.reshapeShapeElement(v.inner, R(60, 60, 400, 300))
  v.deep = pem.createShapeElement(m.deep, pd, false, P(700, 60)); v.wheel = pem.createShapeElement(m.Wheel, pd, false, P(700, 300)) }
def owners = { [left: read { label(m.left.getOwner()) }, front: read { label(m.front.getOwner()) }, deep: read { label(m.deep.getOwner()) }, Wheel: read { label(m.Wheel.getOwner()) }] }
out.owners = owners(); out.start = [nest(d), nest(pd)]
def trial = { Object dpe, Closure work -> def was = nest(dpe); def own = owners(); def model = tree(m.pkg); def r = [result: inSession(work), after: nest(dpe)]; def now = owners(); r.ownersChanged = now.findAll { k, o -> o != own[k] }
  r.modelChanged = diff(model, tree(m.pkg)); if (r.result == "ok") { r.undo = undo() }; def back = nest(dpe); r.restored = back == was && owners() == own; if (!r.restored) { r.notRestored = [was: was, back: back, owners: owners()] }; return r }
out.moveOuter = trial(d) { pem.reshapeShapeElement(v.front, R(160, 130, 420, 320)) }
out.moveInner = trial(d) { pem.reshapeShapeElement(v.left, R(260, 200, 160, 120)) }
out.moveInnerOut = trial(d) { pem.reshapeShapeElement(v.left, R(700, 600, 160, 120)) }
out.shrinkOuter = trial(d) { pem.reshapeShapeElement(v.front, R(60, 80, 100, 60)) }
out.toOtherPart = trial(d) { pem.movePresentationElement(v.left, v.rear, P(660, 180), false) }
out.toDiagram = trial(d) { pem.movePresentationElement(v.left, d, P(500, 600), false) }
out.intoPackage = trial(pd) { pem.movePresentationElement(v.deep, v.inner, P(120, 160), false) }
out.strangerKept = trial(pd) { pem.movePresentationElement(v.wheel, v.inner, P(120, 160), false) }
out.strangerAllowed = trial(pd) { pem.movePresentationElement(v.wheel, v.inner, P(120, 160), true) }
out.strangerByDefault = trial(pd) { pem.movePresentationElement(v.wheel, v.inner, P(120, 160)) }
out.intoItself = trial(d) { pem.movePresentationElement(v.front, v.left, P(140, 200), false) }
out.removeOuter = trial(d) { pem.deletePresentationElement(v.front) }
def was = nest(d); out.cancelled = [cancelled { pem.movePresentationElement(v.left, v.rear, P(660, 180), false) }, nest(d) == was, was, nest(d)]
out.deleteElement = trial(d) { mem.removeElement(m.front) }"""),
    _probe("P-REL-013", ("CL-REL-008", "CL-DGM-011"),
           "A Connector keeps its two ends in the order given, with a role and a partWithPort each, and stays in the block that owns it. "
           "It can be found from its roles, its parts and its owner. A delete of a role, a part or the port's owner takes it; a delete of "
           "another feature does not. Its line meets the port's shape on the right part.", INSIDE + r"""
def join = { Object owner, List ends -> def k = ef.createConnectorInstance(); k.setName("link"); mem.addElement(k, owner); def list = k.getEnd(); while (list.size() < 2) { list.add(ef.createConnectorEndInstance()) }
  new ArrayList(list).eachWithIndex { e, i -> e.setRole(ends[i][0]); if (ends[i][1] != null) { e.setPartWithPort(ends[i][1]) } }; return k }
def looks = { Object k -> read { [owner: label(k.getOwner()), ends: k.getEnd().collect { [role: label(it.getRole()), part: it.getPartWithPort() == null ? "none" : label(it.getPartWithPort()), stereotypes: helper.getStereotypes(it).collect { path(it) }.sort()] }, stereotypes: helper.getStereotypes(k).collect { path(it) }.sort(), type: k.getType() == null ? "none" : "there"] } }
def shapes_ = [parts: { m -> [[m.front, null], [m.rear, null]] }, ports: { m -> [[m.mount, m.front], [m.mount, m.rear]] }, frame: { m -> [[m.socket, null], [m.mount, m.rear]] }]
shapes_.each { kind, ends -> def m = car("__probe_rel013__"); def k = null; def r = [build: m.result, make: inSession { k = join(m.Car, ends(m)) }]
  if (r.make == "ok") { r.after = looks(k)
    r.foundBy = [front: m.front, rear: m.rear, mount: m.mount, socket: m.socket].collectEntries { n, e -> [(n): read { ["getEnd", "get_connectorEndOfPartWithPort", "get_connectorEndOfRole"].findAll { c -> def l = read { e."$c"() }; !(l instanceof String) && l != null && l.any { x -> x.getOwner().is(k) } } }] }
    r.ownedConnector = read { m.Car.getOwnedConnector().any { it.is(k) } }; r.valid = read { !k.isInvalid() }
    r.deletes = [front: m.front, rear: m.rear, mount: m.mount, socket: m.socket, left: m.left, connector: k].collectEntries { n, e -> def before = tree(m.pkg); def x = inSession { mem.removeElement(e) }; def g = diff(before, tree(m.pkg)).gone; def u = x == "ok" ? undo() : "none"; [(n): [x, g, u, tree(m.pkg) == before]] } }
  if (kind == "ports" && r.make == "ok") { def d = null; def v = [:]; r.draw = inSession { d = open(mem.createDiagram("SysML Internal Block Diagram", m.Car))
      ["front", "rear"].eachWithIndex { n, i -> v[n] = pem.createShapeElement(m[n], d, false, P(60 + 500 * i, 80)); pem.reshapeShapeElement(v[n], R(60 + 500 * i, 80, 300, 200)); v[n + "Port"] = pem.createShapeElement(m.mount, v[n], false, P(60 + 500 * i, 150)) } }
    r.right = inSession { v.line = pem.createPathElement(k, v.frontPort, v.rearPort) }; r.meets = read { [client: v.line.getClient().is(v.frontPort) ? "front" : v.line.getClient().is(v.rearPort) ? "rear" : "other", supplier: v.line.getSupplier().is(v.rearPort) ? "rear" : v.line.getSupplier().is(v.frontPort) ? "front" : "other"] }
    r.undo = undo(); r.crossed = inSession { v.wrong = pem.createPathElement(k, v.rearPort, v.frontPort) }; r.crossedMade = read { v.wrong == null ? "nothing" : nest(d).size() }; r.onlyParts = [undo(), inSession { v.parts = pem.createPathElement(k, v.front, v.rear) }, read { v.parts == null ? "nothing" : show(v.parts) }] }
  out[kind] = r; def old = find("__probe_rel013__"); if (old != null) { inSession { mem.removeElement(old) } } }
def m = car("__probe_rel013__"); out.strange = inSession { def k = join(m.Car, [[m.hub, m.front], [m.rear, null]]); out.strangeIs = looks(k) }"""),
    _probe("P-REL-014", ("CL-REL-009",),
           "An InformationFlow, and one with SysML's ItemFlow stereotype, keep their source, target, conveyed classifiers and realizing "
           "connector, in the package they were put in. A flow over a connector is shown on the connector's line; one without is a path of "
           "its own. Records what a delete of the connector, of a conveyed classifier and of each end leaves.", INSIDE + r"""
[false, true].each { item -> [false, true].each { over -> def m = car("__probe_rel014__"); def f = null; def k = null; def r = [build: m.result]
  r.make = inSession { m.Fuel = add("Signal", "Fuel", m.pkg); if (over) { k = ef.createConnectorInstance(); k.setName("pipe"); mem.addElement(k, m.Car); def ends = k.getEnd(); while (ends.size() < 2) { ends.add(ef.createConnectorEndInstance()) }; ends[0].setRole(m.front); ends[1].setRole(m.rear) }
    f = ef.createInformationFlowInstance(); f.setName("front to rear"); f.getInformationSource().add(m.front); f.getInformationTarget().add(m.rear); f.getConveyed().add(m.Fuel); mem.addElement(f, m.pkg)
    if (over) { f.getRealizingConnector().add(k) }; if (item) { helper.addStereotype(f, st("ItemFlow")) } }
  if (r.make == "ok") { r.after = read { [kind: f.eClass().getName(), owner: label(f.getOwner()), source: f.getInformationSource().collect { label(it) }, target: f.getInformationTarget().collect { label(it) }, conveyed: f.getConveyed().collect { label(it) }, over: f.getRealizingConnector().collect { label(it) }, stereotypes: helper.getStereotypes(f).collect { path(it) }.sort()] }
    r.foundBy = [front: m.front, rear: m.rear, Fuel: m.Fuel, pipe: k].findAll { n, e -> e != null }.collectEntries { n, e -> [(n): ["get_informationFlowOfInformationSource", "get_informationFlowOfInformationTarget", "get_informationFlowOfConveyed", "get_informationFlowOfRealizingConnector", "get_directedRelationshipOfSource", "get_directedRelationshipOfTarget", "get_relationshipOfRelatedElement"].findAll { c -> def l = read { e."$c"() }; !(l instanceof String) && l != null && l.any { it.is(f) } }] }
    r.deletes = [front: m.front, rear: m.rear, Fuel: m.Fuel, pipe: k, flow: f].findAll { n, e -> e != null }.collectEntries { n, e -> def before = tree(m.pkg); def x = inSession { mem.removeElement(e) }; def left = read { f.isInvalid() ? "the flow is gone" : [f.getOwner() == null ? "no owner" : "owned", f.getInformationSource().size(), f.getInformationTarget().size(), f.getConveyed().size(), f.getRealizingConnector().size()] }
      def g = diff(before, tree(m.pkg)).gone; def u = x == "ok" ? undo() : "none"; [(n): [x, g, left, u, tree(m.pkg) == before]] }
    def d = null; def a = null; def b = null; r.draw = inSession { d = open(mem.createDiagram("SysML Internal Block Diagram", m.Car)); a = pem.createShapeElement(m.front, d, false, P(60, 80)); b = pem.createShapeElement(m.rear, d, false, P(600, 80)) }
    if (over) { r.drawConnector = inSession { pem.createPathElement(k, a, b) } }; r.beforeFlow = nest(d); r.drawFlow = inSession { def p = pem.createPathElement(f, a, b); r.flowPath = p == null ? "nothing" : show(p) }; r.shown = nest(d) }
  out[(item ? "item" : "information") + (over ? " over a connector" : " alone")] = r; def old = find("__probe_rel014__"); if (old != null) { inSession { mem.removeElement(old) } } } }"""),
    _probe("P-GUI-002", ("CL-GUI-001", "CL-DGM-001"),
           "With a diagram open and a shape selected by the probe itself, the active diagram and the selection can be read, and edits "
           "to another diagram change neither. Opens one diagram and closes it again. Since r2: whether Cameo still calls the closed diagram "
           "active, at once and in a later step, and what tells that it is closed. Since r3 also its drawing surface: run it with no other diagram open.", r"""
def was = read { project.getActiveDiagram() }; def s = scene("__probe_gui002_open__"); def other = scene("__probe_gui002_other__")
def seen = { def d = read { project.getActiveDiagram() }; d == null || d instanceof String ? d : [isOurs: d == s.dpe, selected: read { d.getSelected().collect { show(it) }.sort() }] }
def nodes = { read { application.getMainFrame().getBrowser().getContainmentTree().getSelectedNodes()?.collect { def u = it.getUserObject(); named.isInstance(u) ? label(u) : u.getClass().getSimpleName() }?.sort() } }
out.open = attempt { s.dpe.open() }; out.afterOpen = seen()
out.select = [setSelectedTrue: attempt { s.top.setSelected(true) }, seen: seen()]
out.treeSelect = [attempt { application.getMainFrame().getBrowser().getContainmentTree().openNode(s.car, true) }, nodes()]
def before = [seen(), nodes()]
out.editOther = [inSession { pem.reshapeShapeElement(other.top, R(500, 50, 120, 60)) }, inSession { other.dpe.layout(true) }, attempt { com.nomagic.magicdraw.export.image.ImageExporter.export(other.dpe, false, 100) }]; out.unchangedByOther = [seen(), nodes()] == before
out.editOpen = inSession { pem.reshapeShapeElement(s.bottom, R(400, 300, 120, 60)) }; out.unchangedByOwn = [seen(), nodes()] == before
// Every is...() of the drawing that speaks of being open, active or visible, before and after the close.
def flags = { read { s.dpe.getClass().getMethods().findAll { it.getParameterCount() == 0 && it.getReturnType() == boolean.class && it.getName() =~ /^is.*(?i:open|activ|visib|clos|show)/ }.collect { it.getName() }.unique().sort().collectEntries { n -> [(n): read { s.dpe."$n"() }] } } }
def isActive = { read { def d = project.getActiveDiagram(); d == null ? "none" : d.is(s.dpe) ? "the closed one" : "another" } }
def surface = { [surface: read { s.dpe.getDiagramSurface() == null ? "none" : "there" }, surfaces: read { def l = s.dpe.getSurfaces(); l == null ? "null" : l.size() }] }
out.surfaceOpen = surface(); out.flagsOpen = flags(); out.close = attempt { s.dpe.close() }; out.activeAfterClose = isActive(); out.flagsClosed = flags(); out.surfaceClosed = surface(); out.surfaceNeverOpened = read { other.dpe.getDiagramSurface() == null ? "none" : "there" }
out.projectMethods = read { project.getClass().getMethods().collect { it.getName() }.findAll { it =~ /(?i)(open|activ).*diagram/ }.unique().sort() }
// The user's own diagram is opened again by the next step, so that it does not hide the answer there.
// After a repeat, Cameo may still name the diagram of the run before, which is deleted: that is not the user's.
System.clearProperty("cameo.probe.gui002.was"); if (was != null && !(was instanceof String)) { read { def id = was.getDiagram().getID(); if (project.getElementByID(id) != null) { System.setProperty("cameo.probe.gui002.was", id) } } }""",
           observe=(("later", r"""def pkg = find("__probe_gui002_open__"); def ours = pkg.getOwnedElement().find { it.eClass().getName() == "Diagram" }
out.active = read { def d = project.getActiveDiagram(); d == null ? "none" : d.getDiagram().is(ours) ? "the closed one" : "another" }
out.surface = read { project.getDiagram(ours).getDiagramSurface() == null ? "none" : "there" }
def id = System.getProperty("cameo.probe.gui002.was"); System.clearProperty("cameo.probe.gui002.was")
if (id != null) { out.reopenUsers = attempt { project.getDiagram(project.getElementByID(id)).open() } }"""),)),
    # ---- 2026-12-30, after the first live run of the 0.3 probes ----
    _probe("P-DGM-029", ("CL-DGM-012",),
           "A shape moved into another one: closing the session and undoing it puts every nested shape back, three times in a row, also when "
           "the diagram is unloaded and loaded again. A cancel leaves the contents displaced, also after such a reload.", INSIDE + r"""
def m = car("__probe_dgm029__"); out.build = m.result; def d = null; def v = [:]
out.draw = inSession { d = open(mem.createDiagram("SysML Internal Block Diagram", m.Car)); v.front = pem.createShapeElement(m.front, d, false, P(60, 80)); pem.reshapeShapeElement(v.front, R(60, 80, 420, 320))
  v.rear = pem.createShapeElement(m.rear, d, false, P(600, 80)); pem.reshapeShapeElement(v.rear, R(600, 80, 420, 320)); v.left = pem.createShapeElement(m.left, v.front, false, P(120, 180)); pem.reshapeShapeElement(v.left, R(120, 180, 160, 120))
  v.hub = pem.createShapeElement(m.hub, v.left, false, P(200, 240)) }
def view = { Object e -> def l = []; def w; w = { Object pe -> pe.getPresentationElements().each { c -> if (c.getElement() != null && c.getElement().is(e) && c.getClass().getSimpleName() in ["PartView", "PortView"]) { l << c }; w(c) } }; w(d); return l }
def places = { read { ["front", "rear", "left", "hub"].collect { n -> [n, view(m[n]).collect { bounds(it) + [show(it.getParent())] }] } } }
def reload = { read { d.unloadDiagram(); def was = d.isLoaded(); d.ensureLoaded(); [was, d.isLoaded()] } }
def move = { pem.movePresentationElement(view(m.left)[0], view(m.rear)[0], P(660, 180), false) }
out.start = places(); out.undone = (1..3).collect { def r = inSession(move); def moved = places() != out.start; [r, moved, undo(), places() == out.start] }
out.reload = reload(); out.afterReload = places() == out.start
out.cancel = cancelled(move); out.afterCancel = places(); out.reloadAgain = reload(); out.afterCancelAndReload = places()"""),
    _probe("P-DGM-030", ("CL-DGM-004",),
           "A diagram that is not loaded, asked for on another thread through invokeAndWait while a write holds the EDT: the load waits until "
           "the write's session is closed, both succeed, and sessions work afterwards.", INSIDE + r"""
def s = scene("__probe_dgm030__"); def key = "cameo.probe.dgm030"; def log = java.util.Collections.synchronizedList([]); javax.swing.UIManager.put(key, log)
s.dpe.unloadDiagram(); out.loadedBefore = s.dpe.isLoaded()
def t = new Thread({ log << "asked"; try { javax.swing.SwingUtilities.invokeAndWait({ log << "load starts, session open: " + sm.isSessionCreated(project); s.dpe.ensureLoaded(); log << "loaded: " + s.dpe.isLoaded() + ", shapes and lines: " + s.dpe.getPresentationElements().findAll { !(it.getClass().getSimpleName() in ["DiagramFrameView"]) }.size() } as Runnable) } catch (Throwable x) { log << "threw " + x } } as Runnable, "probe-dgm030"); t.setDaemon(true)
out.write = inSession { t.start(); Thread.sleep(1500); s.car.setName("Written"); log << "write done" }; log << "write closed" """,
           observe=(("order", r"""def key = "cameo.probe.dgm030"; out.order = new ArrayList(javax.swing.UIManager.get(key)); javax.swing.UIManager.put(key, null)
out.nextSession = inSession { add("Class", "Next", find("__probe_dgm030__")) }"""),)),
    _probe("P-DGM-031", ("CL-DGM-010", "CL-DGM-011"),
           "Nodes, Artifacts and InstanceSpecifications can be drawn on a deployment, object and class diagram without a change to the model, and an "
           "Artifact inside its Node. Records each view.", r"""
def pkg = package_("__probe_dgm031__"); def e = [:]
["Node", "Device", "ExecutionEnvironment", "Artifact", "InstanceSpecification", "Component"].each { k -> out["make " + k] = inSession { e[k] = add(k, "a" + k, pkg) } }
out.makeInner = inSession { e.kind = add("Class", "Kind", pkg); e.InstanceSpecification.getClassifier().add(e.kind); e.innerNode = add("Node", "innerNode", e.Node); e.innerArtifact = add("Artifact", "innerArtifact", e.Artifact) }
out.nodeOwnsArtifact = inSession { e.owned = add("Artifact", "owned", e.Node) }
def before = tree(pkg); def owners = { e.collectEntries { k, x -> [(k): label(x.getOwner())] } }; def own = owners()
def draw = { Object x, Object where, int px, int py -> def v = null; def r = inSession { v = pem.createShapeElement(x, where, false, P(px, py)) }; return [r, v == null ? "nothing" : [v.getClass().getSimpleName(), bounds(v), show(v.getParent())], v] }
["Deployment Diagram", "Object Diagram", "Class Diagram", "SysML Package Diagram"].each { type -> def d = null; def made = inSession { d = open(mem.createDiagram(type, pkg)) }; def r = [made: made]
  def shapesOf = [:]; ["Node", "Device", "ExecutionEnvironment", "Artifact", "InstanceSpecification", "Component"].eachWithIndex { k, i -> def x = draw(e[k], d, 60 + 260 * i, 60); shapesOf[k] = x[2]; r[k] = x.take(2) }
  if (shapesOf.Node != null) { read { inSession { pem.reshapeShapeElement(shapesOf.Node, R(60, 60, 240, 300)) } }; r.nodeInNode = draw(e.innerNode, shapesOf.Node, 90, 120).take(2); r.artifactInNode = draw(e.Artifact, shapesOf.Node, 90, 220).take(2); r.ownedInNode = e.owned == null ? "not made" : draw(e.owned, shapesOf.Node, 90, 290).take(2) }
  out[type] = r }
out.ownersChanged = owners().findAll { k, o -> o != own[k] }; out.modelChanges = diff(before, tree(pkg)).collectEntries { k, l -> [(k): l.findAll { !String.valueOf(it).startsWith("Diagram:") && !String.valueOf(it).startsWith("StringTaggedValue:") }] }"""),
    _probe("P-REL-015", ("CL-REL-008", "CL-REL-009"),
           "A Connector to a part of a part: whether Cameo keeps it with and without SysML's NestedConnectorEnd and its propertyPath, adds the path by "
           "itself, and draws it. Records the item property of an ItemFlow, and what a delete of a part on the path or of the item property takes.", INSIDE + r"""
def join = { Object owner, List ends -> def k = ef.createConnectorInstance(); k.setName("link"); mem.addElement(k, owner); def list = k.getEnd(); while (list.size() < 2) { list.add(ef.createConnectorEndInstance()) }
  new ArrayList(list).eachWithIndex { e, i -> e.setRole(ends[i][0]); if (ends[i][1] != null) { e.setPartWithPort(ends[i][1]) } }; return k }
def nested_ = st("NestedConnectorEnd"); out.nestedKind = read { [path(nested_), nested_.getAttribute().collect { it.getName() }.sort()] }
def value = { Object e, Object kind, String tag -> read { def l = helper.getStereotypePropertyValue(e, kind, tag); l == null ? null : l.collect { named.isInstance(it) ? label(it) : String.valueOf(it) } } }
def looks = { Object k -> read { k.getEnd().collect { [role: label(it.getRole()), part: label(it.getPartWithPort()), stereotypes: helper.getStereotypes(it).collect { path(it) }.sort(), propertyPath: helper.getStereotypes(it).isEmpty() ? null : value(it, nested_, "propertyPath")] } } }
def cases = [partNoPath: { m -> [[[m.left, null], [m.rear, null]], null] }, partWithPath: { m -> [[[m.left, null], [m.rear, null]], [m.front]] }, portWithPath: { m -> [[[m.hub, m.left], [m.rear, null]], [m.front, m.left]] }]
cases.each { n, ends -> def m = car("__probe_rel015__"); def k = null; def c = ends(m)
  def r = [build: m.result, make: inSession { k = join(m.Car, c[0]); if (c[1] != null) { def end = k.getEnd().get(0); helper.addStereotype(end, nested_); helper.setStereotypePropertyValue(end, nested_, "propertyPath", c[1]) } }]; r.after = looks(k)
  def d = null; def v = [:]; r.draw = inSession { d = open(mem.createDiagram("SysML Internal Block Diagram", m.Car)); v.front = pem.createShapeElement(m.front, d, false, P(60, 80)); pem.reshapeShapeElement(v.front, R(60, 80, 420, 320)); v.rear = pem.createShapeElement(m.rear, d, false, P(700, 80))
    v.left = pem.createShapeElement(m.left, v.front, false, P(120, 180)); v.hub = pem.createShapeElement(m.hub, v.left, false, P(200, 200)) }
  r.line = inSession { v.line = pem.createPathElement(k, c[0][0][1] == null ? v.left : v.hub, v.rear) }; r.lineIs = read { v.line == null ? "nothing" : [show(v.line), show(v.line.getClient()), show(v.line.getSupplier())] }; r.afterDrawing = looks(k)
  r.deletes = [front: m.front, left: m.left, hub: m.hub].collectEntries { x, e -> def before = tree(m.pkg); def res = inSession { mem.removeElement(e) }; def gone = diff(before, tree(m.pkg)).gone.findAll { !String.valueOf(it).startsWith("StringTaggedValue") }; def left_ = gone.any { String.valueOf(it) == "Connector:link" } ? "connector gone" : looks(k); [(x): [res, gone, left_, res == "ok" ? undo() : "none", tree(m.pkg) == before]] }
  out[n] = r; def old = find("__probe_rel015__"); if (old != null) { inSession { mem.removeElement(old) } } }
def m = car("__probe_rel015__"); def item = st("ItemFlow"); out.itemKind = read { [path(item), item.getAttribute().collect { [it.getName(), label(it.getType()), it.getUpper()] }] }; def f = null; def fuel = null; def held = null
out.flow = inSession { fuel = add("Signal", "Fuel", m.pkg); held = add("Property", "carried", m.Car); held.setType(m.Wheel); f = ef.createInformationFlowInstance(); f.setName("flow"); f.getInformationSource().add(m.front); f.getInformationTarget().add(m.rear); f.getConveyed().add(m.Wheel); mem.addElement(f, m.pkg); helper.addStereotype(f, item) }
out.itemBefore = value(f, item, "itemProperty"); out.setItem = inSession { helper.setStereotypePropertyValue(f, item, "itemProperty", held) }; out.itemAfter = value(f, item, "itemProperty")
def before = tree(m.pkg); out.deleteItem = [inSession { mem.removeElement(held) }, diff(before, tree(m.pkg)).gone, value(f, item, "itemProperty"), undo(), value(f, item, "itemProperty")]
out.setWrong = [inSession { helper.setStereotypePropertyValue(f, item, "itemProperty", m.Car) }, value(f, item, "itemProperty")]"""),
    _probe("P-DGM-032", ("CL-DGM-008", "CL-DGM-009", "CL-DSP-001"),
           "The calls that replace two methods Cameo is going to remove do the same: Layouting.layout(diagram) for layout(true), with and without a "
           "selection, and PresentationElementsManager.getPropertyManager(shape) for getPropertyManager().", r"""
def s = sceneWithExtra("__probe_dgm032__"); def third = null; inSession { third = pem.createShapeElement(s.extra, s.dpe, false, P(600, 60)) }
def r_ = null; def newer = com.nomagic.magicdraw.uml.symbols.layout.Layouting; def start = state(s)
def trial = { List wanted, Closure work -> s.dpe.setSelected(wanted); def r = [result: inSession { r_ = work() }]; r.returned = r_; r.after = state(s); r.undo = undo(); r.restored = state(s) == start; return r }
[nothing: [], one: [s.top]].each { n, wanted -> def a = trial(wanted) { s.dpe.layout(true) }; def b = trial(wanted) { newer.layout(s.dpe) }
  out[n] = [old: [a.result, a.returned, a.undo, a.restored], newer: [b.result, b.returned, b.undo, b.restored], same: a.after == b.after, changed: b.after != start]; if (a.after != b.after) { out[n].oldAfter = a.after; out[n].newerAfter = b.after } }
def all = { Object m -> m.getProperties().collect { [String.valueOf(it.getID()), String.valueOf(it.getValue()), it.getClass().getSimpleName()] }.sort { it[0] } }
out.settings = [s.top, s.path, s.dpe].collect { [show(it), all(it.getPropertyManager()) == all(pem.getPropertyManager(it)), it.getPropertyManager().is(pem.getPropertyManager(it)), all(it.getPropertyManager()).size()] }"""),
    _probe("P-DGM-033", ("CL-DGM-002", "CL-DGM-010", "CL-DGM-011"),
           "Every element the contract allows directly on a diagram type, and inside a shape there, is drawn as itself and changes nothing in the "
           "model. Lists each combination that gives no shape, another element's shape, another parent, or a change of the model.", INSIDE + r"""
def m = car("__probe_dgm033__"); out.build = m.result; def e = [:]; def plain = ["Activity", "Actor", "Class", "Component", "DataType", "Enumeration", "Interface", "Package", "Signal", "StateMachine", "UseCase", "Artifact", "Device", "ExecutionEnvironment", "Node", "InstanceSpecification"]
out.make = inSession { plain.each { k -> e[k] = add(k, "a" + k, m.pkg) }; e.Block = makeBlock("aBlock", m.pkg); [Requirement: "Class", InterfaceBlock: "Class", ConstraintBlock: "Class", ValueType: "DataType"].each { k, base -> e[k] = add(base, "a" + k, m.pkg); helper.addStereotype(e[k], st(k)) }
  m.profile = add("Profile", "aProfile", m.pkg); e.Stereotype = add("Stereotype", "aStereotype", m.profile); e.Property = m.front; e.Port = m.socket }
// What lies inside each kind of outer element.
def inner = [:]; out.makeInner = inSession { plain.each { k -> if (!(k in ["Artifact", "Device", "ExecutionEnvironment", "Node", "InstanceSpecification"])) { inner[k] = add(k, "in" + k, e.Package) } }; inner.Block = makeBlock("inBlock", e.Package)
  [Requirement: "Class", InterfaceBlock: "Class", ConstraintBlock: "Class", ValueType: "DataType"].each { k, base -> inner[k] = add(base, "in" + k, e.Package); helper.addStereotype(inner[k], st(k)) }
  ["Block", "InterfaceBlock", "Class", "Component"].each { k -> inner["Port of " + k] = add("Port", "p" + k, e[k]) } }
def directly = ["SysML Block Definition Diagram": ["Block", "ConstraintBlock", "InterfaceBlock", "ValueType"], "SysML Internal Block Diagram": ["Port", "Property"], "SysML Parametric Diagram": ["Port", "Property"], "Composite Structure Diagram": ["Port", "Property"], "Requirement Diagram": ["Activity", "Actor", "Block", "Class", "Component", "ConstraintBlock", "DataType", "Enumeration", "Interface", "InterfaceBlock", "Package", "Requirement", "Signal", "StateMachine", "UseCase", "ValueType"], "SysML Package Diagram": ["Activity", "Actor", "Block", "Class", "Component", "ConstraintBlock", "DataType", "Enumeration", "Interface", "InterfaceBlock", "Package", "Requirement", "Signal", "StateMachine", "UseCase", "ValueType"], "Class Diagram": ["Class", "Component", "DataType", "Enumeration", "Interface", "Package", "Signal"], "Component Diagram": ["Class", "Component", "Interface", "Package"], "Deployment Diagram": ["Artifact", "Component", "Device", "ExecutionEnvironment", "Node"], "Object Diagram": ["InstanceSpecification"], "Profile Diagram": ["DataType", "Enumeration", "Stereotype"]]
def inside = ["SysML Internal Block Diagram": ["Property": ["Port", "Property"]], "SysML Parametric Diagram": ["Property": ["Port", "Property"]], "Composite Structure Diagram": ["Property": ["Port", "Property"]], "SysML Block Definition Diagram": ["Block": ["Port"], "InterfaceBlock": ["Port"]], "Class Diagram": ["Class": ["Port"], "Component": ["Port"]], "Component Diagram": ["Class": ["Port"], "Component": ["Port"]], "SysML Package Diagram": ["Package": ["Activity", "Actor", "Block", "Class", "Component", "ConstraintBlock", "DataType", "Enumeration", "Interface", "InterfaceBlock", "Package", "Requirement", "Signal", "StateMachine", "UseCase", "ValueType"]]]
def owns = ["SysML Internal Block Diagram": m.Car, "SysML Parametric Diagram": m.Car, "Composite Structure Diagram": m.Car, "Profile Diagram": m.profile]
def all = { tree(m.pkg).collect { String.valueOf(it) } + primaryModel.getOwnedElement().collect { "root " + label(it) } }; def owners = { (e.values() + inner.values()).collect { label(it) + " in " + label(it.getOwner()) } }
out.tried = 0; out.odd = [:]; out.views = [:]; out.diagrams = [:]
def check = { String name, Object x, Object where -> def before = all(); def own = owners(); def v = null; def r = inSession { v = pem.createShapeElement(x, where, false, P(130, 160)) }; out.tried++
  def now = diff(before, all()); def odd = [:]; if (r != "ok") { odd.result = r }; if (v == null) { odd.shape = "nothing" } else { if (v.getElement() == null || !v.getElement().is(x)) { odd.shows = show(v) }
    def up = v.getParent(); def found = false; while (up != null) { if (up.is(where)) { found = true; break }; up = up.getParent() }; if (!found) { odd.parent = "elsewhere" } }
  if (now.added || now.gone) { odd.model = now }; if (owners() != own) { odd.owners = diff(own, owners()) }; if (odd) { out.odd[name] = odd }; out.views[name] = v == null ? null : v.getClass().getSimpleName(); if (r == "ok") { undo() }; if (all() != before) { out.odd[name + " after undo"] = diff(before, all()) } }
directly.each { type, kinds -> def d = null; out.diagrams[type] = inSession { d = open(mem.createDiagram(type, owns[type] ?: m.pkg)) }
  if (d != null) { kinds.each { k -> check(type + " | " + k, e[k], d) }
    (inside[type] ?: [:]).each { outer, list -> def o = null; def r = inSession { o = pem.createShapeElement(e[outer], d, false, P(60, 80)); pem.reshapeShapeElement(o, R(60, 80, 500, 400)) }
      if (r != "ok" || o == null) { out.odd[type + " | outer " + outer] = r } else { list.each { k -> def x = outer == "Property" ? (k == "Port" ? m.mount : m.left) : outer == "Package" ? inner[k] : inner["Port of " + outer]; check(type + " | " + outer + " > " + k, x, o) }; undo() } } } }"""),
    _probe("P-DGM-034", ("CL-DGM-011", "CL-DGM-012", "CL-DGM-009"),
           "A block drawn inside a package's shape can be moved out onto the diagram, unlike a part, and its owner in the model stays. A port keeps "
           "its place on a part that moves to another outer shape. A layout moves what lies inside a shape along and leaves it inside.", INSIDE + r"""
def m = car("__probe_dgm034__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def d = null; def pd = null; def v = [:]
out.drawPackage = inSession { pd = open(mem.createDiagram("SysML Package Diagram", m.pkg)); v.inner = pem.createShapeElement(m.inner, pd, false, P(60, 60)); pem.reshapeShapeElement(v.inner, R(60, 60, 400, 300)); v.deep = pem.createShapeElement(m.deep, v.inner, false, P(120, 160)) }
out.draw = inSession { d = open(mem.createDiagram("SysML Internal Block Diagram", m.Car)); v.front = pem.createShapeElement(m.front, d, false, P(60, 80)); pem.reshapeShapeElement(v.front, R(60, 80, 420, 320))
  v.rear = pem.createShapeElement(m.rear, d, false, P(600, 80)); pem.reshapeShapeElement(v.rear, R(600, 80, 420, 320)); v.left = pem.createShapeElement(m.left, v.front, false, P(120, 180)); pem.reshapeShapeElement(v.left, R(120, 180, 160, 120)); v.hub = pem.createShapeElement(m.hub, v.left, false, P(200, 240)) }
def owners = { [deep: read { label(m.deep.getOwner()) }, left: read { label(m.left.getOwner()) }, hub: read { label(m.hub.getOwner()) }] }
out.start = [nest(pd), nest(d)]
def trial = { Object dpe, Closure work -> def was = nest(dpe); def own = owners(); def model = tree(m.pkg); def r = [result: inSession(work), after: nest(dpe), ownersKept: owners() == own, modelChanged: diff(model, tree(m.pkg))]
  if (r.result == "ok") { r.undo = undo() }; r.restored = nest(dpe) == was && owners() == own; return r }
out.outOfPackage = trial(pd) { pem.movePresentationElement(v.deep, pd, P(700, 400), false) }
out.outAndPlaced = trial(pd) { pem.movePresentationElement(v.deep, pd, P(700, 400), false); pem.reshapeShapeElement(v.deep, R(700, 400, 120, 80)) }
out.portAlong = trial(d) { pem.movePresentationElement(v.left, v.rear, P(660, 180), false) }
out.shrinkTogether = trial(d) { pem.reshapeShapeElement(v.front, R(20, 30, 200, 150)); pem.reshapeShapeElement(v.left, R(40, 60, 100, 80)); pem.reshapeShapeElement(v.front, R(20, 30, 200, 150)) }
[package: pd, inside: d].each { n, dpe -> out["layout " + n] = trial(dpe) { out["laidOut " + n] = com.nomagic.magicdraw.uml.symbols.layout.Layouting.layout(dpe) } }"""),
    # ---- release 0.4: behavior diagrams ----
    _probe("P-DGM-035", ("CL-DGM-013", "CL-DGM-014"),
           "Under a fitting owner a behavior diagram adds nothing but itself, and drawing each kind of node, pin and state once changes no element.", BEHAVIOR + r"""
def m = behavior("__probe_dgm035__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def all = { tree(m.pkg).collect { String.valueOf(it) } }
[["SysML Activity Diagram", m.act, m.nodes], ["SysML State Machine Diagram", m.machine, m.states], ["SysML Use Case Diagram", m.pkg, m.cases], ["SysML Sequence Diagram", m.talk, m.lines]].each { type, owner, things ->
  def r = [:]; def before = all(); def d = null; r.made = inSession { d = open(mem.createDiagram(type, owner)) }; r.added = diff(before, all()).added; r.owner = d == null ? null : read { d.getDiagram().getOwner().is(owner) }; r.start = d == null ? null : nest(d)
  int i = 0; if (d != null) { things.each { k, e -> def was = all(); def own = facts(m); def v = null; int x = 60 + 220 * (i % 4); int y = 80 + 160 * (int) (i / 4); i++
    def a = inSession { v = pem.createShapeElement(e, d, false, P(x, y)) }; r[k] = [a, v == null ? "nothing" : [v.getClass().getSimpleName(), bounds(v), show(v.getParent())], all() == was && facts(m) == own ? "model kept" : [diff(was, all()), facts(m)]] } }
  if (d != null && type.contains("Activity")) { def outer = read { d.getPresentationElements().find { it.getElement() != null && it.getElement().is(m.nodes.steer) } }; def v = null; def was = all()
    r.pin = [inSession { v = pem.createShapeElement(m.pin, outer, false, P(90, 200)) }, v == null ? "nothing" : [v.getClass().getSimpleName(), bounds(v), show(v.getParent())], bounds(outer), all() == was]
    r.flow = [inSession { v = pem.createPathElement(m.flow, read { d.getPresentationElements().find { it.getElement() != null && it.getElement().is(m.nodes.start) } }, outer) }, nest(d).size()] }
  out[type] = r }"""),
    _probe("P-DGM-036", ("CL-DGM-014", "CL-DGM-015", "CL-SPC-005"),
           "createSwimlane draws all lanes at once and changes no element. A node drawn in the lane of its own partition stays in it; one that is dropped on or "
           "moved to a lane is put into that partition by Cameo or not, which is recorded. Undo restores drawing and model.", BEHAVIOR + r"""
def m = behavior("__probe_dgm036__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
out.start = facts(m); def lanes = [m.Driver, m.Car]
def all = { tree(m.pkg).collect { String.valueOf(it) } }
def laneOf = { Object d, Object part -> def found = null; def w; w = { Object pe -> pe.getPresentationElements().each { c -> if (found == null && c.getElement() != null && c.getElement().is(part)) { found = c }; w(c) } }; read { w(d) }; return found }
def d = null; def swim = null; def before = all(); def own = facts(m)
[firstList: { x -> pem.createSwimlane(lanes, [], x) }, secondList: { x -> pem.createSwimlane([], lanes, x) }].each { k, work ->
  def x = null; def made = inSession { x = open(mem.createDiagram("SysML Activity Diagram", m.act)) }; def was = all(); def r = [diagram: made, lanes: inSession { swim = work(x) }]
  r.returned = swim == null ? "null" : swim.getClass().getSimpleName(); r.shown = nest(x); r.modelKept = all() == was && facts(m) == own; r.lane = laneOf(x, m.Driver) == null ? "none" : laneOf(x, m.Driver).getClass().getSimpleName(); out[k] = r; d = x }
def trial = { Closure work -> def was = nest(d); def f = facts(m); def model = all(); def r = [result: inSession(work), after: nest(d), factsNow: facts(m) == f ? "kept" : facts(m), modelChanged: diff(model, all())]
  if (r.result == "ok") { r.undo = undo() }; r.restored = nest(d) == was && facts(m) == f; return r }
def laneA = laneOf(d, m.Driver); def laneB = laneOf(d, m.Car); def b = read { laneB == null ? null : laneB.getBounds() }; def a = read { laneA == null ? null : laneA.getBounds() }
if (a instanceof java.awt.Rectangle && b instanceof java.awt.Rectangle) {
  def inA = P((int) a.x + 40, (int) a.y + 80); def inB = P((int) b.x + 40, (int) b.y + 80); def steer = null
  out.intoItsLane = inSession { steer = pem.createShapeElement(m.nodes.steer, laneA, false, inA) }; out.steerIs = [nest(d), facts(m)]
  out.intoAnotherLane = trial { pem.createShapeElement(m.nodes.roll, laneA, false, P((int) inA.x, (int) inA.y + 100)) }
  out.withoutPartition = trial { pem.createShapeElement(m.nodes.free, laneB, false, inB) }
  out.onTheDiagramOverALane = trial { pem.createShapeElement(m.nodes.free, d, false, inB) }
  out.movedOver = trial { pem.movePresentationElement(steer, inB) }
  out.movedIntoAnother = trial { pem.movePresentationElement(steer, laneB, inB, false) }
  out.movedOut = trial { pem.movePresentationElement(steer, d, P(1200, 900), false) }
  out.partitionChangedInTheModel = trial { m.nodes.steer.getInPartition().clear(); m.nodes.steer.getInPartition().add(m.Car) }
  out.layout = trial { com.nomagic.magicdraw.uml.symbols.layout.Layouting.layout(d) }
  out.moveOneLane = trial { pem.movePresentationElement(laneB, P((int) b.x + 300, (int) b.y)) }
  out.removeOneLane = trial { pem.deletePresentationElement(laneB) }
  out.deletePartition = trial { mem.removeElement(m.Car) } } else { out.noLanes = [String.valueOf(a), String.valueOf(b)] }"""),
    _probe("P-DGM-037", ("CL-DGM-014",),
           "With one region, a state drawn in its composite state keeps its region. With two, its place may move it to the other one.", BEHAVIOR + r"""
def m = behavior("__probe_dgm037__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def d = null; def on = null; def twin = null; out.draw = inSession { d = open(mem.createDiagram("SysML State Machine Diagram", m.machine)); on = pem.createShapeElement(m.states.On, d, false, P(60, 80)); pem.reshapeShapeElement(on, R(60, 80, 400, 300)) }
def regions = { [m.dim, m.bright, m.fast, m.slow, m.states.Off, m.states.On].collect { x -> [label(x), read { label(x.getOwner()) }] } }
def trial = { Closure work -> def was = nest(d); def own = regions(); def model = tree(m.pkg); def r = [result: inSession(work), after: nest(d), regions: regions() == own ? "kept" : regions(), modelChanged: diff(model, tree(m.pkg))]
  if (r.result == "ok") { r.undo = undo() }; r.restored = nest(d) == was && regions() == own; return r }
out.start = [nest(d), regions()]
out.oneRegion = trial { pem.createShapeElement(m.dim, on, false, P(120, 180)) }
out.foreign = trial { pem.createShapeElement(m.states.Off, on, false, P(120, 180)) }
out.onTheDiagramOver = trial { pem.createShapeElement(m.dim, d, false, P(120, 180)) }
out.offMovedOver = trial { def off = pem.createShapeElement(m.states.Off, d, false, P(600, 80)); pem.movePresentationElement(off, P(150, 200)) }
out.drawTwin = inSession { twin = pem.createShapeElement(m.states.Twin, d, false, P(60, 500)); pem.reshapeShapeElement(twin, R(60, 500, 600, 400)) }; out.twin = nest(d)
out.firstAbove = trial { pem.createShapeElement(m.fast, twin, false, P(120, 560)) }
out.firstBelow = trial { pem.createShapeElement(m.fast, twin, false, P(120, 820)) }
out.secondAbove = trial { pem.createShapeElement(m.slow, twin, false, P(120, 560)) }
out.secondBelow = trial { pem.createShapeElement(m.slow, twin, false, P(120, 820)) }
out.layout = trial { pem.createShapeElement(m.dim, on, false, P(120, 180)); pem.createShapeElement(m.bright, on, false, P(260, 180)); com.nomagic.magicdraw.uml.symbols.layout.Layouting.layout(d) }"""),
    _probe("P-DGM-038", ("CL-DGM-014", "CL-SPC-005"),
           "A use case drawn in its subject's shape keeps its owner and subject. One without that subject gets it or not, which is recorded. A lifeline "
           "keeps what it represents when it is drawn.", BEHAVIOR + r"""
def m = behavior("__probe_dgm038__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def d = null; def shop = null; out.draw = inSession { d = open(mem.createDiagram("SysML Use Case Diagram", m.pkg)); shop = pem.createShapeElement(m.cases.Shop, d, false, P(60, 80)); pem.reshapeShapeElement(shop, R(60, 80, 400, 300)) }
def trial = { Object dpe, Closure work -> def was = nest(dpe); def f = facts(m); def model = tree(m.pkg); def r = [result: inSession(work), after: nest(dpe), factsNow: facts(m) == f ? "kept" : facts(m), modelChanged: diff(model, tree(m.pkg))]
  if (r.result == "ok") { r.undo = undo() }; r.restored = nest(dpe) == was && facts(m) == f; return r }
out.start = facts(m)
out.withSubject = trial(d) { pem.createShapeElement(m.cases.Buy, shop, false, P(150, 180)) }
out.withoutSubject = trial(d) { pem.createShapeElement(m.cases.Pay, shop, false, P(150, 180)) }
out.onTheDiagramOver = trial(d) { pem.createShapeElement(m.cases.Pay, d, false, P(150, 180)) }
out.movedOver = trial(d) { def v = pem.createShapeElement(m.cases.Pay, d, false, P(700, 80)); pem.movePresentationElement(v, P(150, 180)) }
out.movedOut = trial(d) { def v = pem.createShapeElement(m.cases.Buy, shop, false, P(150, 180)); pem.movePresentationElement(v, d, P(700, 80), false) }
def s = null; out.sequence = inSession { s = open(mem.createDiagram("SysML Sequence Diagram", m.talk)) }
out.lifelines = trial(s) { pem.createShapeElement(m.lines.client, s, false, P(100, 60)); pem.createShapeElement(m.lines.server, s, false, P(400, 200)) }
out.lifelineMoved = trial(s) { def v = pem.createShapeElement(m.lines.client, s, false, P(100, 60)); pem.movePresentationElement(v, P(300, 250)) }"""),
    _probe("P-DGM-039", ("CL-ELM-005",),
           "createSequenceMessage draws a message on a diagram that is not open, and makes its ends in the model by itself. Undo takes back both.", BEHAVIOR + r"""
def m = behavior("__probe_dgm039__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def d = null; def a = null; def b = null; out.draw = inSession { d = open(mem.createDiagram("SysML Sequence Diagram", m.talk)); a = pem.createShapeElement(m.lines.client, d, false, P(100, 60)); b = pem.createShapeElement(m.lines.server, d, false, P(400, 60)) }
def screen = read { project.getActiveDiagram() }; def sorts = com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.MessageSortEnum
def was = nest(d); def model = tree(m.talk); def msg = null
def ends = { read { msg == null ? null : [owner: msg.getOwner() == null ? "none" : label(msg.getOwner()), sort: String.valueOf(msg.getMessageSort()), send: msg.getSendEvent() == null ? "none" : label(msg.getSendEvent()), receive: msg.getReceiveEvent() == null ? "none" : label(msg.getReceiveEvent())] } }
out.start = [was, model]
out.message = inSession { msg = ef.createMessageInstance(); msg.setName("call"); mem.addElement(msg, m.talk); pem.createSequenceMessage(msg, sorts.SYNCHCALL, a, b, false, 0, null, 40) }
out.shown = nest(d); out.added = diff(model, tree(m.talk)); out.ends = ends(); out.stillNotOpened = read { def now = project.getActiveDiagram(); now == null ? screen == null : now.is(screen) }
out.undo = undo(); out.restored = [nest(d) == was, tree(m.talk) == model]"""),
    # ---- what the live run of 2026-12-30 left open: other parents for a move, and what an undo leaves different ----
    _probe("P-DGM-040", ("CL-DGM-011", "CL-DGM-012", "CL-DGM-014", "CL-DGM-015"),
           "A shape leaves a package's shape, or a lane, when the new parent is the container that holds the diagram's own shapes, not the diagram. "
           "The model stays as it is. What differs in the drawing after an undo is listed.", FLAT + r"""
def m = behavior("__probe_dgm040__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def pd = null; def v = [:]; def inner = null; def deep = null; def side = null
out.drawPackage = inSession { inner = add("Package", "Inner", m.pkg); side = add("Package", "Side", m.pkg); deep = makeBlock("Deep", inner); pd = open(mem.createDiagram("SysML Package Diagram", m.pkg))
  v.inner = pem.createShapeElement(inner, pd, false, P(60, 60)); pem.reshapeShapeElement(v.inner, R(60, 60, 400, 300)); v.side = pem.createShapeElement(side, pd, false, P(60, 500)); pem.reshapeShapeElement(v.side, R(60, 500, 400, 300)); v.deep = pem.createShapeElement(deep, v.inner, false, P(120, 160)) }
def trial = { Object dpe, Object watched, Closure work -> def was = flat(dpe); def f = facts(m); def own = label(deep.getOwner()); def model = tree(m.pkg)
  def r = [result: inSession(work), shapes: things(dpe), parent: watched == null ? null : over(watched), modelKept: facts(m) == f && label(deep.getOwner()) == own && tree(m.pkg) == model]
  if (r.result == "ok") { r.undo = undo() }; r.leftByUndo = diff(was, flat(dpe)); r.modelRestored = facts(m) == f && label(deep.getOwner()) == own && tree(m.pkg) == model; return r }
out.start = things(pd); out.holder = [show(read { v.inner.getParent() }), over(v.deep)]
out.nothing = trial(pd, null) { }
out.toTheHolder = trial(pd, v.deep) { pem.movePresentationElement(v.deep, v.inner.getParent(), P(700, 400), false) }
out.toAnotherPackage = trial(pd, v.deep) { pem.movePresentationElement(v.deep, v.side, P(120, 600), false) }
out.removedAndDrawnAgain = trial(pd, null) { pem.deletePresentationElement(v.deep); pem.createShapeElement(deep, pd, false, P(700, 400)) }
def d = null; def swim = null; def steer = null; def free = null
out.drawLanes = inSession { d = open(mem.createDiagram("SysML Activity Diagram", m.act)); swim = pem.createSwimlane([], [m.Driver, m.Car], d) }
def lane = { Object part -> def found = null; def w; w = { Object pe -> pe.getPresentationElements().each { c -> if (found == null && c.getElement() != null && c.getElement().is(part)) { found = c }; w(c) } }; read { w(d) }; return found }
def cells = { read { swim.getPresentationElements().findAll { it.getClass().getSimpleName() == "SwimlaneCellView" }.sort { it.getBounds().x } } }
out.resizeLanes = inSession { pem.reshapeShapeElement(swim, R(5, 5, 600, 400)) }; out.lanes = things(d) + cells().collect { String.valueOf(bounds(it)) }
out.drawNodes = inSession { steer = pem.createShapeElement(m.nodes.steer, lane(m.Driver), false, P(45, 85)); free = pem.createShapeElement(m.nodes.free, d, false, P(900, 80)) }; out.nodes = [things(d), over(steer), over(free)]
out.laneToHolder = trial(d, steer) { pem.movePresentationElement(steer, free.getParent(), P(900, 200), false) }
out.laneToCell = trial(d, steer) { pem.movePresentationElement(steer, cells()[1], P(400, 85), false) }
out.holderToLane = trial(d, free) { pem.movePresentationElement(free, lane(m.Car), P(400, 85), false) }
out.holderToCell = trial(d, free) { pem.movePresentationElement(free, cells()[1], P(400, 85), false) }
out.drawnInCell = trial(d, null) { v.roll = pem.createShapeElement(m.nodes.roll, cells()[1], false, P(400, 85)) }
out.removedAndDrawnInLane = trial(d, null) { pem.deletePresentationElement(steer); pem.createShapeElement(m.nodes.steer, lane(m.Car), false, P(400, 85)) }
out.layout = trial(d, steer) { com.nomagic.magicdraw.uml.symbols.layout.Layouting.layout(d) }
out.removeLane = trial(d, null) { pem.deletePresentationElement(lane(m.Car)) }
out.removeSwimlane = trial(d, null) { pem.deletePresentationElement(swim) }
out.resizeAgain = trial(d, steer) { pem.reshapeShapeElement(swim, R(5, 5, 300, 200)) }"""),
    _probe("P-DGM-041", ("CL-DGM-014", "CL-ELM-003"),
           "A state drawn into the shape of its own region keeps that region, also when its state has two. A pin comes with its action and can be removed. "
           "Deleting a partition takes the nodes in it, also those in inner partitions, and the flows of those nodes.", FLAT + r"""
def m = behavior("__probe_dgm041__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def d = null; def twin = null; out.draw = inSession { d = open(mem.createDiagram("SysML State Machine Diagram", m.machine)); twin = pem.createShapeElement(m.states.Twin, d, false, P(60, 80)); pem.reshapeShapeElement(twin, R(60, 80, 600, 400)) }
def regionShape = { Object region -> def found = null; def w; w = { Object pe -> pe.getPresentationElements().each { c -> if (found == null && c.getClass().getSimpleName() == "RegionView" && c.getElement() != null && c.getElement().is(region)) { found = c }; w(c) } }; read { w(d) }; return found }
def places = { [fast: read { label(m.fast.getOwner()) }, slow: read { label(m.slow.getOwner()) }] }
out.start = [things(d), places()]
out.inTheirOwn = inSession { pem.createShapeElement(m.fast, regionShape(m.fast.getOwner()), false, P(120, 130)); pem.createShapeElement(m.slow, regionShape(m.slow.getOwner()), false, P(120, 330)) }
out.inTheirOwnAre = [things(d), places()]; out.undoStates = undo(); out.placesAfterUndo = places()
def a = null; def steer = null; out.drawAction = inSession { a = open(mem.createDiagram("SysML Activity Diagram", m.act)); steer = pem.createShapeElement(m.nodes.steer, a, false, P(60, 80)) }; out.pinComesAlong = things(a)
def again = null; out.pinAgain = inSession { again = pem.createShapeElement(m.pin, steer, false, P(100, 90)) }; out.pinAgainIs = [things(a), again == null ? "nothing" : show(again), again == null ? null : over(again)]; out.undoPin = undo(); out.afterUndo = things(a)
def pinShape = read { steer.getPresentationElements().find { it.getElement() != null && it.getElement().is(m.pin) } }
if (pinShape != null && !(pinShape instanceof String)) { out.removePin = inSession { pem.deletePresentationElement(pinShape) }; out.pinRemoved = things(a); out.pinDrawn = inSession { pem.createShapeElement(m.pin, steer, false, P(100, 90)) }; out.pinDrawnIs = things(a) }
out.nestPartitions = inSession { m.sub = add("ActivityPartition", "Wheels", m.Car); m.inSub = add("OpaqueAction", "spin", m.act); m.inSub.getInPartition().add(m.sub); m.both = add("OpaqueAction", "both", m.act); m.both.getInPartition().add(m.Car); m.both.getInPartition().add(m.Driver)
  def f = ef.createControlFlowInstance(); f.setName("steer to roll"); mem.addElement(f, m.act); f.setSource(m.nodes.steer); f.setTarget(m.nodes.roll) }
def model = tree(m.pkg)
[Car: m.Car, Wheels: m.sub].each { n, part -> def r = [result: inSession { mem.removeElement(part) }]; r.changed = diff(model, tree(m.pkg)); r.bothIsIn = read { m.both.getInPartition().collect { label(it) } }; r.undo = undo(); r.restored = tree(m.pkg) == model; out["delete " + n] = r }
out.deleteNodeOnly = [inSession { mem.removeElement(m.nodes.roll) }, diff(model, tree(m.pkg)), undo(), tree(m.pkg) == model]"""),
    _probe("P-DGM-042", ("CL-DGM-014", "CL-DGM-015", "CL-ELM-003"),
           "A pin made after its action was drawn appears by itself or not, which is recorded. A flow in a partition goes with it or stays. A state or a "
           "use case leaves an outer shape through the diagram's container. A move into another lane's cell puts the node into that partition.", FLAT + r"""
def m = behavior("__probe_dgm042__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def trial = { Object dpe, Closure work -> def f = facts(m); def model = tree(m.pkg); def was = flat(dpe); def r = [result: inSession(work), shapes: things(dpe)]
  def now = facts(m); r.factsChanged = f.keySet().findAll { f[it] != now[it] }.collect { k -> [k, now[k].findAll { !f[k].contains(it) }] }; r.model = diff(model, tree(m.pkg)); if (r.result == "ok") { r.undo = undo() }; r.leftByUndo = diff(was, flat(dpe)); return r }
def a = null; def steer = null; def roll = null; def swim = null
out.draw = inSession { a = open(mem.createDiagram("SysML Activity Diagram", m.act)); steer = pem.createShapeElement(m.nodes.steer, a, false, P(60, 80)); roll = pem.createShapeElement(m.nodes.roll, a, false, P(400, 80)) }
out.laterPin = trial(a) { add("InputPin", "late", m.nodes.roll) }
out.laterPinDrawn = trial(a) { def p = add("InputPin", "late", m.nodes.roll); pem.createShapeElement(p, roll, false, P(410, 110)) }
out.flowToAPin = trial(a) { def p = add("InputPin", "late", m.nodes.roll); def f = ef.createObjectFlowInstance(); f.setName("carry"); mem.addElement(f, m.act); f.setSource(m.pin); f.setTarget(p)
  def view = { Object s, Object e -> s.getPresentationElements().find { it.getElement() != null && it.getElement().is(e) } }; out.pinShapes = [view(steer, m.pin) != null, view(roll, p) != null]; if (view(roll, p) != null) { pem.createPathElement(f, view(steer, m.pin), view(roll, p)) } }
out.flowInAPartition = trial(a) { m.flow.getInPartition().add(m.Car); mem.removeElement(m.Car) }
out.flowInAPartitionOnly = trial(a) { m.nodes.roll.getInPartition().clear(); m.flow.getInPartition().add(m.Car); mem.removeElement(m.Car) }
def d = null; def on = null; def dim = null; out.drawStates = inSession { d = open(mem.createDiagram("SysML State Machine Diagram", m.machine)); on = pem.createShapeElement(m.states.On, d, false, P(60, 80)); pem.reshapeShapeElement(on, R(60, 80, 400, 300)); dim = pem.createShapeElement(m.dim, on, false, P(120, 180)) }
out.stateOut = trial(d) { pem.movePresentationElement(dim, on.getParent(), P(600, 80), false) }
def u = null; def shop = null; def buy = null; out.drawCases = inSession { u = open(mem.createDiagram("SysML Use Case Diagram", m.pkg)); shop = pem.createShapeElement(m.cases.Shop, u, false, P(60, 80)); pem.reshapeShapeElement(shop, R(60, 80, 400, 300)); buy = pem.createShapeElement(m.cases.Buy, shop, false, P(150, 180)) }
out.caseOut = trial(u) { pem.movePresentationElement(buy, shop.getParent(), P(700, 80), false) }
def pay = null; out.drawPay = inSession { pay = pem.createShapeElement(m.cases.Pay, u, false, P(700, 200)) }
out.caseIn = trial(u) { pem.movePresentationElement(pay, shop, P(150, 250), false) }
def l = null; def node = null; out.drawLanes = inSession { l = open(mem.createDiagram("SysML Activity Diagram", m.act)); swim = pem.createSwimlane([], [m.Driver, m.Car], l); pem.reshapeShapeElement(swim, R(5, 5, 600, 400)); node = pem.createShapeElement(m.nodes.free, l, false, P(900, 80)) }
def cell = { read { swim.getPresentationElements().findAll { it.getClass().getSimpleName() == "SwimlaneCellView" }.sort { it.getBounds().x }[1] } }
out.intoACell = trial(l) { pem.movePresentationElement(node, cell(), P(400, 85), false) }
out.wholeSwimlane = trial(l) { pem.movePresentationElement(swim, P(100, 200)) }"""),
    _probe("P-DGM-043", ("CL-DGM-006", "CL-DGM-012", "CL-DGM-014", "CL-DGM-015"),
           "A swimlane made and resized in one session has lanes of equal width and the height asked for. A node drawn deep in a lane, moved within it, or moved "
           "with its pins lands where it was asked to. A state goes in and out of a state's shape without changing its region, and in only through the shape of that region. A lifeline moves sideways only.", FLAT + r"""
def m = behavior("__probe_dgm043__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def trial = { Object dpe, Object watched, Closure work -> def f = facts(m); def model = tree(m.pkg); def was = flat(dpe); def r = [result: inSession(work), shapes: things(dpe)]
  if (watched != null) { r.parent = over(watched) }; r.modelKept = facts(m) == f && tree(m.pkg) == model; if (r.result == "ok") { r.undo = undo() }; r.leftByUndo = diff(was, flat(dpe)); return r }
def parts = { Object swim -> read { swim.getPresentationElements().collect { c -> [c.getClass().getSimpleName(), show(c), bounds(c)] }.sort { String.valueOf(it) } } }
def make = { boolean upright, int w, int h -> def r = [:]; r.result = inSession { r.d = open(mem.createDiagram("SysML Activity Diagram", m.act)); def both = [m.Driver, m.Car]; r.swim = pem.createSwimlane(upright ? [] : both, upright ? both : [], r.d); pem.reshapeShapeElement(r.swim, R(5, 5, w, h)) }; return r }
def up = make(true, 400, 600); out.upright = [up.result, bounds(up.swim), parts(up.swim)]
def flatLanes = make(false, 600, 400); out.lying = [flatLanes.result, bounds(flatLanes.swim), parts(flatLanes.swim)]
def header = { Object s, Object part -> read { s.getPresentationElements().find { it.getClass().getSimpleName() == "SwimlaneHeaderView" && it.getElement().is(part) } } }
def cellOf = { Object s, Object part -> read { def h = header(s, part).getBounds(); s.getPresentationElements().find { it.getClass().getSimpleName() == "SwimlaneCellView" && (it.getBounds().x == h.x && it.getBounds().width == h.width || it.getBounds().y == h.y && it.getBounds().height == h.height) } } }
out.cells = [read { cellOf(up.swim, m.Car).getBounds().toString() }, read { cellOf(flatLanes.swim, m.Car).getBounds().toString() }]
def steer = null; def roll = null; def free = null
out.drawNodes = inSession { steer = pem.createShapeElement(m.nodes.steer, header(up.swim, m.Driver), false, P(45, 300)); roll = pem.createShapeElement(m.nodes.roll, header(up.swim, m.Car), false, P(250, 500)) }; out.nodes = [things(up.d), over(steer), over(roll)]
out.resizedNew = trial(up.d, null) { def s = pem.createShapeElement(m.nodes.start, header(up.swim, m.Driver), false, P(45, 100)); pem.reshapeShapeElement(s, R(45, 100, 60, 40)) }
out.movedInLane = trial(up.d, steer) { pem.reshapeShapeElement(steer, R(60, 420, 120, 50)) }
out.toOwnCell = trial(up.d, steer) { pem.movePresentationElement(steer, cellOf(up.swim, m.Driver), P(60, 420), false) }
out.outOfLane = trial(up.d, steer) { pem.movePresentationElement(steer, up.swim.getParent(), P(700, 100), false) }
out.flowInLane = trial(up.d, null) { def s = pem.createShapeElement(m.nodes.start, header(up.swim, m.Driver), false, P(45, 100)); pem.createPathElement(m.flow, s, steer) }
out.lying2 = trial(flatLanes.d, null) { pem.createShapeElement(m.nodes.roll, header(flatLanes.swim, m.Car), false, P(300, 300)) }
def d = null; def on = null; def dim = null; def off = null; out.drawStates = inSession { d = open(mem.createDiagram("SysML State Machine Diagram", m.machine)); on = pem.createShapeElement(m.states.On, d, false, P(60, 80)); pem.reshapeShapeElement(on, R(60, 80, 400, 300)); dim = pem.createShapeElement(m.dim, on, false, P(120, 180)); off = pem.createShapeElement(m.states.Off, d, false, P(600, 80)) }
out.states = [things(d), over(dim)]
out.stateMoved = trial(d, dim) { pem.reshapeShapeElement(dim, R(200, 250, 120, 60)) }
out.outerMoved = trial(d, dim) { pem.reshapeShapeElement(on, R(100, 100, 420, 320)) }
out.stateOut = trial(d, dim) { pem.movePresentationElement(dim, on.getParent(), P(600, 300), false) }
out.outAndIn = [inSession { pem.movePresentationElement(dim, on.getParent(), P(600, 300), false) }, trial(d, dim) { pem.movePresentationElement(dim, on, P(150, 200), false) }]
def region = read { def found = null; def w; w = { Object pe -> pe.getPresentationElements().each { c -> if (found == null && c.getClass().getSimpleName() == "RegionView") { found = c }; w(c) } }; w(on); found }
out.intoTheRegion = trial(d, dim) { pem.movePresentationElement(dim, region, P(150, 200), false) }
out.foreignIntoTheRegion = trial(d, off) { pem.movePresentationElement(off, region, P(250, 250), false) }
def s = null; def client = null; def server = null; out.drawLifelines = inSession { s = open(mem.createDiagram("SysML Sequence Diagram", m.talk)); client = pem.createShapeElement(m.lines.client, s, false, P(100, 200)); server = pem.createShapeElement(m.lines.server, s, false, P(300, 90)) }; out.lifelines = things(s)
out.lifelineMoved = trial(s, client) { pem.reshapeShapeElement(client, R(500, 300, 90, 60)) }
def a = null; def one = null; out.drawAlone = inSession { a = open(mem.createDiagram("SysML Activity Diagram", m.act)); one = pem.createSwimlane([], [m.Car], a); pem.reshapeShapeElement(one, R(5, 5, 200, 600)) }
out.deleteOnlyLane = trial(a, null) { mem.removeElement(m.Car) }"""),
    _probe("P-DGM-044", ("CL-DGM-006", "CL-DGM-014", "CL-DGM-015", "CL-SPC-005"),
           "A node in two partitions keeps both when its shape goes from one lane's cell to the other's and out again only if they are put back in the same session. A lifeline's x is rounded to the grid, "
           "and other lifelines may shift too. An action with a pin on its left border goes exactly where it was asked to when the pin is allowed for.", FLAT + r"""
def m = behavior("__probe_dgm044__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def lanesOf = { read { m.nodes.free.getInPartition().collect { label(it) }.sort() } }
def d = null; def swim = null; def free = null
out.both = inSession { m.nodes.free.getInPartition().add(m.Driver); m.nodes.free.getInPartition().add(m.Car) }
out.draw = inSession { d = open(mem.createDiagram("SysML Activity Diagram", m.act)); swim = pem.createSwimlane([], [m.Driver, m.Car], d); pem.reshapeShapeElement(swim, R(5, 5, 400, 600)) }
def cells = { read { swim.getPresentationElements().findAll { it.getClass().getSimpleName() == "SwimlaneCellView" }.sort { it.getBounds().x } } }
def header = { Object part -> read { swim.getPresentationElements().find { it.getClass().getSimpleName() == "SwimlaneHeaderView" && it.getElement().is(part) } } }
out.drawNode = inSession { free = pem.createShapeElement(m.nodes.free, header(m.Driver), false, P(40, 200)) }; out.start = [lanesOf(), over(free), bounds(free)]
def step = { String n, Closure work -> out[n] = [inSession(work), lanesOf(), over(free), bounds(free)] }
step("toCarsCell") { pem.movePresentationElement(free, cells()[1], P(250, 300), false) }
step("toDriversCell") { pem.movePresentationElement(free, cells()[0], P(40, 300), false) }
step("out") { pem.movePresentationElement(free, swim.getParent(), P(700, 300), false) }
step("inAgain") { pem.movePresentationElement(free, cells()[1], P(250, 300), false) }
out.undos = (1..4).collect { [undo(), lanesOf(), bounds(free)] }
def keeping = { Closure work -> { -> def was = new ArrayList(m.nodes.free.getInPartition()); work(); def now = m.nodes.free.getInPartition(); (new ArrayList(now) - was).each { now.remove(it) }; was.each { if (!now.contains(it)) { now.add(it) } } } }
step("keptToCarsCell", keeping { pem.movePresentationElement(free, cells()[1], P(250, 300), false) }); step("keptToDriversCell", keeping { pem.movePresentationElement(free, cells()[0], P(40, 300), false) })
step("movedInTheCell") { pem.reshapeShapeElement(free, R(60, 400, 120, 40)) }
step("keptOut", keeping { pem.movePresentationElement(free, swim.getParent(), P(700, 300), false) }); step("keptInAgain", keeping { pem.movePresentationElement(free, cells()[1], P(250, 300), false) })
out.keptUndos = (1..5).collect { [undo(), lanesOf(), bounds(free)] }
out.cancelled = [cancelled { keeping { pem.movePresentationElement(free, cells()[1], P(250, 300), false) }.call() }, lanesOf(), over(free), bounds(free)]
out.drawAll = [inSession { pem.movePresentationElement(free, cells()[1], P(250, 300), false) }, lanesOf()]
out.removeNode = [inSession { pem.deletePresentationElement(free) }, things(d), lanesOf()]
def s = null; def client = null; def server = null; def third = null
def lines = { things(s).findAll { it.contains("SequenceLifelineView") } }
out.first = [inSession { s = open(mem.createDiagram("SysML Sequence Diagram", m.talk)); client = pem.createShapeElement(m.lines.client, s, false, P(100, 80)) }, lines()]
out.second = [inSession { server = pem.createShapeElement(m.lines.server, s, false, P(300, 80)) }, lines()]
[100, 101, 104, 105, 300, 500, 503].each { x -> out["clientTo" + x] = [inSession { def b = client.getBounds(); pem.reshapeShapeElement(client, R(x, 75, b.width as int, b.height as int)) }, lines()] }
out.wider = [inSession { pem.reshapeShapeElement(client, R(500, 75, 120, 60)) }, lines()]
def a = null; def steer = null; def shapeOfPin = { read { steer.getPresentationElements().find { it.getElement() != null && it.getElement().is(m.pin) } } }
out.pins = [inSession { a = open(mem.createDiagram("SysML Activity Diagram", m.act)); steer = pem.createShapeElement(m.nodes.steer, a, false, P(60, 80)); pem.createSwimlane([], [m.Driver, m.Car], a) }, things(a)]
out.pinLeft = [inSession { pem.reshapeShapeElement(shapeOfPin(), R(50, 90, 12, 12)) }, things(a)]
out.pinAnywhere = [inSession { pem.reshapeShapeElement(shapeOfPin(), R(400, 400, 12, 12)) }, things(a)]
out.pinTop = [inSession { pem.reshapeShapeElement(shapeOfPin(), R(90, 70, 12, 12)) }, things(a)]
def u = null; def shop = null; def buy = null; out.drawCases = inSession { u = open(mem.createDiagram("SysML Use Case Diagram", m.pkg)); shop = pem.createShapeElement(m.cases.Shop, u, false, P(60, 80)); pem.reshapeShapeElement(shop, R(60, 80, 400, 300)); buy = pem.createShapeElement(m.cases.Buy, shop, false, P(150, 180)) }
out.cases = [things(u), over(buy), facts(m).subjects]; out.caseMoved = [inSession { pem.reshapeShapeElement(buy, R(200, 250, 120, 40)) }, things(u), facts(m).subjects]
out.caseRemoved = [inSession { pem.deletePresentationElement(buy) }, things(u), facts(m).subjects]"""),
    _probe("P-DGM-045", ("CL-DGM-003", "CL-DGM-013", "CL-DGM-014"),
           "For the lines of behavior diagrams, Cameo's client is the source of a flow, a Transition, an Include and an Extend, and createPathElement refuses "
           "the other order. A pin is drawn within the session that draws its action. A drawing with inner shapes can be laid out without a change to the model.", FLAT + r"""
def m = behavior("__probe_dgm045__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def helper2 = com.nomagic.uml2.ext.jmi.helpers.ModelHelper; def l = [:]
def join = { Object e, Object owner, Object from, Object to -> mem.addElement(e, owner); e.setSource(from); e.setTarget(to); return e }
out.make = inSession { l.control = m.flow; m.late = add("InputPin", "late", m.nodes.roll); l.object = join(ef.createObjectFlowInstance(), m.act, m.pin, m.late); l.object.setName("carry")
  l.transition = ef.createTransitionInstance(); mem.addElement(l.transition, m.states.Off.getOwner()); l.transition.setSource(m.states.begin); l.transition.setTarget(m.states.Off)
  l.include = ef.createIncludeInstance(); l.include.setIncludingCase(m.cases.Buy); l.include.setAddition(m.cases.Pay); mem.addElement(l.include, m.cases.Buy)
  l.extend = ef.createExtendInstance(); l.extend.setExtension(m.cases.Pay); l.extend.setExtendedCase(m.cases.Buy); mem.addElement(l.extend, m.cases.Pay) }
out.ends = l.collect { k, e -> [k, read { label(helper2.getClientElement(e)) }, read { label(helper2.getSupplierElement(e)) }] }
def v = [:]; def a = null; def s = null; def u = null
out.draw = inSession { a = open(mem.createDiagram("SysML Activity Diagram", m.act)); ["start", "steer", "roll"].eachWithIndex { n, i -> v[n] = pem.createShapeElement(m.nodes[n], a, false, P(60 + 200 * i, 80)) }
  out.pinInSession = read { v.steer.getPresentationElements().find { it.getElement() != null && it.getElement().is(m.pin) } != null }
  s = open(mem.createDiagram("SysML State Machine Diagram", m.machine)); ["begin", "Off"].eachWithIndex { n, i -> v[n] = pem.createShapeElement(m.states[n], s, false, P(60 + 200 * i, 80)) }
  v.On = pem.createShapeElement(m.states.On, s, false, P(60, 200)); pem.reshapeShapeElement(v.On, R(60, 200, 400, 300)); v.Dim = pem.createShapeElement(m.dim, v.On, false, P(120, 280))
  u = open(mem.createDiagram("SysML Use Case Diagram", m.pkg)); ["Buy", "Pay"].eachWithIndex { n, i -> v[n] = pem.createShapeElement(m.cases[n], u, false, P(500, 80 + 200 * i)) } }
def pinOf = { Object action, Object pin -> read { action.getPresentationElements().find { it.getElement() != null && it.getElement().is(pin) } } }
[control: [v.start, v.steer], object: [pinOf(v.steer, m.pin), pinOf(v.roll, m.late)], transition: [v.begin, v.Off], include: [v.Buy, v.Pay], extend: [v.Pay, v.Buy]].each { k, pair ->
  def r = [:]; def made = null; r.other = inSession { made = pem.createPathElement(l[k], pair[1], pair[0]) }; if (r.other == "ok") { r.otherMade = made != null; r.undo = undo() }
  r.sourceAsClient = inSession { made = pem.createPathElement(l[k], pair[0], pair[1]) }; r.is = made == null ? null : [made.getClass().getSimpleName(), read { made.getClient().is(pair[0]) }, read { made.getSupplier().is(pair[1]) }]; out[k] = r }
def model = tree(m.pkg); def f = facts(m); out.beforeLayout = things(s)
out.layout = [inSession { out.laid = com.nomagic.magicdraw.uml.symbols.layout.Layouting.layout(s) }, things(s), over(v.Dim), tree(m.pkg) == model && facts(m) == f]; out.undoLayout = [undo(), things(s) == out.beforeLayout]
out.layoutActions = [inSession { com.nomagic.magicdraw.uml.symbols.layout.Layouting.layout(a) }, things(a), tree(m.pkg) == model && facts(m) == f]"""),
    _probe("P-DGM-046", ("CL-DGM-003", "CL-DGM-004", "CL-DGM-014", "CL-DGM-015"),
           "Records what holds a line on the diagram: the diagram itself, or, when both its ends lie in one swimlane, State, class or part, a view inside that. "
           "Such a line can be bent and removed like any other, and moves to another holder when its ends do, or not.", FLAT + r"""
def m = behavior("__probe_dgm046__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def linesOf = { Object d -> def l = []; def w; w = { Object pe, List at -> pe.getPresentationElements().each { c -> if (isLine(c)) { l.add([show(c), at.take(5)]) }; w(c, [c.getClass().getSimpleName()] + at) } }; read { w(d, []) }; l.sort { String.valueOf(it) } }
def flow = { String n, Object from, Object to -> def f = ef.createControlFlowInstance(); f.setName(n); mem.addElement(f, m.act); f.setSource(from); f.setTarget(to); return f }
def l = [:]; out.make = inSession { m.nodes.call.getInPartition().add(m.Driver); l.same = flow("same", m.nodes.steer, m.nodes.call); l.across = flow("across", m.nodes.steer, m.nodes.roll); l.beside = flow("beside", m.nodes.steer, m.nodes.free)
  l.go = ef.createTransitionInstance(); l.go.setName("go"); mem.addElement(l.go, m.dim.getOwner()); l.go.setSource(m.dim); l.go.setTarget(m.bright)
  l.away = ef.createTransitionInstance(); l.away.setName("away"); mem.addElement(l.away, m.states.Off.getOwner()); l.away.setSource(m.dim); l.away.setTarget(m.states.Off)
  l.include = ef.createIncludeInstance(); l.include.setName("include"); l.include.setIncludingCase(m.cases.Buy); l.include.setAddition(m.cases.Pay); mem.addElement(l.include, m.cases.Buy); m.cases.Pay.getSubject().add(m.cases.Shop) }
def v = [:]; def d = null; def swim = null
def header = { Object part -> read { swim.getPresentationElements().find { it.getClass().getSimpleName() == "SwimlaneHeaderView" && it.getElement().is(part) } } }
out.draw = inSession { d = open(mem.createDiagram("SysML Activity Diagram", m.act)); swim = pem.createSwimlane([], [m.Driver, m.Car], d); pem.reshapeShapeElement(swim, R(5, 5, 400, 600)) }
out.nodes = inSession { v.steer = pem.createShapeElement(m.nodes.steer, header(m.Driver), false, P(40, 100)); v.call = pem.createShapeElement(m.nodes.call, header(m.Driver), false, P(40, 300)); v.roll = pem.createShapeElement(m.nodes.roll, header(m.Car), false, P(250, 200)); v.free = pem.createShapeElement(m.nodes.free, d, false, P(700, 200)) }
def model = tree(m.pkg)
out.flows = [inSession { v.same = pem.createPathElement(l.same, v.steer, v.call); v.across = pem.createPathElement(l.across, v.steer, v.roll); v.beside = pem.createPathElement(l.beside, v.steer, v.free) }, linesOf(d)]
out.bend = [inSession { route(v.across, [P(300, 120)]) }, line(v.across), undo(), line(v.across)]
out.nodeOut = [inSession { pem.movePresentationElement(v.roll, swim.getParent(), P(700, 400), false); if (!m.nodes.roll.getInPartition().contains(m.Car)) { m.nodes.roll.getInPartition().add(m.Car) } }, linesOf(d), undo(), linesOf(d)]
out.removeLine = [inSession { pem.deletePresentationElement(v.across) }, linesOf(d), undo(), linesOf(d)]
out.removeNode = [inSession { pem.deletePresentationElement(v.steer) }, linesOf(d), undo(), linesOf(d)]
out.modelKept = tree(m.pkg) == model
def s = null; out.states = [inSession { s = open(mem.createDiagram("SysML State Machine Diagram", m.machine)); v.On = pem.createShapeElement(m.states.On, s, false, P(60, 80)); pem.reshapeShapeElement(v.On, R(60, 80, 500, 300)); v.Dim = pem.createShapeElement(m.dim, v.On, false, P(120, 180)); v.Bright = pem.createShapeElement(m.bright, v.On, false, P(350, 180)); v.Off = pem.createShapeElement(m.states.Off, s, false, P(700, 80))
  pem.createPathElement(l.go, v.Dim, v.Bright); pem.createPathElement(l.away, v.Dim, v.Off) }, linesOf(s)]
def u = null; out.cases = [inSession { u = open(mem.createDiagram("SysML Use Case Diagram", m.pkg)); v.shop = pem.createShapeElement(m.cases.Shop, u, false, P(60, 80)); pem.reshapeShapeElement(v.shop, R(60, 80, 500, 300)); v.buy = pem.createShapeElement(m.cases.Buy, v.shop, false, P(100, 180)); v.pay = pem.createShapeElement(m.cases.Pay, v.shop, false, P(350, 180)); pem.createPathElement(l.include, v.buy, v.pay) }, linesOf(u)]
def c = car("__probe_dgm046_car__"); def right = null; def pipe = null; def shaft = null; def i = null
out.parts = [inSession { right = add("Property", "right", c.Axle); right.setType(c.Wheel); right.setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.COMPOSITE)
  def connect = { Object a, Object b, Object owner, String n -> def k = ef.createConnectorInstance(); k.setName(n); k.getEnd().get(0).setRole(a); k.getEnd().get(1).setRole(b); mem.addElement(k, owner); return k }
  pipe = connect(c.left, right, c.Axle, "pipe"); shaft = connect(c.front, c.rear, c.Car, "shaft"); i = open(mem.createDiagram("SysML Internal Block Diagram", c.Car))
  v.front = pem.createShapeElement(c.front, i, false, P(60, 80)); pem.reshapeShapeElement(v.front, R(60, 80, 500, 300)); v.rear = pem.createShapeElement(c.rear, i, false, P(700, 80)); v.left = pem.createShapeElement(c.left, v.front, false, P(100, 180)); v.right = pem.createShapeElement(right, v.front, false, P(350, 180))
  pem.createPathElement(pipe, v.left, v.right); pem.createPathElement(shaft, v.front, v.rear) }, linesOf(i)]
// The same once more, each line in a session of its own, as a plugin makes them: which of them are held elsewhere then?
def again = { Object dpe, Map ends -> def of = { Object e -> def f = null; def w; w = { Object pe -> pe.getPresentationElements().each { x -> if (f == null && isLine(x) && x.getElement() != null && x.getElement().is(e)) { f = x }; w(x) } }; read { w(dpe) }; f }
  def r = [removed: inSession { ends.keySet().each { pem.deletePresentationElement(of(l[it])) } }]; ends.each { k, pair -> r[k] = inSession { pem.createPathElement(l[k], pair[0], pair[1]) } }; r.lines = linesOf(dpe); def t0 = linesOf(dpe)
  r.emptySession = [inSession { }, linesOf(dpe) == t0]; return r }
l.pipe = pipe; l.shaft = shaft
out.statesLater = again(s, [go: [v.Dim, v.Bright], away: [v.Dim, v.Off]]); out.casesLater = again(u, [include: [v.buy, v.pay]]); out.partsLater = again(i, [pipe: [v.left, v.right], shaft: [v.front, v.rear]])
def d2 = null; out.lanesAtOnce = [inSession { d2 = open(mem.createDiagram("SysML Activity Diagram", m.act)); swim = pem.createSwimlane([], [m.Driver, m.Car], d2); pem.reshapeShapeElement(swim, R(5, 5, 400, 600)); def a = pem.createShapeElement(m.nodes.steer, header(m.Driver), false, P(40, 100)); def b = pem.createShapeElement(m.nodes.call, header(m.Driver), false, P(40, 300)); def c2 = pem.createShapeElement(m.nodes.roll, header(m.Car), false, P(250, 200)); pem.createPathElement(l.same, a, b); pem.createPathElement(l.across, a, c2) }, linesOf(d2)]"""),
    _probe("P-DGM-047", ("CL-DGM-004", "CL-DGM-007", "CL-DSP-001", "CL-DSP-002"),
           "A line's labels are shapes in the line, with their text as getName(). One can be moved, resetLabelPositions puts it back, an undo restores both and a "
           "cancel does not. Display settings hide and show them. Records how labels follow a line that is bent, and what hiding does to a label that was moved.", FLAT + r"""
def m = behavior("__probe_dgm047__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def labels = { Object p -> read { p.getPresentationElements().findAll { it.getClass().getSimpleName().startsWith("TextBox") }.collect { [it.getClass().getSimpleName(), it.getName(), bounds(it)] }.sort { String.valueOf(it) } } }
def l = [:]; out.make = inSession { l.go = ef.createTransitionInstance(); l.go.setName("go"); mem.addElement(l.go, m.states.Off.getOwner()); l.go.setSource(m.states.begin); l.go.setTarget(m.states.Off)
  l.include = ef.createIncludeInstance(); l.include.setName("needs"); l.include.setIncludingCase(m.cases.Buy); l.include.setAddition(m.cases.Pay); mem.addElement(l.include, m.cases.Buy); m.flow.setName("begin") }
def v = [:]; def s = null; def u = null; def a = null
out.draw = inSession { s = open(mem.createDiagram("SysML State Machine Diagram", m.machine)); v.begin = pem.createShapeElement(m.states.begin, s, false, P(60, 80)); v.Off = pem.createShapeElement(m.states.Off, s, false, P(460, 80))
  u = open(mem.createDiagram("SysML Use Case Diagram", m.pkg)); v.Buy = pem.createShapeElement(m.cases.Buy, u, false, P(60, 80)); v.Pay = pem.createShapeElement(m.cases.Pay, u, false, P(460, 80)) }
out.lines = inSession { v.go = pem.createPathElement(l.go, v.begin, v.Off); v.include = pem.createPathElement(l.include, v.Buy, v.Pay) }
def model = tree(m.pkg); out.changedModel = []; def check = { if (tree(m.pkg) != model) { out.changedModel.add(it) } }
["go", "include"].each { n -> def p = v[n]; def r = [:]; r.drawn = [labels(p), line(p)]
  def first = { read { p.getPresentationElements().find { it.getClass().getSimpleName() == "TextBoxView" } } }
  def t = first(); if (t == null) { r.none = true; out[n] = r; return }
  def b = t.getBounds(); def there = R((b.x as int) + 40, (b.y as int) + 90, b.width as int, b.height as int)
  r.moved = [inSession { pem.reshapeShapeElement(t, there) }, labels(p)]; r.undone = [undo(), labels(p)]
  r.cancelled = [cancelled { pem.reshapeShapeElement(t, there) }, labels(p)]
  r.reset = [inSession { pem.resetLabelPositions(p) }, labels(p)]
  r.movedAgain = inSession { pem.reshapeShapeElement(first(), there) }
  r.bent = [inSession { route(p, [P(300, 250)]) }, labels(p), line(p)]
  r.resetBent = [inSession { pem.resetLabelPositions(p) }, labels(p)]; r.undoReset = [undo(), labels(p)]
  r.hidden = [inSession { set(p, "SHOW_NAME", false) }, labels(p)]; r.shown = [inSession { set(p, "SHOW_NAME", true) }, labels(p)]
  r.resetTwice = [inSession { pem.resetLabelPositions(p) }, labels(p), inSession { pem.resetLabelPositions(p) }, labels(p)]
  check(n); r.renamed = [inSession { l[n].setName("a much longer name than before") }, labels(p)]
  r.removed = [inSession { pem.deletePresentationElement(first()) }, labels(p), undo(), labels(p)]
  out[n] = r }
out.choices = read { setting(v.include, "SUSPEND_LABEL_AUTO_DISPLAY").getChoice().collect { String.valueOf(it) } }
out.suspended = [read { u.isLabelsAutoDisplaySuspended() }, inSession { set(v.include, "SUSPEND_LABEL_AUTO_DISPLAY", "SUSPEND_LABEL_AUTO_DISPLAY_TRUE") }, labels(v.include), inSession { set(v.include, "SHOW_NAME", false) }, labels(v.include), inSession { set(v.include, "SHOW_NAME", true) }, labels(v.include)]
out.notAChoice = [inSession { set(v.include, "SUSPEND_LABEL_AUTO_DISPLAY", "NO_SUCH_CHOICE") }, read { setting(v.include, "SUSPEND_LABEL_AUTO_DISPLAY").getValue() }, undo()]"""),
    _probe("P-DGM-048", ("CL-DGM-004", "CL-DSP-001", "CL-DSP-002", "CL-REL-008", "CL-REL-009"),
           "A Transition's label shows its trigger and guard, a Connector's its name and what the flows over it convey. Records which display settings hide each, "
           "whether what is hidden comes back at the same place, and the settings that name allocations.", FLAT + r"""
def m = behavior("__probe_dgm048__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def labels = { Object p -> read { p.getPresentationElements().findAll { !(it.getClass().getSimpleName() in ["ConnectorEndView", "RoleView"]) }.collect { [it.getClass().getSimpleName(), it.getName(), bounds(it)] }.sort { String.valueOf(it) } } }
def flags = { Object p -> pem.getPropertyManager(p).getProperties().findAll { it.getValue() instanceof Boolean && it.getID().startsWith("SHOW_") }.collect { [it.getID(), it.getValue()] } }
def each1 = { Object p -> def was = labels(p); def r = [drawn: was]; flags(p).each { id, on -> def x = inSession { set(p, id, !on) }; def now = labels(p); if (x != "ok" || now != was) { r[id + "=" + !on] = [x, now] }; def u = undo(); if (labels(p) != was) { r[id + " undone"] = [u, labels(p)] } }; return r }
def go = null; def s = null; def v = [:]
out.make = inSession { go = ef.createTransitionInstance(); mem.addElement(go, m.states.Off.getOwner()); go.setSource(m.states.Off); go.setTarget(m.states.On)
  def k = ef.createConstraintInstance(); k.setName("k1"); def lit = ef.createLiteralStringInstance(); lit.setValue("key turned"); k.setSpecification(lit); go.setGuard(k) }
out.draw = inSession { s = open(mem.createDiagram("SysML State Machine Diagram", m.machine)); v.Off = pem.createShapeElement(m.states.Off, s, false, P(60, 80)); v.On = pem.createShapeElement(m.states.On, s, false, P(500, 80)) }
out.line = inSession { v.go = pem.createPathElement(go, v.Off, v.On) }; out.transition = each1(v.go)
def c = car("__probe_dgm048_car__"); def pipe = null; def flow = null; def i = null; def fuel = null
out.makeParts = inSession { fuel = add("Signal", "Fuel", c.pkg); pipe = ef.createConnectorInstance(); pipe.setName("pipe"); pipe.getEnd().get(0).setRole(c.front); pipe.getEnd().get(1).setRole(c.rear); mem.addElement(pipe, c.Car)
  flow = ef.createInformationFlowInstance(); flow.setName("supply"); flow.getInformationSource().add(c.front); flow.getInformationTarget().add(c.rear); flow.getConveyed().add(fuel); mem.addElement(flow, c.pkg); flow.getRealizingConnector().add(pipe); helper.addStereotype(flow, st("ItemFlow")) }
out.drawParts = inSession { i = open(mem.createDiagram("SysML Internal Block Diagram", c.Car)); v.front = pem.createShapeElement(c.front, i, false, P(60, 80)); v.rear = pem.createShapeElement(c.rear, i, false, P(500, 80)) }
out.lineParts = inSession { v.pipe = pem.createPathElement(pipe, v.front, v.rear) }; out.connector = each1(v.pipe)
out.allocations = read { pem.getPropertyManager(v.front).getProperties().findAll { (it.getID() + it.getName()) =~ /(?i)alloc/ }.collect { [it.getID(), it.getName(), String.valueOf(it.getValue())] } }
out.afterOthers = [inSession { pem.reshapeShapeElement(v.rear, R(500, 200, 100, 60)) }, labels(v.pipe), inSession { pem.resetLabelPositions(v.pipe) }, labels(v.pipe)]
def block = null; def b = null; out.block = inSession { b = open(mem.createDiagram(BDD, c.pkg)); block = pem.createShapeElement(c.Car, b, false, P(60, 80)) }
out.blockAllocations = read { pem.getPropertyManager(block).getProperties().findAll { (it.getID() + it.getName()) =~ /(?i)alloc/ }.collect { [it.getID(), it.getName(), String.valueOf(it.getValue())] } }
out.compartments = read { pem.getPropertyManager(block).getProperties().findAll { it.getID().startsWith("SUPPRESS_") }.collect { it.getID() + "=" + it.getValue() } }"""),
    # ---- what release 0.1 still assumes ----
    _probe("P-SPC-004", ("CL-SPC-001", "CL-GLB-001"),
           "No new classifier is abstract, whatever its type, and Cameo gives the same Project object every time while the project is open.", r"""
out.created = inSession { def pkg = add("Package", "__probe_spc004__", primaryModel)
  ["Class", "Component", "Node", "Artifact", "DataType", "Enumeration", "PrimitiveType", "Signal", "Interface", "UseCase", "Actor", "Activity", "StateMachine", "Interaction", "Stereotype"].each { t ->
    out[t] = read { add(t, t, pkg).isAbstract() } }
  // With ends, or Cameo's integrity check asks the user about it when the session closes, and everything waits for the answer.
  def ends = ["End1", "End2"].collect { add("Class", it, pkg) }
  def a = ef.createAssociationInstance(); a.setName("Association")
  new ArrayList(a.getMemberEnd()).eachWithIndex { e, i -> e.setType(ends[i]) }
  mem.addElement(a, pkg); out.Association = read { a.isAbstract() } }
def app = com.nomagic.magicdraw.core.Application.getInstance()
out.sameProject = (1..5).every { app.getProject().is(project) }"""),
    _probe("P-DGM-049", ("CL-DGM-009", "CL-DSP-001"),
           "With one shape selected, layout moves only that shape, as the vendor says; with nothing selected it moves them all. Every display "
           "property ID is a constant of Cameo's PropertyID class, so it does not depend on the user's language.", r"""
def ids = Class.forName("com.nomagic.magicdraw.properties.PropertyID").getFields().findAll { it.getType() == String }.collect { f -> f.get(null) } as Set
[one: true, none: false].each { n, some ->
  def s = sceneWithExtra("__probe_dgm049_" + n + "__"); inSession { pem.createShapeElement(s.extra, s.dpe, true, P(110, 60)) }
  s.dpe.setSelected(some ? [s.top] : []); def before = state(s).places
  out[n] = [selected: read { s.dpe.getSelected().collect { show(it) } }, layout: inSession { s.dpe.layout(true) }, places: diff(before, state(s).places), selectedAfter: read { s.dpe.getSelected().collect { show(it) } }]
  if (some) { out.ids = [s.top, s.path, s.dpe].collect { pe -> def all = pe.getPropertyManager().getProperties().collect { String.valueOf(it.getID()) }; [all.size(), all.findAll { !ids.contains(it) }.sort()] } }
}"""),
    _probe("P-DGM-050", ("CL-DGM-003", "CL-LBL-001", "CL-LBL-002", "CL-TXT-001"),
           "A Dependency is drawn like an Allocate: from its client to its supplier, with its name as a label. Resetting the labels of one line in "
           "a session changes no bend of any line and no label of another, and an undo restores it. Records which kinds of line have SHOW_NAME, "
           "and whether replacing a documentation keeps its Comment.", FLAT + r"""
def m = behavior("__probe_dgm050__"); out.build = m.result; if (m.result != "ok") { return __json(out) }
def labels = { Object p -> read { p.getPresentationElements().findAll { it.getClass().getSimpleName().startsWith("TextBox") }.collect { [it.getClass().getSimpleName(), it.getName(), bounds(it)] }.sort { String.valueOf(it) } } }
def e = [:]; out.make = inSession { ["A", "B"].each { e[it] = add("Class", it, m.pkg) }
  ["one", "two"].each { n -> e[n] = ef.createDependencyInstance(); e[n].setName(n); e[n].getClient().add(e.A); e[n].getSupplier().add(e.B); mem.addElement(e[n], m.pkg) }
  com.nomagic.uml2.ext.jmi.helpers.CoreHelper.setComment(e.A, "It  is.") }
def v = [:]; def d = null
out.draw = inSession { d = open(mem.createDiagram(BDD, m.pkg)); v.A = pem.createShapeElement(e.A, d, false, P(60, 80)); v.B = pem.createShapeElement(e.B, d, false, P(500, 80)) }
out.lines = inSession { ["one", "two"].each { v[it] = pem.createPathElement(e[it], v.A, v.B) } }
if (v.one == null || v.two == null) { out.drawn = false; return __json(out) }
def look = { ["one", "two"].collectEntries { [it, [line(v[it]), labels(v[it])]] } }
out.ends = read { [show(v.one.getClient()), show(v.one.getSupplier())] }; out.drawn = look()
out.showName = ["one", "two"].collect { n -> read { def s = setting(v[n], "SHOW_NAME"); s == null ? null : s.getValue() } }
def drag = { n -> def l = read { v[n].getPresentationElements().find { it.getClass().getSimpleName() == "TextBoxView" } }; def b = read { l.getBounds() }; pem.reshapeShapeElement(l, new java.awt.Rectangle((int) b.x + 40, (int) b.y + 90, (int) b.width, (int) b.height)) }
out.drag = [inSession { drag("one"); drag("two") }, look()]
out.reset = [inSession { pem.resetLabelPositions(v.one) }, look()]; out.undone = [undo(), look()]
def note = { read { e.A.getOwnedComment().collect { it.getID() } } }; def was = note()
out.comment = [inSession { com.nomagic.uml2.ext.jmi.helpers.CoreHelper.setComment(e.A, "It is.") }, note() == was, read { com.nomagic.uml2.ext.jmi.helpers.CoreHelper.getComment(e.A) }]"""),
)
