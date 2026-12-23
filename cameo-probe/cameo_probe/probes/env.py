from ..model import Probe, Step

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
  return text.length() > 200 ? text.substring(0, 200) + "..." : text
}
def wanted = java.util.regex.Pattern.compile("(?i).*(version|build|product|edition|release).*")
def getters = { Object target, Class type ->
  def out = new TreeMap()
  type.getMethods().each { java.lang.reflect.Method m ->
    String n = m.getName()
    boolean isStatic = java.lang.reflect.Modifier.isStatic(m.getModifiers())
    if (m.getParameterTypes().length == 0 && (n.startsWith("get") || n.startsWith("is")) && wanted.matcher(n).matches()
        && (target != null || isStatic) && m.getDeclaringClass() != Object.class) {
      try { out[(isStatic ? "static " : "") + n] = scrub(m.invoke(isStatic ? null : target)) }
      catch (Throwable t) {
        Throwable c = (t instanceof java.lang.reflect.InvocationTargetException && t.getCause() != null) ? t.getCause() : t
        out[n] = "ERROR " + c.getClass().getName()
      }
    }
  }
  return out
}
def sources = new TreeMap()
try {
  Class appClass = Class.forName("com.nomagic.magicdraw.core.Application")
  def app = appClass.getMethod("getInstance").invoke(null)
  sources["Application"] = getters(app, appClass)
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
    try { sources[name] = getters(null, Class.forName(name, false, appClass.getClassLoader())) }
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
    ),
)
