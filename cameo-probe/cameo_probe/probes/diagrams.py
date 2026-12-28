"""Phase 2 probes: relationships and BDDs (contract CL-REL-001, CL-REL-002, CL-DGM-001 to -004).

Every Cameo call under test goes through `attempt` or `read`, so a wrong API name is recorded as
"threw <type>" instead of ending the probe.
"""
from ..model import Probe, Step
from .common import CLEANUP

HELPERS = r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def helper = com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper
def out = [ok: true]
def failure = { Throwable t -> "threw " + t.getClass().getName() }
def attempt = { Closure work -> try { work.call(); return "ok" } catch (Throwable t) { return failure(t) } }
def read = { Closure work -> try { return work.call() } catch (Throwable t) { return failure(t) } }
def label = { Object e -> e == null ? null : (e.eClass().getName() + ":" + (named.isInstance(e) ? e.getName() : "")) }
def tree
tree = { Object e -> def l = [label(e)]; e.getOwnedElement().each { l.addAll(tree(it)) }; return l }
def fail = { Throwable t ->
  try { if (sm.isSessionCreated(project)) { sm.cancelSession(project) } } catch (Throwable ignored) { }
  return __json([ok: false, error: [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]])
}
def makeClass = { String n, Object owner -> def c = ef.createClassInstance(); c.setName(n); mem.addElement(c, owner); return c }
def makeBlock = { String n, Object owner ->
  def c = makeClass(n, owner); helper.addStereotype(c, helper.getStereotype(project, "Block", "SysML")); return c }
def generalize = { Object specific, Object general ->
  def g = ef.createGeneralizationInstance(); g.setSpecific(specific); g.setGeneral(general); mem.addElement(g, specific); return g }
"""

# CL-REL-001 B3, written as the plugin would do it. By UML, the part end is the property typed by the part, it is
# owned by the whole, and it carries the composite aggregation.
COMPOSE = r"""
def compose = { Object whole, Object part, Object owner ->
  def a = ef.createAssociationInstance()
  def ends = new ArrayList(a.getMemberEnd())
  while (ends.size() < 2) { def p = ef.createPropertyInstance(); a.getOwnedEnd().add(p); ends << p }
  ends[0].setType(whole); ends[0].setName("vehicle")
  ends[1].setType(part); ends[1].setName("engine")
  ends[1].setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.COMPOSITE)
  a.setName("A_vehicle_engine")
  mem.addElement(a, owner)
  mem.addElement(ends[1], whole)
  return [association: a, wholeEnd: ends[0], partEnd: ends[1]]
}
"""

NEEDS_SYSML = Step("sysml-present", r"""
def st = null
try { st = com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper.getStereotype(project, "Block", "SysML") }
catch (Throwable t) { return __json([ok: false, reason: "stereotype lookup failed: " + t.getClass().getName()]) }
return __json(st == null ? [ok: false, reason: "run against a SysML project"] : [ok: true])
""")

# Presentation side. Bounds are recorded: they are Cameo's own numbers and must repeat between runs.
DRAW = r"""
def pem = com.nomagic.magicdraw.openapi.uml.PresentationElementsManager.getInstance()
def BDD = "SysML Block Definition Diagram"
def bounds = { Object pe -> read { def b = pe.getBounds(); [b.x as int, b.y as int, b.width as int, b.height as int] } }
def show = { Object pe -> read { pe.getClass().getSimpleName() + " " + label(pe.getElement()) } }
def open = { Object diagram -> def d = project.getDiagram(diagram); d.ensureLoaded(); return d }
"""

PROBES = (
    Probe(
        id="P-REL-001",
        family="diagrams",
        status="reviewed",
        hypothesis=("A Generalization is owned by its specific end, and Cameo accepts or refuses self, cyclic, "
                    "duplicate and cross-metaclass ones. A Composition built with a part property owned by the "
                    "whole keeps its names, ownership and composite aggregation after the session closes "
                    "(CL-REL-001 B2 to B5)."),
        clauses=("CL-REL-001", "CL-REL-002"),
        action=Step("build-relationships", HELPERS + COMPOSE + r"""
try {
  out.endsFromFactory = read { ef.createAssociationInstance().getMemberEnd().size() }
  sm.createSession(project, "probe P-REL-001")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_rel001__"); mem.addElement(pkg, primaryModel)
  def vehicle = makeClass("Vehicle", pkg); def car = makeClass("Car", pkg); def engine = makeClass("Engine", pkg)
  def iface = ef.createInterfaceInstance(); iface.setName("I"); mem.addElement(iface, pkg)
  def g = generalize(car, vehicle)
  def c = null
  out.compose = attempt { c = compose(vehicle, engine, pkg) }
  sm.closeSession(project)
  out.generalizationOwner = label(g.getOwner())
  out.tree = tree(pkg)
  if (c != null) {
    out.associationOwner = label(c.association.getOwner())
    out.memberEnds = read { c.association.getMemberEnd().collect { label(it) } }
    out.ownedEnds = read { c.association.getOwnedEnd().collect { label(it) } }
    out.partOwner = label(c.partEnd.getOwner())
    out.aggregation = read { [whole: String.valueOf(c.wholeEnd.getAggregation()), part: String.valueOf(c.partEnd.getAggregation())] }
    out.navigable = read { [whole: c.wholeEnd.isNavigable(), part: c.partEnd.isNavigable()] }
    out.partStereotypes = read { helper.getStereotypes(c.partEnd).collect { it.getName() } }
  }
  // How the plugin could find an element's relationships (CL-REL-002).
  out.generalizationsOfCar = read { car.getGeneralization().size() }
  out.specializationsOfVehicle = read { vehicle.get_generalizationOfGeneral().size() }
  out.typedByEngine = read { engine.get_typedElementOfType().collect { label(it) } }
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        observe=(Step("odd-generalizations", HELPERS + r"""
def pkg = primaryModel.getOwnedElement().find { named.isInstance(it) && it.getName() == "__probe_rel001__" }
def by = { String n -> pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == n } }
// Each in its own cancelled session, so one refusal cannot affect the next.
def tryOne = { Object specific, Object general ->
  def r = "not run"
  sm.createSession(project, "probe P-REL-001 odd")
  try { r = attempt { generalize(specific, general) } } finally { sm.cancelSession(project) }
  return r
}
try {
  out.self = tryOne(by("Vehicle"), by("Vehicle"))
  out.cycle = tryOne(by("Vehicle"), by("Car"))
  out.duplicate = tryOne(by("Car"), by("Vehicle"))
  out.classToInterface = tryOne(by("Car"), by("I"))
  out.generalizationsOfCarAfter = by("Car").getGeneralization().size()
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-REL-002",
        family="diagrams",
        status="reviewed",
        hypothesis=("Records what else Cameo removes when one piece of a Composition is deleted: the part's class, "
                    "the whole's class, the association, or the part property (CL-ELM-003 B3). Each deletion runs "
                    "in its own session, which is then cancelled."),
        clauses=("CL-ELM-003", "CL-REL-001"),
        setup=(Step("build-composition", HELPERS + COMPOSE + r"""
try {
  sm.createSession(project, "probe P-REL-002 setup")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_rel002__"); mem.addElement(pkg, primaryModel)
  compose(makeClass("Vehicle", pkg), makeClass("Engine", pkg), pkg)
  sm.closeSession(project)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),),
        action=Step("delete-each-piece", HELPERS + r"""
def pkg = primaryModel.getOwnedElement().find { named.isInstance(it) && it.getName() == "__probe_rel002__" }
if (pkg == null) { return __json([ok: false, reason: "setup package missing"]) }
def find
find = { Object e, String l -> if (label(e) == l) { return e }; for (k in new ArrayList(e.getOwnedElement())) { def r = find(k, l); if (r != null) { return r } }; return null }
try {
  out.before = tree(pkg)
  out.after = [:]
  ["Class:Engine", "Class:Vehicle", "Association:A_vehicle_engine", "Property:engine"].each { String l ->
    sm.createSession(project, "probe P-REL-002 delete")
    try {
      def r = attempt { mem.removeElement(find(pkg, l)) }
      out.after[l] = r == "ok" ? tree(pkg) : r
    } finally { sm.cancelSession(project) }
  }
  out.restored = tree(pkg) == out.before
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-DGM-001",
        status="reviewed",
        family="diagrams",
        hypothesis=("createDiagram makes a BDD without opening it: the Diagram is an element owned by its parent, "
                    "and getDiagramType gives 'SysML Block Definition Diagram'. Records which parents accept one, "
                    "what an unknown type and a project without SysML do, and whether a cancelled session leaves "
                    "the diagram behind (CL-DGM-001). Since r2 the other parents are tried in closed sessions, with the owner "
                    "the diagram gets, and the active diagram itself is compared. Run it on a UML and on a SysML project."),
        clauses=("CL-DGM-001",),
        action=Step("create-diagrams", HELPERS + DRAW + r"""
def count = { read { project.getDiagrams().size() } }
def active = { read { project.getActiveDiagram() } }
try {
  out.sysml = helper.getStereotype(project, "Block", "SysML") != null
  def countBefore = count(); def activeBefore = active()
  out.activeDiagramBefore = activeBefore == null ? "none" : activeBefore instanceof String ? activeBefore : "some"
  sm.createSession(project, "probe P-DGM-001")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_dgm001__"); mem.addElement(pkg, primaryModel)
  def d = null
  out.inPackage = attempt { d = mem.createDiagram(BDD, pkg); d.setName("Structure") }
  sm.closeSession(project)
  if (d != null) {
    out.element = label(d); out.humanType = read { d.getHumanType() }; out.owner = label(d.getOwner())
    out.type = read { project.getDiagram(d).getDiagramType().getType() }
    out.listed = read { project.getDiagrams().any { it.getDiagram() == d } }
    out.foundById = read { project.getElementByID(d.getID()) == d }
    out.packageTree = tree(pkg)
  }
  def countAfter = count()
  out.added = read { countAfter - countBefore }
  // Everything here runs in one cancelled session.
  sm.createSession(project, "probe P-DGM-001 variants")
  def cls = makeClass("C", pkg)
  def iface = ef.createInterfaceInstance(); iface.setName("I"); mem.addElement(iface, pkg)
  def act = ef.createActivityInstance(); act.setName("Act"); mem.addElement(act, pkg)
  def sub = ef.createStateMachineInstance(); sub.setName("SM"); mem.addElement(sub, pkg)
  out.otherParents = [Model: attempt { mem.createDiagram(BDD, primaryModel) }, Class: attempt { mem.createDiagram(BDD, cls) },
                      Interface: attempt { mem.createDiagram(BDD, iface) }, Activity: attempt { mem.createDiagram(BDD, act) },
                      StateMachine: attempt { mem.createDiagram(BDD, sub) }]
  if (out.sysml) { out.otherParents.Block = attempt { mem.createDiagram(BDD, makeBlock("B", pkg)) } }
  out.unknownType = read { def x = mem.createDiagram("No Such Diagram", pkg); x == null ? "null" : "made one" }
  sm.cancelSession(project)
  out.countAfterCancelUnchanged = count() == countAfter
  // The same parents for real, a session each. The names let the cleanup find the diagram in the root model.
  def owners = [Model: primaryModel]
  sm.createSession(project, "probe P-DGM-001 parents")
  owners.Class = makeClass("C", pkg)
  [Interface: "I", Activity: "Act", StateMachine: "SM"].each { type, n -> def e = ef."create${type}Instance"(); e.setName(n); mem.addElement(e, pkg); owners[type] = e }
  if (out.sysml) { owners.Block = makeBlock("B", pkg) }
  sm.closeSession(project)
  out.closedParents = owners.collectEntries { k, o ->
    def made = null
    sm.createSession(project, "probe P-DGM-001 parent")
    def r = attempt { made = mem.createDiagram(BDD, o); made.setName("__probe_dgm001_diagram__") }
    if (r != "ok") { sm.cancelSession(project); return [(k): r] }
    sm.closeSession(project)
    return [(k): [owner: read { made.getOwner().is(o) ? "the parent" : label(made.getOwner()) }, type: read { project.getDiagram(made).getDiagramType().getType() }]]
  }
  out.activeDiagramUnchanged = active().is(activeBefore)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-DGM-002",
        status="reviewed",
        family="diagrams",
        hypothesis=("A shape goes exactly where it is put; a requested size is a minimum that Cameo may enlarge; "
                    "bounds do not change after the session closes; a shape's ID is not its element's ID. Records "
                    "the default size, and what a second shape for the same element does (CL-DGM-002)."),
        clauses=("CL-DGM-002",),
        precondition=NEEDS_SYSML,
        action=Step("draw-shapes", HELPERS + DRAW + r"""
try {
  sm.createSession(project, "probe P-DGM-002")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_dgm002__"); mem.addElement(pkg, primaryModel)
  def d = mem.createDiagram(BDD, pkg); d.setName("D")
  def dpe = open(d)
  def shapes = [:]
  def put = { String key, Object element, int x, int y, List size ->
    out["add_" + key] = attempt {
      def s = pem.createShapeElement(element, dpe, true, new java.awt.Point(x, y))
      if (size != null) { pem.reshapeShapeElement(s, new java.awt.Rectangle(x, y, size[0], size[1])) }
      shapes[key] = s
    }
  }
  def a = makeBlock("A", pkg)
  put("default", a, 70, 140, null)
  put("large", makeBlock("Large", pkg), 400, 50, [400, 300])
  put("tiny", makeBlock("Tiny", pkg), 400, 500, [5, 5])
  put("origin", makeBlock("Origin", pkg), 0, 0, null)
  put("longName", makeBlock("A block with a name that is much longer than a default shape", pkg), 900, 50, [100, 60])
  out.boundsInSession = shapes.collectEntries { k, s -> [(k): bounds(s)] }
  out.secondShape = attempt { shapes.second = pem.createShapeElement(a, dpe, true, new java.awt.Point(70, 700)) }
  sm.closeSession(project)
  out.boundsAfterClose = shapes.collectEntries { k, s -> [(k): bounds(s)] }
  out.presentations = read { dpe.getPresentationElements().collect { show(it) }.sort() }
  out.children = read { shapes["default"].getPresentationElements().collect { show(it) } }
  out.shapeIdIsElementId = read { shapes["default"].getID() == a.getID() }
  out.secondIsSameShape = shapes.second == null ? null : read { shapes.second.getID() == shapes["default"].getID() }
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        observe=(Step("read-again", HELPERS + DRAW + r"""
def pkg = primaryModel.getOwnedElement().find { named.isInstance(it) && it.getName() == "__probe_dgm002__" }
def d = pkg.getOwnedElement().find { it.eClass().getName() == "Diagram" }
out.bounds = read { open(d).getPresentationElements().collect { [show(it), bounds(it)] }.sort { String.valueOf(it) } }
return __json(out)
"""),),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-DGM-003",
        family="diagrams",
        status="reviewed",
        hypothesis=("Adding shapes draws no path by itself. createPathElement(relationship, source, target) joins the "
                    "two shapes. Records which end Cameo calls client and supplier when the ends are given in either "
                    "order, for a Generalization and a Composition, and what drawing the same one twice does "
                    "(CL-DGM-003)."),
        clauses=("CL-DGM-003",),
        precondition=NEEDS_SYSML,
        action=Step("draw-paths", HELPERS + COMPOSE + DRAW + r"""
try {
  sm.createSession(project, "probe P-DGM-003")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_dgm003__"); mem.addElement(pkg, primaryModel)
  def vehicle = makeBlock("Vehicle", pkg); def car = makeBlock("Car", pkg); def engine = makeBlock("Engine", pkg)
  def g = generalize(car, vehicle)
  def a = compose(vehicle, engine, pkg).association
  def d = mem.createDiagram(BDD, pkg); d.setName("D")
  def dpe = open(d)
  def at = { Object e, int x, int y -> pem.createShapeElement(e, dpe, true, new java.awt.Point(x, y)) }
  def sv = at(vehicle, 100, 50); def sc = at(car, 100, 300); def se = at(engine, 500, 50)
  sm.closeSession(project)
  out.afterShapesOnly = read { dpe.getPresentationElements().collect { show(it) }.sort() }
  def ends = { Object p -> [client: read { label(p.getClient().getElement()) }, supplier: read { label(p.getSupplier().getElement()) }] }
  def draw = { Object rel, Object s, Object t ->
    def p = null
    sm.createSession(project, "probe P-DGM-003 path")
    def r = attempt { p = pem.createPathElement(rel, s, t) }
    sm.closeSession(project)
    return p == null ? [result: r, path: null] : [result: r, path: show(p), ends: ends(p)]
  }
  out.generalization = draw(g, sc, sv)
  out.composition = draw(a, sv, se)
  out.all = read { dpe.getPresentationElements().collect { show(it) }.sort() }
  out.generalizationAgainSwapped = draw(g, sv, sc)
  out.allAfterSecond = read { dpe.getPresentationElements().collect { show(it) }.sort() }
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-DGM-004",
        family="diagrams",
        status="reviewed",
        hypothesis=("Deleting an element removes its shapes, and the paths attached to them, from every diagram; "
                    "deleting a diagram leaves the model elements it shows (CL-DGM-004 B4, CL-ELM-003 B3)."),
        clauses=("CL-DGM-004", "CL-ELM-003"),
        precondition=NEEDS_SYSML,
        action=Step("delete-shown-elements", HELPERS + DRAW + r"""
try {
  sm.createSession(project, "probe P-DGM-004")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_dgm004__"); mem.addElement(pkg, primaryModel)
  def vehicle = makeBlock("Vehicle", pkg); def car = makeBlock("Car", pkg)
  def g = generalize(car, vehicle)
  def d = mem.createDiagram(BDD, pkg); d.setName("D")
  def dpe = open(d)
  def sv = pem.createShapeElement(vehicle, dpe, true, new java.awt.Point(100, 50))
  def sc = pem.createShapeElement(car, dpe, true, new java.awt.Point(100, 300))
  out.path = attempt { pem.createPathElement(g, sc, sv) }
  sm.closeSession(project)
  def shown = { read { dpe.getPresentationElements().collect { show(it) }.sort() } }
  out.before = shown()
  sm.createSession(project, "probe P-DGM-004 delete element")
  out.deleteVehicle = attempt { mem.removeElement(vehicle) }
  out.shownInSession = shown()
  sm.closeSession(project)
  out.shownAfter = shown()
  sm.createSession(project, "probe P-DGM-004 delete diagram")
  out.deleteDiagram = attempt { mem.removeElement(d) }
  sm.closeSession(project)
  out.treeAfter = tree(pkg)
  out.stillListed = read { project.getDiagrams().any { it.getDiagram() == d } }
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
)
