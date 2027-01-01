package testplugin;

import java.util.List;
import java.util.Locale;

/** G-031 and G-032: what may be stored, which is then stored as it was sent. */
final class Stored {
    private static final List<String> TAGS = List.of("html", "head", "body", "p", "b", "i", "u", "ul", "ol", "li", "table", "tr", "td", "th");

    private Stored() {
    }

    static boolean page(Object text) {
        return text instanceof String && ((String) text).replaceFirst("^\\s+", "").toLowerCase(Locale.ROOT).startsWith("<html");
    }

    /** The text again, if it may be stored. What is no text is left to other checks. */
    static String of(Object given, boolean formatting, String field) {
        if (!(given instanceof String)) {
            return null;
        }
        String text = (String) given;
        for (int i = page(text) ? text.indexOf('<') : -1; i >= 0; i = text.indexOf('<', i + 1)) {
            int end = text.indexOf('>', i);
            String tag = end < 0 ? "" : text.substring(i + 1, end);
            if (!formatting || !tag.equals("br") && !TAGS.contains(tag.startsWith("/") ? tag.substring(1) : tag)) {
                throw ApiError.invalid("html", field);
            }
        }
        if (text.codePoints().anyMatch(c -> c >= 0x202A && c <= 0x202E || c >= 0x2066 && c <= 0x2069 || c >= 0xE0000 && c <= 0xE007F)) {
            throw ApiError.invalid("hidden_character", field);
        }
        return text;
    }

    static void keepFormatting(String name, Object there, Object wanted) {
        if (page(there) && !there.equals(wanted)) {
            throw new ApiError(422, "INVALID_VALUE", "name", name, "reason", "formatted");
        }
    }
}
