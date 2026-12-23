from ..model import Probe, Step
from .common import CLEANUP

PROBES = (
    Probe(
        id="P-SES-001",
        family="sessions",
        hypothesis=("An element added inside a session is really in its owner until the session is cancelled; "
                    "after the cancel it is absent from its owner and no session is open, so a cancelled "
                    "write leaves no partial state (G-006)."),
        clauses=("CL-ELM-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("add-then-cancel", r'''
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def out = [ok: true, opened: false, cancelled: false]
def c = null
def where = { Object e ->
  def o = e == null ? null : e.getOwner()
  return o == null ? "none" : (o == primaryModel ? "root" : "other")
}
try {
  sm.createSession(project, "probe P-SES-001")
  out.opened = true
  c = ef.createClassInstance()
  c.setName("__probe_ses001__")
  com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().addElement(c, primaryModel)
  out.addedInSession = true
  // Not vacuous: the element must really be in the model before the cancel.
  out.presentInSession = primaryModel.getOwnedElement().contains(c) && where(c) == "root"
  sm.cancelSession(project)
  out.cancelled = true
  out.ownerAfterCancel = where(c)
  out.sessionOpenAfter = sm.isSessionCreated(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  if (out.opened && !out.cancelled) { try { sm.cancelSession(project) } catch (Throwable ignored) { } }
}
return __json(out)
'''),
        observe=(Step("count-leftovers", r'''
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def n = primaryModel.getOwnedElement().findAll { named.isInstance(it) && it.getName() == "__probe_ses001__" }.size()
return __json([ok: true, remaining: n])
'''),),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-SES-002",
        family="sessions",
        hypothesis=("Closing a session records exactly one undo step: after two committed sessions, one undo "
                    "reverts the whole second session (a package and the class inside it) and leaves the first "
                    "session's element in place (CL-ELM-001 B3, CL-ELM-003 B5). Also records where Cameo's undo "
                    "API lives."),
        clauses=("CL-ELM-001", "CL-ELM-003"),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("two-sessions-then-undo-once", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def out = [ok: true]
def methodsOf = { Object o, String regex ->
  if (o == null) { return null }
  def pattern = java.util.regex.Pattern.compile(regex)
  def found = new TreeSet()
  o.getClass().getMethods().each { java.lang.reflect.Method m ->
    if (pattern.matcher(m.getName()).matches()) { found << (m.getName() + "/" + m.getParameterTypes().length) }
  }
  return found as List
}
def failure = { Throwable t -> [threw: true, type: t.getClass().getName(), message: String.valueOf(t.getMessage())] }
out.projectMethods = methodsOf(project, "(?i).*(undo|redo|history|command).*")
out.sessionManagerMethods = methodsOf(sm, "(?i).*(undo|redo|history|command).*")
def history = null
try { history = project.getCommandHistory() } catch (Throwable t) { out.getCommandHistory = failure(t) }
if (history == null) {
  out.undoApi = "not found"
  return __json(out)
}
out.historyClass = history.getClass().getName().replaceAll("@[0-9a-f]+", "")
out.historyMethods = methodsOf(history, "(?i).*(undo|redo|can|command|size|count|index|clear|flush|limit).*")
def present = { Object e -> e != null && primaryModel.getOwnedElement().contains(e) }
try {
  sm.createSession(project, "probe P-SES-002 first")
  def a = ef.createClassInstance()
  a.setName("__probe_ses002_a__")
  mem.addElement(a, primaryModel)
  sm.closeSession(project)
  sm.createSession(project, "probe P-SES-002 second")
  def b = ef.createPackageInstance()
  b.setName("__probe_ses002_b__")
  mem.addElement(b, primaryModel)
  def inner = ef.createClassInstance()
  inner.setName("inner")
  mem.addElement(inner, b)
  sm.closeSession(project)
  out.beforeUndo = [first: present(a), second: present(b), innerInSecond: inner.getOwner() == b]
  try { out.canUndo = history.canUndo() } catch (Throwable t) { out.canUndo = failure(t) }
  try { history.undo(); out.undo = [threw: false] } catch (Throwable t) { out.undo = failure(t) }
  out.afterOneUndo = [first: present(a), second: present(b),
                      innerOwner: inner.getOwner() == null ? "none" : (inner.getOwner() == b ? "second" : "other")]
  out.sessionOpenAfter = sm.isSessionCreated(project)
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
        id="P-SES-003",
        family="sessions",
        hypothesis=("Records how Cameo treats session misuse: opening a session while one is open, closing "
                    "twice, and cancelling with none open; and whether cancelSession recovers a stuck session "
                    "so that no session is left open (G-006)."),
        clauses=("CL-ELM-001",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("session-misuse", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def out = [ok: true]
def attempt = { Closure work ->
  try { work.call(); return [threw: false] }
  catch (Throwable t) { return [threw: true, type: t.getClass().getName(), message: String.valueOf(t.getMessage())] }
}
if (sm.isSessionCreated(project)) {
  return __json([ok: false, reason: "a session is already open in Cameo; finish or cancel it first"])
}
try {
  sm.createSession(project, "probe P-SES-003 outer")
  out.createWhileOpen = attempt { sm.createSession(project, "probe P-SES-003 inner") }
  out.openAfterSecondCreate = sm.isSessionCreated(project)
  out.cancelStuck = attempt { sm.cancelSession(project) }
  out.openAfterCancel = sm.isSessionCreated(project)
  if (sm.isSessionCreated(project)) {
    out.secondCancel = attempt { sm.cancelSession(project) }
    out.openAfterSecondCancel = sm.isSessionCreated(project)
  }
  sm.createSession(project, "probe P-SES-003 close twice")
  out.firstClose = attempt { sm.closeSession(project) }
  out.secondClose = attempt { sm.closeSession(project) }
  out.cancelWithNone = attempt { sm.cancelSession(project) }
  out.openAtEnd = sm.isSessionCreated(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
} finally {
  int guard = 0
  while (guard++ < 5 && sm.isSessionCreated(project)) { try { sm.cancelSession(project) } catch (Throwable ignored) { } }
}
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
)
