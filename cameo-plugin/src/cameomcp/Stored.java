package cameomcp;

import java.util.regex.Pattern;

/**
 * What a client may store (G-031, G-032). Cameo draws a text that begins with {@code <html} as a web page on a diagram, and fetches the
 * pictures it names. Any other text is plain, whatever it holds. A text is stored exactly as it was sent, or refused.
 */
final class Stored {
    private static final Pattern PAGE = Pattern.compile("\\s*<html", Pattern.CASE_INSENSITIVE);
    /** In lower case and without any attribute, so without an address. */
    private static final Pattern SIMPLE_TAG = Pattern.compile("</?(?:html|head|body|p|b|i|u|ul|ol|li|table|tr|td|th)>|<br>");
    /** They reverse what a person reads, or hide text from a person but not from a program. */
    private static final Pattern HIDDEN = Pattern.compile("[\\x{202A}-\\x{202E}\\x{2066}-\\x{2069}\\x{E0000}-\\x{E007F}]");

    private Stored() {
    }

    /** A name, or text that Cameo may run. Null is fine. */
    static String plain(String text, String field) {
        return checked(text, field, false);
    }

    /** Documentation, a comment, or a text tag: may be a page of simple formatting. Null is fine. */
    static String formatted(String text, String field) {
        return checked(text, field, true);
    }

    /** The {@code field} of an item: a name, or some other text. */
    static String item(String field, String text, String where) {
        return checked(text, where, !field.equals("name"));
    }

    private static String checked(String text, String field, boolean formatting) {
        if (text == null) {
            return null;
        }
        // Each tag leaves a space, so that what stood around it cannot become a tag.
        if (isPage(text) && !(formatting && SIMPLE_TAG.matcher(text).replaceAll(" ").indexOf('<') < 0)) {
            throw ApiError.invalid(field, "html");
        }
        if (HIDDEN.matcher(text).find()) {
            throw ApiError.invalid(field, "hidden_character");
        }
        return text;
    }

    private static boolean isPage(String text) {
        return PAGE.matcher(text).lookingAt();
    }

    /** What a person formatted, perhaps with links, is replaced only by a request that says what is there. */
    static void requireNotFormatted(String name, String there, String wanted) {
        if (there != null && !there.equals(wanted) && isPage(there)) {
            throw ApiError.invalidValue(name, "formatted");
        }
    }
}
