/*
 * self_document.groovy: AUTHOR-ONLY test. Builds a SysML model of this repository, with twelve
 * diagrams, in the project that is open in Cameo, then reads every diagram back and reports PASS or FAIL.
 *
 * Run it inside Cameo's Groovy macro engine, like shim/probe_shim.groovy, with a blank SysML project open.
 * It adds one package, "Cameo MCP Bridge", to the root model and changes nothing else. It never saves the
 * project. Report and pictures go to <home>/cameo-self-document/<time>/.
 *
 * Facts used, seen live 2026-12-27 (Cameo 2024x Refresh 3 HF3): adding shapes draws their relationships
 * automatically, so only missing paths are drawn here; a path between the wrong ends throws
 * IllegalArgumentException, so both orders are tried; a StateMachine comes with one Region; Cameo replaces a
 * requirement's Id when the session that made it a requirement closes, so Ids are set in a later session;
 * changePathBreakPoints wants the whole line, both ends included, from the supplier (target) to the client.
 */
import javax.swing.SwingUtilities

def ROOT = "Cameo MCP Bridge"
def app = com.nomagic.magicdraw.core.Application.getInstance()
def project = app.getProject()
def say = { String s -> app.getGUILog().log("[self-document] " + s) }
if (project == null) { say("Open a blank SysML project first."); return }

def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def pem = com.nomagic.magicdraw.openapi.uml.PresentationElementsManager.getInstance()
def helper = com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def ef = project.getElementsFactory()
def model = project.getPrimaryModel()

def report = []
def problems = []
def note = { String s -> report << s; say(s) }
def why = { Throwable t -> t.getClass().getSimpleName() + (t.getMessage() ? ": " + t.getMessage() : "") }
def attempt = { String what, Closure work ->
    try { return work.call() } catch (Throwable t) { problems << (what + ": " + why(t)); return null }
}
// One session, one undo step. A failure cancels it.
def session = { String name, Closure work ->
    sm.createSession(project, name)
    try { def r = work.call(); sm.closeSession(project); return r }
    catch (Throwable t) { if (sm.isSessionCreated(project)) { sm.cancelSession(project) }; throw t }
}

// ---- model building ----------------------------------------------------------------------------
def E = [:]          // key -> element
def R = [:]          // key -> [element, from key, to key]
def st = { String n -> helper.getStereotype(project, n, "SysML") }
def make = { String type, String key, String name, String owner, String doc = null ->
    def e = ef."create${type}Instance"()
    e.setName(name)
    mem.addElement(e, owner == null ? model : E[owner])
    E[key] = e
    if (doc) { attempt("documentation of " + name) { com.nomagic.uml2.ext.jmi.helpers.CoreHelper.setComment(e, doc) } }
    return e
}
def block = { String key, String name, String owner, String doc -> def b = make("Class", key, name, owner, doc); helper.addStereotype(b, st("Block")); return b }
def IDS = [:]        // requirement key -> Id
def requirement = { String key, String id, String name, String text ->
    def r = make("Class", key, name, "requirements", null)
    helper.addStereotype(r, st("Requirement"))
    IDS[key] = id
    helper.setStereotypePropertyValue(r, st("Requirement"), "Text", text)
    return r
}
// The whole's end takes the whole's key as its name, so nothing is unnamed.
def compose = { String whole, String part, String partName, String owner, String multiplicity = null ->
    def a = ef.createAssociationInstance()
    def ends = new ArrayList(a.getMemberEnd())
    while (ends.size() < 2) { def p = ef.createPropertyInstance(); a.getOwnedEnd().add(p); ends << p }
    def wholeName = whole.replace("block", "")
    ends[0].setType(E[whole]); ends[0].setName(wholeName)
    ends[1].setType(E[part]); ends[1].setName(partName)
    ends[1].setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum.COMPOSITE)
    a.setName("A_" + wholeName + "_" + partName)
    mem.addElement(a, E[owner])
    mem.addElement(ends[1], E[whole])
    if (multiplicity) { attempt("multiplicity of " + partName) { com.nomagic.uml2.ext.jmi.helpers.ModelHelper.setMultiplicity(multiplicity, ends[1]) } }
    R["compose " + whole + " " + partName] = [a, whole, part]
    E["part " + whole + "." + partName] = ends[1]
}
def associate = { String from, String to, String role, String owner ->
    def a = ef.createAssociationInstance()
    def ends = new ArrayList(a.getMemberEnd())
    while (ends.size() < 2) { def p = ef.createPropertyInstance(); a.getOwnedEnd().add(p); ends << p }
    ends[0].setType(E[from]); ends[0].setName(from)
    ends[1].setType(E[to]); ends[1].setName(role)
    a.setName("A_" + from + "_" + role)
    mem.addElement(a, E[owner])
    R["associate " + from + " " + to] = [a, from, to]
}
def depend = { String from, String to, String name, String owner, String stereotype = null ->
    def d = stereotype ? ef.createAbstractionInstance() : ef.createDependencyInstance()
    d.setName(name)
    d.getClient().add(E[from]); d.getSupplier().add(E[to])
    mem.addElement(d, E[owner])
    if (stereotype) { helper.addStereotype(d, st(stereotype)) }
    R[(stereotype ?: "depend") + " " + from + " " + to] = [d, from, to]
}
def include = { String from, String to ->
    def i = ef.createIncludeInstance()
    i.setName("includes " + E[to].getName())
    i.setIncludingCase(E[from]); i.setAddition(E[to])
    mem.addElement(i, E[from])
    R["include " + from + " " + to] = [i, from, to]
}
def text = { String s -> def l = ef.createLiteralStringInstance(); l.setValue(s); return l }
def flow = { String activity, String from, String to, String name, String guard = null ->
    def f = ef.createControlFlowInstance()
    f.setName(name)
    f.setSource(E[from]); f.setTarget(E[to])
    mem.addElement(f, E[activity])
    if (guard) { attempt("guard of " + name) { f.setGuard(text(guard)) } }
    R["flow " + from + " " + to] = [f, from, to]
}
def machine = { String key, String name, String owner, String doc ->
    def m = make("StateMachine", key, name, owner, doc)
    def r = m.getRegion().isEmpty() ? null : m.getRegion().iterator().next()
    if (r == null) { r = ef.createRegionInstance(); mem.addElement(r, m) }
    r.setName(name + " region")
    E[key + ".region"] = r
}
def initial = { String key, String region ->
    def p = ef.createPseudostateInstance()
    p.setName("start")
    p.setKind(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum.INITIAL)
    mem.addElement(p, E[region]); E[key] = p
}
def transition = { String region, String from, String to, String guard = null ->
    def t = ef.createTransitionInstance()
    t.setName(E[from].getName() + " to " + E[to].getName())
    mem.addElement(t, E[region])
    t.setSource(E[from]); t.setTarget(E[to])
    if (guard) { attempt("guard of " + t.getName()) { def c = ef.createConstraintInstance(); c.setName(t.getName() + " guard"); c.setSpecification(text(guard)); t.setGuard(c) } }
    R["transition " + from + " " + to] = [t, from, to]
}
def connect = { String owner, String from, String to, String name ->
    def c = ef.createConnectorInstance()
    c.setName(name)
    mem.addElement(c, E[owner])
    def ends = c.getEnd()
    while (ends.size() < 2) { ends.add(ef.createConnectorEndInstance()) }
    ends[0].setRole(E[from]); ends[1].setRole(E[to])
    R["connect " + from + " " + to] = [c, from, to]
}

// ---- content: what this repository is ----------------------------------------------------------
def buildStructure = {
    make("Package", "root", ROOT, null, "Self-documentation of the cameo-mcp-tdd repository, generated by self_document.groovy. A test-driven contract, precise enough that an AI can build a Cameo MCP bridge from it alone.")
    make("Package", "repository", "Repository", "root", "The folders of the repository and how they depend on each other.")
    make("Package", "structure", "Structure", "root", "The bridge at run time, its tools and the test tooling.")
    make("Package", "requirements", "Requirements", "root", "A selection of the contract's rules, each with what satisfies it and the test that verifies it.")
    make("Package", "usecases", "Use Cases", "root", "Who does what with the repository.")
    make("Package", "behavior", "Behavior", "root", "How the contract is made, and how a write is handled.")

    make("Package", "contract", "cameo-contract.md", "repository", "The only specification an implementer receives: interfaces, behavior, examples and limits, each statement tagged with its evidence.")
    make("Package", "implementer", "cameo-implementer-package", "repository", "Conformance tests, fake plugin and fixtures. Given to implementers.")
    make("Package", "probe", "cameo-probe", "repository", "Runs small experiments in a live Cameo. Authors only.")
    make("Package", "refserver", "cameo-reference-server", "repository", "A server that proves the server tests can be passed. Authors only.")
    make("Package", "review", "review", "repository", "Live evidence, blind builds and the review record. Authors only.")
    depend("implementer", "contract", "tests", "repository")
    depend("refserver", "contract", "implements", "repository")
    depend("refserver", "implementer", "passes", "repository")
    depend("probe", "contract", "gives evidence for", "repository")
    depend("review", "probe", "keeps results of", "repository")

    block("system", "Bridge System", "structure", "Lets an AI client read and change a SysML model in Cameo.")
    block("client", "MCP Client", "structure", "The AI application. Starts the server and calls its tools.")
    block("server", "MCP Server", "structure", "Python 3.10 or newer, standard library only. Offers 40 tools and runs the rule checks.")
    block("plugin", "Cameo Plugin", "structure", "Java, inside Cameo. Serves 34 HTTP routes on 127.0.0.1, port 18740 by default. Not built yet.")
    block("cameo", "Cameo", "structure", "Cameo 2024x Refresh 3 HF3 on Java 17. Owns the model.")
    compose("system", "client", "client", "structure")
    compose("system", "server", "server", "structure")
    compose("system", "plugin", "plugin", "structure")
    compose("system", "cameo", "cameo", "structure")
    [["client", "server", "MCP over stdio"], ["server", "plugin", "JSON over HTTP"], ["plugin", "cameo", "Cameo Open API"]].each { a, b, n ->
        attempt("connector " + n) { connect("system", "part system." + a, "part system." + b, n) } }
}
def TOOLS = [
    basics  : ["Basics Tools", "API version 1", ["cameo_status", "cameo_get_capabilities", "cameo_get_project", "cameo_create_element", "cameo_get_element", "cameo_query_elements", "cameo_delete_element"]],
    diagrams: ["Diagram Tools", "API version 2", ["cameo_create_relationship", "cameo_get_relationships", "cameo_create_diagram", "cameo_list_diagrams", "cameo_get_diagram", "cameo_add_to_diagram", "cameo_add_diagram_path"]],
    editing : ["Editing Tools", "API version 3", ["cameo_get_specification", "cameo_set_specification", "cameo_apply_stereotype", "cameo_apply_profile", "cameo_get_transition", "cameo_set_transition", "cameo_get_state_behaviors", "cameo_set_state_behaviors", "cameo_get_containment_tree", "cameo_save_project"]],
    drawing : ["Drawing Tools", "API version 4", ["cameo_get_diagram_image", "cameo_move_shapes", "cameo_route_paths", "cameo_remove_from_diagram", "cameo_layout_diagram", "cameo_get_display_settings", "cameo_set_display_settings", "cameo_get_ui_state"]],
    checks  : ["Check Tools", "API version 5", ["cameo_check_requirements", "cameo_check_traceability", "cameo_check_activity", "cameo_check_interfaces", "cameo_check_diagram", "cameo_get_trace_graph", "cameo_list_validation_suites", "cameo_run_validation"]]
]
def buildTools = {
    TOOLS.each { key, t ->
        block(key, t[0], "structure", t[1] + ": " + t[2].size() + " tools.")
        t[2].each { String tool -> make("Operation", key + "." + tool, tool, key) }
        compose("server", key, key, "structure")
    }
    block("package", "Implementer Package", "structure", "Everything an implementer may use besides the contract.")
    block("conformance", "Conformance Suite", "structure", "161 black-box tests of the plugin's HTTP routes.")
    block("serversuite", "Server Suite", "structure", "72 tests of the MCP server over stdio.")
    block("fake", "Fake Plugin", "structure", "A stand-in for the plugin, made from the contract. 74 deliberate faults show that the tests notice defects.")
    block("fixtures", "Fixtures", "structure", "52 example requests and replies.")
    compose("package", "conformance", "conformance", "structure")
    compose("package", "serversuite", "serverSuite", "structure")
    compose("package", "fake", "fake", "structure")
    compose("package", "fixtures", "fixtures", "structure")
    block("harness", "Probe Harness", "structure", "Runs each probe several times and compares the results. Authors only.")
    block("shim", "Probe Shim", "structure", "A Groovy macro in Cameo that runs the harness's snippets. Local machine only, with a token.")
    block("reference", "Reference Server", "structure", "Passes the server suite; 54 deliberate faults are each caught. Authors only.")
    depend("conformance", "plugin", "tests plugin", "structure")
    depend("serversuite", "server", "tests server", "structure")
    depend("fake", "plugin", "stands in for", "structure")
    depend("harness", "shim", "sends snippets", "structure")
    depend("shim", "cameo", "runs inside", "structure")
    depend("reference", "server", "example of", "structure")
}
def buildEvidence = {
    block("clause", "Clause", "structure", "One capability, in five tiers: intent, interface, behavior, examples and limits.")
    block("statement", "Statement", "structure", "One rule. It carries one evidence tag.")
    block("test", "Test", "structure", "Every rule needs at least one test.")
    block("probeblock", "Probe", "structure", "One question about Cameo, as a small script.")
    block("evidence", "Evidence", "structure", "What Cameo did, recorded and compared over repeated runs.")
    block("defect", "Defect", "structure", "Something a builder could not know from the contract. Logged and closed.")
    make("Enumeration", "tag", "Evidence Tag", "structure", "How well a statement is known.")
    ["LIVE", "DECISION", "REF", "ASSUMED"].each { n -> attempt("literal " + n) { make("EnumerationLiteral", "tag." + n, n, "tag") } }
    compose("clause", "statement", "statement", "structure", "1..*")
    compose("probeblock", "evidence", "evidence", "structure", "0..*")
    depend("test", "statement", "verifies", "structure")
    depend("evidence", "statement", "supports", "structure")
    depend("defect", "clause", "improves", "structure")
    depend("statement", "tag", "tagged with", "structure")
}
def buildRequirements = {
    requirement("rLocal", "A-004", "Local only", "The plugin listens on 127.0.0.1 and nowhere else.")
    requirement("rStdlib", "A-005", "No installs", "The server needs only Python's standard library.")
    requirement("rAtomic", "G-006", "All or nothing", "A failed write leaves the model unchanged.")
    requirement("rBrowser", "G-013", "No browser access", "A web page cannot drive the plugin.")
    requirement("rPreview", "CL-ELM-003", "Preview first", "A delete only previews unless it is allowed to write.")
    depend("plugin", "rLocal", "satisfies A-004", "requirements", "Satisfy")
    depend("server", "rStdlib", "satisfies A-005", "requirements", "Satisfy")
    depend("plugin", "rAtomic", "satisfies G-006", "requirements", "Satisfy")
    depend("plugin", "rBrowser", "satisfies G-013", "requirements", "Satisfy")
    depend("plugin", "rPreview", "satisfies CL-ELM-003", "requirements", "Satisfy")
    [["rLocal", "T-HSK-001-05"], ["rStdlib", "T-MCP-001-09"], ["rAtomic", "T-ELM-002-06"], ["rBrowser", "T-GLB-001-05"], ["rPreview", "T-ELM-003-01"]].each { r, id ->
        def t = make("Activity", id, id, "requirements", "A test in the implementer package.")
        attempt("TestCase on " + id) { helper.addStereotype(t, st("TestCase")) }
        depend(id, r, "verifies " + E[r].getName(), "requirements", "Verify")
    }
}
def buildUseCases = {
    make("Actor", "author", "Contract Author", "usecases", "Reads the reference, runs probes and writes the contract.")
    make("Actor", "builder", "Implementer", "usecases", "Builds from the contract and the implementer package alone.")
    make("Actor", "modeler", "Modeler", "usecases", "Uses Cameo, and runs the probes on that machine.")
    [ucProbe: "Probe Cameo", ucEvidence: "Review evidence", ucContract: "Write contract", ucFaults: "Prove tests catch faults",
     ucBuild: "Build the bridge", ucRun: "Run conformance tests", ucModel: "Edit model through AI"].each { k, n -> make("UseCase", k, n, "usecases") }
    [["author", "ucContract", "writes"], ["author", "ucEvidence", "reviews"], ["modeler", "ucProbe", "runs"], ["modeler", "ucModel", "requests"], ["builder", "ucBuild", "builds"]].each { a, u, role ->
        attempt("association " + a + " " + u) { associate(a, u, role, "usecases") } }
    [["ucContract", "ucFaults"], ["ucBuild", "ucRun"], ["ucEvidence", "ucProbe"]].each { a, b -> attempt("include " + b) { include(a, b) } }
}
def buildActivities = {
    make("Activity", "aContract", "Develop a Clause", "behavior", "How one clause goes from a question to a frozen specification.")
    def a = { String type, String key, String name -> make(type, key, name, "aContract") }
    a("InitialNode", "c0", "start"); a("MergeNode", "cAgain", "revise"); a("OpaqueAction", "c1", "Write clause"); a("OpaqueAction", "c2", "Write tests and fake")
    a("OpaqueAction", "c3", "Probe Cameo"); a("DecisionNode", "cd1", "As assumed?"); a("OpaqueAction", "c4", "Blind build")
    a("DecisionNode", "cd2", "New defects?"); a("OpaqueAction", "c5", "Log defects"); a("OpaqueAction", "c6", "Freeze clause"); a("ActivityFinalNode", "c9", "done")
    flow("aContract", "c0", "cAgain", "begin"); flow("aContract", "cAgain", "c1", "draft"); flow("aContract", "c1", "c2", "clause"); flow("aContract", "c2", "c3", "tests")
    flow("aContract", "c3", "cd1", "evidence"); flow("aContract", "cd1", "cAgain", "correct", "no"); flow("aContract", "cd1", "c4", "confirmed", "yes")
    flow("aContract", "c4", "cd2", "result"); flow("aContract", "cd2", "c5", "found", "yes"); flow("aContract", "c5", "cAgain", "defects")
    flow("aContract", "cd2", "c6", "clean", "no"); flow("aContract", "c6", "c9", "frozen")

    make("Activity", "aWrite", "Handle a Write", "behavior", "What the plugin does with a write request (contract G-004, G-006, G-008, G-010).")
    def w = { String type, String key, String name -> make(type, key, name, "aWrite") }
    w("InitialNode", "w0", "start"); w("OpaqueAction", "w1", "Receive request"); w("DecisionNode", "wd1", "Request valid?"); w("DecisionNode", "wd2", "Project open?")
    w("DecisionNode", "wd3", "Clause checks pass?"); w("DecisionNode", "wd4", "Session free?"); w("OpaqueAction", "w2", "Change model in session"); w("DecisionNode", "wd5", "Worked?")
    w("OpaqueAction", "w3", "Close session"); w("OpaqueAction", "w4", "Reply with result"); w("OpaqueAction", "w5", "Cancel session"); w("MergeNode", "wm", "refused")
    w("OpaqueAction", "w6", "Reply with error"); w("ActivityFinalNode", "w8", "written"); w("ActivityFinalNode", "w9", "unchanged")
    flow("aWrite", "w0", "w1", "begin"); flow("aWrite", "w1", "wd1", "request")
    flow("aWrite", "wd1", "wd2", "valid", "yes"); flow("aWrite", "wd2", "wd3", "open", "yes"); flow("aWrite", "wd3", "wd4", "accepted", "yes"); flow("aWrite", "wd4", "w2", "free", "yes")
    flow("aWrite", "wd1", "wm", "INVALID_REQUEST", "no"); flow("aWrite", "wd2", "wm", "NO_ACTIVE_PROJECT", "no"); flow("aWrite", "wd3", "wm", "clause error", "no"); flow("aWrite", "wd4", "wm", "SESSION_CONFLICT", "no")
    flow("aWrite", "w2", "wd5", "outcome"); flow("aWrite", "wd5", "w3", "success", "yes"); flow("aWrite", "wd5", "w5", "failure", "no"); flow("aWrite", "w5", "wm", "rolled back")
    flow("aWrite", "w3", "w4", "committed"); flow("aWrite", "w4", "w8", "sent"); flow("aWrite", "wm", "w6", "error"); flow("aWrite", "w6", "w9", "sent error")
}
def buildMachines = {
    machine("mClause", "Clause Status", "behavior", "Contract section 2.2.")
    initial("s0", "mClause.region")
    [["sDraft", "DRAFT", "Written; open items remain."], ["sProbed", "PROBED", "Probes have run; nothing is assumed any more."],
     ["sReady", "READY", "Every statement is LIVE or DECISION and has a test."], ["sFrozen", "FROZEN", "Survived a blind build without new defects."]].each { k, n, d -> make("State", k, n, "mClause.region", d) }
    transition("mClause.region", "s0", "sDraft"); transition("mClause.region", "sDraft", "sProbed", "nothing assumed")
    transition("mClause.region", "sProbed", "sReady", "every statement tested"); transition("mClause.region", "sReady", "sFrozen", "blind build finds no defects")

    machine("mWrite", "Write Timing", "behavior", "What the 25 s limit means for a write (contract G-008).")
    initial("t0", "mWrite.region")
    [["tQueued", "Queued", "Waiting for Cameo's user interface thread."], ["tRunning", "Running", "The session is open and cannot be stopped."],
     ["tLate", "Running Late", "The client was told TIMEOUT with started true; the write may still commit."], ["tNever", "Never Started", "The client was told TIMEOUT with started false; safe to retry."],
     ["tCommitted", "Committed", "The change is in the model."], ["tCancelled", "Cancelled", "The write failed and was undone."]].each { k, n, d -> make("State", k, n, "mWrite.region", d) }
    transition("mWrite.region", "t0", "tQueued"); transition("mWrite.region", "tQueued", "tRunning", "Cameo is free"); transition("mWrite.region", "tQueued", "tNever", "25 s passed")
    transition("mWrite.region", "tRunning", "tCommitted", "worked"); transition("mWrite.region", "tRunning", "tCancelled", "failed"); transition("mWrite.region", "tRunning", "tLate", "25 s passed")
    transition("mWrite.region", "tLate", "tCommitted", "worked"); transition("mWrite.region", "tLate", "tCancelled", "failed")
}

// ---- diagrams: name, Cameo's type names to try, owner, documentation, shapes [key, x, y, width, height],
//      options: lines (a Cameo path style), bends (relationship -> bend points from source to target) ----
def BDD = ["SysML Block Definition Diagram"]
def ACT = ["SysML Activity Diagram", "Activity Diagram"]
def STM = ["SysML State Machine Diagram", "State Machine Diagram"]
def structureDiagrams = { [
    ["01 Repository Map", ["SysML Package Diagram", "Package Diagram"], "repository", "Start here. The folders and what each one needs.",
     [["contract", 420, 80, 240, 80], ["implementer", 80, 300, 260, 80], ["probe", 740, 300, 220, 80], ["refserver", 420, 520, 240, 80], ["review", 740, 520, 220, 80]]],
    ["02 System Context", BDD, "structure", "The four parts of the bridge at run time.",
     [["system", 440, 80, 240, 120], ["client", 60, 360, 220, 80], ["server", 330, 360, 220, 120], ["plugin", 600, 360, 220, 80], ["cameo", 870, 360, 220, 80]]],
    ["03 Runtime Connections", ["SysML Internal Block Diagram"], "system", "How the four parts talk to each other.",
     [["part system.client", 60, 120, 200, 80], ["part system.server", 460, 120, 200, 80], ["part system.plugin", 860, 120, 200, 80], ["part system.cameo", 1260, 120, 200, 80]]],
    ["04 Tool Catalogue", BDD, "structure", "All 40 tools, grouped by the API version that adds them.",
     [["server", 740, 80, 260, 160], ["basics", 60, 420, 280, 220], ["diagrams", 400, 420, 280, 220], ["editing", 740, 420, 280, 270], ["drawing", 1080, 420, 280, 240], ["checks", 1420, 420, 280, 240]]],
    ["05 Test Tooling", BDD, "structure", "What tests what. The bottom row is for authors only.",
     [["package", 480, 80, 260, 140], ["fixtures", 60, 340, 200, 70], ["fake", 330, 340, 200, 70], ["conformance", 600, 340, 200, 70], ["serversuite", 960, 340, 200, 70],
      ["cameo", 60, 560, 200, 70], ["plugin", 460, 560, 220, 70], ["server", 960, 560, 220, 130], ["shim", 60, 800, 200, 70], ["harness", 460, 800, 220, 70], ["reference", 960, 800, 220, 70]]],
    ["06 Evidence Model", BDD, "structure", "Why a statement in the contract can be trusted.",
     [["defect", 60, 80, 200, 70], ["clause", 440, 80, 220, 90], ["test", 60, 340, 200, 70], ["statement", 440, 340, 220, 70], ["evidence", 860, 340, 200, 70], ["tag", 440, 560, 220, 130], ["probeblock", 860, 80, 200, 90]]]
] }
def behaviorDiagrams = { [
    ["07 Key Rules", ["Requirement Diagram", "SysML Requirement Diagram"], "requirements", "Five rules, what satisfies them and the test that verifies each.",
     [["server", 60, 100, 220, 130], ["plugin", 60, 560, 220, 80],
      ["rStdlib", 500, 80, 420, 110], ["rLocal", 500, 280, 420, 110], ["rAtomic", 500, 480, 420, 110], ["rBrowser", 500, 680, 420, 110], ["rPreview", 500, 880, 420, 110],
      ["T-MCP-001-09", 1140, 95, 200, 70], ["T-HSK-001-05", 1140, 295, 200, 70], ["T-ELM-002-06", 1140, 495, 200, 70], ["T-GLB-001-05", 1140, 695, 200, 70], ["T-ELM-003-01", 1140, 895, 200, 70]]],
    ["08 Who Does What", ["SysML Use Case Diagram", "Use Case Diagram"], "usecases", "The three roles and their work.",
     [["author", 80, 130, 60, 90], ["modeler", 80, 400, 60, 90], ["builder", 80, 640, 60, 90],
      ["ucContract", 340, 80, 200, 70], ["ucEvidence", 340, 220, 200, 70], ["ucProbe", 340, 380, 200, 70], ["ucModel", 340, 510, 200, 70], ["ucBuild", 340, 650, 200, 70],
      ["ucFaults", 720, 80, 220, 70], ["ucRun", 720, 650, 220, 70]]],
    ["09 Develop a Clause", ACT, "aContract", "Test first, probe, then a blind build; every surprise goes back into the contract.",
     [["c0", 90, 100, 20, 20], ["cAgain", 240, 90, 40, 40], ["c1", 400, 80, 160, 60], ["c2", 680, 80, 180, 60], ["c3", 980, 80, 160, 60], ["cd1", 1040, 260, 40, 40],
      ["c4", 980, 420, 160, 60], ["cd2", 760, 430, 40, 40], ["c5", 400, 420, 160, 60], ["c6", 700, 600, 160, 60], ["c9", 980, 620, 20, 20]],
     [lines: "OBLIQUE", bends: ["flow cd1 cAgain": [[340, 285]], "flow c5 cAgain": [[265, 455]]]]],
    ["10 Handle a Write", ACT, "aWrite", "The checks come in a fixed order, and a failure leaves the model unchanged.",
     [["w0", 90, 100, 20, 20], ["w1", 200, 80, 160, 60], ["wd1", 480, 90, 40, 40], ["wd2", 480, 230, 40, 40], ["wd3", 480, 370, 40, 40], ["wd4", 480, 510, 40, 40],
      ["w2", 400, 640, 200, 60], ["wd5", 480, 780, 40, 40], ["w3", 420, 900, 160, 60], ["w4", 420, 1040, 160, 60], ["w8", 490, 1180, 20, 20],
      ["w5", 740, 770, 160, 60], ["wm", 1000, 370, 40, 40], ["w6", 1160, 360, 160, 60], ["w9", 1440, 380, 20, 20]],
     [lines: "OBLIQUE", bends: ["flow wd1 wm": [[1025, 115]], "flow w5 wm": [[1025, 805]]]]],
    ["11 Clause Status", STM, "mClause", "How trust in a clause grows.",
     [["s0", 80, 140, 20, 20], ["sDraft", 200, 120, 140, 60], ["sProbed", 540, 120, 140, 60], ["sReady", 900, 120, 140, 60], ["sFrozen", 1300, 120, 140, 60]]],
    ["12 Write Timing", STM, "mWrite", "Why a timeout reply says whether the write had started.",
     [["t0", 80, 280, 20, 20], ["tQueued", 200, 260, 160, 60], ["tNever", 200, 480, 160, 60], ["tRunning", 560, 260, 160, 60], ["tLate", 1260, 260, 160, 60],
      ["tCommitted", 910, 80, 160, 60], ["tCancelled", 910, 440, 160, 60]], [lines: "OBLIQUE", bends: [:]]]
] }

// ---- drawing and reading back ------------------------------------------------------------------
def elementOf = { Object pe -> try { return pe.getElement() } catch (Throwable ignored) { return null } }
def isPath = { Object pe -> pe instanceof com.nomagic.magicdraw.uml.symbols.paths.PathElement }
// A shape's header and compartments are views of the same element (seen live), so the search stops at the outermost one.
// It does not look inside a line either: an association's end labels are views of the blocks they belong to.
def viewsOf
viewsOf = { Object pe, Object element ->
    def l = []
    new ArrayList(pe.getPresentationElements() ?: []).each { if (elementOf(it) == element) { l << it } else if (!isPath(it)) { l.addAll(viewsOf(it, element)) } }
    return l
}
def trail = { Object pe -> def l = []; for (def x = pe; x != null && l.size() < 6; x = x.getParent()) { l << x.getClass().getSimpleName() }; return l.reverse().join(" > ") }
def rect = { Object pe -> def b = pe.getBounds(); new java.awt.Rectangle(b.x as int, b.y as int, b.width as int, b.height as int) }
def points = { Object path -> path.getAllBreakPoints().collect { new java.awt.Point(it.x as int, it.y as int) } }
def setting = { Object pe, String id, Object value ->
    def manager = pe.getPropertyManager().clone()
    def property = manager.getProperties().find { String.valueOf(it.getID()) == id }
    if (property == null) { throw new IllegalStateException("no display setting " + id) }
    property.setValue(value)
    pem.setPresentationElementProperties(pe, manager)
}
def folder = new File(System.getProperty("user.home"), "cameo-self-document/" + new java.text.SimpleDateFormat("yyyyMMdd-HHmmss").format(new Date()))
def totals = [passed: 0, failed: 0]

def draw = { List spec ->
    def (String name, List types, String owner, String doc, List places) = spec
    def options = spec.size() > 5 ? spec[5] : [:]
    def faults = []
    def shapes = [:]
    def dpe = null
    problems.clear()
    try {
        dpe = session("Self-document: " + name) {
            def d = null
            for (String type in types) {
                try { d = mem.createDiagram(type, E[owner]); break } catch (IllegalArgumentException e) { if (type == types.last()) { throw e } }
            }
            d.setName(name)
            attempt("documentation") { com.nomagic.uml2.ext.jmi.helpers.CoreHelper.setComment(d, doc) }
            def p = project.getDiagram(d); p.ensureLoaded()
            places.each { key, x, y, w, h ->
                attempt("shape " + key) {
                    def s = pem.createShapeElement(E[key], p, true, new java.awt.Point(x, y))
                    pem.reshapeShapeElement(s, new java.awt.Rectangle(x, y, w, h))
                    shapes[key] = s
                }
            }
            return p
        }
        // Cameo draws relationships between shown elements by itself, so look first and draw what is missing.
        def expected = R.findAll { k, r -> shapes[r[1]] != null && shapes[r[2]] != null }
        def missing = expected.findAll { k, r -> viewsOf(dpe, r[0]).isEmpty() }
        if (missing) {
            session("Self-document: paths of " + name) {
                missing.each { k, r ->
                    try { pem.createPathElement(r[0], shapes[r[1]], shapes[r[2]]) }
                    catch (Throwable first) { attempt("path " + k) { pem.createPathElement(r[0], shapes[r[2]], shapes[r[1]]) } }
                }
            }
        }
        def lines = expected.collectEntries { k, r -> [(k): viewsOf(dpe, r[0])[0]] }.findAll { k, v -> v != null }
        session("Self-document: display of " + name) {
            shapes.each { k, v ->
                def kind = E[k].eClass().getName()
                // By default Cameo shows an opaque action's body, which is empty here, and hides operations.
                if (kind == "OpaqueAction") { attempt("name of " + k) { setting(v, "OPAQUE_ACTION_DISPLAY_MODE", "SHOW_ACTION_NAME") } }
                if (kind == "Class" && TOOLS.containsKey(k)) { attempt("operations of " + k) { setting(v, "SUPPRESS_CLASS_OPERATIONS", false) } }
            }
            lines.each { k, v ->
                if (R[k][0].eClass().getName() == "Association") { attempt("label of " + k) { setting(v, "SHOW_NAME", false) } }
                if (options.lines) { attempt("style of " + k) { setting(v, "LINK_LINE_STYLE", options.lines) } }
            }
        }
        if (options.lines) {
            session("Self-document: routes of " + name) {
                lines.each { k, v -> attempt("route of " + k) {
                    def bends = (options.bends[k] ?: []).collect { new java.awt.Point(it[0], it[1]) }
                    pem.changePathBreakPoints(v, [v.getSupplierPoint()] + bends.reverse() + [v.getClientPoint()])
                } }
            }
        }
        // A line may touch its own two shapes at the edge, but not run through their middle or through any other shape.
        def crossing = {
            def found = []
            lines.each { k, v ->
                def p = points(v)
                shapes.each { sk, sv ->
                    def b = rect(sv); boolean own = sk == R[k][1] || sk == R[k][2]
                    b.grow(own ? -(int) (b.width / 4) : -2, own ? -(int) (b.height / 4) : -2)
                    if ((1..<p.size()).any { i -> b.intersectsLine(p[i - 1].x, p[i - 1].y, p[i].x, p[i].y) }) { found << (k + " runs through " + sk) }
                }
            }
            return found
        }
        def overlapping = { def l = shapes.collect { k, s -> [k, rect(s)] }
            [l, l].combinations().findAll { a, b -> a[0] < b[0] && a[1].intersects(b[1]) }.collect { a, b -> a[0] + " and " + b[0] } }
        def laidOut = false
        if (overlapping()) { attempt("layout") { session("Self-document: layout of " + name) { laidOut = dpe.layout(true) } } }

        // The test: one shape per element, one line per relationship, nothing on top of or running through anything else.
        places.each { p -> def v = viewsOf(dpe, E[p[0]]); if (v.size() != 1) { faults << (p[0] + " has " + v.size() + " shapes: " + v.collect { trail(it) }) } }
        expected.each { k, r -> def n = viewsOf(dpe, r[0]).size(); if (n != 1) { faults << (k + " has " + n + " paths") } }
        overlapping().each { faults << ("overlap: " + it) }
        crossing().each { faults << it }
        options.bends?.each { k, b -> if (lines[k] == null || points(lines[k]).size() != b.size() + 2) { faults << (k + " did not keep its bends") } }
        attempt("picture") {
            def image = com.nomagic.magicdraw.export.image.ImageExporter.export(dpe, false, 100)
            javax.imageio.ImageIO.write(image, "png", new File(folder, name.replace(" ", "-") + ".png"))
        }
        faults.addAll(problems)
        note((faults ? "FAIL " : "PASS ") + name + ": " + dpe.getDiagramType().getType() + ", " + shapes.size() + " shapes, " + expected.size() +
             " paths (" + (expected.size() - missing.size()) + " drawn by Cameo)" + (laidOut ? ", laid out by Cameo" : ""))
    } catch (Throwable t) {
        faults.addAll(problems); faults << why(t)
        note("FAIL " + name)
    }
    faults.each { note("     " + it) }
    totals[faults ? "failed" : "passed"]++
    return dpe
}

def run = {
    if (st("Block") == null) { say("This project has no SysML profile. Create a new SysML project and run the macro again."); return }
    if (sm.isSessionCreated(project)) { say("Another edit is in progress in Cameo. Finish it and run the macro again."); return }
    if (model.getOwnedElement().any { named.isInstance(it) && it.getName() == ROOT }) { say("The project already has a package named " + ROOT + ". Delete or rename it and run the macro again."); return }
    if (!folder.mkdirs()) { say("Cannot create " + folder); return }
    try {
        try { session("Self-document: model") { [buildStructure, buildTools, buildEvidence, buildRequirements, buildUseCases, buildActivities, buildMachines].each { it.call() } } }
        catch (Throwable t) { note("FAIL model: " + why(t) + ". Nothing was added."); problems.each { note("     " + it) }; return }
        attempt("requirement Ids") {
            session("Self-document: requirement Ids") { IDS.each { k, id -> helper.setStereotypePropertyValue(E[k], st("Requirement"), "Id", id) } }
            IDS.each { k, id -> def now = helper.getStereotypePropertyValue(E[k], st("Requirement"), "Id").collect { String.valueOf(it) }
                if (now != [id]) { problems << (id + " reads back as " + now) } }
        }
        note((problems ? "FAIL" : "PASS") + " model: " + E.size() + " elements, " + R.size() + " relationships")
        problems.each { note("     " + it) }
        totals[problems ? "failed" : "passed"]++
        def first = null
        (structureDiagrams() + behaviorDiagrams()).each { def d = draw(it); if (first == null) { first = d } }
        if (first != null) { try { first.open() } catch (Throwable t) { note("Could not open the first diagram: " + why(t)) } }
        note(totals.passed + " passed, " + totals.failed + " failed. The project has not been saved.")
    } finally {
        new File(folder, "report.txt").setText(report.join(System.lineSeparator()) + System.lineSeparator(), "UTF-8")
        say("Report and pictures: " + folder)
    }
}
if (SwingUtilities.isEventDispatchThread()) { run.call() } else { SwingUtilities.invokeAndWait(run as Runnable) }
