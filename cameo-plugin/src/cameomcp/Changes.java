package cameomcp;

import java.util.List;
import java.util.Map;
import java.util.Timer;
import java.util.TimerTask;

/**
 * Refuses every change while the bridge only reads (G-030), and tells the person at Cameo about changes. Numbers and fixed
 * words only, and at most one line in QUIET_MS, so that no client can fill Cameo's window or write into it.
 */
final class Changes {
    static final long QUIET_MS = 30_000;
    private static final List<String> READING = List.of("/query", "/tree", "/image", "/validation/run");

    /** Read once, when the plugin starts. Anything but "false" means yes, so that a typing error is on the safe side. */
    private final boolean readOnly = !"false".equals(System.getProperty("cameo.mcp.read_only", "false"));
    private boolean refusalTold;
    private long changes;
    private long deleted;
    private long saves;
    private Timer quiet;            // while it runs, nothing is told

    Changes() {
        if (readOnly) {
            Log.tell("read only: nothing in the project can be changed through the bridge");
        }
    }

    private static boolean mayChange(String method, String route) {
        return method.equals("POST") && READING.stream().noneMatch(route::endsWith);
    }

    void require(String method, String route) {
        if (!readOnly || !mayChange(method, route)) {
            return;
        }
        synchronized (this) {
            if (!refusalTold) {
                refusalTold = true;
                Log.tell("refused a change, because the bridge is read only. This is said once until the plugin is loaded again");
            }
        }
        throw ApiError.readOnlyMode();
    }

    /** After a request that was carried out. */
    synchronized void done(String method, String route, Map<String, Object> reply) {
        if (!mayChange(method, route) || Boolean.TRUE.equals(reply.get("preview")) || reply.containsKey("check_only")) {
            return;
        }
        if (reply.get("deleted_count") instanceof Number count) {
            deleted += count.longValue();
        } else if (route.endsWith("/save")) {
            saves++;
        } else {
            changes++;
        }
        if (quiet == null) {
            tell();
        }
    }

    private synchronized void tell() {
        if (quiet != null) {
            quiet.cancel();
            quiet = null;
        }
        if (changes + deleted + saves == 0) {
            return;
        }
        Log.tell("a program changed the project: " + changes + (changes == 1 ? " change, " : " changes, ") + deleted
                + (deleted == 1 ? " element deleted" : " elements deleted") + (saves > 0 ? ", saved" : "") + ". Undo in Cameo takes back all but a save");
        changes = 0;
        deleted = 0;
        saves = 0;
        quiet = new Timer("cameo-mcp-changes", true);
        quiet.schedule(new TimerTask() {
            @Override
            public void run() {
                tell();
            }
        }, QUIET_MS);
    }

    /** Tells what is not told yet. */
    synchronized void stop() {
        tell();
        if (quiet != null) {
            quiet.cancel();
            quiet = null;
        }
    }
}
