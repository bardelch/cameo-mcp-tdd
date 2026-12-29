package cameomcp;

import java.math.BigInteger;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/** Request validation, in the order each clause gives. */
final class Requests {
    private Requests() {
    }

    /** {@code metaclasses} is always absent or empty in api_version 1. */
    record Create(String type, String name, String parentId) {
    }

    record Query(String parentId, String type, String name, String stereotype, int limit, String cursor) {
    }

    /** The body as an object with only known fields. */
    private static Map<?, ?> object(byte[] body, Set<String> fields) {
        Object value;
        try {
            value = Json.parse(body);
        } catch (IllegalArgumentException e) {
            throw ApiError.invalid("not_a_json_object");
        }
        if (!(value instanceof Map<?, ?> map)) {
            throw ApiError.invalid("not_a_json_object");
        }
        if (!isStorable(map)) {
            throw ApiError.invalid("invalid_character");
        }
        TreeSet<String> unknown = new TreeSet<>(Model::codePointOrder);
        for (Object key : map.keySet()) {
            if (!fields.contains((String) key)) {
                unknown.add((String) key);
            }
        }
        if (!unknown.isEmpty()) {
            throw ApiError.invalid(unknown.first(), "unknown");
        }
        return map;
    }

    /** G-022: only what XML 1.0 can hold, because Cameo saves a project as XML. */
    private static boolean isStorable(Object value) {
        if (value instanceof Map<?, ?> map) {
            return map.entrySet().stream().allMatch(e -> isStorable(e.getKey()) && isStorable(e.getValue()));
        }
        if (value instanceof List<?> list) {
            return list.stream().allMatch(Requests::isStorable);
        }
        return !(value instanceof String text) || text.codePoints().allMatch(c -> c == '\t' || c == '\n' || c == '\r'
                || c >= 0x20 && c < 0xD800 || c >= 0xE000 && c < 0xFFFE || c >= 0x10000);
    }

    private static boolean isBlank(String text) {
        return text.codePoints()
                .allMatch(c -> Character.isWhitespace(c) || Character.isSpaceChar(c) || c == 0x85);
    }

    private static String text(Map<?, ?> map, String field) {
        if (!(map.get(field) instanceof String text)) {
            throw ApiError.invalid(field, "wrong_type");
        }
        if (isBlank(text)) {
            throw ApiError.invalid(field, "blank");
        }
        return text;
    }

    private static String required(Map<?, ?> map, String field) {
        if (!map.containsKey(field)) {
            throw ApiError.invalid(field, "missing");
        }
        return text(map, field);
    }

    private static String optional(Map<?, ?> map, String field) {
        return map.containsKey(field) ? text(map, field) : null;
    }

    static Create create(byte[] body) {
        Map<?, ?> map = object(body, Set.of("type", "name", "parent_id", "metaclasses"));
        Create create = new Create(required(map, "type"), required(map, "name"), required(map, "parent_id"));
        if (map.containsKey("metaclasses")) {
            if (!"Stereotype".equals(create.type())) {
                throw ApiError.invalid("metaclasses", "not_allowed");
            }
            if (!(map.get("metaclasses") instanceof List<?> list)
                    || !list.stream().allMatch(item -> item instanceof String)) {
                throw ApiError.invalid("metaclasses", "wrong_type");
            }
            if (!list.isEmpty()) {
                throw ApiError.invalid("metaclasses", "not_supported");
            }
        }
        return create;
    }

    static Query query(byte[] body) {
        Map<?, ?> map = object(body, Set.of("parent_id", "type", "name", "stereotype", "limit", "cursor"));
        String parentId = required(map, "parent_id");
        String type = optional(map, "type");
        String name = optional(map, "name");
        String stereotype = optional(map, "stereotype");
        int limit = 100;
        if (map.containsKey("limit")) {
            if (!(map.get("limit") instanceof BigInteger number)) {
                throw ApiError.invalid("limit", "wrong_type");
            }
            if (number.compareTo(BigInteger.ONE) < 0 || number.compareTo(BigInteger.valueOf(500)) > 0) {
                throw ApiError.invalid("limit", "out_of_range");
            }
            limit = number.intValue();
        }
        Object cursor = map.get("cursor");
        if (cursor != null && !(cursor instanceof String)) {
            throw ApiError.invalid("cursor", "wrong_type");
        }
        return new Query(parentId, type, name, stereotype, limit, (String) cursor);
    }

    /** True when the delete is to be committed (CL-ELM-003 B10). */
    static boolean allowWrite(byte[] body) {
        Map<?, ?> map = object(body, Set.of("allow_write"));
        if (!map.containsKey("allow_write")) {
            return false;
        }
        if (!(map.get("allow_write") instanceof Boolean allow)) {
            throw ApiError.invalid("allow_write", "wrong_type");
        }
        return allow;
    }
}
