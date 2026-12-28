from ..model import Probe, Step
from .common import CLEANUP
from .fake_api import FAKE_API

# Also used by the CLI to fingerprint the target before a run.
ENV_FINGERPRINT = Step(name="fingerprint", code=r'''
def info = [:]
info.java = System.getProperty("java.version")
info.os = System.getProperty("os.name")
info.groovy = GroovySystem.getVersion()
info.boundNames = binding.variables.keySet().collect { String.valueOf(it) }.sort()
info.hasProject = binding.hasVariable("project") && binding.getVariable("project") != null
if (info.hasProject) {
  info.projectName = String.valueOf(project.getName())
  info.hasPrimaryModel = binding.hasVariable("primaryModel") && binding.getVariable("primaryModel") != null
}
// Cameo version (CL-HSK-001 B5): discover, do not guess. Zero-argument getters whose names mention
// version, build, product, edition or release, on Application and on candidate classes; the jar
// manifest; the install folder; Cameo-looking system properties. All read-only.
String home = String.valueOf(System.getProperty("user.home"))
String user = String.valueOf(System.getProperty("user.name"))
def scrub = { Object v ->
  if (v == null) { return null }
  String text = String.valueOf(v)
  if (home.length() > 3) { text = text.replace(home, "~") }
  if (user.length() > 1) { text = text.replace(user, "<user>") }
  text = text.replaceAll("@[0-9a-f]{4,}\\b", "@<hash>")
  return text.length() > 200 ? text.substring(0, 200) + "..." : text
}
def wanted = java.util.regex.Pattern.compile("(?i).*(version|build|product|edition|release).*")
def plain = { Object v -> v == null || v instanceof CharSequence || v instanceof Number || v instanceof Boolean || v instanceof Enum }
def interfacesOf = { Class c ->
  def seen = new TreeSet()
  def todo = []
  for (Class k = c; k != null; k = k.getSuperclass()) { todo.addAll(k.getInterfaces() as List) }
  while (!todo.isEmpty()) {
    Class i = todo.remove(0)
    if (seen.add(i.getName())) { todo.addAll(i.getInterfaces() as List) }
  }
  return seen as List
}
// Values that are not plain become {class, interfaces, getters} (getters one level deep), so an
// object such as the version manager shows what public API reaches it. Object.toString hash codes
// (@54d41e7c) change every Cameo session, so they are masked.
def getters
getters = { Object target, Class type, int depth ->
  def out = new TreeMap()
  type.getMethods().each { java.lang.reflect.Method m ->
    String n = m.getName()
    boolean isStatic = java.lang.reflect.Modifier.isStatic(m.getModifiers())
    if (m.getParameterTypes().length == 0 && (n.startsWith("get") || n.startsWith("is")) && wanted.matcher(n).matches()
        && (target != null || isStatic) && m.getDeclaringClass() != Object.class) {
      String key = (isStatic ? "static " : "") + n
      try {
        def v
        try { v = m.invoke(isStatic ? null : target) }
        catch (IllegalAccessException denied) { m.setAccessible(true); v = m.invoke(isStatic ? null : target) }
        if (plain(v)) { out[key] = scrub(v) }
        else {
          def d = new TreeMap()
          d["class"] = v.getClass().getName()
          d["interfaces"] = interfacesOf(v.getClass())
          if (depth < 1) { d["getters"] = getters(v, v.getClass(), depth + 1) }
          out[key] = d
        }
      } catch (Throwable t) {
        Throwable c = (t instanceof java.lang.reflect.InvocationTargetException && t.getCause() != null) ? t.getCause() : t
        out[key] = "ERROR " + c.getClass().getName()
      }
    }
  }
  return out
}
def sources = new TreeMap()
try {
  Class appClass = Class.forName("com.nomagic.magicdraw.core.Application")
  def app = appClass.getMethod("getInstance").invoke(null)
  sources["Application"] = getters(app, appClass, 0)
  Package pkg = appClass.getPackage()
  sources["manifest"] = pkg == null ? null : [title: scrub(pkg.getImplementationTitle()), version: scrub(pkg.getImplementationVersion()),
                                              vendor: scrub(pkg.getImplementationVendor()), spec: scrub(pkg.getSpecificationVersion())]
  def where = appClass.getProtectionDomain()?.getCodeSource()?.getLocation()
  if (where != null) {
    def parts = new File(where.toURI()).getAbsolutePath().split("[/\\\\]").findAll { it }
    sources["installTail"] = scrub(parts.size() > 4 ? parts[-4..-1].join("/") : parts.join("/"))
  }
  ['com.nomagic.magicdraw.core.ApplicationEnvironment', 'com.nomagic.magicdraw.core.Application$Version',
   'com.nomagic.runtime.ApplicationInfo', 'com.nomagic.magicdraw.utils.MDUtils'].each { String name ->
    try {
      Class c = Class.forName(name, false, appClass.getClassLoader())
      def single = c.getMethods().find { it.getName() == "getInstance" && it.getParameterTypes().length == 0 &&
                                         java.lang.reflect.Modifier.isStatic(it.getModifiers()) }
      sources[name] = getters(single == null ? null : single.invoke(null), c, 0)
    }
    catch (ClassNotFoundException e) { sources[name] = "absent" }
    catch (Throwable t) { sources[name] = "ERROR " + t.getClass().getName() }
  }
} catch (Throwable t) {
  sources["_application"] = "ERROR " + t.getClass().getName()
}
def props = new TreeMap()
System.getProperties().stringPropertyNames().each { String k ->
  if (k ==~ /(?i).*(magicdraw|cameo|nomagic|catia|3ds|md\.|esi\.|product|teamwork).*/ && !(k ==~ /^(java|user|sun|os|file|line|path|jdk)\..*/)
      && !(k ==~ /(?i).*(token|passw|secret|key|credential|auth).*/)) {
    props[k] = scrub(System.getProperty(k))
  }
}
sources["systemProperties"] = props
info.versionSources = sources
// Element ID format (G-003): the raw root ID tests the evidence normalizer (it becomes <ID:1> when a
// pattern recognises it); the shape (digits '#', letters 'x'/'X') survives normalization.
if (info.hasProject && info.hasPrimaryModel) {
  try {
    String rootId = String.valueOf(primaryModel.getID())
    info.rootId = rootId
    // '#', 'x' and 'X' are not hex digits, so no normalizer pattern can match the shape.
    info.rootIdShape = rootId.replaceAll("[0-9]", "#").replaceAll("[a-z]", "x").replaceAll("[A-Z]", "X")
  } catch (Throwable t) { info.rootId = "ERROR " + t.getClass().getName() }
}
return __json(info)
''')

# Compares Cameo's classes with FAKE_API by reflection, so nothing here depends on the names being right. Where a name is
# wrong, the factory's return types and their super types give the real one.
FAKE_API_CHECK = Step(name="compare-api", code='def API = """' + FAKE_API + '"""\n' + r'''
def out = [:]
def loaders = [project, ef, primaryModel, application].collect { it.getClass().getClassLoader() } + [Thread.currentThread().getContextClassLoader()]
def load = { String n -> for (l in loaders) { try { return java.lang.Class.forName(n, false, l) } catch (Throwable t) { } }; return null }
def text = { Throwable t -> t.getClass().getName() + ": " + t.getMessage() }
def real = new TreeMap()
def learn
learn = { java.lang.Class c -> if (c != null && !c.isPrimitive() && !c.getName().startsWith("java.") && !real.containsKey(c.getSimpleName())) {
  real[c.getSimpleName()] = c.getName(); c.getInterfaces().each { learn(it) }; learn(c.getSuperclass()) } }
ef.getClass().getMethods().findAll { it.getName() ==~ /create\w+Instance/ && it.getParameterCount() == 0 }.sort { it.getName() }.each { learn(it.getReturnType()) }
primaryModel.getClass().getInterfaces().each { learn(it) }
primaryModel.getClass().getMethods().findAll { it.getName() == "eClass" }.each { learn(it.getReturnType()) }
def kindOf = { java.lang.Class c -> c.isInterface() ? "interface" : c.isEnum() ? "enum" : "class" }
def checked = { java.lang.Class c -> !RuntimeException.isAssignableFrom(c) && !Error.isAssignableFrom(c) }
def signature = { m -> (java.lang.reflect.Modifier.isStatic(m.getModifiers()) ? "static " : "") + m.getGenericReturnType().getTypeName() + " " + m.getName() +
  "(" + m.getParameterTypes().collect { it.getTypeName() }.join(",") + ") " + (m.getExceptionTypes().findAll { checked(it) }.collect { it.getName() }.sort().join(",") ?: "-") }
def same = []; def absent = new TreeMap(); def different = new TreeMap()
int methods = 0
String type = null; java.lang.Class c = null; def odd = []
def finish = { if (type != null && c != null) { if (odd) { different[type] = odd } else { same << type } } }
API.readLines().each { String line ->
  def w = line.split(" ", 2)
  if (w[0] == "type") {
    finish(); odd = []; def p = w[1].split(" "); type = p[0]; c = load(type)
    if (c == null) { absent[type] = real[type.substring(type.lastIndexOf(".") + 1)] ?: "not found"; return }
    if (kindOf(c) != p[1]) { odd << [expected: p[1], found: kindOf(c)] }
    p[2].split(",").findAll { it != "-" }.each { String s -> def parent = load(s); if (parent == null || !parent.isAssignableFrom(c)) { odd << [expected: "extends " + s, found: c.getInterfaces().collect { it.getName() }.sort() + [String.valueOf(c.getSuperclass()?.getName())]] } }
  } else if (c != null && w[0] == "constant") {
    if (!c.getFields().any { it.getName() == w[1] }) { odd << [expected: w[1], found: c.getFields().collect { it.getName() }.sort()] }
  } else if (c != null) {
    methods++
    String name = (w[1] =~ /(\w+)\(/)[0][1]
    def found = c.getMethods().findAll { it.getName() == name && !it.isBridge() }.collect { signature(it) }.unique().sort()
    if (!found.contains(w[1])) { odd << [expected: w[1], found: found] }
  }
}
finish()
out.same = same; out.methodsCompared = methods; out.absent = absent; out.different = different
def readOnly = load("com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException")
out.readOnlyIsChecked = readOnly == null ? "absent" : checked(readOnly)
// What a plugin class must implement, and whether it can call super().
def plugin = load("com.nomagic.magicdraw.plugins.Plugin")
out.plugin = plugin == null ? "absent" : [mustImplement: plugin.getMethods().findAll { java.lang.reflect.Modifier.isAbstract(it.getModifiers()) }.collect { signature(it) }.sort(),
  constructors: plugin.getDeclaredConstructors().collect { java.lang.reflect.Modifier.toString(it.getModifiers()) + " (" + it.getParameterTypes().collect { p -> p.getTypeName() }.join(",") + ")" }.sort()]
// Where used profiles are: only elements Cameo itself calls attached are named, so nothing of the user's is.
def utilities = load("com.nomagic.magicdraw.core.ProjectUtilities")
def attached = { e -> utilities.isElementInAttachedProject(e) }
def nameOf = { e -> e.is(primaryModel) ? "ROOT" : e.eClass().getName() + ":" + (e.respondsTo("getName") ? e.getName() : "") }
def place = { e -> def l = []; while (e != null) { l << nameOf(e); e = e.getOwner() }; return l }
out.attachedUnderRoot = [:]
try { out.attachedUnderRoot = primaryModel.getOwnedElement().findAll { attached(it) }.collect { [nameOf(it), "editable " + it.isEditable()] }.sort { it[0] } } catch (Throwable t) { out.attachedUnderRoot = text(t) }
out.placeOf = [:]
[["Block", "SysML"], ["Requirement", "SysML"], ["auxiliary", "UML Standard Profile"], ["auxiliary", "StandardProfile"]].each { n, p ->
  try { def s = load("com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper").getStereotype(project, n, p); out.placeOf[p + " " + n] = s == null ? null : place(s) } catch (Throwable t) { out.placeOf[p + " " + n] = text(t) }
}
// Does the profile name in getStereotype bind? "found in" is the profile that holds the stereotype it gave.
def helper = load("com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper")
out.lookups = [["Block", "SysML"], ["Block", "No Such Profile"], ["Block", "Validation Profile"], ["validationRule", "SysML"], ["No Such Stereotype", "SysML"]].collectEntries { n, p ->
  def r; try { def s = helper.getStereotype(project, n, p); r = s == null ? null : "found in " + helper.getProfileForStereotype(s)?.getName() } catch (Throwable t) { r = text(t) }
  [(n + " of " + p): r] }
return __json(out)
''')

# Every attempt is cancelled. A Package goes first, to show that the root takes a legal child the same way.
ROOT_CHILDREN = Step(name="region-under-root", code=r'''
def out = [:]
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def trial = { Closure work ->
  sm.createSession(project, "probe P-ENV-002")
  try { return work() } catch (Throwable t) { return [threw: t.getClass().getName(), message: String.valueOf(t.getMessage()).replaceAll("@[0-9a-f]{4,}\\b", "@<hash>")] } finally { sm.cancelSession(project) }
}
int before = primaryModel.getOwnedElement().size()
out.rootKind = primaryModel.eClass().getName()
out.Package = trial { def p = ef.createPackageInstance(); p.setName("__probe_env002_package__"); mem.addElement(p, primaryModel); [accepted: true, ownerIsRoot: p.getOwner().is(primaryModel)] }
out.Region = trial { def r = ef.createRegionInstance(); r.setName("__probe_env002_region__"); mem.addElement(r, primaryModel); [accepted: true, ownerIsRoot: r.getOwner().is(primaryModel)] }
out.rootUnchanged = primaryModel.getOwnedElement().size() == before
out.sessionOpenAfter = sm.isSessionCreated(project)
return __json(out)
''')

PROBES = (
    Probe(
        id="P-ENV-001",
        family="env",
        hypothesis=("The shim binds project, application, primaryModel and ef; the Java, Groovy and Cameo "
                    "versions can be read (versionSources says where the Cameo version lives); and the "
                    "root model ID shows the element ID format."),
        action=ENV_FINGERPRINT,
        clauses=("CL-HSK-001",),
        needs_project=False,
        # Reviewed 2026-12-23 against three live runs (review/live-evidence/2026-12-23/env, r3).
        status="reviewed",
    ),
    Probe(
        id="P-ENV-002",
        family="env",
        hypothesis=("The Java names, super types, signatures and checked exceptions that the fake Cameo assumes are Cameo's own; "
                    "used profiles are children of the root model; and the root refuses a Region, as a Package does."),
        action=FAKE_API_CHECK,
        observe=(ROOT_CHILDREN,),
        teardown=(CLEANUP,),
        clauses=("CL-ELM-001", "CL-ELM-002", "CL-ELM-003"),
        # Reviewed 2026-12-28, r4, after the fake was corrected. A change of the fake's classes needs another live run.
        status="reviewed",
    ),
)
