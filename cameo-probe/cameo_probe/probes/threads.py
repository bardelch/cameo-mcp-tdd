from ..model import Probe, Step
from .common import CLEANUP

# Both probes run on the EDT (the default thread) and start their own threads, because a probe run
# uses one thread for every snippet. Their outputs are booleans and type names only, never counts or
# timings, so that repeated runs compare equal.

PROBES = (
    Probe(
        id="P-THR-001",
        family="threads",
        hypothesis=("Reads from a thread other than the EDT are safe while the EDT holds a write session open "
                    "and adds elements: no exception, getElementByID agrees with the object, and the reader "
                    "either sees or does not see uncommitted children, which the probe records (G-005)."),
        clauses=("CL-ELM-002",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("read-off-edt-during-a-write", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def out = [ok: true]
if (!javax.swing.SwingUtilities.isEventDispatchThread()) {
  return __json([ok: false, reason: "run on the EDT (the default thread)"])
}
int total = 40
def phase = new java.util.concurrent.atomic.AtomicInteger(0)   // 0 before the write, 1 during, 2 committed
def stop = new java.util.concurrent.atomic.AtomicBoolean(false)
def pkgRef = new java.util.concurrent.atomic.AtomicReference()
def reads = [new java.util.concurrent.atomic.AtomicInteger(), new java.util.concurrent.atomic.AtomicInteger(),
             new java.util.concurrent.atomic.AtomicInteger()]
def sizes = [new java.util.concurrent.ConcurrentSkipListSet(), new java.util.concurrent.ConcurrentSkipListSet(),
             new java.util.concurrent.ConcurrentSkipListSet()]
def errors = new java.util.concurrent.ConcurrentSkipListSet()
def reader = new Thread({
  while (!stop.get()) {
    def pkg = pkgRef.get()
    if (pkg != null) {
      int p = phase.get()
      try {
        def kids = new ArrayList(pkg.getOwnedElement())
        kids.each { it.getName() }
        if (project.getElementByID(pkg.getID()) != pkg) { errors << "getElementByID returned another object" }
        sizes[p] << kids.size()
        reads[p].incrementAndGet()
      } catch (Throwable t) {
        errors << t.getClass().getName()
      }
    }
    Thread.sleep(2)
  }
} as Runnable, "probe-thr001-reader")
reader.setDaemon(true)
try {
  sm.createSession(project, "probe P-THR-001 setup")
  def pkg = ef.createPackageInstance()
  pkg.setName("__probe_thr001__")
  mem.addElement(pkg, primaryModel)
  sm.closeSession(project)
  pkgRef.set(pkg)
  reader.start()
  Thread.sleep(100)
  sm.createSession(project, "probe P-THR-001 write")
  phase.set(1)
  total.times { i ->
    def c = ef.createClassInstance()
    c.setName("c" + i)
    mem.addElement(c, pkg)
    Thread.sleep(20)
  }
  sm.closeSession(project)
  phase.set(2)
  Thread.sleep(100)
  stop.set(true)
  reader.join(2000)
  def during = sizes[1] as List
  out.readerStopped = !reader.isAlive()
  out.readsBefore = reads[0].get() > 0
  out.readsDuringWrite = reads[1].get() > 0
  out.readsAfterCommit = reads[2].get() > 0
  out.sawUncommittedChildren = during.any { it > 0 }
  out.sawEveryChildBeforeCommit = during.contains(total)
  out.afterCommitSeesAll = (sizes[2] as List) == [total]
  out.errors = errors as List
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
} finally {
  stop.set(true)
}
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
    Probe(
        id="P-THR-002",
        family="threads",
        hypothesis=("A write dispatched to the EDT with a timeout, as the plugin does (G-008): (a) if the EDT is "
                    "busy, the write times out before it starts, is cancelled and never runs, and no session is "
                    "open; (b) if the write has started, it times out with its session open and still commits "
                    "afterwards, so a TIMEOUT reply cannot promise that nothing was written."),
        clauses=("CL-MCP-003",),
        # Reviewed 2026-12-23 against live runs (review/live-evidence/2026-12-23).
        status="reviewed",
        action=Step("dispatch-with-timeout", r"""
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def mem = com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance()
def out = [ok: true]
if (!javax.swing.SwingUtilities.isEventDispatchThread()) {
  return __json([ok: false, reason: "run on the EDT (the default thread)"])
}
def ms = java.util.concurrent.TimeUnit.MILLISECONDS
// The plugin's dispatch: whoever claims `started` first decides whether the write runs.
def dispatch = { Closure work, long timeoutMs ->
  def started = new java.util.concurrent.atomic.AtomicBoolean(false)
  def task = new java.util.concurrent.FutureTask({
    if (!started.compareAndSet(false, true)) { return "skipped" }
    work.call()
    return "ran"
  } as java.util.concurrent.Callable)
  javax.swing.SwingUtilities.invokeLater(task)
  def r = [:]
  try {
    r.result = task.get(timeoutMs, ms)
    r.timedOut = false
  } catch (java.util.concurrent.TimeoutException e) {
    r.timedOut = true
    r.cancelledBeforeRun = started.compareAndSet(false, true)
    r.sessionOpenAtTimeout = sm.isSessionCreated(project)
    r.result = task.get(10000L, ms)
  }
  r.sessionOpenAfter = sm.isSessionCreated(project)
  return r
}
def write = { String name, long holdMs ->
  return {
    sm.createSession(project, "probe P-THR-002 " + name)
    def c = ef.createClassInstance()
    c.setName("__probe_" + name)
    mem.addElement(c, primaryModel)
    if (holdMs > 0) { Thread.sleep(holdMs) }
    sm.closeSession(project)
  }
}
def results = new java.util.concurrent.ConcurrentHashMap()
def loop = java.awt.Toolkit.getDefaultToolkit().getSystemEventQueue().createSecondaryLoop()
def worker = new Thread({
  try {
    // (a) This snippet keeps the EDT busy, so the queued write cannot start within 300 ms.
    results.put("queued", dispatch(write("thr002_a__", 0L), 300L))
    // (b) The EDT is free (pumped by the secondary loop below): the write starts, then overruns.
    results.put("running", dispatch(write("thr002_b__", 800L), 300L))
  } catch (Throwable t) {
    results.put("workerError", t.getClass().getName() + ": " + t.getMessage())
  } finally {
    loop.exit()
  }
} as Runnable, "probe-thr002-worker")
worker.setDaemon(true)
def named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
def present = { String n -> primaryModel.getOwnedElement().any { named.isInstance(it) && it.getName() == n } }
def watchdog = new java.util.Timer("probe-thr002-watchdog", true)
try {
  worker.start()
  Thread.sleep(1000)
  watchdog.schedule({ loop.exit() } as java.util.TimerTask, 15000L)
  out.secondaryLoop = loop.enter()
  worker.join(1000)
  out.queued = results.get("queued")
  out.running = results.get("running")
  if (results.containsKey("workerError")) { out.workerError = results.get("workerError") }
  out.queuedWriteLeftNothing = !present("__probe_thr002_a__")
  out.runningWriteCommittedLate = present("__probe_thr002_b__")
  out.sessionOpenAtEnd = sm.isSessionCreated(project)
} catch (Throwable t) {
  out.ok = false
  out.error = [type: t.getClass().getName(), message: String.valueOf(t.getMessage())]
  try { sm.cancelSession(project) } catch (Throwable ignored) { }
} finally {
  watchdog.cancel()
}
return __json(out)
"""),
        teardown=(CLEANUP,),
    ),
)
