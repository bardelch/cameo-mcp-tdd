"""Releases 0.6 and 0.7, written 2026-12-31 without Cameo: requirements made in one go, tables, matrices, reports and Relation Maps.

The method names come from the vendor's public 2024x API documentation, not from a run; a wrong one shows as "threw ...".
Nothing here fills a table from a script, and no report is generated. See review/DRAFT-0.6.md for the questions.
"""
from .followup import _probe

REQUIREMENTS = r"""
def req = { String n, Object owner -> def e = add("Class", n, owner); helper.addStereotype(e, st("Requirement")); return e }
def tag = { Object e, String t -> def l = helper.getStereotypePropertyValue(e, st("Requirement"), t); l.isEmpty() || l.get(0) == null ? null : String.valueOf(l.get(0)) }
def setTag = { Object e, String t, String v -> helper.setStereotypePropertyValue(e, st("Requirement"), t, v) }
"""

TABLE = REQUIREMENTS + r"""
def gtm = com.nomagic.generictable.GenericTableManager
def KEY = "cameo.probe.tab003"
def cell = { Object t, Object e, String id -> read { def q = gtm.getCellValue(t, e, id); q == null ? null : [q.getClass().getSimpleName(), q.getValue() == null ? null : String.valueOf(q.getValue()).take(60)] } }
def again = { def pkg = find("__probe_tab003__"); def t = pkg.getOwnedElement().find { it.eClass().getName() == "Diagram" }; def l = pkg.getOwnedElement().findAll { it.eClass().getName() == "Class" }; [pkg: pkg, t: t, first: l.find { it.getName() == "r0" }, all: l] }
def ids = { def v = [name: gtm.getColumnIDByPropertyName("name"), text: gtm.getColumnIDByTag("Text", st("Requirement")), derived: "QPROP:Element:SatisfiedBy", plainText: "QPROP:Element:Text"]; v }
"""

SIZES = REQUIREMENTS + r"""
def gtm = com.nomagic.generictable.GenericTableManager
def SLOW = "cameo.probe.tab004"
def part = { String n -> find("__probe_tab004__").getOwnedElement().find { named.isInstance(it) && it.getName() == n } }
def fillUp = { String n, int count -> System.getProperty(SLOW) != null ? "not tried" : inSession { def p = part(n); count.times { def e = req("r" + it, p); setTag(e, "Text", "It shall do " + it + ".") } } }
def readAll = { List names -> if (System.getProperty(SLOW) != null) { return "not tried" }
  def t = find("__probe_tab004__").getOwnedElement().find { it.eClass().getName() == "Diagram" }; def put = inSession { gtm.setScope(t, names.collect { part(it) }) }
  long start = System.nanoTime(); def n = read { gtm.getCellValues(t).size() }; if (System.nanoTime() - start > 5000000000L) { System.setProperty(SLOW, "yes") }; [put, n] }
"""

PROBES = (
    _probe("P-REQ-001", ("CL-REQ-003", "CL-STR-001"),
           "Cameo numbers many new requirements of one session when it closes, over any Id set in it. Ids set in a second session stay, and an Id of an "
           "older requirement can be changed in the first one. Records whether the numbers follow the order of creation, also for one inside another.", REQUIREMENTS + r"""
def pkg = package_("__probe_req001__"); def old = null; def made = [:]
out.old = inSession { old = req("old", pkg) }
out.make = inSession { ["a", "b", "c"].each { made[it] = req(it, pkg) }; made.inB = req("inB", made.b); made.d = req("d", pkg); setTag(made.a, "Id", "MINE-1"); setTag(made.a, "Text", "It shall."); setTag(old, "Id", "OLD-1") }
def ids = { read { made.collectEntries { k, e -> [k, tag(e, "Id")] } } }
def first = ids()
out.all = [everyOneHasAnId: first.values().every { it }, allDifferent: (first.values() as Set).size() == made.size(), mineKept: first.a == "MINE-1", textKept: read { tag(made.a, "Text") }, oldChanged: read { tag(old, "Id") }]
out.inOrder = read { def n = ["a", "b", "c", "d"].collect { (first[it] =~ /\d+$/)[0] as int }; n == n.sort(false) }
out.second = [inSession { made.each { k, e -> setTag(e, "Id", "SET-" + k) } }, ids()]
out.later = [inSession { made.a.setName("renamed") }, ids().a, read { tag(old, "Id") }]
out.undo = [undo(), undo(), ids() == first, undo(), read { pkg.getOwnedElement().collect { it.getName() } }]"""),
    _probe("P-TAB-001", ("CL-TAB-001",),
           "GenericTableManager makes a generic table in the root model inside a session, takes element types, rows and columns, and gives cells as Property "
           "objects, all without opening the table. Records what else in the model changes, and where the table lies.", REQUIREMENTS + r"""
def gtm = com.nomagic.generictable.GenericTableManager
def pkg = package_("__probe_tab001__"); def r = [:]
out.make = inSession { r.one = req("one", pkg); r.two = req("two", pkg); setTag(r.one, "Text", "It shall."); r.inside = req("inside", r.one) }
def everything = { read { def l = []; def w; w = { e -> e.getOwnedElement().each { l.add(it.eClass().getName() + ":" + (named.isInstance(it) ? it.getName() : "")); w(it) } }; w(primaryModel); l } }
def before = everything(); def t = null
out.withoutSession = [attempt { t = gtm.createGenericTable(project, "__probe_tab001_none__") }, t == null ? null : label(t.getOwner())]
if (t != null) { out.removedNone = inSession { mem.removeElement(t) } }
t = null; out.create = inSession { t = gtm.createGenericTable(project, "__probe_tab001_table__") }
if (t == null) { return __json(out) }
out.where = read { [label(t), label(t.getOwner()), t.getAppliedStereotype().collect { it.getName() }.sort()] }
out.added = diff(before, everything())
out.types = [inSession { gtm.setTableElementTypes(t, [st("Requirement")]) }, read { gtm.getTableElementTypes(t).collect { label(it) } }]
out.possible = read { def l = gtm.getPossibleColumnIDs(st("Requirement")); [l.size(), l.collect { String.valueOf(it) }.sort().take(40)] }
out.columnsAtFirst = read { gtm.getColumnIds(t).collect { [it, gtm.getColumnNameById(t, it)] } }
def c = [:]; out.ids = read { c.name = gtm.getColumnIDByPropertyName("name"); c.text = gtm.getColumnIDByTag("Text", st("Requirement")); c.id = gtm.getColumnIDByTag("Id", st("Requirement")); c }
out.addColumns = [inSession { gtm.addColumnsById(t, [c.text, c.id]) }, read { gtm.getColumnIds(t) }, read { gtm.getVisibleColumnIds(t) }]
out.rows = [inSession { gtm.addRowElement(t, r.one); gtm.addRowElement(t, r.two) }, read { gtm.getRowElements(t).collect { label(it) } }, read { gtm.getVisibleRowElements(t).collect { label(it) } }]
def cell = { Object e, String id -> read { def p = gtm.getCellValue(t, e, id); p == null ? null : [p.getClass().getSimpleName(), p.getValue() == null ? null : p.getValue().getClass().getSimpleName(), String.valueOf(p.getValue())] } }
out.cells = [name: cell(r.one, c.name), text: cell(r.one, c.text), noText: cell(r.two, c.text), notARow: cell(r.inside, c.name), noColumn: cell(r.one, "NO_SUCH_COLUMN")]
out.noSuchColumn = [inSession { gtm.addColumnsById(t, ["NO_SUCH_COLUMN"]) }, read { gtm.getColumnIds(t).size() }]
out.scope = [inSession { gtm.setScope(t, [pkg]) }, read { gtm.getScope(t).collect { label(it) } }, read { gtm.getRowElements(t).collect { label(it) } }]
out.changed = [inSession { setTag(r.one, "Text", "It shall now.") }, cell(r.one, c.text)]
out.removeRow = [inSession { gtm.removeRowElement(t, r.two) }, read { gtm.getRowElements(t).collect { label(it) } }, read { r.two.getOwner() != null }]
out.open = read { def d = project.getDiagram(t); d == null ? null : d.isLoaded() }
out.moved = [inSession { mem.moveElement(t, pkg) }, label(t.getOwner())]"""),
    _probe("P-TAB-002", ("CL-TAB-001",),
           "Every way a table's column can hold something Cameo evaluates has a column ID that can be told from a plain property's or tag's. Records the beginnings of "
           "the column IDs that Cameo offers, and the tags of a table's own stereotypes, where a stored expression or query would be. It evaluates none.", REQUIREMENTS + r"""
def gtm = com.nomagic.generictable.GenericTableManager
def start = { Object id -> def m = (String.valueOf(id) =~ /^[A-Za-z_]+/); m.find() ? m.group() : "other" }
def offered = { Object type -> read { gtm.getPossibleColumnIDs(type).collect { start(it) }.countBy { it }.sort() } }
out.offered = [Requirement: offered(st("Requirement")), Block: offered(st("Block"))]
def pkg = package_("__probe_tab002__"); def t = null
out.create = inSession { t = gtm.createGenericTable(project, "__probe_tab002_table__") }
if (t == null) { return __json(out) }
out.tags = read { t.getAppliedStereotype().collectEntries { s -> [s.getName(), helper.getPropertiesWithDerived(s).collect { p -> [p.getName(), p.getType() == null ? null : p.getType().getName(), p.getUpper()] }.sort { String.valueOf(it) }] } }
out.methods = read { gtm.getMethods().findAll { java.lang.reflect.Modifier.isStatic(it.getModifiers()) }.collect { it.getName() + "(" + it.getParameterTypes().collect { p -> p.getSimpleName() }.join(",") + ")" }.unique().sort() }"""),
    _probe("P-TAB-003", ("CL-TAB-001",),
           "getCellValues reads a whole closed table at once, in the order of its rows and columns, and takes hardly longer than one getCellValue, which builds the whole table each "
           "time (seen live on 2027-01-01: about 0.45 s a cell with 1,000 rows). A Requirement's Text comes as the plain property QPROP:Element:Text, while the column of the tag "
           "stays empty, also after waitForCellValuesLoad. The report's timings show how long each step takes. Never read many cells one by one: that holds Cameo up for minutes.", TABLE + r"""
def pkg = package_("__probe_tab003__"); def t = null
out.make = inSession { 200.times { def e = req("r" + it, pkg); setTag(e, "Text", "It shall do " + it + ".") } }
out.table = inSession { t = gtm.createGenericTable(project, "__probe_tab003_table__"); mem.moveElement(t, pkg); gtm.setTableElementTypes(t, [st("Requirement")]); gtm.setScope(t, [pkg]); gtm.addColumnsById(t, ids().values() as List) }
System.clearProperty(KEY); out.rows = read { [gtm.getRowElements(t).size(), gtm.getVisibleRowElements(t).size()] }""",
           observe=(("one-cell", TABLE + "def a = again(); out.cell = cell(a.t, a.first, ids().plainText)"),
                    ("all-cells", TABLE + r"""
def a = again(); def v = read { gtm.getCellValues(a.t) }; out.kind = v == null ? null : v.getClass().getName()
out.signature = gtm.getMethods().find { it.getName() == "getCellValues" }.toGenericString()
if (v instanceof Map) { out.size = v.size(); def plainly = { q -> q == null ? null : [q.getClass().getSimpleName(), q.getValue() instanceof String ? q.getValue() : q.getValue() == null ? null : q.getValue().getClass().getSimpleName()] }
  out.columns = v[a.first].keySet().collect { String.valueOf(it) }; out.first = v[a.first].collectEntries { k, q -> [k, plainly(q)] }; out.inOrder = v.keySet().collect { it.getName() } == (0..<v.size()).collect { "r" + it } }"""),
                    ("start-waiting", TABLE + r"""
def a = again(); Thread.startDaemon { try { gtm.waitForCellValuesLoad(a.t); System.setProperty(KEY, "came back") } catch (Throwable x) { System.setProperty(KEY, "threw " + x.getClass().getName()) } }; out.started = true"""),
                    ("waited", TABLE + "def a = again(); out.wait = System.getProperty(KEY); out.tag = cell(a.t, a.first, ids().text)"),
                    ("without-table", TABLE + "def a = again(); out.read = read { a.all.count { it.getName() != null && tag(it, 'Text') != null } }"))),
    _probe("P-TAB-004", ("CL-TAB-001",),
           "One getCellValues of a closed table grows evenly with its rows. Done with 200, 500, 1,000 and 2,000 requirements and four columns; the report's timings show how long "
           "each read takes. After a read of more than 5 seconds the larger ones are not tried, because nothing can stop a read.", SIZES + r"""
def pkg = package_("__probe_tab004__"); def t = null; System.clearProperty(SLOW)
inSession { ["a", "b", "c", "d"].each { add("Package", it, pkg) }; t = gtm.createGenericTable(project, "__probe_tab004_table__"); mem.moveElement(t, pkg)
  gtm.setTableElementTypes(t, [st("Requirement")]); gtm.addColumnsById(t, ["QPROP:Element:name", "QPROP:Element:Text", "QPROP:Element:Id"]) }
out.made = fillUp("a", 200)""",
           observe=(("read-200", SIZES + 'out.rows = readAll(["a"])'), ("make-500", SIZES + 'out.made = fillUp("b", 300)'), ("read-500", SIZES + 'out.rows = readAll(["a", "b"])'),
                    ("make-1000", SIZES + 'out.made = fillUp("c", 500)'), ("read-1000", SIZES + 'out.rows = readAll(["a", "b", "c"])'),
                    ("make-1500", SIZES + 'out.made = fillUp("d", 500)'), ("make-2000", SIZES + 'out.made = fillUp("d", 500)'), ("read-2000", SIZES + 'out.rows = readAll(["a", "b", "c", "d"])'))),
    _probe("P-TAB-006", ("CL-TAB-001", "CL-TAB-002", "CL-TAB-003"),
           "The steps of CL-TAB-001 B1 make a small table, also next to one of the same name, and its set-up is stored in the tags of DiagramTable: columnIds in the order of the "
           "columns (nothing at first), scope and rowElementType. No tag says that somebody added rows by hand, or that there is a query. The class loader of Application, which "
           "a plugin sees, finds GenericTableManager. Records which jar that lies in, and of which class an owner's cell and an empty one are.", REQUIREMENTS + r"""
def gtm = com.nomagic.generictable.GenericTableManager
def pkg = package_("__probe_tab006__"); def one = null; out.make = inSession { one = req("one", pkg) }
def place = { Class c -> def l = c.getProtectionDomain().getCodeSource()?.getLocation(); l == null ? null : String.valueOf(l).split("/").reverse().take(3).reverse().join("/") }
out.jar = place(gtm); out.loader = gtm.getClassLoader().is(com.nomagic.magicdraw.core.Application.getClassLoader())
out.pluginSees = attempt { com.nomagic.magicdraw.core.Application.getClassLoader().loadClass("com.nomagic.generictable.GenericTableManager") }
def held = { Object t -> read { def s = t.getAppliedStereotype().find { it.getName() == "DiagramTable" }
  ["columnIds", "scope", "rowElementType", "rowElements", "additionalElements", "rowFilters", "customColumns", "query"].collectEntries { n -> [n, helper.getStereotypePropertyValue(t, s, n).take(6).collect { named.isInstance(it) ? label(it) : String.valueOf(it) }] } } }
def table = null
def build = { String temporary, List columns -> inSession { table = gtm.createGenericTable(project, temporary); mem.moveElement(table, pkg); table.setName("__probe_tab006_table__")
  gtm.setTableElementTypes(table, [st("Requirement")]); gtm.setScope(table, [pkg]); if (columns) { gtm.addColumnsById(table, columns) } } }
out.plain = [build("__probe_tab006_a__", []), table == null ? null : held(table)]
table = null; out.full = [build("__probe_tab006_b__", ["QPROP:Element:Text", "QPROP:Element:Id", "QPROP:Element:owner"]), table == null ? null : held(table)]
if (table != null) { out.cells = read { gtm.getCellValues(table).values().collect { row -> row.collectEntries { k, q -> [k, q == null ? null : [q.getClass().getSimpleName(), q.getValue() == null ? null : q.getValue().getClass().getSimpleName()]] } } } }
out.owners = read { pkg.getOwnedElement().collect { label(it) } }; out.leftInRoot = read { primaryModel.getOwnedElement().count { named.isInstance(it) && it.getName().startsWith("__probe_tab006_") && !it.is(pkg) } }"""),
    _probe("P-TAB-007", ("CL-TAB-001",),
           "Which columns Cameo gives a new table by itself for Requirement, for Block and for both, at which step, and in which order added ones stand. Writing the tag columnIds "
           "in the same session sets exactly the columns asked for, and getCellValues then gives those. One requirement, one block and four small tables.", REQUIREMENTS + r"""
def gtm = com.nomagic.generictable.GenericTableManager
def pkg = package_("__probe_tab007__"); out.make = inSession { req("one", pkg); makeBlock("Pump", pkg) }
def tagged = { Object t -> def s = t.getAppliedStereotype().find { it.getName() == "DiagramTable" }; [s, helper.getStereotypePropertyValue(t, s, "columnIds").collect { String.valueOf(it) }] }
def table = { String n, List types, List columns, boolean exact -> def t = null; def steps = [:]
  def done = inSession { t = gtm.createGenericTable(project, "__probe_tab007_" + n + "__"); mem.moveElement(t, pkg); steps.new = tagged(t)[1]
    gtm.setTableElementTypes(t, types.collect { st(it) }); steps.types = tagged(t)[1]; gtm.setScope(t, [pkg]); steps.scope = tagged(t)[1]
    if (exact) { helper.setStereotypePropertyValue(t, tagged(t)[0], "columnIds", columns) } else if (columns) { gtm.addColumnsById(t, columns) } }
  steps.done = done; if (t != null) { steps.after = read { tagged(t)[1] }; steps.ids = read { new ArrayList(gtm.getColumnIds(t)) }
    steps.cells = read { gtm.getCellValues(t).collect { row, cells -> [row.getName(), cells.collect { k, v -> [k, v == null || v.getValue() == null ? null : String.valueOf(v.getValue()).take(30)] }] } } }
  return steps }
def asked = ["_NUMBER_", "QPROP:Element:name", "QPROP:Element:Text", "QPROP:Element:owner"]
out.requirement = table("a", ["Requirement"], [], false); out.block = table("b", ["Block"], [], false)
out.both = table("c", ["Requirement", "Block"], ["QPROP:Element:Text", "QPROP:Element:owner"], false); out.exact = table("d", ["Requirement", "Block"], asked, true)"""),
    _probe("P-MTX-001", ("CL-MTX-001",),
           "createDiagram makes a Dependency Matrix. MatrixDataHelper builds and reads one that is closed. Records which settings it has, through which calls they can be "
           "written, and which of them can hold a script or an expression.", REQUIREMENTS + r"""
def types = read { com.nomagic.magicdraw.core.Application.getInstance().getDiagramTypes().collect { it.getType() }.findAll { it =~ /(?i)matrix|table|map/ }.sort() }
out.types = types instanceof List ? types : read { com.nomagic.magicdraw.uml.DiagramType.getClass().getSimpleName() }
def pkg = package_("__probe_mtx001__"); def r = [:]; def x = null
out.make = inSession { r.need = req("need", pkg); r.pump = makeBlock("Pump", pkg); def a = ef.createAbstractionInstance(); a.getClient().add(r.pump); a.getSupplier().add(r.need); mem.addElement(a, pkg); helper.addStereotype(a, st("Satisfy")) }
def model = tree(pkg)
["Dependency Matrix", "Satisfy Requirement Matrix"].each { n -> def d = null; out[n] = [inSession { d = mem.createDiagram(n, pkg) }, label(d), tree(pkg) == model]; if (d != null && x == null) { x = d } }
if (x == null) { return __json(out) }
def names = { Object o -> read { o.getClass().getMethods().findAll { it.getDeclaringClass() != Object }.collect { it.getReturnType().getSimpleName() + " " + it.getName() + "(" + it.getParameterTypes().collect { p -> p.getSimpleName() }.join(",") + ")" }.unique().sort() } }
def pm = null; out.settings = attempt { pm = com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager.getConstructor(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram).newInstance(x) }
if (pm != null) { out.defined = read { pm.isMainCriteriaDefined() }; out.matrixCalls = names(read { pm.getMatrixSettings() }); out.rowCalls = names(read { pm.getRowSettings() }) }
out.tags = read { x.getAppliedStereotype().collectEntries { s -> [s.getName(), helper.getPropertiesWithDerived(s).collect { p -> [p.getName(), p.getType() == null ? null : p.getType().getName(), p.getUpper()] }.sort { String.valueOf(it) }] } }
def h = com.nomagic.magicdraw.dependencymatrix.configuration.MatrixDataHelper
def size = { Object data -> data == null ? null : [data.getRowElements().size(), data.getColumnElements().size(), data.isEmpty()] }
out.closed = [read { h.isRebuildNeeded(x) }, read { size(h.getMatrixData(x)) }, read { size(h.buildMatrix(x)) }]
out.modelKept = tree(pkg).size() - model.size()"""),
    _probe("P-RPT-001", ("CL-RPT-001",),
           "Cameo's report templates call tools by name, and some of those tools run scripts or queries. Records the tools in the report plugin's own "
           "jar, and how many of Cameo's templates name one that sounds like it. It reads files that came with Cameo, generates nothing and names no folder.", r"""
def h = com.nomagic.magicdraw.magicreport.helper.TemplateHelper
def suspect = /(?i)script|groovy|query|macro|import|evaluate|ocl/
out.classes = read { def f = new java.util.jar.JarFile(new File(h.getProtectionDomain().getCodeSource().getLocation().toURI())); try { f.entries().collect { it.getName() }.findAll { it =~ /Tool\d*\.class$/ }.collect { it.replaceAll(".*/", "").replace(".class", "") }.unique().sort() } finally { f.close() } }
def beans = read { h.listTemplates(false) }
if (!(beans instanceof List)) { out.templates = beans; return __json(out) }
out.templates = beans.size(); out.beanCalls = read { beans.get(0).getClass().getMethods().findAll { it.getName() =~ /^(get|is)/ && it.getParameterCount() == 0 && it.getDeclaringClass() != Object }.collect { it.getName() }.unique().sort() }
def counts = new TreeMap(); def looked = 0; def skipped = 0; long end = System.currentTimeMillis() + 5000
beans.take(200).each { b ->
  def f = read { h.getTemplateFile(b) }
  if (!(f instanceof File) || !f.isFile() || f.length() > 3000000 || System.currentTimeMillis() > end) { skipped++; return }
  def texts = []
  if (f.getName() =~ /(?i)\.(docx|pptx|xlsx|odt|ods|odp)$/) { read { def z = new java.util.zip.ZipFile(f); try { z.entries().findAll { it.getName().endsWith(".xml") && it.getSize() < 5000000 }.each { texts.add(z.getInputStream(it).getText("UTF-8").replaceAll("<[^>]+>", "")) } } finally { z.close() } } }
  else { texts.add(read { f.getText("UTF-8") }) }
  looked++; def used = [] as Set
  texts.each { t -> def m = (String.valueOf(t) =~ /[$#]!?\{?([A-Za-z]+)/); while (m.find()) { if (m.group(1) =~ suspect) { used.add(m.group(1)) } } }
  used.each { counts[it] = (counts[it] ?: 0) + 1 } }
out.looked = looked; out.skipped = skipped; out.words = counts"""),
    _probe("P-MTX-002", ("CL-MTX-001",),
           "A dependency matrix can be set up through MatrixSettings and FilterSettings: element types and scope for rows and columns, and relationship criteria copied "
           "from one of Cameo's own kinds of matrix. Its cells then show the one Satisfy there is. Records how criteria and queries are written down, and runs none of its own.", REQUIREMENTS + r"""
def pkg = package_("__probe_mtx002__"); def r = [:]; def own = null; def x = null
out.make = inSession { r.need = req("need", pkg); r.spare = req("spare", pkg); r.pump = makeBlock("Pump", pkg); def a = ef.createAbstractionInstance(); a.getClient().add(r.pump); a.getSupplier().add(r.need); mem.addElement(a, pkg); helper.addStereotype(a, st("Satisfy")) }
out.diagrams = [inSession { own = mem.createDiagram("Satisfy Requirement Matrix", pkg) }, inSession { x = mem.createDiagram("Dependency Matrix", pkg) }]
def PM = com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager; def H = com.nomagic.magicdraw.dependencymatrix.configuration.MatrixDataHelper
def settings = { Object d -> read { def p = PM.newInstance(d); def f = { Object w -> [types: w.getElementTypes().collect { label(it) }, typesDefined: w.isElementTypesDefined(), scope: w.getScopeRoots().collect { label(it) }, query: w.getQueryExpression()] }
  [criteria: p.getMatrixSettings().getDependencyCriteria(), direction: String.valueOf(p.getMatrixSettings().getDirection()), rows: f(p.getRowSettings()), columns: f(p.getColumnSettings()), defined: p.isMainCriteriaDefined()] } }
out.own = own == null ? null : settings(own); if (x == null) { return __json(out) }
out.fresh = settings(x); def model = tree(pkg).size()
out.set = inSession { def p = PM.newInstance(x); p.getRowSettings().setElementTypes([st("Requirement")]); p.getRowSettings().setScope([pkg]); p.getColumnSettings().setElementTypes([st("Block")]); p.getColumnSettings().setScope([pkg])
  if (own != null) { p.getMatrixSettings().setDependencyCriteria(new ArrayList(PM.newInstance(own).getMatrixSettings().getDependencyCriteria())) } }
out.after = settings(x); out.rebuild = read { H.isRebuildNeeded(x) }; def data = null; out.built = attempt { data = H.buildMatrix(x) }
if (data != null) { out.rows = read { data.getRowElements().collect { label(it) }.sort() }; out.columns = read { data.getColumnElements().collect { label(it) }.sort() }
  out.cells = read { def l = []; data.getRowNodes().each { a -> data.getColumnNodes().each { b -> def v = data.getValue(a, b); if (v != null) { l.add([String.valueOf(a), String.valueOf(b), v.getClass().getSimpleName(), v.getClass().getMethods().findAll { it.getName() =~ /^(get|is|has)/ && it.getParameterCount() == 0 && it.getDeclaringClass() != Object }.collect { it.getName() }.unique().sort()]) } } }; l.take(6) } }
out.modelGrew = tree(pkg).size() - model; out.undo = [undo(), settings(x) == out.fresh]"""),
    _probe("P-MTX-003", ("CL-MTX-001", "CL-MTX-003"),
           "A Satisfy Requirement Matrix with Blocks in its rows, and only Cameo's direct criterion, shows each Satisfy in one cell, and the entry's cause is that relationship. "
           "The element that the implied criterion runs lies in a standard profile of Cameo's. Records where MatrixFilter lies, which jar the classes come from, which nodes are "
           "no elements, and whether building takes less than a second with 5, 20 and 50 rows and columns; it stops after one that takes more than 5 seconds. Evaluates only Cameo's own criteria.", REQUIREMENTS + r"""
def pkg = package_("__probe_mtx003__"); def r = [:]; def d = null
def PM = com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager; def H = com.nomagic.magicdraw.dependencymatrix.configuration.MatrixDataHelper
def satisfy = { Object from, Object to -> def a = ef.createAbstractionInstance(); a.getClient().add(from); a.getSupplier().add(to); mem.addElement(a, pkg); helper.addStereotype(a, st("Satisfy")); a }
out.make = inSession { r.need = req("need", pkg); r.pump = makeBlock("Pump", pkg); r.seal = makeBlock("Seal", r.pump); r.one = satisfy(r.seal, r.need); r.two = satisfy(r.seal, r.need) }
def model = tree(pkg).size()
out.create = inSession { d = mem.createDiagram("Satisfy Requirement Matrix", pkg); d.setName("__probe_mtx003_matrix__") }
if (d == null) { return __json(out) }
def PU = com.nomagic.magicdraw.core.ProjectUtilities
def all = read { new ArrayList(PM.newInstance(d).getMatrixSettings().getDependencyCriteria()) }
if (!(all instanceof List)) { out.criteria = all; return __json(out) }
out.runs = all.collect { String c -> (c =~ /elementExpressionSpecification" element="([^"]+)"/).collect { m -> read { def e = project.getElementByID(m[1]); e == null ? "not there" : [e.eClass().getName(), e.getQualifiedName(), PU.isStandardSystemProfile(PU.getProject(e)), PU.getProject(e).getName()] } } }
out.satisfy = all.findAll { !it.contains("interpretElement") }.collect { String c -> (c =~ / stereotype="([^"]+)"/).collect { m -> read { def e = project.getElementByID(m[1]); e == null ? "not there" : [e.eClass().getName(), e.getName(), PU.isStandardSystemProfile(PU.getProject(e))] } } }
out.stereotypes = read { d.getAppliedStereotype().collect { it.getQualifiedName() }.sort() }
out.set = inSession { def p = PM.newInstance(d); p.getMatrixSettings().setDependencyCriteria(all.findAll { !it.contains("interpretElement") }); p.getRowSettings().setElementTypes([st("Block")]); p.getRowSettings().setScope([pkg])
  p.getColumnSettings().setElementTypes([st("Requirement")]); p.getColumnSettings().setScope([pkg]) }
out.left = read { def p = PM.newInstance(d); [p.getMatrixSettings().getDependencyCriteria().size(), p.getRowSettings().getQueryExpression(), p.getRowSettings().getPropertyFilter(), p.getRowSettings().isScopeDefined(), p.getMatrixSettings().isWholeModelTakenAsScope()] }
def build = { long t = System.currentTimeMillis(); def data = H.buildMatrix(d); [data, System.currentTimeMillis() - t] }
def nodes = { Object l -> l.collect { n -> [n.isReal(), n.getElement() == null ? null : label(n.getElement())] } }
out.small = read { def b = build(); def data = b[0]; [rows: nodes(data.getRowNodes()), columns: nodes(data.getColumnNodes()), cells: data.getRowNodes().collectMany { a -> data.getColumnNodes().collectMany { c ->
  def v = data.getValue(a, c); v.getDependencies().collect { e -> [String.valueOf(a.getElement()?.getName()), String.valueOf(c.getElement()?.getName()), e.getCause().collect { it.is(r.one) ? "first" : it.is(r.two) ? "second" : label(it) }.sort()] } } }] }
out.modelGrew = tree(pkg).size() - model
def place = { Class c -> def l = c.getProtectionDomain().getCodeSource()?.getLocation(); l == null ? null : String.valueOf(l).split("/").reverse().take(3).reverse().join("/") }
out.jars = read { [place(PM), place(H)] }
out.took = [:]; int have = 2
for (int n : [5, 20, 50]) {
  out["more" + n] = inSession { for (int i = have; i < n; i++) { satisfy(makeBlock("B" + i, pkg), req("r" + i, pkg)) } }; have = n
  def b = read { def x = build(); [x[1], x[0].getRowNodes().size(), x[0].getColumnNodes().size()] }; out.took[n] = b instanceof List ? [b[0] < 1000, b[1], b[2]] : b
  if (!(b instanceof List) || b[0] > 5000) { break } }"""),
    _probe("P-MAP-001", ("CL-MAP-001",),
           "createDiagram makes a Relation Map, whose settings are tags of its own stereotype. The public call refreshMap works on a closed map and changes nothing in the "
           "model. Records which tags there are, their types and first values, and which of them could hold an expression.", REQUIREMENTS + r"""
out.types = read { project.getDiagrams().collect { it.getDiagramType().getType() }.unique().sort() }
def pkg = package_("__probe_map001__"); def r = [:]; def d = null
out.make = inSession { r.need = req("need", pkg); r.inside = req("inside", r.need); r.pump = makeBlock("Pump", pkg); def a = ef.createAbstractionInstance(); a.getClient().add(r.pump); a.getSupplier().add(r.need); mem.addElement(a, pkg); helper.addStereotype(a, st("Satisfy")) }
def model = tree(pkg)
["Relation Map Diagram", "Relation Map", "Relationship Map"].each { n -> if (d == null) { out[n] = [inSession { d = mem.createDiagram(n, pkg) }, label(d)] } }
if (d == null) { return __json(out) }
def tags = { read { d.getAppliedStereotype().collectEntries { s -> [s.getName(), helper.getPropertiesWithDerived(s).collect { p -> [p.getName(), p.getType() == null ? null : p.getType().getName(), p.getUpper(), helper.getStereotypePropertyValue(d, s, p.getName()).collect { v -> v instanceof com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element ? label(v) : String.valueOf(v).take(200) }] }.sort { String.valueOf(it) }] } } }
out.tags = tags(); def first = out.tags
out.loaded = read { project.getDiagram(d).isLoaded() }
out.refresh = [attempt { com.nomagic.magicdraw.visualization.relationshipmap.RelationshipMapUtilities.refreshMap(d) }, read { project.getDiagram(d).isLoaded() }, sm.isSessionCreated(project)]
out.shapes = read { project.getDiagram(d).getPresentationElements().collect { it.getClass().getSimpleName() }.countBy { it } }
out.tagsKept = tags() == first; out.modelGrew = tree(pkg).size() - model.size()"""),
    _probe("P-MAP-002", ("CL-MAP-001",),
           "A closed Relation Map takes a context, a depth of 1, a scope and the direct criterion that Cameo itself wrote for a Satisfy matrix, all through its tags, and gives them "
           "back. refreshMap then changes nothing in the model. One Block, one Requirement and one Satisfy; the map is never opened, and no criterion of our own is written.", REQUIREMENTS + r"""
def pkg = package_("__probe_map002__"); def d = null; def m = null; def r = [:]
out.make = inSession { r.need = req("need", pkg); r.pump = makeBlock("Pump", pkg); def a = ef.createAbstractionInstance(); a.getClient().add(r.pump); a.getSupplier().add(r.need); mem.addElement(a, pkg); helper.addStereotype(a, st("Satisfy")) }
out.create = inSession { m = mem.createDiagram("Satisfy Requirement Matrix", pkg); d = mem.createDiagram("Relation Map Diagram", pkg) }
if (d == null || m == null) { return __json(out) }
def direct = read { new com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager(m).getMatrixSettings().getDependencyCriteria().find { !it.contains("interpretElement") } }
def map = read { d.getAppliedStereotype().find { it.getName() == "RelationMap" } }
def mapTag = { String n -> read { helper.getStereotypePropertyValue(d, map, n).collect { v -> v instanceof com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element ? label(v) : [v.getClass().getSimpleName(), String.valueOf(v).take(80)] } } }
out.found = [direct instanceof String && direct.contains("<"), map == null ? null : read { map.getQualifiedName() }]
if (!(direct instanceof String) || map == null) { return __json(out) }
out.set = inSession { helper.setStereotypePropertyValue(d, map, "contextElement", r.pump); helper.setStereotypePropertyValue(d, map, "depth", 1); helper.setStereotypePropertyValue(d, map, "scope", [pkg]); helper.setStereotypePropertyValue(d, map, "relationCriterion", [direct]); mem.removeElement(m) }
def names = ["contextElement", "depth", "scope", "relationCriterion", "expandedElements", "removedElements", "layoutData", "isInitialized"]
def told = { names.collectEntries { [it, mapTag(it)] } }; out.told = told(); def model = tree(pkg).size()
long t = System.currentTimeMillis(); out.refresh = attempt { com.nomagic.magicdraw.visualization.relationshipmap.RelationshipMapUtilities.refreshMap(d) }; out.quick = System.currentTimeMillis() - t < 2000
out.kept = told() == out.told; out.modelGrew = tree(pkg).size() - model; out.session = sm.isSessionCreated(project)"""),
    _probe("P-MAP-003", ("CL-MAP-001",),
           "Opened, the map of P-MAP-002 shows the Block, the Requirement and one line. Records the kinds of shapes, what opening changes in its tags and in the model, and that it "
           "closes again. One Block, one Requirement and one Satisfy. This one opens a window in Cameo, so it is not queued: the person at Cameo is told first.", REQUIREMENTS + r"""
def pkg = package_("__probe_map003__"); def d = null; def m = null; def r = [:]
out.make = inSession { r.need = req("need", pkg); r.pump = makeBlock("Pump", pkg); def a = ef.createAbstractionInstance(); a.getClient().add(r.pump); a.getSupplier().add(r.need); mem.addElement(a, pkg); helper.addStereotype(a, st("Satisfy")) }
out.create = inSession { m = mem.createDiagram("Satisfy Requirement Matrix", pkg); d = mem.createDiagram("Relation Map Diagram", pkg) }
if (d == null || m == null) { return __json(out) }
def direct = read { new com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager(m).getMatrixSettings().getDependencyCriteria().find { !it.contains("interpretElement") } }
def map = read { d.getAppliedStereotype().find { it.getName() == "RelationMap" } }
def mapTag = { String n -> read { helper.getStereotypePropertyValue(d, map, n).collect { v -> v instanceof com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element ? label(v) : [v.getClass().getSimpleName(), String.valueOf(v).take(80)] } } }
out.found = [direct instanceof String && direct.contains("<"), map == null ? null : read { map.getQualifiedName() }]
if (!(direct instanceof String) || map == null) { return __json(out) }
out.set = inSession { helper.setStereotypePropertyValue(d, map, "contextElement", r.pump); helper.setStereotypePropertyValue(d, map, "depth", 1); helper.setStereotypePropertyValue(d, map, "scope", [pkg]); helper.setStereotypePropertyValue(d, map, "relationCriterion", [direct]); mem.removeElement(m) }
def names = ["contextElement", "depth", "scope", "relationCriterion", "expandedElements", "removedElements", "layoutData", "isInitialized"]
def told = { names.collectEntries { [it, mapTag(it)] } }; out.told = told(); def model = tree(pkg).size()
long t = System.currentTimeMillis(); out.opened = attempt { project.getDiagram(d).open() }; out.quick = System.currentTimeMillis() - t < 5000
out.shapes = read { project.getDiagram(d).getPresentationElements().collect { [it.getClass().getSimpleName(), label(it.getElement())] }.sort { String.valueOf(it) } }
out.closed = attempt { project.getDiagram(d).close() }
out.after = told().findAll { k, v -> v != out.told[k] }; out.modelGrew = tree(pkg).size() - model; out.session = sm.isSessionCreated(project)"""),
    _probe("P-GUI-003", ("CL-ELM-001",),
           "The containment tree and its tooltips draw a name as plain text, wherever HTML stands in it, and show an escaped name with its escapes. If one draws it as a web "
           "page instead, Java fetches the picture the name asks for: here from a listener on 127.0.0.1 that this snippet opens for a moment, and from nowhere else. A plain "
           "Java label shows that the listener works.", REQUIREMENTS + r"""
out.java = [System.getProperty("java.version"), System.getProperty("swing.html.object")]
def asked = Collections.synchronizedList([]); def listener = new java.net.ServerSocket(0, 5, java.net.InetAddress.getByName("127.0.0.1"))
def waiting = Thread.startDaemon { try { while (true) { def s = listener.accept(); s.setSoTimeout(1000); asked.add(new BufferedReader(new InputStreamReader(s.getInputStream())).readLine().split(" ")[1]); s.close() } } catch (Exception e) { } }
def img = { String which -> "<img src='http://127.0.0.1:" + listener.getLocalPort() + "/" + which + "'>" }
def hidden = { String t -> t == null ? null : t.replaceAll("127.0.0.1:[0-9]+", "LISTENER").take(300) }
def draw = { Object c -> c.setSize(c.getPreferredSize()); def g = new java.awt.image.BufferedImage(600, 200, 2).createGraphics(); c.paint(g); g.dispose() }
def parts; parts = { Object x -> def l = []; if (x instanceof javax.swing.JComponent) { l.add([x.getClass().getName(), x.getClientProperty("html") != null, x.getClientProperty("html.disable"), x instanceof javax.swing.JLabel ? hidden(x.getText()) : null]) }; if (x instanceof java.awt.Container) { x.getComponents().each { l.addAll(parts(it)) } }; l }
try {
  def label0 = new javax.swing.JLabel("<html>" + img("label")); draw(label0); out.plainJava = label0.getClientProperty("html") != null
  def pkg = package_("__probe_gui003__"); def made = [:]
  out.make = inSession { made.begins = add("Class", "<html>" + img("begins") + "x", pkg); made.middle = add("Class", "Pump" + img("middle"), pkg); made.escaped = add("Class", "R&amp;D &lt;b&gt;x&lt;/b&gt; &#039;y&#039;", pkg) }
  def t = application.getMainFrame().getBrowser().getContainmentTree(); def browserTree = t.getTree()
  made.each { which, e ->
    out[which] = [select: attempt { t.openNode(e, true) }, row: read { def at = browserTree.getSelectionPath(); def c = browserTree.getCellRenderer().getTreeCellRendererComponent(browserTree, at.getLastPathComponent(), true, false, true, browserTree.getRowForPath(at), false); def l = parts(c); draw(c); l },
      tip: read { def at = browserTree.getSelectionPath(); def box = browserTree.getPathBounds(at); def text = browserTree.getToolTipText(new java.awt.event.MouseEvent(browserTree, java.awt.event.MouseEvent.MOUSE_MOVED, 0L, 0, (int) (box.x + box.width / 2), (int) (box.y + box.height / 2), 0, false))
        if (text != null) { def tip = new javax.swing.JToolTip(); tip.setTipText(text.replace("/" + which + "'", "/" + which + "-tip'")); draw(tip) }; hidden(text) }] }
  for (int i = 0; i < 15 && !asked.contains("/label"); i++) { Thread.sleep(100) }
  Thread.sleep(300); out.fetched = (asked as Set).sort()
} finally { listener.close() }"""),
    _probe("P-GUI-004", ("CL-ELM-001", "CL-DGM-002"),
           "On a diagram Cameo draws a name, a note and the text of a requirement as a web page if it begins with <html, in any case and also with attributes, and fetches the "
           "pictures it names as soon as the shape is there. With anything in front of it, white space included, or with other HTML, it draws plain text. The pictures are on "
           "a listener on 127.0.0.1 that this snippet opens for a moment, and nowhere else.", REQUIREMENTS + r"""
def asked = Collections.synchronizedList([]); def listener = com.sun.net.httpserver.HttpServer.create(new java.net.InetSocketAddress(java.net.InetAddress.getByName("127.0.0.1"), 0), 0)
listener.createContext("/", { x -> asked.add(x.getRequestURI().getPath().substring(1)); x.sendResponseHeaders(404, -1); x.close() } as com.sun.net.httpserver.HttpHandler); listener.start()
def zero = new String(Character.toChars(0x200B))
def starts = [html: "<html>", upper: "<HTML>", attribute: "<html lang='en'>", spaceInside: "<html >", spaceBefore: " <html>", lineBefore: "\n<html>", hiddenBefore: zero + "<html>", body: "<body>", doctype: "<!DOCTYPE html><html>", escaped: "&lt;html&gt;", word: "x <b>"]
def img = { String n -> "<img src='http://127.0.0.1:" + listener.getAddress().getPort() + "/" + n + "'>" }
try {
  def pkg = package_("__probe_gui004__"); def d = null; int row = 0
  out.make = inSession { d = mem.createDiagram("Requirement Diagram", pkg); def sheet = project.getDiagram(d)
    starts.each { k, start -> def y = 40 + 120 * row++
      pem.createShapeElement(add("Class", start + k + img("name-" + k), pkg), sheet, false, new java.awt.Point(40, y))
      def note = ef.createCommentInstance(); note.setBody(start + k + img("note-" + k)); mem.addElement(note, pkg); pem.createShapeElement(note, sheet, false, new java.awt.Point(500, y))
      def r = req("r-" + k, pkg); setTag(r, "Text", start + k + img("text-" + k)); pem.createShapeElement(r, sheet, false, new java.awt.Point(900, y)) } }
  Thread.sleep(700); out.fetchedByMaking = (asked as Set).sort()
  out.picture = read { def i = com.nomagic.magicdraw.export.image.ImageExporter.export(project.getDiagram(d), false, 50); i != null }
  Thread.sleep(700); out.fetched = (asked as Set).sort(); out.neverOpened = read { project.getActiveDiagram() == null || project.getActiveDiagram().getDiagram() != d }
} finally { listener.stop(0) }"""),
    _probe("P-SPC-005", ("CL-SPC-001",),
           "A text a person formatted in Cameo is stored with <html> at its beginning, and a link to an element as mdel:// with the element's ID. Looks through the comments, "
           "documentation and text tags of the open project and what it uses, and records only which tags, attributes and kinds of address occur, never a text. Writes nothing. "
           "For a good answer somebody first formats a documentation by hand and puts a link to another element into it.", REQUIREMENTS + r"""
def seen = [elements: 0, texts: 0, marked: 0, beginsWithHtml: 0]; def tags = [:].withDefault { 0 }; def attributes = [:].withDefault { 0 }; def addresses = [:].withDefault { 0 }; def where = [:].withDefault { 0 }
def text = { String kind, String s -> if (s == null || s.isEmpty()) { return }; seen.texts++
  if (!(s =~ /<[A-Za-z\/!]/).find()) { return }; seen.marked++; where[kind]++; if (s.trim().toLowerCase().startsWith("<html")) { seen.beginsWithHtml++ }
  (s =~ /<(\/?[A-Za-z][A-Za-z0-9]{0,15})([^<>]{0,500})>/).each { m -> tags[m[1]]++; (m[2] =~ /([A-Za-z-]{1,30})\s*=/).each { a -> attributes[m[1] + " " + a[1]]++ } }
  (s =~ /(?i)(href|src)\s*=\s*(["']?)([A-Za-z][A-Za-z0-9+.-]{0,15}:(?:\/\/)?)/).each { m -> addresses[m[1].toLowerCase() + " " + m[2] + m[3]]++ } }
def comment = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment; def tagged = null
try { tagged = Class.forName("com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue", true, comment.getClassLoader()) } catch (Throwable x) { out.noTaggedValues = x.getClass().getSimpleName() }
out.walk = attempt { def todo = new ArrayDeque([primaryModel]); while (!todo.isEmpty() && seen.elements < 60000) { def e = todo.pop(); seen.elements++
  if (comment.isInstance(e)) { text("comment", e.getBody()) } else if (named.isInstance(e)) { text("name", e.getName()) }; if (tagged != null && tagged.isInstance(e)) { e.getValue().each { text("tag", String.valueOf(it)) } }
  todo.addAll(e.getOwnedElement()) } }
out.seen = seen; out.where = where.sort(); out.tags = tags.sort(); out.attributes = attributes.sort(); out.addresses = addresses.sort()"""),
)
