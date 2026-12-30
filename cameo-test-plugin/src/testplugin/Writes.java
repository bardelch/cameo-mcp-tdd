package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.swing.SwingUtilities;

/** One write: one session on the user interface thread, at most 25 s of waiting (G-004, G-006, G-008). */
final class Writes {
    private static final long LIMIT_S = 25;

    private Writes() {
    }

    static <T> T run(Project project, Callable<T> work) throws Exception {
        return run(project, () -> { }, work);
    }

    /** The check runs on the same turn as the work, before a session is opened. */
    static <T> T run(Project project, Runnable check, Callable<T> work) throws Exception {
        return turn(project, () -> session(project, check, work, null));
    }

    /** The whole of a write, on one turn of the user interface thread; it may take more than one session (D-054). */
    static <T> T turn(Project project, Callable<T> write) throws Exception {
        return turn(project, write, LIMIT_S);
    }

    static <T> T turn(Project project, Callable<T> write, long limit) throws Exception {
        if (SwingUtilities.isEventDispatchThread()) {
            return write.call();
        }
        if (Faults.on("write_off_edt")) {
            return write.call();
        }
        AtomicBoolean claimed = new AtomicBoolean();            // whoever claims first decides: the write or the time limit
        CountDownLatch done = new CountDownLatch(1);
        FutureTask<T> task = new FutureTask<>(write);
        SwingUtilities.invokeLater(() -> {
            if (claimed.compareAndSet(false, true) || Faults.on("late_write_still_runs")) {
                task.run();
            }
            done.countDown();
        });
        if (!done.await(Faults.on("waits_too_long") ? limit + 10 : limit, TimeUnit.SECONDS)) {
            boolean started = !claimed.compareAndSet(false, true);
            throw new ApiError(504, "TIMEOUT", "started", started && !Faults.on("overrun_says_not_started"));
        }
        try {
            return task.get();
        } catch (ExecutionException e) {
            throw e.getCause() instanceof Exception ? (Exception) e.getCause() : e;
        }
    }

    /** One session. When it fails while closing, "changed" tells whether the change is there all the same (G-006). */
    static <T> T session(Project project, Runnable check, Callable<T> work,
            java.util.function.BooleanSupplier changed) throws Exception {
        if (com.nomagic.magicdraw.core.Application.getInstance().getProject() != project && !Faults.on("project_checked_too_early")) {
            throw new ApiError(409, "PROJECT_CHANGED");            // G-023: somebody opened another one while this write waited
        }
        check.run();
        SessionManager sessions = SessionManager.getInstance();
        if (sessions.isSessionCreated(project)) {
            if (Faults.on("cancels_their_session")) {
                sessions.cancelSession(project);
            } else if (Faults.on("joins_their_session")) {
                return work.call();
            } else if (!Faults.on("conflict_is_internal_error")) {
                throw new ApiError(409, "SESSION_CONFLICT");
            }
        }
        sessions.createSession(project, "Cameo MCP Bridge");
        boolean finished = false;
        T result = null;
        try {
            result = work.call();
            sessions.closeSession(project);
            finished = true;
            return result;
        } finally {
            if (!finished && Faults.on("failure_is_committed")) {
                sessions.closeSession(project);
            } else if (!finished && sessions.isSessionCreated(project)) {
                if (result instanceof String && !Faults.on("dgm_cancels_a_delete")) {          // a delete (D-092)
                    sessions.closeSession(project);
                    project.getCommandHistory().undo();
                } else if (!Faults.on("failure_leaves_session_open")) {
                    sessions.cancelSession(project);
                }
            } else if (!finished && ((changed == null ? happened(project, result) : changed.getAsBoolean()) && !Faults.on("failed_close_is_kept") || Faults.on("failed_close_always_undone"))) {
                project.getCommandHistory().undo();
            }
        }
    }

    /** An edit of a drawing: never cancelled, but closed and undone (G-006). */
    static void drawing(Project project, Callable<Object> work, java.util.function.Supplier<String> look) throws Exception {
        if (Faults.on("drw_cancels")) {
            session(project, () -> { }, work, () -> true);
            return;
        }
        SessionManager sessions = SessionManager.getInstance();
        if (com.nomagic.magicdraw.core.Application.getInstance().getProject() != project) {
            throw new ApiError(409, "PROJECT_CHANGED");
        }
        if (sessions.isSessionCreated(project)) {
            throw new ApiError(409, "SESSION_CONFLICT");
        }
        String before = look.get();
        sessions.createSession(project, "Cameo MCP Bridge");
        boolean finished = false;
        try {
            work.call();
            sessions.closeSession(project);
            finished = true;
        } finally {
            if (!finished) {
                boolean open = sessions.isSessionCreated(project);
                if (open) {
                    sessions.closeSession(project);
                }
                if (open || !look.get().equals(before)) {
                    project.getCommandHistory().undo();
                }
            }
        }
    }

    /** After a close that threw (G-006): the work gives a new element, or the ID of a deleted one. */
    private static boolean happened(Project project, Object result) {
        return result instanceof Element ? project.getElementByID(((Element) result).getID()) != null
                : result instanceof String && project.getElementByID((String) result) == null;
    }
}
