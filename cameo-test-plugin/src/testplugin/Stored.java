package testplugin;

/** G-031: escaped like PHP's htmlspecialchars, then only known formatting is turned back. */
final class Stored {
    private static final String[] TAGS = {"html", "head", "body", "p", "b", "i", "u", "ul", "ol", "li", "table", "tr", "td", "th"};

    private Stored() {
    }

    static String of(String given, boolean formatting) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < given.length(); i++) {
            char c = given.charAt(i);
            String rest = given.substring(i, Math.min(given.length(), i + 9));
            if (c == '&') {
                out.append(rest.matches("(?s)&(amp|lt|gt|quot|#039);.*") ? "&" : "&amp;");
            } else if (c == '<') {
                String tag = formatting ? tag(rest) : null;
                out.append(tag == null ? "&lt;" : tag);
                i += tag == null ? 0 : tag.length() - 1;
            } else {
                out.append(c == '>' ? "&gt;" : c == '"' ? "&quot;" : c == '\'' ? "&#039;" : String.valueOf(c));
            }
        }
        return out.toString();
    }

    private static String tag(String rest) {
        for (String tag : TAGS) {
            for (String whole : new String[] {"<" + tag + ">", "</" + tag + ">"}) {
                if (rest.startsWith(whole)) {
                    return whole;
                }
            }
        }
        return rest.startsWith("<br>") ? "<br>" : null;
    }

    static void code(Object text, String field) {
        if (text instanceof String && ((String) text).replaceFirst("^[ \\t\\r\\n]+", "").toLowerCase(java.util.Locale.ROOT).startsWith("<html")) {
            throw ApiError.invalid("html", field);
        }
    }

    static void keepFormatting(String name, Object there, Object wanted) {
        if (there instanceof String && !there.equals(wanted) && ((String) there).matches("(?s).*<[A-Za-z/!].*")) {
            throw new ApiError(422, "INVALID_VALUE", "name", name, "reason", "formatted");
        }
    }
}
