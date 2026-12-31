package cameomcp;

import javax.swing.UIManager;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.UUID;

/**
 * What every request must carry (G-029), so that only a program the user gave it to can use the bridge. It is made and kept
 * as the authors' probe shim does it: the one of an earlier load in this Cameo, else the system property, else a random one.
 */
final class Token {
    static final String HEADER = "X-Cameo-Bridge-Token";
    /** A map for the whole JVM: the plugin loaded again has other classes, so a static field would be a new one. */
    private static final String KEY = "cameo.mcp.bridge.token";
    private static final String FORM = "[A-Za-z0-9._-]{16,200}";

    private final String text;

    private Token(String text) {
        this.text = text;
    }

    static Token get() {
        String text = UIManager.get(KEY) instanceof String kept ? kept : System.getProperty("cameo.mcp.token");
        if (text == null) {
            text = UUID.randomUUID().toString();
        }
        if (!text.matches(FORM)) {
            throw new IllegalArgumentException("cameo.mcp.token must be 16 to 200 letters, digits, dots, hyphens or underscores");
        }
        UIManager.put(KEY, text);
        return new Token(text);
    }

    /** For Cameo's window only. */
    String shown() {
        return text;
    }

    /** Takes as long for a nearly right one as for any other. */
    boolean is(String given) {
        return given != null && MessageDigest.isEqual(given.getBytes(StandardCharsets.UTF_8), text.getBytes(StandardCharsets.UTF_8));
    }
}
