package cameomcp;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedMap;
import java.util.TreeMap;
import java.util.regex.Pattern;

/** The requests of api_version 3, checked in the order each clause gives (contract 5.5). None of it needs a model. */
final class Edits {
    private static final Pattern PLAIN_TIME =
            Pattern.compile("(?:(?:after|at) +)?[0-9][0-9.:-]*(?: *[A-Za-z]{1,12})?");

    private Edits() {
    }

    /** {@code name} is null when it stays. {@code documentation} counts only when {@code documented}. */
    record Specification(String projectId, String name, boolean documented, String documentation,
                         SortedMap<String, Object> properties) {
        boolean isRunnable() {
            return Specifications.RUNNABLE.stream().anyMatch(name -> properties.get(name) != null);
        }
    }

    record Stereotype(String projectId, String stereotype, String profile, SortedMap<String, Object> values,
                      boolean checkOnly) {
    }

    record Profile(String projectId, String profileId, boolean checkOnly) {
    }

    record Code(String language, String body) {
    }

    /** {@code signalId} for a signal, {@code expression} for the other kinds. {@code name} is null for the default. */
    record Trigger(String kind, String name, String signalId, String expression) {
        boolean isRunnable() {
            return kind.equals("change") || kind.equals("time") && !PLAIN_TIME.matcher(expression).matches();
        }
    }

    /** {@code triggers} is null when they stay; {@code guard} and {@code effect} count only when {@code sets} names them. */
    record Transition(String projectId, Set<String> sets, List<Trigger> triggers, String guard, Code effect) {
        boolean isRunnable() {
            return guard != null || effect != null || triggers != null && triggers.stream().anyMatch(Trigger::isRunnable);
        }
    }

    /** Only the behaviors the request names; null removes one. */
    record Behaviors(String projectId, Map<String, Code> codes) {
        boolean isRunnable() {
            return codes.values().stream().anyMatch(code -> code != null);
        }
    }

    record Tree(String rootId, int depth, int limit) {
    }

    record Save(String projectId, boolean allowWrite) {
    }

    private static String projectId(Map<?, ?> map) {
        return (String) map.get("project_id");
    }

    private static void requireSomething(boolean something) {
        if (!something) {
            throw ApiError.invalid("nothing_to_set");
        }
    }

    /** A text that may be null; {@code where} is its full name in an error. */
    private static String nullableText(Object value, String where) {
        if (value == null) {
            return null;
        }
        if (!(value instanceof String text)) {
            throw ApiError.invalid(where, "wrong_type");
        }
        if (Requests.isBlank(text)) {
            throw ApiError.invalid(where, "blank");
        }
        return text;
    }

    private static String nestedText(Map<?, ?> map, String prefix, String field) {
        String where = prefix + "." + field;
        if (!map.containsKey(field)) {
            throw ApiError.invalid(where, "missing");
        }
        String text = nullableText(map.get(field), where);
        if (text == null) {
            throw ApiError.invalid(where, "wrong_type");
        }
        return text;
    }

    private static Map<?, ?> nestedObject(Object value, String where, Set<String> fields) {
        if (!(value instanceof Map<?, ?> map)) {
            throw ApiError.invalid(where, "wrong_type");
        }
        Requests.requireKnown(map, fields, where + ".");
        return map;
    }

    static Specification specification(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "name", "documentation", "properties"));
        String name = Stored.plain(Requests.optional(map, "name"), "name");
        String documentation = Stored.formatted(nullableText(map.get("documentation"), "documentation"), "documentation");
        SortedMap<String, Object> properties = new TreeMap<>(Model::codePointOrder);
        if (map.containsKey("properties")) {
            nestedObject(map.get("properties"), "properties", Specifications.PROPERTIES.keySet())
                    .forEach((key, value) -> properties.put((String) key, value));
            properties.replaceAll(Edits::property);
        }
        boolean documented = map.containsKey("documentation");
        requireSomething(name != null || documented || !properties.isEmpty());
        return new Specification(projectId(map), name, documented, documentation, properties);
    }

    /** One property value, in the form the rest of the plugin uses: numbers as Integer, "*" as {@link Specifications#MANY}. */
    private static Object property(String name, Object value) {
        String where = "properties." + name;
        switch (name) {
            case "body":
                return Stored.formatted(nullableText(value, where), where);
            case "expression", "guard", "pre_condition", "post_condition", "goal", "assumption":
                return Stored.plain(nullableText(value, where), where);
            case "type_id", "behavior_id", "represents_id":
                return require(value == null || value instanceof String, value, where);
            case "partition_ids", "subject_ids", "metaclasses":
                return require(value instanceof List<?> list && list.stream().allMatch(one -> one instanceof String),
                        value, where);
            case "aggregation":
                require(value instanceof String, value, where);
                if (!Set.of("none", "shared", "composite").contains(value)) {
                    throw ApiError.invalid(where, "not_allowed");
                }
                return value;
            case "visibility":
                require(value instanceof String, value, where);
                if (!Specifications.VISIBILITIES.containsKey(value)) {
                    throw ApiError.invalid(where, "not_allowed");
                }
                return value;
            case "lower", "upper":
                boolean upper = name.equals("upper");
                require(value instanceof BigInteger || upper && value instanceof String, value, where);
                if (upper && value.equals("*")) {
                    return Specifications.MANY;
                }
                if (!(value instanceof BigInteger number) || number.bitLength() > 31
                        || number.intValue() < (upper ? 1 : 0)) {
                    throw ApiError.invalid(where, "out_of_range");
                }
                return number.intValue();
            default:
                return require(value instanceof Boolean, value, where);
        }
    }

    private static Object require(boolean fits, Object value, String where) {
        if (!fits) {
            throw ApiError.invalid(where, "wrong_type");
        }
        return value;
    }

    static Stereotype stereotype(byte[] body, int version) {
        Map<?, ?> map = Requests.changing(body, checkable(version, "project_id", "stereotype", "profile", "values"));
        String stereotype = Requests.required(map, "stereotype");
        String profile = Requests.optional(map, "profile");
        SortedMap<String, Object> values = new TreeMap<>(Model::codePointOrder);
        if (map.containsKey("values")) {
            if (!(map.get("values") instanceof Map<?, ?> given)) {
                throw ApiError.invalid("values", "wrong_type");
            }
            given.forEach((key, value) -> values.put((String) key, value));
            values.forEach((tag, value) -> (value instanceof List<?> several ? several : Collections.singletonList(value)).forEach(one -> {
                if (one instanceof String text) {
                    Stored.formatted(text, "values." + tag);
                }
            }));
        }
        return new Stereotype(projectId(map), stereotype, profile, values, Requests.flag(map, "check_only"));
    }

    static Profile profile(byte[] body, int version) {
        Map<?, ?> map = Requests.changing(body, checkable(version, "project_id", "profile_id"));
        return new Profile(projectId(map), Requests.required(map, "profile_id"), Requests.flag(map, "check_only"));
    }

    /** CL-STR-004: an older plugin does not know {@code check_only}, and so refuses it. */
    private static Set<String> checkable(int version, String... fields) {
        Set<String> all = new java.util.HashSet<>(List.of(fields));
        if (version >= 6) {
            all.add("check_only");
        }
        return all;
    }

    private static Code code(Object value, String where) {
        if (value == null) {
            return null;
        }
        Map<?, ?> map = nestedObject(value, where, Set.of("language", "body"));
        return new Code(Stored.plain(nestedText(map, where, "language"), where + ".language"),
                Stored.plain(nestedText(map, where, "body"), where + ".body"));
    }

    static Transition transition(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "triggers", "guard", "effect"));
        List<Trigger> triggers = null;
        if (map.containsKey("triggers")) {
            if (!(map.get("triggers") instanceof List<?> list)) {
                throw ApiError.invalid("triggers", "wrong_type");
            }
            triggers = new ArrayList<>();
            for (Object one : list) {
                triggers.add(trigger(one, "triggers[" + triggers.size() + "]"));
            }
        }
        String guard = Stored.plain(nullableText(map.get("guard"), "guard"), "guard");
        Code effect = code(map.get("effect"), "effect");
        Set<String> sets = new java.util.HashSet<>();
        for (String field : List.of("triggers", "guard", "effect")) {
            if (map.containsKey(field)) {
                sets.add(field);
            }
        }
        requireSomething(!sets.isEmpty());
        return new Transition(projectId(map), sets, triggers, guard, effect);
    }

    private static Trigger trigger(Object value, String where) {
        Map<?, ?> map = nestedObject(value, where, Set.of("kind", "name", "signal_id", "expression"));
        String kind = nestedText(map, where, "kind");
        if (!Set.of("signal", "change", "time").contains(kind)) {
            throw ApiError.invalid(where + ".kind", "not_allowed");
        }
        boolean signal = kind.equals("signal");
        String wanted = nestedText(map, where, signal ? "signal_id" : "expression");
        if (!signal) {
            Stored.plain(wanted, where + ".expression");
        }
        String name = map.containsKey("name") ? Stored.plain(nestedText(map, where, "name"), where + ".name") : null;
        String other = signal ? "expression" : "signal_id";
        if (map.containsKey(other)) {
            throw ApiError.invalid(where + "." + other, "not_allowed");
        }
        return new Trigger(kind, name, signal ? wanted : null, signal ? null : wanted);
    }

    static Behaviors behaviors(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "entry", "do", "exit"));
        Map<String, Code> codes = new java.util.LinkedHashMap<>();
        for (String slot : Machines.SLOTS) {
            if (map.containsKey(slot)) {
                codes.put(slot, code(map.get(slot), slot));
            }
        }
        requireSomething(!codes.isEmpty());
        return new Behaviors(projectId(map), codes);
    }

    static Tree tree(byte[] body) {
        Map<?, ?> map = Requests.reading(body, Set.of("root_id", "depth", "limit"));
        String rootId = Requests.required(map, "root_id");
        int depth = map.containsKey("depth") ? Requests.whole(map, "depth", 1, 20) : 2;
        return new Tree(rootId, depth, Requests.limit(map));
    }

    static Save save(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "allow_write"));
        return new Save(projectId(map), Requests.allowWrite(map));
    }
}
