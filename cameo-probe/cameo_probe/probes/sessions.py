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
)
