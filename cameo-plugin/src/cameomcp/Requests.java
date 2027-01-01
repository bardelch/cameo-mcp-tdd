package cameomcp;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Pattern;

/** Request validation, in the order each clause gives. */
final class Requests {
    private Requests() {
    }

    /** {@code metaclasses} is empty for anything but a Stereotype, and always before api_version 3. */
    record Create(String projectId, String type, String name, String parentId, List<String> metaclasses) {
    }

    /** {@code previewToken} is null for a preview. */
    record Delete(String projectId, boolean allowWrite, String previewToken) {
    }

    record Query(String parentId, String type, String name, String stereotype, int limit, String cursor) {
    }

    /** What is null was not given. {@code partName} is null for anything but a Composition. */
    record Relate(String projectId, String type, String sourceId, String targetId, String partName, String endName,
                  String name, String guard, Joined joined) {
    }

    /** What a Connector or a flow needs besides its ends. What is null was not given; {@code conveyedIds} is never null. */
    record Joined(String contextId, String sourcePartId, String targetPartId, List<String> conveyedIds, String connectorId) {
    }

    record Related(String elementId, String direction, String type, int limit, String cursor) {
    }

    /** A new diagram. */
    record Draw(String projectId, String type, String name, String parentId) {
    }

    record Drawn(String type, int limit, String cursor) {
    }

    /** {@code width} and {@code height} are both null, or neither. {@code parentShapeId} is null for directly on the diagram. */
    record Shape(String projectId, String elementId, int x, int y, Integer width, Integer height, String parentShapeId) {
    }

    /** Which shape to join at an end is null when it was not given. */
    record Path(String projectId, String relationshipId, String sourceShapeId, String targetShapeId) {
    }

    private static final Pattern HTML = Pattern.compile("[ \\t\\r\\n]*<html", Pattern.CASE_INSENSITIVE);

    /** The body of a request that may change something: it must name its project, before anything else (G-023). */
    static Map<?, ?> changing(byte[] body, Set<String> fields) {
        Map<?, ?> map = object(body);
        required(map, "project_id");
        if (holdsHtml(map, 0)) {
            throw ApiError.invalid("html");
        }
        requireKnown(map, fields);
        return map;
    }

    /** The body of a reading request. */
    static Map<?, ?> reading(byte[] body, Set<String> fields) {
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
        requireKnown(map, fields, "");
    }

    /** {@code prefix} is where the map is in the body, as an error names it. */
    static void requireKnown(Map<?, ?> map, Set<String> fields, String prefix) {
        TreeSet<String> unknown = new TreeSet<>(Model::codePointOrder);
        for (Object key : map.keySet()) {
            if (!fields.contains((String) key)) {
                unknown.add((String) key);
            }
        }
        if (!unknown.isEmpty()) {
            throw ApiError.invalid(prefix + unknown.first(), "unknown");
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

    /**
     * G-031: Java draws a text that begins like this as a web page, and fetches the pictures it names. What an item expects to
     * be there is not stored, and may be such a text: {@code items[n].expected}, or a field of it.
     */
    private static boolean holdsHtml(Object value, int depth) {
        if (value instanceof Map<?, ?> map) {
            return map.entrySet().stream().anyMatch(e -> !(depth == 2 && e.getKey().equals("expected")) && holdsHtml(e.getValue(), depth + 1));
        }
        if (value instanceof List<?> list) {
            return list.stream().anyMatch(one -> holdsHtml(one, depth + 1));
        }
        return value instanceof String text && HTML.matcher(text).lookingAt();
    }

    static boolean isBlank(String text) {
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

    static String required(Map<?, ?> map, String field) {
        if (!map.containsKey(field)) {
            throw ApiError.invalid(field, "missing");
        }
        return text(map, field);
    }

    static String optional(Map<?, ?> map, String field) {
        return map.containsKey(field) ? text(map, field) : null;
    }

    /** Null is the same as leaving it out. */
    static String nullable(Map<?, ?> map, String field) {
        return map.get(field) == null ? null : text(map, field);
    }

    static Create create(byte[] body, int version) {
        Map<?, ?> map = changing(body, Set.of("project_id", "type", "name", "parent_id", "metaclasses"));
        String type = required(map, "type");
        String name = required(map, "name");
        String parentId = required(map, "parent_id");
        List<String> metaclasses = List.of();
        if (map.containsKey("metaclasses")) {
            if (!type.equals("Stereotype")) {
                throw ApiError.invalid("metaclasses", "not_allowed");
            }
            if (!(map.get("metaclasses") instanceof List<?> list)
                    || !list.stream().allMatch(item -> item instanceof String)) {
                throw ApiError.invalid("metaclasses", "wrong_type");
            }
            if (!list.isEmpty() && version < 3) {
                throw ApiError.invalid("metaclasses", "not_supported");
            }
            metaclasses = list.stream().map(item -> (String) item).toList();
        }
        return new Create((String) map.get("project_id"), type, name, parentId, metaclasses);
    }

    static Query query(byte[] body) {
        Map<?, ?> map = reading(body, Set.of("parent_id", "type", "name", "stereotype", "limit", "cursor"));
        String parentId = required(map, "parent_id");
        String type = optional(map, "type");
        String name = optional(map, "name");
        String stereotype = optional(map, "stereotype");
        return new Query(parentId, type, name, stereotype, limit(map), cursor(map));
    }

    static int limit(Map<?, ?> map) {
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

    static String cursor(Map<?, ?> map) {
        Object cursor = map.get("cursor");
        if (cursor != null && !(cursor instanceof String)) {
            throw ApiError.invalid("cursor", "wrong_type");
        }
        return (String) cursor;
    }

    static Relate relate(byte[] body, int version) {
        Set<String> fields = new TreeSet<>(Set.of("project_id", "type", "source_id", "target_id", "part_name"));
        if (version >= 6) {
            fields.addAll(Set.of("end_name", "name", "guard"));
        }
        if (version >= 7) {
            fields.addAll(Set.of("context_id", "source_part_id", "target_part_id", "conveyed_ids", "connector_id"));
        }
        Map<?, ?> map = changing(body, fields);
        String type = required(map, "type");
        String sourceId = required(map, "source_id");
        String targetId = required(map, "target_id");
        boolean composition = type.equals(Relations.COMPOSITION);
        if (!composition && map.containsKey("part_name")) {
            throw ApiError.invalid("part_name", "not_allowed");
        }
        String partName = composition ? required(map, "part_name") : null;
        String endName = allowed(map, "end_name", Relations.ASSOCIATIONS.contains(type));
        String name = allowed(map, "name", !type.equals(Relations.GENERALIZATION));
        String guard = allowed(map, "guard", Relations.FLOWS.contains(type));
        return new Relate((String) map.get("project_id"), type, sourceId, targetId, partName, endName, name, guard,
                joined(map, type));
    }

    /** CL-REL-008 B5 and CL-REL-009 B6. */
    private static Joined joined(Map<?, ?> map, String type) {
        boolean connector = type.equals(Relations.CONNECTOR);
        boolean flow = Relations.INFORMATION.contains(type);
        String contextId = connector ? required(map, "context_id") : allowed(map, "context_id", false);
        String sourcePartId = allowed(map, "source_part_id", connector);
        String targetPartId = allowed(map, "target_part_id", connector);
        List<String> conveyed = List.of();
        if (flow) {
            conveyed = conveyed(map);
        } else if (map.containsKey("conveyed_ids")) {
            throw ApiError.invalid("conveyed_ids", "not_allowed");
        }
        return new Joined(contextId, sourcePartId, targetPartId, conveyed, allowed(map, "connector_id", flow));
    }

    private static List<String> conveyed(Map<?, ?> map) {
        if (!map.containsKey("conveyed_ids")) {
            throw ApiError.invalid("conveyed_ids", "missing");
        }
        if (!(map.get("conveyed_ids") instanceof List<?> given)) {
            throw ApiError.invalid("conveyed_ids", "wrong_type");
        }
        if (given.isEmpty() || given.size() > 100) {
            throw ApiError.invalid("conveyed_ids", "out_of_range");
        }
        List<String> ids = new ArrayList<>();
        for (Object one : given) {
            String where = "conveyed_ids[" + ids.size() + "]";
            if (!(one instanceof String id)) {
                throw ApiError.invalid(where, "wrong_type");
            }
            if (isBlank(id)) {
                throw ApiError.invalid(where, "blank");
            }
            ids.add(id);
        }
        for (int i = 0; i < ids.size(); i++) {
            if (ids.indexOf(ids.get(i)) < i) {
                throw ApiError.invalid("conveyed_ids[" + i + "]", "duplicate");
            }
        }
        return ids;
    }

    private static String allowed(Map<?, ?> map, String field, boolean fits) {
        if (!fits && map.containsKey(field)) {
            throw ApiError.invalid(field, "not_allowed");
        }
        return optional(map, field);
    }

    /** False unless it is there. */
    static boolean flag(Map<?, ?> map, String field) {
        Object given = map.containsKey(field) ? map.get(field) : Boolean.FALSE;
        if (!(given instanceof Boolean on)) {
            throw ApiError.invalid(field, "wrong_type");
        }
        return on;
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

    static Draw draw(byte[] body) {
        Map<?, ?> map = changing(body, Set.of("project_id", "type", "name", "parent_id"));
        return new Draw((String) map.get("project_id"), required(map, "type"), required(map, "name"),
                required(map, "parent_id"));
    }

    static Drawn drawn(byte[] body) {
        Map<?, ?> map = reading(body, Set.of("type", "limit", "cursor"));
        return new Drawn(optional(map, "type"), limit(map), cursor(map));
    }

    static Shape shape(byte[] body, int version) {
        Map<?, ?> map = changing(body, version >= 7
                ? Set.of("project_id", "element_id", "x", "y", "width", "height", "parent_shape_id")
                : Set.of("project_id", "element_id", "x", "y", "width", "height"));
        String elementId = required(map, "element_id");
        int x = whole(map, "x", 0, 100_000);
        int y = whole(map, "y", 0, 100_000);
        boolean sized = map.containsKey("width") || map.containsKey("height");
        return new Shape((String) map.get("project_id"), elementId, x, y,
                sized ? (Integer) whole(map, "width", 1, 10_000) : null,
                sized ? (Integer) whole(map, "height", 1, 10_000) : null, nullable(map, "parent_shape_id"));
    }

    static Path path(byte[] body, int version) {
        Map<?, ?> map = changing(body, version >= 7
                ? Set.of("project_id", "relationship_id", "source_shape_id", "target_shape_id")
                : Set.of("project_id", "relationship_id"));
        return new Path((String) map.get("project_id"), required(map, "relationship_id"),
                nullable(map, "source_shape_id"), nullable(map, "target_shape_id"));
    }

    static int whole(Map<?, ?> map, String field, int least, int most) {
        return whole(map, "", field, least, most);
    }

    /** {@code prefix} is where the map is in the body, as an error names it. */
    static int whole(Map<?, ?> map, String prefix, String field, int least, int most) {
        String where = prefix + field;
        if (!map.containsKey(field)) {
            throw ApiError.invalid(where, "missing");
        }
        if (!(map.get(field) instanceof BigInteger number)) {
            throw ApiError.invalid(where, "wrong_type");
        }
        if (number.compareTo(BigInteger.valueOf(least)) < 0 || number.compareTo(BigInteger.valueOf(most)) > 0) {
            throw ApiError.invalid(where, "out_of_range");
        }
        return number.intValue();
    }

    /** Only a JSON true allows it (CL-ELM-003 B10). */
    static boolean allowWrite(Map<?, ?> map) {
        return flag(map, "allow_write");
    }

    static Delete delete(byte[] body) {
        Map<?, ?> map = changing(body, Set.of("project_id", "allow_write", "preview_token"));
        boolean allowWrite = allowWrite(map);
        if (!allowWrite && map.containsKey("preview_token")) {
            throw ApiError.invalid("preview_token", "not_allowed");
        }
        return new Delete((String) map.get("project_id"), allowWrite, allowWrite ? required(map, "preview_token") : null);
    }
}
