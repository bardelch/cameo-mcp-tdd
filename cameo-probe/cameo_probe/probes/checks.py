"""Phase 5 probes: traces, activity flows and native validation (contract CL-REL-003, CL-REL-004, CL-VAL-001, -002).

As in diagrams.py, every Cameo call under test goes through `attempt` or `read`.
"""
from ..model import Probe, Step
from .common import CLEANUP
from .diagrams import HELPERS, NEEDS_SYSML

VALIDATION = r"""
def finder = { String qualified -> com.nomagic.magicdraw.uml.Finder.byQualifiedName().find(project, qualified) }
def path = { Object e -> def l = []; def x = e
  while (x != null && x != primaryModel && l.size() < 20) { l.add(0, named.isInstance(x) ? x.getName() : "?"); x = x.getOwner() }; return l.join("::") }
"""

PROBES = (
    Probe(
        id="P-REL-003",
        family="checks",
        status="reviewed",
        hypothesis=("Satisfy, Verify, DeriveReqt, Refine, Trace and Allocate are stereotyped Abstractions: the client is the source, "
                    "the supplier the target, and they can be owned by a package and named. Records which stereotypes resolve in "
                    "which profile, on which metaclass they fit, and what deleting one end does (CL-REL-003, CL-ELM-003 B3)."),
        clauses=("CL-REL-003", "CL-ELM-003"),
        precondition=NEEDS_SYSML,
        action=Step("traces", HELPERS + r"""
def kinds = ["Satisfy", "Verify", "DeriveReqt", "Refine", "Trace", "Allocate"]
try {
  out.profiles = kinds.collectEntries { k -> [(k): read { helper.getStereotypes(project, k).collect { it.getProfile().getName() }.sort() }] }
  out.lookup = kinds.collectEntries { k -> [(k): read { def s = helper.getStereotype(project, k, "SysML"); s == null ? "null" : s.getName() }] }
  out.metaclasses = kinds.collectEntries { k -> [(k): read { helper.getBaseClasses(helper.getStereotype(project, k)).collect { it.getName() }.sort() }] }
  sm.createSession(project, "probe P-REL-003")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_rel003__"); mem.addElement(pkg, primaryModel)
  def block = makeBlock("Engine", pkg)
  def req = makeClass("Start", pkg); helper.addStereotype(req, helper.getStereotype(project, "Requirement", "SysML"))
  out.made = [:]
  def made = [:]
  kinds.each { k -> out.made[k] = attempt {
    def a = ef.createAbstractionInstance(); a.setName("Engine to Start")
    a.getClient().add(block); a.getSupplier().add(req); mem.addElement(a, pkg)
    helper.addStereotype(a, helper.getStereotype(project, k)); made[k] = a } }
  sm.closeSession(project)
  out.after = made.collectEntries { k, a -> [(k): [metaclass: a.eClass().getName(), human: read { a.getHumanType() }, owner: label(a.getOwner()),
    client: read { a.getClient().collect { label(it) } }, supplier: read { a.getSupplier().collect { label(it) } },
    stereotypes: read { helper.getStereotypes(a).collect { it.getName() }.sort() }]] }
  out.fromTheRequirement = read { req.getSupplierDependency().size() }
  out.fromTheBlock = read { block.getClientDependency().size() }
  [Engine: block, Start: req].each { n, e ->
    sm.createSession(project, "probe P-REL-003 delete")
    try { out["treeAfterDeleting" + n] = attempt { mem.removeElement(e) } == "ok" ? tree(pkg) : "refused" } finally { sm.cancelSession(project) }
  }
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-REL-004",
        family="checks",
        status="reviewed",
        hypothesis=("A ControlFlow joins actions and control nodes and an ObjectFlow joins pins; both are owned by the Activity. Records "
                    "whether Cameo refuses flows that UML forbids, what it reports as owner, and what deleting an action does to its "
                    "flows (CL-REL-004, CL-ELM-003 B3)."),
        clauses=("CL-REL-004", "CL-ELM-003"),
        action=Step("flows", HELPERS + r"""
try {
  sm.createSession(project, "probe P-REL-004")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_rel004__"); mem.addElement(pkg, primaryModel)
  def node = { Object e, String n, Object owner -> e.setName(n); mem.addElement(e, owner); return e }
  def act = node(ef.createActivityInstance(), "Drive", pkg); def other = node(ef.createActivityInstance(), "Other", pkg)
  def start = node(ef.createInitialNodeInstance(), "start", act); def a = node(ef.createOpaqueActionInstance(), "read", act)
  def b = node(ef.createOpaqueActionInstance(), "write", act); def end = node(ef.createActivityFinalNodeInstance(), "end", act)
  def far = node(ef.createOpaqueActionInstance(), "far", other)
  def o = node(ef.createOutputPinInstance(), "data out", a); def i = node(ef.createInputPinInstance(), "data in", b)
  sm.closeSession(project)
  def flow = { Object f, Object s, Object t -> f.setName("flow"); f.setSource(s); f.setTarget(t); mem.addElement(f, act); return f }
  def commit = { Closure work -> sm.createSession(project, "probe flow"); def r = attempt(work); if (r == "ok") { sm.closeSession(project) } else { sm.cancelSession(project) }; return r }
  def cancelled = { Closure work -> sm.createSession(project, "probe flow"); try { return attempt(work) } finally { sm.cancelSession(project) } }
  def cf = null; def of = null
  out.control = commit { flow(ef.createControlFlowInstance(), start, a); cf = flow(ef.createControlFlowInstance(), b, end) }
  out.object = commit { of = flow(ef.createObjectFlowInstance(), o, i) }
  out.owners = [read { label(cf.getOwner()) }, read { label(of.getOwner()) }]
  out.outgoing = read { [start.getOutgoing().size(), o.getOutgoing().size(), end.getIncoming().size()] }
  out.odd = [intoInitial: cancelled { flow(ef.createControlFlowInstance(), a, start) }, outOfFinal: cancelled { flow(ef.createControlFlowInstance(), end, a) },
             objectWithoutPin: cancelled { flow(ef.createObjectFlowInstance(), a, b) }, acrossActivities: cancelled { flow(ef.createControlFlowInstance(), a, far) }]
  out.tree = tree(act)
  sm.createSession(project, "probe delete")
  try { out.treeAfterDeletingRead = attempt { mem.removeElement(a) } == "ok" ? tree(act) : "refused" } finally { sm.cancelSession(project) }
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-VAL-001",
        family="checks",
        status="reviewed",
        hypothesis=("Validation suites are packages with the stereotype ValidationSuite, in the used profiles too, and can be found by "
                    "that instead of by name. Lists them (CL-VAL-001)."),
        clauses=("CL-VAL-001",),
        action=Step("suites", HELPERS + VALIDATION + r"""
try {
  def s = read { helper.getStereotype(project, "ValidationSuite") }
  out.stereotype = s == null ? null : (s instanceof String ? s : path(s))
  out.suites = read { helper.getExtendedElements(s).collect { [path(it), it.eClass().getName(), it.getID().size() > 0] }.sort { it[0] } }
  def known = read { finder("UML Standard Profile::Validation Profile::Active Validation::UML Correctness") }
  out.knownByName = known == null ? null : (known instanceof String ? known : [path(known), read { helper.getStereotypes(known).collect { it.getName() } }])
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
    ),
    Probe(
        id="P-VAL-002",
        status="reviewed",
        family="checks",
        hypothesis=("ValidationHelper.validate runs a suite on a scope with no dialog, no session and no change to the model. Since r2 it "
                    "also runs a suite that finds something, on one of two packages with the same mistakes: only elements of the scope are "
                    "reported, a minimum severity gives exactly the findings at or above it, and every finding has a rule and an element "
                    "with an ID (CL-VAL-002)."),
        clauses=("CL-VAL-002",),
        setup=(Step("build", HELPERS + r"""
try {
  sm.createSession(project, "probe P-VAL-002 setup")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_val002__"); mem.addElement(pkg, primaryModel)
  def requirement = helper.getStereotype(project, "Requirement", "SysML")
  ["inside", "outside"].each { n ->
    def p = ef.createPackageInstance(); p.setName(n); mem.addElement(p, pkg)
    makeClass("Same", p); makeClass("Same", p); makeClass("", p)
    def a = ef.createPropertyInstance(); a.setName(""); mem.addElement(a, makeClass("Holder", p))
    if (requirement != null) { helper.addStereotype(makeClass("Empty requirement", p), requirement) }
  }
  sm.closeSession(project)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),),
        action=Step("validate", HELPERS + VALIDATION + r"""
def pkg = primaryModel.getOwnedElement().find { named.isInstance(it) && it.getName() == "__probe_val002__" }
if (pkg == null) { return __json([ok: false, reason: "setup package missing"]) }
def inside = pkg.getOwnedElement().find { it.getName() == "inside" }
// Where an element is: the name of the part of the package it lies in, "the package", or "elsewhere".
def where = { Object e -> def x = e; def last = null; while (x != null && !x.is(pkg)) { last = x; x = x.getOwner() }; x == null ? "elsewhere" : last == null ? "the package" : last.getName() }
def hasId = { Object e -> e != null && e.getID() != null && !e.getID().trim().isEmpty() }
def run = { Object suite, Object scope, Object severity -> read {
  def d = new com.nomagic.magicdraw.validation.ValidationRunData(suite, false, [scope], severity, true)
  d.setEnableSettingsDialog(false); d.setAddElementsRecursively(true)
  com.nomagic.magicdraw.validation.ValidationHelper.validate(d, "probe P-VAL-002", null).collect { r ->
    [severity: read { r.getAnnotation().getSeverity().getName() }, message: read { r.getErrorMessage() }, text: read { r.getAnnotation().getText() },
     rule: read { r.getRule().getName() }, ruleHasId: read { hasId(r.getRule()) }, element: read { label(r.getElement()) }, elementHasId: read { hasId(r.getElement()) },
     where: read { where(r.getElement()) }, ignored: read { r.isIgnored() }]
  }.sort { String.valueOf(it) } } }
try {
  def before = tree(pkg); def dirty = read { project.isDirty() }
  out.dirtyBefore = dirty
  def order = [com.nomagic.magicdraw.annotation.Annotation.DEBUG, com.nomagic.magicdraw.annotation.Annotation.INFO, com.nomagic.magicdraw.annotation.Annotation.WARNING,
               com.nomagic.magicdraw.annotation.Annotation.ERROR, com.nomagic.magicdraw.annotation.Annotation.FATAL]
  def severity = { String n -> com.nomagic.magicdraw.annotation.Annotation.getSeverityLevel(project, n) }
  out.levels = read { order.collect { severity(it).getName() } }
  ["Active Validation::UML Correctness", "UML completeness constraints"].each { n ->
    def suite = read { finder("UML Standard Profile::Validation Profile::" + n) }
    if (suite == null || suite instanceof String) { out[n] = "not found: " + suite; return }
    def r = [:]; def all = run(suite, inside, null); r.scopeOnly = all; def both = run(suite, pkg, null)
    r.wholePackage = both instanceof Collection ? both.countBy { it.where } : both
    // For each minimum severity: the number of findings, and whether they are exactly those of the full run at or above it.
    r.minimum = order.collectEntries { m -> def got = run(suite, inside, read { severity(m) })
      [(m): got instanceof Collection && all instanceof Collection ? [findings: got.size(), asExpected: got == all.findAll { order.indexOf(it.severity) >= order.indexOf(m) }] : got] }
    out[n] = r
  }
  out.modelUnchanged = tree(pkg) == before
  out.dirtyUnchanged = read { project.isDirty() } == dirty
  out.sessionOpenAfter = sm.isSessionCreated(project)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
)
