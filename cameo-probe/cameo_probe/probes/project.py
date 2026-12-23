from ..model import Probe, Step

PROBES = (
    Probe(
        id="P-PRJ-001",
        family="project",
        hypothesis=("A project's name, file path and root model ID can be read, and the file path is null or "
                    "empty for a project that has never been saved (CL-PRJ-001 B3)."),
        clauses=("CL-PRJ-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("read-project", r'''
def out = [ok: true, name: String.valueOf(project.getName()), rootId: primaryModel.getID()]
// Paths are masked (home folder -> "~", user name -> "<user>") so evidence can be shared; the
// *Kind field says what the value was: null, empty, or an absolute/relative path and its extension.
String home = String.valueOf(System.getProperty("user.home"))
String user = String.valueOf(System.getProperty("user.name"))
def mask = { String text ->
  if (home.length() > 3) { text = text.replace(home, "~") }
  return user.length() > 1 ? text.replace(user, "<user>") : text
}
def kind = { Object v ->
  if (v == null) { return "null" }
  String text = String.valueOf(v)
  if (text.isEmpty()) { return "empty" }
  String ext = text.lastIndexOf('.') > Math.max(text.lastIndexOf('/'), text.lastIndexOf('\\')) ? text.substring(text.lastIndexOf('.')) : ""
  return (new File(text).isAbsolute() ? "absolute" : "relative") + (ext ? " " + ext : "")
}
["getFileName", "getFilePath", "getLocationURI"].each { m ->
  if (project.metaClass.respondsTo(project, m)) {
    try { def v = project."$m"(); out[m] = (v == null ? null : mask(String.valueOf(v))); out[m + "Kind"] = kind(v) }
    catch (Throwable t) { out[m] = "ERROR " + t.getClass().getName() }
  }
}
try { out.isRemote = project.isRemote() } catch (Throwable t) { out.isRemote = "ERROR " + t.getClass().getName() }
return __json(out)
'''),
    ),
)
