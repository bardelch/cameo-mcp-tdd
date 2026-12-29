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

    /** {@code metaclasses} is always absent or empty before api_version 3. */
    record Create(String projectId, String type, String name, String parentId) {
    }

    /** {@code previewToken} is null for a preview. */
    record Delete(String projectId, boolean allowWrite, String previewToken) {
    }

    record Query(String parentId, String type, String name, String stereotype, int limit, String cursor) {
    }

    /** {@code partName} is null for a Generalization. */
    record Relate(String projectId, String type, String sourceId, String targetId, String partName) {
    }

    record Related(String elementId, String direction, String type, int limit, String cursor) {
    }

    /** The body of a request that may change something: it must name its project, before anything else (G-023). */
    private static Map<?, ?> changing(byte[] body, Set<String> fields) {
        Map<?, ?> map = object(body);
        required(map, "project_id");
        requireKnown(map, fields);
        return map;
    }

    /** The body of a reading request. */
    private static Map<?, ?> reading(byte[] body, Set<String> fields) {
        Map<?, ?> map = object(body);
        requireKnown(map, fields);
        return map;
    }

    private static Map<?, ?> object(byte[] body) {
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
        return map;
    }

    private static void requireKnown(Map<?, ?> map, Set<String> fields) {
        TreeSet<String> unknown = new TreeSet<>(Model::codePointOrder);
        for (Object key : map.keySet()) {
            if (!fields.contains((String) key)) {
                unknown.add((String) key);
            }
        }
        if (!unknown.isEmpty()) {
            throw ApiError.invalid(unknown.first(), "unknown");
        }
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
        Map<?, ?> map = changing(body, Set.of("project_id", "type", "name", "parent_id", "metaclasses"));
        Create create = new Create((String) map.get("project_id"), required(map, "type"), required(map, "name"), required(map, "parent_id"));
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
        Map<?, ?> map = reading(body, Set.of("parent_id", "type", "name", "stereotype", "limit", "cursor"));
        String parentId = required(map, "parent_id");
        String type = optional(map, "type");
        String name = optional(map, "name");
        String stereotype = optional(map, "stereotype");
        return new Query(parentId, type, name, stereotype, limit(map), cursor(map));
    }

    private static int limit(Map<?, ?> map) {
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
        return limit;
    }

    private static String cursor(Map<?, ?> map) {
        Object cursor = map.get("cursor");
        if (cursor != null && !(cursor instanceof String)) {
            throw ApiError.invalid("cursor", "wrong_type");
        }
        return (String) cursor;
    }

    static Relate relate(byte[] body) {
        Map<?, ?> map = changing(body, Set.of("project_id", "type", "source_id", "target_id", "part_name"));
        String type = required(map, "type");
        String sourceId = required(map, "source_id");
        String targetId = required(map, "target_id");
        boolean composition = type.equals(Relations.COMPOSITION);
        if (!composition && map.containsKey("part_name")) {
            throw ApiError.invalid("part_name", "not_allowed");
        }
        return new Relate((String) map.get("project_id"), type, sourceId, targetId,
                composition ? required(map, "part_name") : null);
    }

    static Related related(byte[] body) {
        Map<?, ?> map = reading(body, Set.of("element_id", "direction", "type", "limit", "cursor"));
        String elementId = required(map, "element_id");
        Object direction = map.containsKey("direction") ? map.get("direction") : "both";
        if (!(direction instanceof String way)) {
            throw ApiError.invalid("direction", "wrong_type");
        }
        if (!Set.of("in", "out", "both").contains(way)) {
            throw ApiError.invalid("direction", "not_allowed");
        }
        return new Related(elementId, way, optional(map, "type"), limit(map), cursor(map));
    }

    /** Commits only with a JSON true (CL-ELM-003 B10). */
    static Delete delete(byte[] body) {
        Map<?, ?> map = changing(body, Set.of("project_id", "allow_write", "preview_token"));
        Object allow = map.containsKey("allow_write") ? map.get("allow_write") : Boolean.FALSE;
        if (!(allow instanceof Boolean allowWrite)) {
            throw ApiError.invalid("allow_write", "wrong_type");
        }
        if (!allowWrite && map.containsKey("preview_token")) {
            throw ApiError.invalid("preview_token", "not_allowed");
        }
        return new Delete((String) map.get("project_id"), allowWrite, allowWrite ? required(map, "preview_token") : null);
    }
}
