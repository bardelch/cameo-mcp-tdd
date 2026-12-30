package cameomcp;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Finding elements anywhere in the model (CL-ELM-004). */
final class Search {
    /** How many elements one request looks at (B5). */
    private static final int MOST = 20_000;

    /** Every filter is null when it is not given, and {@code rootId} for the root model. */
    record Query(String rootId, String nameContains, String type, String stereotype, boolean includeUsed, int limit,
                 String cursor) {
    }

    private final Model model;
    private final Element root;
    private final boolean withUsed;
    /** What is still to come at each level, the deepest first. */
    private final Deque<Iterator<Element>> levels = new ArrayDeque<>();

    private Search(Model model, Query asked) {
        this.model = model;
        this.root = asked.rootId() == null ? model.root : Writes.found(model, asked.rootId());
        this.withUsed = asked.includeUsed() || Model.isUsed(root);
    }

    static Query query(byte[] body) {
        Map<?, ?> map = Requests.reading(body, Set.of("root_id", "name_contains", "type", "stereotype", "include_used",
                "limit", "cursor"));
        Query query = new Query(Requests.optional(map, "root_id"), Requests.optional(map, "name_contains"),
                Requests.optional(map, "type"), Requests.optional(map, "stereotype"), Requests.flag(map, "include_used"),
                Requests.limit(map), Requests.cursor(map));
        if (query.nameContains() == null && query.type() == null && query.stereotype() == null) {
            throw ApiError.invalid("nothing_to_search");
        }
        return query;
    }

    static Map<String, Object> run(Model model, Query asked, Cursors cursors) {
        Search search = new Search(model, asked);
        List<String> bound = Arrays.asList("search", search.root.getID(), asked.nameContains(), asked.type(),
                asked.stereotype(), String.valueOf(asked.includeUsed()));
        String after = cursors.after(bound, asked.cursor());
        if (after == null) {
            search.levels.push(List.of(search.root).iterator());
        } else {
            search.goOnAfter(after);
        }
        String part = asked.nameContains() == null ? null : folded(asked.nameContains());
        List<Object> items = new ArrayList<>();
        int seen = 0;
        String last = null;
        for (Element element = search.next(); element != null; element = search.next()) {
            if (items.size() == asked.limit() || seen == MOST) {
                return Json.object("items", items, "next_cursor", cursors.issueAfter(bound, last));
            }
            seen++;
            last = element.getID();
            List<Element> children = search.children(element);
            search.levels.push(children.iterator());
            if (matches(model, element, asked, part)) {
                Map<String, Object> item = model.describe(element);
                item.put("child_count", search.withUsed ? children.size() : model.children(element).size());
                items.add(item);
            }
        }
        return Json.object("items", items, "next_cursor", null);
    }

    private Element next() {
        while (!levels.isEmpty() && !levels.peek().hasNext()) {
            levels.pop();
        }
        return levels.isEmpty() ? null : levels.peek().next();
    }

    private List<Element> children(Element element) {
        List<Element> children = model.children(element);
        if (!withUsed) {
            children.removeIf(Model::isUsed);
        }
        return children;
    }

    /** As if this element had just been looked at, wherever it is by now (B4). */
    private void goOnAfter(String id) {
        Element last = model.find(id);
        List<Element> path = new ArrayList<>();
        for (Element e = last; e != null && !e.equals(root); e = e.getOwner()) {
            path.add(0, e);
        }
        if (last == null || !last.equals(root) && !root.equals(path.get(0).getOwner())) {
            throw ApiError.invalid("cursor", "invalid");
        }
        for (Element step : path) {
            List<Element> siblings = children(step.getOwner());
            int at = siblings.indexOf(step);
            if (at < 0) {                                          // it belongs to a used project
                throw ApiError.invalid("cursor", "invalid");
            }
            levels.push(siblings.listIterator(at + 1));
        }
        levels.push(children(last).iterator());
    }

    private static boolean matches(Model model, Element element, Query asked, String part) {
        String name = Model.name(element);
        return (part == null || name != null && folded(name).contains(part))
                && (asked.type() == null || asked.type().equals(model.type(element)))
                && (asked.stereotype() == null || Model.stereotypeNames(element).contains(asked.stereotype()));
    }

    /** Character by character: String.toLowerCase looks at what is around a letter (B1). */
    static String folded(String text) {
        return text.codePoints().map(Character::toLowerCase)
                .collect(StringBuilder::new, StringBuilder::appendCodePoint, StringBuilder::append).toString();
    }
}
