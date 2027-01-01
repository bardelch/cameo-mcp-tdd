package cameomcp;

import java.util.regex.Pattern;

/**
 * What is stored of a client's text (G-031). Java, and Cameo with it, may draw a text as a web page and then fetches the pictures it
 * names. So every character HTML gives a meaning is escaped, as PHP's htmlspecialchars does, and then only known, harmless patterns
 * are turned back. What nobody thought of stays escaped.
 */
final class Stored {
    /** Our own escapes, so that a text that was read can be written again unchanged. */
    private static final Pattern ESCAPED = Pattern.compile("&amp;(amp|lt|gt|quot|#039);");
    /** Without any attribute, and in lower case. */
    private static final Pattern TAG =
            Pattern.compile("&lt;(/?(?:html|head|body|p|b|i|u|ul|ol|li|table|tr|td|th)|br)&gt;");
    private static final Pattern PAGE = Pattern.compile("[ \\t\\r\\n]*<html", Pattern.CASE_INSENSITIVE);
    private static final Pattern FORMATTED = Pattern.compile("<[A-Za-z/!]");

    private Stored() {
    }

    /** A name: nothing but plain text. Null stays null. */
    static String name(String text) {
        if (text == null) {
            return null;
        }
        String safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;").replace("'", "&#039;");
        return ESCAPED.matcher(safe).replaceAll("&$1;");
    }

    /** Documentation, a comment, the text of a requirement and other tags: simple formatting is kept. Null stays null. */
    static String text(String text) {
        return text == null ? null : TAG.matcher(name(text)).replaceAll("<$1>");
    }

    /** Text that Cameo may run is stored as it is, or it would mean something else; but it may not be a web page. Null is fine. */
    static String code(String text, String where) {
        if (text != null && PAGE.matcher(text).lookingAt()) {
            throw ApiError.invalid(where, "html");
        }
        return text;
    }

    /** A text with formatting, perhaps with links, that a plain one would lose: it goes only through a request that names it. */
    static void requireNotFormatted(String name, String there, String wanted) {
        if (there != null && !there.equals(wanted) && FORMATTED.matcher(there).find()) {
            throw ApiError.invalidValue(name, "formatted");
        }
    }
}
