"""Phase 4a probes: images, moving, routing, removing, layout, display settings and the UI state
(contract CL-DGM-005 to -009, CL-DSP-001 and -002, CL-GUI-001).

As in diagrams.py, every Cameo call under test goes through `attempt` or `read`.
"""
from ..model import Probe, Step
from .common import CLEANUP
from .diagrams import DRAW, HELPERS, NEEDS_SYSML

# Vehicle above Car with the Generalization between them, committed in its own session.
SCENE = HELPERS + DRAW + r"""
def scene = { String name ->
  def r = [:]
  sm.createSession(project, "probe scene")
  r.pkg = ef.createPackageInstance(); r.pkg.setName(name); mem.addElement(r.pkg, primaryModel)
  r.vehicle = makeBlock("Vehicle", r.pkg); r.car = makeBlock("Car", r.pkg)
  r.gen = generalize(r.car, r.vehicle)
  r.diagram = mem.createDiagram(BDD, r.pkg); r.diagram.setName("D")
  r.dpe = open(r.diagram)
  r.top = pem.createShapeElement(r.vehicle, r.dpe, true, new java.awt.Point(100, 50))
  r.bottom = pem.createShapeElement(r.car, r.dpe, true, new java.awt.Point(100, 400))
  r.path = pem.createPathElement(r.gen, r.bottom, r.top)
  sm.closeSession(project)
  return r
}
def inSession = { Closure work ->
  sm.createSession(project, "probe edit")
  def r = attempt(work)
  if (r == "ok") { sm.closeSession(project) } else { sm.cancelSession(project) }
  return r
}
def points = { Object list -> list == null ? null : list.collect { [it.x as int, it.y as int] } }
// Which call gives a path's bend points, and whether it includes the ends, is part of the question.
def bends = { Object p -> [getBreakPoints: read { points(p.getBreakPoints()) }, getAllBreakPoints: read { points(p.getAllBreakPoints()) },
                           clientPoint: read { points([p.getClientPoint()]) }, supplierPoint: read { points([p.getSupplierPoint()]) }] }
"""

PROBES = (
    Probe(
        id="P-DGM-005",
        family="drawing",
        status="reviewed",
        hypothesis=("ImageExporter.export(diagram, false, scale) renders a diagram that is not open, opens nothing, needs no "
                    "session and does not mark the project changed. The image is cropped to its content, and its sides grow "
                    "with the scale. Records an empty diagram's image and whether the size is known before rendering "
                    "(CL-DGM-005)."),
        clauses=("CL-DGM-005",),
        precondition=NEEDS_SYSML,
        action=Step("export", SCENE + r"""
def export = { Object dpe, int scale -> read { def i = com.nomagic.magicdraw.export.image.ImageExporter.export(dpe, false, scale); i == null ? "null" : [i.getWidth(), i.getHeight()] } }
try {
  def s = scene("__probe_dgm005__")
  def dirty = { read { project.isDirty() } }
  out.unopened = read { application.getMainFrame() != null && project.getActiveDiagram() != s.dpe }
  def before = dirty()
  out.size = [25, 100, 200, 400].collectEntries { [(String.valueOf(it)): export(s.dpe, it)] }
  out.dirtyUnchanged = dirty() == before
  out.sessionOpenAfter = sm.isSessionCreated(project)
  out.diagramBounds = bounds(s.dpe)
  out.move = inSession { pem.reshapeShapeElement(s.bottom, new java.awt.Rectangle(1500, 400, 120, 60)) }
  out.sizeAfterMove = export(s.dpe, 100)
  sm.createSession(project, "probe empty")
  def e = mem.createDiagram(BDD, s.pkg); e.setName("Empty")
  sm.closeSession(project)
  out.empty = export(open(e), 100)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-DGM-006",
        family="drawing",
        status="reviewed",
        hypothesis=("reshapeShapeElement moves a shape exactly and leaves the other shapes alone; with the shape's present size it "
                    "keeps that size. Records what happens to an attached path, to a shape dropped on another, and to a size "
                    "below the minimum, and whether a cancelled session restores the drawing (CL-DGM-006)."),
        clauses=("CL-DGM-006",),
        precondition=NEEDS_SYSML,
        action=Step("move", SCENE + r"""
try {
  def s = scene("__probe_dgm006__")
  def now = { [top: bounds(s.top), bottom: bounds(s.bottom), path: bends(s.path)] }
  def to = { Object shape, int x, int y, int w, int h -> inSession { pem.reshapeShapeElement(shape, new java.awt.Rectangle(x, y, w, h)) } }
  out.start = now()
  def b = s.bottom.getBounds()
  out.moved = [to(s.bottom, 700, 90, b.width as int, b.height as int), now()]
  out.resized = [to(s.bottom, 700, 90, 420, 310), now()]
  out.tiny = [to(s.bottom, 700, 90, 5, 5), now()]
  out.ontoTheOther = [to(s.bottom, 110, 60, 40, 30), now()]
  out.parentAfterDrop = read { s.bottom.getParent() == s.dpe }
  out.ownerAfterDrop = label(s.car.getOwner())
  def before = now()
  sm.createSession(project, "probe cancelled move")
  attempt { pem.reshapeShapeElement(s.top, new java.awt.Rectangle(900, 900, 200, 200)) }
  sm.cancelSession(project)
  out.cancelRestores = now() == before
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-DGM-007",
        family="drawing",
        status="reviewed",
        hypothesis=("changePathBreakPoints sets a path's bend points and Cameo keeps them after the session closes. Records in "
                    "which order they are, whether reading them includes the ends, and the path style. "
                    "deletePresentationElement on a shape also removes its paths, and never deletes model elements "
                    "(CL-DGM-007, CL-DGM-008)."),
        clauses=("CL-DGM-007", "CL-DGM-008"),
        precondition=NEEDS_SYSML,
        action=Step("route-and-remove", SCENE + r"""
try {
  def s = scene("__probe_dgm007__")
  def P = { int x, int y -> new java.awt.Point(x, y) }
  out.start = bends(s.path)
  out.bent = [inSession { pem.changePathBreakPoints(s.path, [P(500, 420), P(500, 70)]) }, bends(s.path)]
  out.diagonal = [inSession { pem.changePathBreakPoints(s.path, [P(333, 250)]) }, bends(s.path)]
  out.straight = [inSession { pem.changePathBreakPoints(s.path, []) }, bends(s.path)]
  out.styleProperties = read { s.path.getPropertyManager().getProperties().findAll { String.valueOf(it.getID()).contains("STYLE") }
    .collect { [String.valueOf(it.getID()), String.valueOf(it.getValue())] }.sort { it[0] } }
  out.shapesUntouched = [bounds(s.top), bounds(s.bottom)]
  def shown = { read { s.dpe.getPresentationElements().collect { show(it) }.sort() } }
  out.before = shown()
  out.removePath = [inSession { pem.deletePresentationElement(s.path) }, shown()]
  out.redraw = inSession { s.path = pem.createPathElement(s.gen, s.bottom, s.top) }
  out.removeShape = [inSession { pem.deletePresentationElement(s.bottom) }, shown()]
  out.modelAfter = tree(s.pkg)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-DGM-008",
        family="drawing",
        status="reviewed",
        hypothesis=("layout(true) inside a session arranges a diagram that is not open: overlapping shapes come apart, nothing is "
                    "added or removed, and a cancelled session restores the drawing. Records its return value, also for an empty "
                    "diagram (CL-DGM-009)."),
        clauses=("CL-DGM-009",),
        precondition=NEEDS_SYSML,
        action=Step("layout", SCENE + r"""
try {
  def s = scene("__probe_dgm008__")
  out.overlap = inSession { pem.reshapeShapeElement(s.bottom, new java.awt.Rectangle(100, 50, 120, 60)) }
  def shown = { read { s.dpe.getPresentationElements().collect { show(it) }.sort() } }
  def shownBefore = shown(); def before = [bounds(s.top), bounds(s.bottom)]
  sm.createSession(project, "probe cancelled layout")
  out.returnedInCancelled = read { s.dpe.layout(true) }
  sm.cancelSession(project)
  out.cancelRestores = [bounds(s.top), bounds(s.bottom)] == before
  sm.createSession(project, "probe layout")
  out.returned = read { s.dpe.layout(true) }
  sm.closeSession(project)
  out.after = [top: bounds(s.top), bottom: bounds(s.bottom), path: bends(s.path)]
  out.apart = read { !s.top.getBounds().intersects(s.bottom.getBounds()) }
  out.sameContents = shown() == shownBefore
  sm.createSession(project, "probe empty layout")
  def e = mem.createDiagram(BDD, s.pkg); e.setName("Empty")
  out.emptyReturned = read { open(e).layout(true) }
  sm.closeSession(project)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-DSP-001",
        family="drawing",
        status="reviewed",
        hypothesis=("Every display property of a shape, a path and a diagram has a non-blank ID that is unique on it. Lists them with "
                    "name, class and value type, which decides the setting kinds. A changed clone of the property manager can be "
                    "set back, changes only that shape, and survives the session (CL-DSP-001, CL-DSP-002)."),
        clauses=("CL-DSP-001", "CL-DSP-002"),
        precondition=NEEDS_SYSML,
        action=Step("display-properties", SCENE + r"""
def simple = { Object v -> v == null ? null : v.getClass().getSimpleName() }
def list = { Object pe -> read { pe.getPropertyManager().getProperties().collect { p ->
  [id: String.valueOf(p.getID()), name: read { p.getName() }, property: simple(p), value: simple(read { p.getValue() }),
   choices: read { p.getChoice().collect { String.valueOf(it) } }] }.sort { it.id + "|" + it.name } } }
def unique = { Object l -> l instanceof String ? l : (l.every { it.id != "null" && it.id.trim() } && l.collect { it.id }.toSet().size() == l.size()) }
try {
  def s = scene("__probe_dsp001__")
  out.shape = list(s.top); out.path = list(s.path); out.diagram = list(s.dpe)
  out.idsUnique = [unique(out.shape), unique(out.path), unique(out.diagram)]
  def value = { Object pe, String id -> read { pe.getPropertyManager().getProperties().find { it.getID() == id }.getValue() } }
  def set = { Object pe, String id, Object v -> inSession {
    def m = pe.getPropertyManager().clone(); m.getProperties().find { it.getID() == id }.setValue(v)
    pem.setPresentationElementProperties(pe, m) } }
  def flags = read { s.top.getPropertyManager().getProperties().findAll { it.getValue() instanceof Boolean }.collect { it.getID() }.sort() }
  if (flags instanceof List && flags) {
    def id = flags[0]; def old = value(s.top, id)
    out.flag = [id: id, before: old, set: set(s.top, id, !old), after: value(s.top, id), otherShape: value(s.bottom, id)]
  }
  def colors = read { s.top.getPropertyManager().getProperties().findAll { it.getValue() instanceof java.awt.Color }.collect { it.getID() }.sort() }
  if (colors instanceof List && colors) {
    out.color = [ids: colors, set: set(s.top, colors[0], new java.awt.Color(0x12AB9F)), after: read { Integer.toHexString(value(s.top, colors[0]).getRGB()) }]
  }
  out.boundsAfter = [bounds(s.top), bounds(s.bottom)]
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-GUI-001",
        status="reviewed",
        family="drawing",
        hypothesis=("The active diagram and the selection in it and in the containment tree can be read on the EDT. Creating, moving, "
                    "laying out, exporting and removing change neither. Records only types and counts, never names from the open "
                    "project. Run it once with a diagram open and something selected in it and in the tree (CL-GUI-001)."),
        clauses=("CL-GUI-001",),
        precondition=NEEDS_SYSML,
        action=Step("ui-state", SCENE + r"""
def active = { read { project.getActiveDiagram() } }
def nodes = { read { def n = application.getMainFrame().getBrowser().getContainmentTree().getSelectedNodes(); n == null ? [] : (n as List) } }
def selected = { def a = active(); a == null || a instanceof String ? a : read { a.getSelected() as List } }
def state = { [active(), selected(), read { nodes().collect { it.getUserObject() } }] }
def shape = { Object v -> v == null ? null : v instanceof List ? [count: v.size(), types: v.collect { it == null ? null : it.getClass().getSimpleName() }.toSet().sort()] : v instanceof String ? v : v.getClass().getSimpleName() }
try {
  def before = state()
  out.activeDiagram = shape(before[0]); out.selectedInDiagram = shape(before[1]); out.selectedInTree = shape(before[2])
  def s = scene("__probe_gui001__")
  out.edits = [inSession { pem.reshapeShapeElement(s.top, new java.awt.Rectangle(500, 50, 120, 60)) },
               inSession { s.dpe.layout(true) }, inSession { pem.deletePresentationElement(s.path) },
               attempt { com.nomagic.magicdraw.export.image.ImageExporter.export(s.dpe, false, 100) }]
  out.unchanged = state() == before
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
)
