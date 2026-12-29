package cameomcp;

/** Messages go to stderr (contract A-006 allows the log or stderr). */
final class Log {
    private Log() {
    }

    static void say(String message) {
        System.err.println("[cameo-mcp] " + message);
    }

    static void say(String message, Throwable failure) {
        say(message);
        failure.printStackTrace();
    }
}
