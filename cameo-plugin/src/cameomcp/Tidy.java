package cameomcp;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedMap;
import java.util.TreeMap;
import java.util.function.BiFunction;
import java.util.function.Function;

/** The requests of api_version 4, checked in the order of contract 5.6. None of it needs a model. */
final class Tidy {
    private static final int ITEMS_MAX = 500;
    private static final int POINTS_MAX = 100;
    private static final int LANES_MAX = 20;

    private Tidy() {
    }

    /** {@code width} and {@code height} are both null, or neither. */
    record Move(String id, int x, int y, Integer width, Integer height) {
    }

    /** {@code parentShapeId} is null for directly on the diagram. */
    record Reparent(String projectId, String shapeId, String parentShapeId, int x, int y) {
    }

    record At(int x, int y) {
    }

    record Route(String id, List<At> points) {
    }

    /** What a request wants done with several things on one diagram. */
    record Items<T>(String projectId, List<T> items) {
    }

    record Layout(String projectId, boolean allowWrite) {
    }

    record Image(String projectId, int scale) {
    }

    /** {@code presentationId} is null for the diagram itself. */
    record Display(String projectId, String presentationId, SortedMap<String, Object> values) {
    }

    private static List<?> list(Map<?, ?> map, String field, String where, int most) {
        if (!map.containsKey(field)) {
            throw ApiError.invalid(where, "missing");
        }
        if (!(map.get(field) instanceof List<?> list)) {
            throw ApiError.invalid(where, "wrong_type");
        }
        if (list.size() > most) {
            throw ApiError.invalid(where, "out_of_range");
        }
        return list;
    }

    static Map<?, ?> object(Object value, String where, Set<String> fields) {
        if (!(value instanceof Map<?, ?> map)) {
            throw ApiError.invalid(where, "wrong_type");
        }
        Requests.requireKnown(map, fields, where + ".");
        return map;
    }

    static String text(Object value, String where) {
        if (!(value instanceof String text)) {
            throw ApiError.invalid(where, "wrong_type");
        }
        if (Requests.isBlank(text)) {
            throw ApiError.invalid(where, "blank");
        }
        return text;
    }

    private static String id(Map<?, ?> map, String where) {
        if (!map.containsKey("id")) {
            throw ApiError.invalid(where + ".id", "missing");
        }
        return text(map.get("id"), where + ".id");
    }

    /** One list of 1 to 500 items: each in turn, and then the first ID that repeats an earlier one. */
    private static <T> Items<T> items(byte[] body, String field, BiFunction<Object, String, T> read,
            Function<T, String> id, String idField) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", field));
        return new Items<>((String) map.get("project_id"), items(map, field, read, id, idField));
    }

    /** {@code id} is what may not repeat; it can be null. */
    static <T> List<T> items(Map<?, ?> map, String field, BiFunction<Object, String, T> read, Function<T, ?> id,
            String idField) {
        List<?> given = list(map, field, field, ITEMS_MAX);
        if (given.isEmpty()) {
            throw ApiError.invalid("nothing_to_set");
        }
        List<T> items = new ArrayList<>();
        for (Object one : given) {
            items.add(read.apply(one, field + "[" + items.size() + "]"));
        }
        Set<Object> seen = new HashSet<>();
        for (int i = 0; i < items.size(); i++) {
            if (!seen.add(id.apply(items.get(i)))) {
                throw ApiError.invalid(field + "[" + i + "]" + idField, "duplicate");
            }
        }
        return items;
    }

    static Items<Move> moves(byte[] body) {
        return items(body, "shapes", (value, where) -> {
            Map<?, ?> map = object(value, where, Set.of("id", "x", "y", "width", "height"));
            String id = id(map, where);
            int x = Requests.whole(map, where + ".", "x", 0, 100_000);
            int y = Requests.whole(map, where + ".", "y", 0, 100_000);
            boolean sized = map.containsKey("width") || map.containsKey("height");
            return new Move(id, x, y, sized ? (Integer) Requests.whole(map, where + ".", "width", 1, 10_000) : null,
                    sized ? (Integer) Requests.whole(map, where + ".", "height", 1, 10_000) : null);
        }, Move::id, ".id");
    }

    static Reparent reparent(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "shape_id", "parent_shape_id", "x", "y"));
        String shapeId = Requests.required(map, "shape_id");
        if (!map.containsKey("parent_shape_id")) {
            throw ApiError.invalid("parent_shape_id", "missing");
        }
        return new Reparent((String) map.get("project_id"), shapeId, Requests.nullable(map, "parent_shape_id"),
                Requests.whole(map, "x", 0, 100_000), Requests.whole(map, "y", 0, 100_000));
    }

    /** CL-DGM-015 B5: what is wrong with one ID comes before an ID that repeats another. */
    static Behaviors.Request swimlanes(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "partition_ids", "orientation"));
        List<?> given = list(map, "partition_ids", "partition_ids", LANES_MAX);
        if (given.isEmpty()) {
            throw ApiError.invalid("partition_ids", "out_of_range");
        }
        List<String> ids = new ArrayList<>();
        for (Object one : given) {
            ids.add(text(one, "partition_ids[" + ids.size() + "]"));
        }
        for (int i = 0; i < ids.size(); i++) {
            if (ids.indexOf(ids.get(i)) < i) {
                throw ApiError.invalid("partition_ids[" + i + "]", "duplicate");
            }
        }
        String orientation = map.containsKey("orientation") ? text(map.get("orientation"), "orientation") : "vertical";
        if (!Set.of("vertical", "horizontal").contains(orientation)) {
            throw ApiError.invalid("orientation", "not_allowed");
        }
        return new Behaviors.Request((String) map.get("project_id"), ids, orientation.equals("vertical"));
    }

    static Items<Route> routes(byte[] body) {
        return items(body, "paths", (value, where) -> {
            Map<?, ?> map = object(value, where, Set.of("id", "points"));
            String id = id(map, where);
            List<At> points = new ArrayList<>();
            for (Object one : list(map, "points", where + ".points", POINTS_MAX)) {
                String at = where + ".points[" + points.size() + "]";
                Map<?, ?> point = object(one, at, Set.of("x", "y"));
                points.add(new At(Requests.whole(point, at + ".", "x", 0, 100_000),
                        Requests.whole(point, at + ".", "y", 0, 100_000)));
            }
            return new Route(id, points);
        }, Route::id, ".id");
    }

    static Items<String> removals(byte[] body) {
        return items(body, "ids", Tidy::text, id -> id, "");
    }

    /** The IDs of lines (CL-LBL-001 B4). The items are null for every line, which only a read may ask for. */
    static Items<String> labels(byte[] body, boolean changes) {
        Map<?, ?> map = changes ? Requests.changing(body, Set.of("project_id", "path_ids"))
                : Requests.reading(body, Set.of("path_ids"));
        return new Items<>((String) map.get("project_id"), changes || map.containsKey("path_ids")
                ? items(map, "path_ids", Tidy::text, id -> id, "") : null);
    }

    /** What to set on one thing, and what must be there now for some of it. {@code id} is null for the diagram itself. */
    record Setting(String id, SortedMap<String, Object> values, SortedMap<String, Object> expected) {
    }

    /** CL-DSP-003 B4. */
    static Items<Setting> batch(byte[] body) {
        return items(body, "items", (value, where) -> {
            Map<?, ?> map = object(value, where, Set.of("presentation_id", "values", "expected"));
            Object id = Repairs.need(map, "presentation_id", where);
            String presentationId = id == null ? null : text(id, where + ".presentation_id");
            SortedMap<String, Object> values = sorted(Repairs.need(map, "values", where), where + ".values");
            if (values.isEmpty()) {
                throw ApiError.invalid(where + ".values", "nothing_to_set");
            }
            SortedMap<String, Object> expected =
                    sorted(map.containsKey("expected") ? map.get("expected") : Map.of(), where + ".expected");
            for (String name : expected.keySet()) {
                if (!values.containsKey(name)) {
                    throw ApiError.invalid(where + ".expected." + name, "not_allowed");
                }
            }
            return new Setting(presentationId, values, expected);
        }, Setting::id, ".presentation_id");
    }

    private static SortedMap<String, Object> sorted(Object given, String where) {
        if (!(given instanceof Map<?, ?> map)) {
            throw ApiError.invalid(where, "wrong_type");
        }
        SortedMap<String, Object> sorted = new TreeMap<>(Model::codePointOrder);
        map.forEach((key, value) -> sorted.put((String) key, value));
        return sorted;
    }

    static Layout layout(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "allow_write"));
        return new Layout((String) map.get("project_id"), Requests.allowWrite(map));
    }

    static Image image(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "scale"));
        return new Image((String) map.get("project_id"),
                map.containsKey("scale") ? Requests.whole(map, "scale", 25, 400) : 100);
    }

    /** The presentation ID, or null. */
    static String displayQuery(byte[] body) {
        return Requests.optional(Requests.reading(body, Set.of("presentation_id")), "presentation_id");
    }

    /** The values stay as JSON gave them: what fits is known only when the setting is. */
    static Display display(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "presentation_id", "values"));
        String presentationId = Requests.optional(map, "presentation_id");
        if (!map.containsKey("values")) {
            throw ApiError.invalid("values", "missing");
        }
        if (!(map.get("values") instanceof Map<?, ?> given)) {
            throw ApiError.invalid("values", "wrong_type");
        }
        if (given.isEmpty()) {
            throw ApiError.invalid("nothing_to_set");
        }
        SortedMap<String, Object> values = new TreeMap<>(Model::codePointOrder);
        given.forEach((key, value) -> values.put((String) key, value));
        return new Display((String) map.get("project_id"), presentationId, values);
    }

    /** A whole number that Cameo can store, or null. */
    static Integer small(BigInteger number) {
        return number.signum() < 0 || number.bitLength() > 31 ? null : number.intValue();
    }
}
