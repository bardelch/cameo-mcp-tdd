"""The clean-up section: what earlier runs left in the open project, and removing it.

Every probe removes its own packages in its teardown. That never runs when the tunnel or Cameo goes away in the middle, so `run` ends
with this section, and `cleanup` does it by itself. Only elements directly under the root model whose name begins with "__probe_" count."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .executors import Executor
from .model import Step
from .runner import PRELUDE, _parse_value

_FIND = r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def find = { primaryModel == null ? [] : primaryModel.getOwnedElement().findAll { named.isInstance(it) && it.getName() != null && it.getName().startsWith("__probe_") } }
def look = { [ok: true, left: find().collect { it.getName() }.sort(), session_open: project != null && sm.isSessionCreated(project)] }
"""

LOOK = Step(name="cleanup-look", code=_FIND + "return __json(look())\n")

# A session that is already open belongs to somebody else: it is neither used nor cancelled.
REMOVE = Step(name="cleanup-remove", code=_FIND + r"""
if (project == null || find().isEmpty() || sm.isSessionCreated(project)) { return __json(look()) }
sm.createSession(project, "probe cleanup")
try {
  find().each { com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().removeElement(it) }
  sm.closeSession(project)
} catch (Throwable t) {
  if (sm.isSessionCreated(project)) { sm.cancelSession(project) }
  return __json([ok: false, error: t.getClass().getName() + ": " + t.getMessage()])
}
return __json(look())
""")


def _ask(executor: Executor, step: Step) -> Dict[str, Any]:
    result = executor.execute(PRELUDE + step.code)
    value = _parse_value(result)
    if result.ok and isinstance(value, dict) and value.get("ok") is True and isinstance(value.get("left"), list):
        return value
    reason = value.get("error") if isinstance(value, dict) else None
    return {"error": reason or f"{result.error_type or 'unexpected answer'}: {result.error_message or ''}".rstrip(": ")}


def clean_up(executor: Executor, *, remove: bool) -> Tuple[bool, List[str]]:
    """Whether nothing is left, and what to tell."""
    lines = ["Clean-up"]
    found = _ask(executor, LOOK)
    if "error" in found:
        return False, lines + [f"  could not look: {found['error']}", "  run `cleanup` when the shim answers again"]
    if not found["left"]:
        return True, lines + ["  nothing left"]
    lines += [f"  left: {name}" for name in found["left"]]
    if not remove:
        return False, lines + ["  nothing removed; add --remove to remove these"]
    if found["session_open"]:
        return False, lines + ["  not removed: a session is open in Cameo, and it may be somebody else's"]
    after = _ask(executor, REMOVE)
    if "error" in after:
        return False, lines + [f"  not removed: {after['error']}"]
    if after["left"]:
        return False, lines + [f"  still there: {name}" for name in after["left"]]
    return True, lines + [f"  removed {len(found['left'])}; the project was not saved"]
