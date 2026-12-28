from ..model import Probe, Step
from .common import CLEANUP


# The 7.2.1 tokens with a UML metaclass of their own (32 of 39), and the ElementsFactory method for each.
# SysML tokens (Block, Requirement, InterfaceBlock, ConstraintBlock, ValueType, FlowProperty) are a base
# metaclass plus a stereotype, so they share their base's row; InitialState is Pseudostate (D-012).
FACTORY_TABLE = r"""
def factories = new LinkedHashMap()
[Package: "createPackageInstance", Profile: "createProfileInstance", Stereotype: "createStereotypeInstance",
 Class: "createClassInstance", Property: "createPropertyInstance", Port: "createPortInstance",
 Interface: "createInterfaceInstance", Activity: "createActivityInstance", UseCase: "createUseCaseInstance",
 Actor: "createActorInstance", StateMachine: "createStateMachineInstance", State: "createStateInstance",
 Pseudostate: "createPseudostateInstance", DataType: "createDataTypeInstance", Signal: "createSignalInstance",
 Enumeration: "createEnumerationInstance", Component: "createComponentInstance", Comment: "createCommentInstance",
 Constraint: "createConstraintInstance", CallBehaviorAction: "createCallBehaviorActionInstance",
 OpaqueAction: "createOpaqueActionInstance", ActivityPartition: "createActivityPartitionInstance",
 InitialNode: "createInitialNodeInstance", ActivityFinalNode: "createActivityFinalNodeInstance",
 FlowFinalNode: "createFlowFinalNodeInstance", DecisionNode: "createDecisionNodeInstance", MergeNode: "createMergeNodeInstance",
 ForkNode: "createForkNodeInstance", JoinNode: "createJoinNodeInstance", InputPin: "createInputPinInstance",
 OutputPin: "createOutputPinInstance", Operation: "createOperationInstance"].each { k, v -> factories[k] = v }
"""

UML_TOKENS = ("Package", "Profile", "Stereotype", "Class", "Property", "Port", "Interface", "Activity", "UseCase",
              "Actor", "StateMachine", "State", "Pseudostate", "DataType", "Signal", "Enumeration", "Component",
              "Comment", "Constraint", "CallBehaviorAction", "OpaqueAction", "ActivityPartition", "InitialNode",
              "ActivityFinalNode", "FlowFinalNode", "DecisionNode", "MergeNode", "ForkNode", "JoinNode", "InputPin",
              "OutputPin", "Operation")


def _build_parents(probe_id, package):
    """Setup: a committed package holding one element of each parent kind (and a Region in the StateMachine)."""
    return Step("build-parents", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def out = [ok: true, built: new LinkedHashMap()]
try {
  sm.createSession(project, "probe PROBE_ID parents")
  def pkg = ef.createPackageInstance()
  pkg.setName("PACKAGE")
  mem.addElement(pkg, primaryModel)
  [["Package", "P", "createPackageInstance"], ["Profile", "Pr", "createProfileInstance"], ["Class", "C", "createClassInstance"],
   ["Interface", "I", "createInterfaceInstance"], ["Component", "Co", "createComponentInstance"],
   ["Activity", "A", "createActivityInstance"], ["StateMachine", "SM", "createStateMachineInstance"],
   ["UseCase", "U", "createUseCaseInstance"]].each { spec ->
    try {
      def e = ef."${spec[2]}"()
      e.setName(spec[1])
      mem.addElement(e, pkg)
      out.built[spec[0]] = "ok"
    } catch (Throwable t) { out.built[spec[0]] = "threw " + t.getClass().getName() }
  }
  try {
    def machine = pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == "SM" }
    def region = ef.createRegionInstance()
    region.setName("R")
    mem.addElement(region, machine)
    out.built["Region"] = "ok"
  } catch (Throwable t) { out.built["Region"] = "threw " + t.getClass().getName() }
  try {
    def activity = pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == "A" }
    def action = ef.createOpaqueActionInstance()
    action.setName("OA")
    mem.addElement(action, activity)
    out.built["OpaqueAction"] = "ok"
  } catch (Throwable t) { out.built["OpaqueAction"] = "threw " + t.getClass().getName() }
  sm.closeSession(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
""".replace("PACKAGE", package).replace("PROBE_ID", probe_id))


def _find_parents(package):
    return r"""
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def pkg = primaryModel.getOwnedElement().find { named.isInstance(it) && it.getName() == "PACKAGE" }
if (pkg == null) { return __json([ok: false, reason: "setup package missing"]) }
def child = { Object owner, String n -> owner == null ? null : owner.getOwnedElement().find { named.isInstance(it) && it.getName() == n } }
def parents = new LinkedHashMap()
parents["Model"] = primaryModel
[Package: "P", Profile: "Pr", Class: "C", Interface: "I", Component: "Co", Activity: "A", StateMachine: "SM", UseCase: "U"].each { k, n ->
  def e = child(pkg, n)
  if (e != null) { parents[k] = e }
}
def region = child(child(pkg, "SM"), "R")
if (region != null) { parents["Region"] = region }
def action = child(child(pkg, "A"), "OA")
if (action != null) { parents["OpaqueAction"] = action }
""".replace("PACKAGE", package)


def _matrix_step(name, tokens):
    listed = ", ".join(f'"{t}"' for t in tokens)
    return Step(name, FACTORY_TABLE + _find_parents("__probe_elm010__") + r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def out = [ok: true, matrix: new LinkedHashMap()]
// Each attempt runs in its own session, which is then cancelled, so nothing persists (P-SES-001).
[TOKENS].each { String token ->
  def row = new LinkedHashMap()
  parents.each { String kind, parent ->
    String r
    try {
      sm.createSession(project, "probe P-ELM-010")
      try {
        def element = ef."${factories[token]}"()
        if (named.isInstance(element)) { element.setName("__probe_elm010__") }
        mem.addElement(element, parent)
        def owner = element.getOwner()
        r = owner == parent ? "ok" : ("owner " + (owner == null ? "none" : owner.getClass().getSimpleName()))
      } catch (MissingMethodException e) {
        r = e.getMethod() == factories[token] ? "no factory" : ("threw " + e.getClass().getName())
      } catch (Throwable t) {
        r = "threw " + t.getClass().getName()
      } finally {
        if (sm.isSessionCreated(project)) { sm.cancelSession(project) }
      }
    } catch (Throwable t) {
      r = "session " + t.getClass().getName()
    }
    row[kind] = r
  }
  out.matrix[token] = row
}
out.sessionOpenAfter = sm.isSessionCreated(project)
return __json(out)
""".replace("TOKENS", listed))


# Where P-ELM-011 adds each type: a parent that is likely to accept it (P-ELM-010 settles which really do).
NAME_PARENT = {"Stereotype": "Profile", "Property": "Class", "Port": "Class", "State": "Region",
               "Pseudostate": "Region", "CallBehaviorAction": "Activity", "OpaqueAction": "Activity",
               "ActivityPartition": "Activity", "InitialNode": "Activity", "ActivityFinalNode": "Activity",
               "FlowFinalNode": "Activity", "DecisionNode": "Activity", "MergeNode": "Activity", "ForkNode": "Activity",
               "JoinNode": "Activity", "InputPin": "OpaqueAction", "OutputPin": "OpaqueAction", "Operation": "Class"}


PROBES = (
    Probe(
        id="P-ELM-001",
        family="elements",
        hypothesis=("A plain UML Class added to the root model inside a committed session gets a non-empty "
                    "ID, keeps the requested name and is owned by the root model."),
        clauses=("CL-ELM-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("create-class", r'''
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def out = [ok: true]
try {
  sm.createSession(project, "probe P-ELM-001")
  def c = ef.createClassInstance()
  c.setName("__probe_elm001__")
  com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().addElement(c, primaryModel)
  out.id = c.getID()
  // The shape survives normalization ('#' digits, 'x'/'X' letters), so evidence shows the real format.
  out.idShape = out.id.replaceAll("[0-9]", "#").replaceAll("[a-z]", "x").replaceAll("[A-Z]", "X")
  out.name = c.getName()
  out.javaType = c.getClass().getName()
  out.rootId = primaryModel.getID()
  out.ownerId = c.getOwner() == null ? null : c.getOwner().getID()
  out.ownerIsRoot = (c.getOwner() == primaryModel)
  sm.closeSession(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
'''),
        observe=(Step("find-by-name", r'''
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def found = primaryModel.getOwnedElement().findAll { named.isInstance(it) && it.getName() == "__probe_elm001__" }
return __json([ok: true, count: found.size(), ids: found.collect { it.getID() }])
'''),),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-002",
        family="elements",
        hypothesis=("In a project without the SysML profile the Block stereotype does not resolve, so the "
                    "bridge, not Cameo, must raise REQUIRED_PROFILE_MISSING; the probe also records what "
                    "applying a null stereotype does."),
        clauses=("CL-ELM-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        precondition=Step("sysml-absent", r'''
def st = null
def err = null
try {
  st = com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper.getStereotype(project, "Block", "SysML")
} catch (Throwable t) {
  err = t.getClass().getName() + ": " + t.getMessage()
}
if (err != null) { return __json([ok: false, reason: "stereotype lookup failed: " + err]) }
if (st != null) { return __json([ok: false, reason: "SysML Block stereotype resolves; run against a project without the SysML profile"]) }
return __json([ok: true])
'''),
        action=Step("lookup-and-apply-null", r'''
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def helper = com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper
def out = [ok: true]
try {
  sm.createSession(project, "probe P-ELM-002")
  def c = ef.createClassInstance()
  c.setName("__probe_elm002__")
  com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().addElement(c, primaryModel)
  def st = helper.getStereotype(project, "Block", "SysML")
  out.lookup = (st == null) ? "null" : "found"
  try {
    helper.addStereotype(c, (com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) st)
    out.applyNull = [threw: false]
  } catch (Throwable t) {
    out.applyNull = [threw: true, type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  }
  out.stereotypesAfter = helper.getStereotypes(c).collect { it.getName() }
  sm.cancelSession(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
'''),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-003",
        family="elements",
        hypothesis="Two sibling elements may share the same name under one parent.",
        clauses=("CL-ELM-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("create-two-same-name", r'''
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def out = [ok: true, created: []]
try {
  sm.createSession(project, "probe P-ELM-003")
  2.times {
    def c = ef.createClassInstance()
    c.setName("__probe_elm003__")
    com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().addElement(c, primaryModel)
    out.created << c.getID()
  }
  sm.closeSession(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
'''),
        observe=(Step("count-by-name", r'''
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def n = primaryModel.getOwnedElement().findAll { named.isInstance(it) && it.getName() == "__probe_elm003__" }.size()
return __json([ok: true, count: n])
'''),),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-012",
        family="elements",
        hypothesis=("A package's owned elements are returned in creation order, and the order is the same "
                    "on every read (CL-ELM-002 B3)."),
        clauses=("CL-ELM-002",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("create-three-then-read-twice", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def out = [ok: true]
try {
  sm.createSession(project, "probe P-ELM-012")
  def pkg = ef.createPackageInstance()
  pkg.setName("__probe_elm012__")
  mem.addElement(pkg, primaryModel)
  ["c2", "c0", "c1"].each { n ->
    def c = ef.createClassInstance()
    c.setName(n)
    mem.addElement(c, pkg)
  }
  sm.closeSession(project)
  out.firstRead = pkg.getOwnedElement().collect { it.getName() }
  out.secondRead = pkg.getOwnedElement().collect { it.getName() }
  out.packagedRead = pkg.getPackagedElement().collect { it.getName() }
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-013",
        family="elements",
        hypothesis=("The root model and plain UML elements expose a metaclass name the bridge can report as "
                    "its type (\"Model\", \"Class\"); records the candidates: EMF eClass name, human type and "
                    "Java class (CL-ELM-002 B5)."),
        clauses=("CL-ELM-002",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("read-type-names", r"""
def describe = { e ->
  def d = [javaClass: e.getClass().getName()]
  try { d.eClass = e.eClass().getName() } catch (Throwable t) { d.eClass = "ERROR " + t.getClass().getName() }
  try { d.humanType = e.getHumanType() } catch (Throwable t) { d.humanType = "ERROR " + t.getClass().getName() }
  try { d.humanName = e.getHumanName() } catch (Throwable t) { d.humanName = "ERROR " + t.getClass().getName() }
  try { d.owner = e.getOwner() == null ? null : e.getOwner().getID() } catch (Throwable t) { d.owner = "ERROR" }
  return d
}
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def out = [ok: true, root: describe(primaryModel)]
try {
  sm.createSession(project, "probe P-ELM-013")
  def c = ef.createClassInstance()
  c.setName("__probe_elm013__")
  com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().addElement(c, primaryModel)
  out.plainClass = describe(c)
  sm.cancelSession(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-020",
        family="elements",
        hypothesis=("Deleting a class removes a Generalization owned by another class that points at it, "
                    "so a delete preview must list relationships owned elsewhere (CL-ELM-003 B3)."),
        clauses=("CL-ELM-003",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        setup=(Step("build-a-b-generalization", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def out = [ok: true]
try {
  sm.createSession(project, "probe P-ELM-020 setup")
  def pkg = ef.createPackageInstance()
  pkg.setName("__probe_elm020__")
  mem.addElement(pkg, primaryModel)
  def a = ef.createClassInstance(); a.setName("A"); mem.addElement(a, pkg)
  def b = ef.createClassInstance(); b.setName("B"); mem.addElement(b, pkg)
  def g = ef.createGeneralizationInstance()
  g.setGeneral(a)
  g.setSpecific(b)
  mem.addElement(g, b)
  sm.closeSession(project)
  out.generalizationsOnB = b.getGeneralization().size()
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
"""),),
        action=Step("delete-a", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def pkg = primaryModel.getOwnedElement().find { named.isInstance(it) && it.getName() == "__probe_elm020__" }
def out = [ok: true]
if (pkg == null) { return __json([ok: false, reason: "setup package missing"]) }
def a = pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == "A" }
try {
  sm.createSession(project, "probe P-ELM-020 delete")
  com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().removeElement(a)
  sm.closeSession(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
"""),
        observe=(Step("what-is-left-on-b", r"""
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def pkg = primaryModel.getOwnedElement().find { named.isInstance(it) && it.getName() == "__probe_elm020__" }
def b = pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == "B" }
def gens = b.getGeneralization()
return __json([ok: true, packageChildren: pkg.getOwnedElement().collect { named.isInstance(it) ? it.getName() : it.getClass().getSimpleName() },
               generalizationsOnB: gens.size(),
               danglingGeneral: gens.collect { it.getGeneral() == null }])
"""),),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-021",
        family="elements",
        hypothesis=("Elements of a used profile are not editable, and Cameo signals an attempt to remove one; "
                    "records isEditable and what removeElement does inside a cancelled session (CL-ELM-003 B8)."),
        clauses=("CL-ELM-003",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("try-remove-profile-element", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def helper = com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper
def profile = null
["UML Standard Profile", "StandardProfile", "MagicDraw Profile"].each { n ->
  if (profile == null) { try { profile = helper.getProfile(project, n) } catch (Throwable ignored) { } }
}
if (profile == null) { return __json([ok: false, reason: "no standard profile found by name"]) }
def out = [ok: true, profile: profile.getName()]
try { out.isEditable = profile.isEditable() } catch (Throwable t) { out.isEditable = "ERROR " + t.getClass().getName() }
try {
  out.inAttachedProject = com.nomagic.magicdraw.core.ProjectUtilities.isElementInAttachedProject(profile)
} catch (Throwable t) { out.inAttachedProject = "ERROR " + t.getClass().getName() }
try {
  sm.createSession(project, "probe P-ELM-021")
  try {
    com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().removeElement(profile)
    out.remove = [threw: false]
  } catch (Throwable t) {
    out.remove = [threw: true, type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  }
  sm.cancelSession(project)
  out.stillPresent = (helper.getProfile(project, profile.getName()) != null)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-004",
        family="elements",
        hypothesis=("With the SysML profile present, the Block stereotype resolves and applying it to a new Class "
                    "makes a Block: getStereotypes lists Block and the element stays a UML Class (eClass Class). "
                    "Also records which other SysML stereotypes in 7.2.1 resolve (CL-ELM-001 B1)."),
        clauses=("CL-ELM-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        precondition=Step("sysml-present", r"""
def st = null
try {
  st = com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper.getStereotype(project, "Block", "SysML")
} catch (Throwable t) {
  return __json([ok: false, reason: "stereotype lookup failed: " + t.getClass().getName()])
}
if (st == null) { return __json([ok: false, reason: "SysML Block stereotype does not resolve; run against a SysML project"]) }
return __json([ok: true])
"""),
        action=Step("create-block", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def helper = com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper
def out = [ok: true, lookups: new LinkedHashMap()]
["Block", "Requirement", "InterfaceBlock", "ConstraintBlock", "ValueType", "FlowProperty"].each { String n ->
  try {
    def st = helper.getStereotype(project, n, "SysML")
    out.lookups[n] = st == null ? "null" : ("found in " + (st.getOwner() == null ? "?" : st.getOwner().getName()))
  } catch (Throwable t) { out.lookups[n] = "threw " + t.getClass().getName() }
}
try {
  def two = helper.getStereotype(project, "Block")
  out.lookupWithoutProfileName = two == null ? "null" : "found"
} catch (Throwable t) { out.lookupWithoutProfileName = "threw " + t.getClass().getName() }
try {
  sm.createSession(project, "probe P-ELM-004")
  def c = ef.createClassInstance()
  c.setName("__probe_elm004__")
  mem.addElement(c, primaryModel)
  helper.addStereotype(c, helper.getStereotype(project, "Block", "SysML"))
  sm.closeSession(project)
  out.applied = helper.getStereotypes(c).collect { it.getName() }
  try { out.eClass = c.eClass().getName() } catch (Throwable t) { out.eClass = "ERROR " + t.getClass().getName() }
  try { out.humanType = c.getHumanType() } catch (Throwable t) { out.humanType = "ERROR " + t.getClass().getName() }
  out.javaClass = c.getClass().getName()
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
}
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-010",
        family="elements",
        hypothesis=("Records, for every 7.2.1 type with its own UML metaclass, which parent kinds "
                    "ModelElementsManager.addElement accepts (Model, Package, Profile, Class, Interface, Component, "
                    "Activity, StateMachine, Region, UseCase, OpaqueAction) and how it refuses the rest; every attempt is "
                    "cancelled (CL-ELM-001 B6)."),
        clauses=("CL-ELM-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        setup=(_build_parents("P-ELM-010", "__probe_elm010__"),),
        action=_matrix_step("matrix-1", UML_TOKENS[:8]),
        observe=(_matrix_step("matrix-2", UML_TOKENS[8:15]), _matrix_step("matrix-3", UML_TOKENS[15:22]),
                 _matrix_step("matrix-4", UML_TOKENS[22:])),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-011",
        family="elements",
        hypothesis=("Records, for every 7.2.1 type with its own UML metaclass, what Cameo stores as the name when "
                    "none is set, when null, empty or only spaces is set, and whether the element can still be "
                    "added; every attempt is cancelled (CL-ELM-001 B8)."),
        clauses=("CL-ELM-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        setup=(_build_parents("P-ELM-011", "__probe_elm011__"),),
        action=Step("names", FACTORY_TABLE + _find_parents("__probe_elm011__") + r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def out = [ok: true, names: new LinkedHashMap()]
parents["Package"] = pkg
def where = [NAME_PARENT]
def variants = new LinkedHashMap()
variants["unset"] = { e -> }
variants["null"] = { e -> e.setName(null) }
variants["empty"] = { e -> e.setName("") }
variants["blank"] = { e -> e.setName("   ") }
factories.each { String token, String factory ->
  def row = new LinkedHashMap()
  def parent = parents[where[token] ?: "Package"]
  variants.each { String variant, Closure apply ->
    def r = new LinkedHashMap()
    try {
      sm.createSession(project, "probe P-ELM-011")
      try {
        def element = ef."${factory}"()
        if (!named.isInstance(element)) {
          r.named = false
        } else {
          apply(element)
          mem.addElement(element, parent)
          r.added = element.getOwner() == parent
          r.stored = element.getName()
        }
      } catch (MissingMethodException e) {
        r.failed = e.getMethod() == factory ? "no factory" : ("threw " + e.getClass().getName())
      } catch (Throwable t) {
        r.failed = "threw " + t.getClass().getName()
      } finally {
        if (sm.isSessionCreated(project)) { sm.cancelSession(project) }
      }
    } catch (Throwable t) {
      r.failed = "session " + t.getClass().getName()
    }
    row[variant] = r
  }
  out.names[token] = row
}
out.sessionOpenAfter = sm.isSessionCreated(project)
return __json(out)
""".replace("[NAME_PARENT]", "[" + ", ".join(f'{k}: "{v}"' for k, v in NAME_PARENT.items()) + "]")),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-ELM-014",
        family="elements",
        status="reviewed",
        hypothesis=("Records how Cameo builds state machines (CL-ELM-001 B12): how many Regions a StateMachine "
                    "has straight from the factory, whether a Region can be owned by a StateMachine and by a "
                    "State, whether a State goes into a nested Region, the default kind of a new Pseudostate, "
                    "and whether an initial pseudostate is accepted directly under a StateMachine. Everything "
                    "runs in one cancelled session."),
        clauses=("CL-ELM-001",),
        action=Step("state-machine-structure", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def out = [ok: true]
def failure = { Throwable t -> "threw " + t.getClass().getName() }
def attempt = { Closure work -> try { work.call(); return "ok" } catch (Throwable t) { return failure(t) } }
def regionsOf = { Object e ->
  try { return e.getRegion().size() } catch (Throwable t) { return failure(t) }
}
def describe = { Object e ->
  def d = [:]
  try { d.eClass = e.eClass().getName() } catch (Throwable t) { d.eClass = failure(t) }
  try { d.humanType = e.getHumanType() } catch (Throwable t) { d.humanType = failure(t) }
  try { d.name = e.getName() } catch (Throwable t) { d.name = failure(t) }
  return d
}
try {
  sm.createSession(project, "probe P-ELM-014")
  def pkg = ef.createPackageInstance()
  pkg.setName("__probe_elm014__")
  mem.addElement(pkg, primaryModel)
  def machine = ef.createStateMachineInstance()
  out.regionsFromFactory = regionsOf(machine)
  machine.setName("M")
  mem.addElement(machine, pkg)
  out.regionsAfterAdd = regionsOf(machine)
  def region = ef.createRegionInstance()
  out.regionInMachine = attempt { mem.addElement(region, machine) }
  out.regionsAfterRegionAdded = regionsOf(machine)
  out.region = describe(region)
  def state = ef.createStateInstance()
  state.setName("S")
  out.stateInRegion = attempt { mem.addElement(state, region) }
  out.state = describe(state)
  out.regionsOfNewState = regionsOf(state)
  def inner = ef.createRegionInstance()
  out.regionInState = attempt { mem.addElement(inner, state) }
  def nested = ef.createStateInstance()
  nested.setName("N")
  out.stateInNestedRegion = out.regionInState == "ok" ? attempt { mem.addElement(nested, inner) } : "skipped"
  out.regionUnderPackage = attempt { mem.addElement(ef.createRegionInstance(), pkg) }
  def initialKind = null
  try { initialKind = com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum.INITIAL }
  catch (Throwable t) { out.initialKind = failure(t) }
  def pseudoInRegion = ef.createPseudostateInstance()
  try { out.pseudostateDefaultKind = String.valueOf(pseudoInRegion.getKind()) } catch (Throwable t) { out.pseudostateDefaultKind = failure(t) }
  if (initialKind != null) {
    out.setInitialKind = attempt { pseudoInRegion.setKind(initialKind) }
    out.initialInRegion = attempt { mem.addElement(pseudoInRegion, region) }
    def pseudoInMachine = ef.createPseudostateInstance()
    pseudoInMachine.setKind(initialKind)
    out.initialInMachine = attempt { mem.addElement(pseudoInMachine, machine) }
    try { out.initialInMachineIsConnectionPoint = machine.getConnectionPoint().contains(pseudoInMachine) } catch (Throwable t) { out.initialInMachineIsConnectionPoint = failure(t) }
  }
  sm.cancelSession(project)
  out.sessionOpenAfter = sm.isSessionCreated(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { if (sm.isSessionCreated(project)) { sm.cancelSession(project) } } catch (Throwable ignored) { }
}
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
)
