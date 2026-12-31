package cameomcp;

import com.nomagic.magicdraw.core.Application;

/** Messages go to stderr (contract A-006 allows the log or stderr). A running Cameo shows that nowhere, so a failure is also told in its window. */
final class Log {
    private Log() {
    }

    static void say(String message) {
        System.err.println("[cameo-mcp] " + message);
    }

    static void say(String message, Throwable failure) {
        say(message);
        failure.printStackTrace();
        try {
            Application.getInstance().getGUILog().log("Cameo MCP bridge: " + message + ": " + failure
                    + (failure.getStackTrace().length == 0 ? "" : " at " + failure.getStackTrace()[0]));
        } catch (RuntimeException | LinkageError e) {
            System.err.println("[cameo-mcp] Cameo's window is not there: " + e);
        }
    }
}
