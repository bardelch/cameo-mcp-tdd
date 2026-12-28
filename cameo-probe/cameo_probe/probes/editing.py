"""Phase 3 probes: specifications, stereotypes, state machine detail and saving (contract 5.5).

As in diagrams.py, calls under test go through `attempt` or `read`, so a wrong API name is an
observation. Each probe records what it finds; none assumes an answer.
"""
from ..model import Probe, Step
from .common import CLEANUP
from .diagrams import HELPERS, NEEDS_SYSML

PROBES = (
    Probe(
        id="P-SPC-001",
        family="editing",
        status="reviewed",
        hypothesis=("Records the default property values of new elements, how Cameo stores documentation (which "
                    "comment, whether it shows among the owned elements, and whether an ordinary comment is mistaken "
                    "for it), and how multiplicity, type and aggregation are set and read (CL-SPC-001, CL-SPC-002)."),
        clauses=("CL-SPC-001", "CL-SPC-002"),
        action=Step("specification", HELPERS + r"""
def mh = read { com.nomagic.uml2.ext.jmi.helpers.ModelHelper }
def ch = read { com.nomagic.uml2.ext.jmi.helpers.CoreHelper }
def facts = { Object p -> [lower: read { p.getLower() }, upper: read { p.getUpper() }, type: read { label(p.getType()) },
  aggregation: read { String.valueOf(p.getAggregation()) }, derived: read { p.isDerived() }, readOnly: read { p.isReadOnly() },
  owned: read { p.getOwnedElement().collect { label(it) } }] }
try {
  sm.createSession(project, "probe P-SPC-001")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_spc001__"); mem.addElement(pkg, primaryModel)
  def c = makeClass("C", pkg); def d = makeClass("D", pkg)
  def p = ef.createPropertyInstance(); p.setName("p"); mem.addElement(p, c)
  out.defaults = facts(p); out.abstractDefault = read { c.isAbstract() }
  out.setType = attempt { p.setType(d) }
  out.setMultiplicityText = attempt { mh.setMultiplicity("0..*", p) }
  out.afterText = facts(p)
  out.setMultiplicityNumbers = attempt { mh.setMultiplicity(2, 5, p) }
  out.afterNumbers = facts(p)
  // Documentation, with an ordinary comment already there.
  def note = ef.createCommentInstance(); note.setBody("ordinary note"); mem.addElement(note, c)
  out.docBefore = [modelHelper: read { mh.getComment(c) }, coreHelper: read { ch.getComment(c) }]
  out.setDoc = [modelHelper: attempt { mh.setComment(c, "the documentation") }, coreHelper: attempt { ch.setComment(c, "the documentation") }]
  out.docAfter = [modelHelper: read { mh.getComment(c) }, coreHelper: read { ch.getComment(c) }]
  out.comments = read { c.getOwnedComment().collect { it.getBody() } }
  out.ownedAfterDoc = c.getOwnedElement().collect { label(it) }
  out.clearDoc = attempt { ch.setComment(c, null) }
  out.commentsAfterClear = read { c.getOwnedComment().collect { it.getBody() } }
  def u = ef.createUseCaseInstance(); u.setName("U"); mem.addElement(u, pkg)
  out.addSubject = attempt { u.getSubject().add(c) }
  out.subjects = read { u.getSubject().collect { label(it) } }
  def k = ef.createConstraintInstance(); k.setName("K"); mem.addElement(k, c)
  out.constraintText = attempt { def s = ef.createLiteralStringInstance(); s.setValue("p > 0"); k.setSpecification(s) }
  out.constraintOwned = read { k.getOwnedElement().collect { label(it) } }
  sm.closeSession(project)
  out.tree = tree(pkg)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-STR-001",
        family="editing",
        status="reviewed",
        hypothesis=("Records the tags of the SysML type stereotypes, inherited ones included (Requirement's Id and Text), "
                    "their types, the value a new Requirement gets, how strings, booleans and enumeration literals are "
                    "written and read, and what applying a stereotype to the wrong metaclass or a second SysML type "
                    "does (CL-STR-001)."),
        clauses=("CL-STR-001", "CL-SPC-001"),
        precondition=NEEDS_SYSML,
        action=Step("stereotypes-and-tags", HELPERS + r"""
def st = { String n -> helper.getStereotype(project, n, "SysML") }
def values = { Object e, String s, String tag -> read { helper.getStereotypePropertyValue(e, st(s), tag).collect { named.isInstance(it) ? label(it) : it } } }
try {
  out.tags = ["Block", "Requirement", "InterfaceBlock", "ConstraintBlock", "ValueType", "FlowProperty"].collectEntries { String n ->
    [(n): [own: read { st(n).getAttribute().collect { it.getName() + ":" + label(it.getType()) }.sort() },
           all: read { helper.getPropertiesWithDerived(st(n)).collect { it.getName() }.sort() },
           parents: read { st(n).getGeneral().collect { label(it) } }]] }
  sm.createSession(project, "probe P-STR-001")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_str001__"); mem.addElement(pkg, primaryModel)
  def req = makeClass("R", pkg)
  out.applyRequirement = attempt { helper.addStereotype(req, st("Requirement")) }
  out.newRequirement = [Id: values(req, "Requirement", "Id"), Text: values(req, "Requirement", "Text")]
  out.setText = attempt { helper.setStereotypePropertyValue(req, st("Requirement"), "Text", "It shall start.") }
  out.setId = attempt { helper.setStereotypePropertyValue(req, st("Requirement"), "Id", "R-1") }
  out.afterSet = [Id: values(req, "Requirement", "Id"), Text: values(req, "Requirement", "Text")]
  out.unknownTag = attempt { helper.setStereotypePropertyValue(req, st("Requirement"), "NoSuchTag", "x") }
  out.numberForText = attempt { helper.setStereotypePropertyValue(req, st("Requirement"), "Text", 5) }
  out.textAfterNumber = values(req, "Requirement", "Text")
  out.clearText = attempt { helper.clearStereotypeProperty(req, st("Requirement"), "Text") }
  out.textAfterClear = values(req, "Requirement", "Text")
  out.secondSysmlType = attempt { helper.addStereotype(req, st("Block")) }
  out.stereotypesOfBoth = read { helper.getStereotypes(req).collect { it.getName() }.sort() }
  out.humanTypeOfBoth = read { req.getHumanType() }
  out.canApplyBlockToPackage = read { helper.canApplyStereotype(pkg, st("Block")) }
  out.blockOnPackage = attempt { helper.addStereotype(pkg, st("Block")) }
  def b = makeBlock("B", pkg)
  def f = ef.createPropertyInstance(); f.setName("f"); mem.addElement(f, b); helper.addStereotype(f, st("FlowProperty"))
  out.directionDefault = values(f, "FlowProperty", "direction")
  out.directionAsText = attempt { helper.setStereotypePropertyValue(f, st("FlowProperty"), "direction", "out") }
  out.directionAfterText = values(f, "FlowProperty", "direction")
  out.humanTypes = [block: read { b.getHumanType() }, flow: read { f.getHumanType() }]
  sm.closeSession(project)
  out.treeAfterClose = tree(pkg)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-STR-002",
        family="editing",
        status="reviewed",
        hypothesis=("A Profile made in the model can be applied to a Package, and a Stereotype's metaclasses can be set by "
                    "name; a stereotype defined that way can then be applied (CL-STR-002, CL-SPC-002 metaclasses, "
                    "CL-STR-001 B3)."),
        clauses=("CL-STR-002", "CL-SPC-002"),
        action=Step("own-profile", HELPERS + r"""
try {
  sm.createSession(project, "probe P-STR-002")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_str002__"); mem.addElement(pkg, primaryModel)
  def profile = ef.createProfileInstance(); profile.setName("MyProfile"); mem.addElement(profile, pkg)
  def s = ef.createStereotypeInstance(); s.setName("Mine"); mem.addElement(s, profile)
  def meta = { String n -> helper.getMetaClassByName(project, n) }
  out.metaclass = read { label(meta("Class")) }
  out.unknownMetaclass = read { meta("Gadget") == null ? "null" : "found" }
  out.setBase = attempt { helper.setBaseClasses(s, [meta("Class")]) }
  out.base = read { helper.getBaseClasses(s).collect { it.getName() } }
  out.stereotypeOwned = read { s.getOwnedElement().collect { label(it) } }
  def user = ef.createPackageInstance(); user.setName("User"); mem.addElement(user, pkg)
  out.applyProfile = attempt {
    def pa = ef.createProfileApplicationInstance(); pa.setAppliedProfile(profile); pa.setApplyingPackage(user); mem.addElement(pa, user) }
  out.applied = read { user.getProfileApplication().collect { label(it.getAppliedProfile()) } }
  def c = makeClass("C", user)
  out.lookup = read { label(helper.getStereotype(project, "Mine", "MyProfile")) }
  out.applyMine = attempt { helper.addStereotype(c, s) }
  out.stereotypes = read { helper.getStereotypes(c).collect { it.getName() } }
  sm.closeSession(project)
  out.tree = tree(pkg)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-STM-001",
        family="editing",
        status="reviewed",
        hypothesis=("A Transition is owned by its Region and takes a name, signal, change and time triggers, a guard and an "
                    "opaque effect; a State takes opaque entry, do and exit behaviours. Records who owns the events and "
                    "behaviours, what removing a trigger leaves behind, and what deleting a State does to its transitions "
                    "(CL-STM-001, CL-STM-002, CL-ELM-003 B3)."),
        clauses=("CL-STM-001", "CL-STM-002", "CL-ELM-003"),
        action=Step("state-machine-detail", HELPERS + r"""
try {
  sm.createSession(project, "probe P-STM-001")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_stm001__"); mem.addElement(pkg, primaryModel)
  def m = ef.createStateMachineInstance(); m.setName("M"); mem.addElement(m, pkg)
  def r = read { m.getRegion().isEmpty() ? null : m.getRegion().iterator().next() }
  if (r == null || r instanceof String) { r = ef.createRegionInstance(); mem.addElement(r, m) }
  r.setName("M region")
  def a = ef.createStateInstance(); a.setName("Off"); mem.addElement(a, r)
  def b = ef.createStateInstance(); b.setName("On"); mem.addElement(b, r)
  def sig = ef.createSignalInstance(); sig.setName("Go"); mem.addElement(sig, pkg)
  def text = { String v -> def l = ef.createLiteralStringInstance(); l.setValue(v); return l }
  def t = ef.createTransitionInstance(); t.setName("Off to On")
  out.transition = attempt { mem.addElement(t, r); t.setSource(a); t.setTarget(b) }
  out.transitionOwner = label(t.getOwner())
  def trigger = { String n, Object event ->
    mem.addElement(event, pkg); def g = ef.createTriggerInstance(); g.setName(n); g.setEvent(event); mem.addElement(g, t) }
  out.signalTrigger = attempt { def e = ef.createSignalEventInstance(); e.setName("Go event"); e.setSignal(sig); trigger("Go", e) }
  out.changeTrigger = attempt { def e = ef.createChangeEventInstance(); e.setName("key event"); e.setChangeExpression(text("key == on")); trigger("key", e) }
  out.timeTrigger = attempt { def e = ef.createTimeEventInstance(); e.setName("time event")
    def w = ef.createTimeExpressionInstance(); w.setExpr(text("5 s")); e.setWhen(w); e.setRelative(true); trigger("after 5 s", e) }
  out.guard = attempt { def g = ef.createConstraintInstance(); g.setName("Off to On guard"); g.setSpecification(text("fuel > 0")); t.setGuard(g) }
  def opaque = { String n, String body -> def o = ef.createOpaqueBehaviorInstance(); o.setName(n); o.getBody().add(body); o.getLanguage().add("English"); return o }
  out.effect = attempt { t.setEffect(opaque("Off to On effect", "pump on")) }
  out.entry = attempt { b.setEntry(opaque("On entry", "x")) }
  out.doActivity = attempt { b.setDoActivity(opaque("On do", "y")) }
  out.exit = attempt { b.setExit(opaque("On exit", "z")) }
  sm.closeSession(project)
  out.tree = tree(pkg)
  def inCancelled = { Closure work -> sm.createSession(project, "probe P-STM-001 try")
    try { def res = attempt(work); return res == "ok" ? tree(pkg) : res } finally { sm.cancelSession(project) } }
  out.afterRemovingATrigger = inCancelled { mem.removeElement(t.getTrigger().iterator().next()) }
  out.afterDeletingOn = inCancelled { mem.removeElement(b) }
  out.afterDeletingSignal = inCancelled { mem.removeElement(sig) }
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-PRJ-002",
        family="saving",
        hypothesis=("isDirty tells whether there are unsaved changes; saveProject(descriptor, true) writes the project to its "
                    "own file without a dialog, on the EDT and outside a session. THIS PROBE SAVES THE OPEN PROJECT: use a "
                    "disposable one that already has a file. Right after the save, exporting an image leaves the project "
                    "without unsaved changes and the active diagram as it was (CL-PRJ-002, CL-DGM-005 B4)."),
        clauses=("CL-PRJ-002", "CL-DGM-005"),
        precondition=Step("project-has-a-local-file", r"""
if (project.isRemote()) { return __json([ok: false, reason: "remote project"]) }
def f = project.getFileName()
if (f == null || !new File(f).isFile()) { return __json([ok: false, reason: "the project has no file yet: save it once by hand"]) }
return __json([ok: true])
"""),
        action=Step("save", HELPERS + r"""
def dirty = { read { project.isDirty() } }
def descriptor = { com.nomagic.magicdraw.core.project.ProjectDescriptorsFactory.getDescriptorForProject(project) }
try {
  sm.createSession(project, "probe P-PRJ-002")
  def pkg = ef.createPackageInstance(); pkg.setName("__probe_prj002__"); mem.addElement(pkg, primaryModel)
  makeClass("C", pkg)
  def d = mem.createDiagram("Class Diagram", pkg); d.setName("D")
  sm.closeSession(project)
  out.dirtyAfterChange = dirty()
  out.descriptor = read { descriptor() == null ? "null" : "found" }
  def file = new File(project.getFileName())
  def stamp = file.lastModified()
  out.saved = read { application.getProjectsManager().saveProject(descriptor(), true) }
  out.dirtyAfterSave = dirty()
  out.fileWritten = file.lastModified() > stamp
  out.sessionOpenAfter = sm.isSessionCreated(project)
  // Loading the diagram and exporting it are told apart: either could mark the project as changed.
  def active = read { project.getActiveDiagram() }; def dpe = null
  out.load = attempt { dpe = project.getDiagram(d); dpe.ensureLoaded() }
  out.dirtyAfterLoad = dirty()
  out.export = read { def i = com.nomagic.magicdraw.export.image.ImageExporter.export(dpe, false, 100); i == null ? "null" : "an image" }
  out.dirtyAfterExport = dirty()
  out.activeDiagramUnchanged = read { project.getActiveDiagram() }.is(active)
} catch (Throwable t) { return fail(t) }
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
)
