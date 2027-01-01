package cameomcp;

import com.nomagic.magicdraw.core.Application;

/** Messages go to stderr (contract A-006 allows the log or stderr). A running Cameo shows that nowhere, so a failure is also told in its window. */
final class Log {
    private static final long QUIET_NS = 60_000_000_000L;
    private static final int FAILURES = 10;
    private static final int LENGTH = 300;
    private static Long lastDropped;
    private static Long firstFailure;
    private static int failures;

    private Log() {
    }

    static void say(String message) {
        System.err.println("[cameo-mcp] " + message);
    }

    static void say(String message, Throwable failure) {
        say(message);
        failure.printStackTrace();
        synchronized (Log.class) {
            long now = System.nanoTime();
            if (firstFailure == null || now - firstFailure >= QUIET_NS) {
                firstFailure = now;
                failures = 0;
            }
            if (++failures > FAILURES) {
                return;
            }
        }
        window(plain(message + ": " + failure) + (failure.getStackTrace().length == 0 ? "" : " at " + failure.getStackTrace()[0])
                + (failures == FAILURES ? ". More failures within this minute are not listed" : ""));
    }

    /** The request and the exception may hold text from a client or a model: one short line of it, and nothing to draw as a web page. */
    private static String plain(String text) {
        String line = text.replaceAll("\\p{C}|\\s", " ").replace('<', '(').replace('>', ')');
        return line.length() <= LENGTH ? line : line.substring(0, LENGTH) + "...";
    }

    /** At most one line a minute, so that no client can fill Cameo's window. */
    static void dropped() {
        synchronized (Log.class) {
            long now = System.nanoTime();
            if (lastDropped != null && now - lastDropped < QUIET_NS) {
                return;
            }
            lastDropped = now;
        }
        tell("dropped a request that did not arrive completely; more within a minute are not listed");
    }

    /** For the person at Cameo. */
    static void tell(String message) {
        say(message);
        window(message);
    }

    /** Only in the window, not on stderr: for the token. */
    static void window(String message) {
        try {
            Application.getInstance().getGUILog().log("Cameo MCP bridge: " + message);
        } catch (RuntimeException | LinkageError e) {
            System.err.println("[cameo-mcp] Cameo's window is not there: " + e);
        }
    }
}
