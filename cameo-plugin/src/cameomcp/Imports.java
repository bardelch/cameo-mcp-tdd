package cameomcp;

import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/** Release 0.6 (contract 5.12): importing requirements (CL-REQ-003). The server reads the table and makes the plan. */
final class Imports {
    /** In the order they are checked, each with its tag, which a name does not have. */
    private static final List<String> FIELDS = List.of("name", "text", "id");
    private static final Map<String, String> TAGS = Map.of("text", "Text", "id", "Id");
    private static final Set<String> PARENTS = Set.of("Model", "Package", "Profile");
    private static final String REQUIREMENT = "Requirement";

    private Imports() {
    }

    /**
     * One that exists has an {@code elementId}, and {@code expected} has null for no value. A new one has either a {@code parentId}
     * or a {@code parentItem}, and only the values it was given.
     */
    record Item(String elementId, Map<String, String> values, Map<String, String> expected, String parentId, Integer parentItem) {
        boolean isNew() {
            return elementId == null;
        }
    }

    record Request(String projectId, boolean allowWrite, List<Item> items) {
    }

    // Reading the request (B8).

    static Request request(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "items", "allow_write"));
        boolean allowWrite = Requests.allowWrite(map);
        List<Item> earlier = new ArrayList<>();
        List<Item> items = Tidy.items(map, "items", (value, where) -> {
            Item item = value instanceof Map<?, ?> one && one.containsKey("element_id")
                    ? existing(value, where) : added(value, where, earlier);
            earlier.add(item);
            return item;
        }, item -> item.isNew() ? new Object() : item.elementId(), ".element_id");
        return new Request((String) map.get("project_id"), allowWrite, items);
    }

    private static String stored(String field, String text) {
        return field.equals("name") ? Stored.name(text) : Stored.text(text);
    }

    private static Item existing(Object value, String where) {
        Map<?, ?> map = Tidy.object(value, where, Set.of("element_id", "values", "expected"));
        String elementId = Tidy.text(map.get("element_id"), where + ".element_id");
        Map<?, ?> given = Tidy.object(Repairs.need(map, "values", where), where + ".values", Set.copyOf(FIELDS));
        if (given.isEmpty()) {
            throw ApiError.invalid(where + ".values", "nothing_to_set");
        }
        Map<String, String> values = new LinkedHashMap<>();
        for (String field : FIELDS) {
            if (given.containsKey(field)) {
                values.put(field, stored(field, Tidy.text(given.get(field), where + ".values." + field)));
            }
        }
        String expectation = where + ".expected";
        if (!(Repairs.need(map, "expected", where) instanceof Map<?, ?> there)) {
            throw ApiError.invalid(expectation, "wrong_type");
        }
        there.keySet().stream().map(String.class::cast).filter(field -> !values.containsKey(field)).min(Model::codePointOrder)
                .ifPresent(field -> {
                    throw ApiError.invalid(expectation + "." + field, "not_allowed");
                });
        Map<String, String> expected = new LinkedHashMap<>();
        for (String field : values.keySet()) {
            Object one = Repairs.need(there, field, expectation);
            if (one != null && !(one instanceof String)) {
                throw ApiError.invalid(expectation + "." + field, "wrong_type");
            }
            expected.put(field, (String) one);
        }
        return new Item(elementId, values, expected, null, null);
    }

    private static Item added(Object value, String where, List<Item> earlier) {
        Map<?, ?> map = Tidy.object(value, where, Set.of("name", "text", "id", "parent_id", "parent_item"));
        Map<String, String> values = new LinkedHashMap<>();
        values.put("name", Stored.name(Tidy.text(Repairs.need(map, "name", where), where + ".name")));
        for (String field : List.of("text", "id")) {
            if (map.get(field) != null) {
                values.put(field, stored(field, Tidy.text(map.get(field), where + "." + field)));
            }
        }
        boolean inside = map.containsKey("parent_item");
        String parentId = inside && !map.containsKey("parent_id") ? null
                : Tidy.text(Repairs.need(map, "parent_id", where), where + ".parent_id");
        if (!inside) {
            return new Item(null, values, Map.of(), parentId, null);
        }
        String field = where + ".parent_item";
        if (parentId != null) {
            throw ApiError.invalid(field, "not_allowed");
        }
        if (!(map.get("parent_item") instanceof BigInteger index)) {
            throw ApiError.invalid(field, "wrong_type");
        }
        if (index.signum() < 0 || index.compareTo(BigInteger.valueOf(earlier.size())) >= 0) {
            throw ApiError.invalid(field, "out_of_range");
        }
        if (!earlier.get(index.intValue()).isNew()) {
            throw ApiError.invalid(field, "not_allowed");
        }
        return new Item(null, values, Map.of(), null, index.intValue());
    }

    // Checking (B7).

    /** What an item is about: the requirement with the stereotype that holds its tags, or the parent of a new one, if that exists yet. */
    private record Place(Element element, Stereotype stereotype) {
        String read(String field) {
            String value = field.equals("name") ? Model.name(element) : Tags.text(element, stereotype, TAGS.get(field));
            return value == null || value.isEmpty() ? null : value;
        }

        void write(Map<String, String> values) {
            values.forEach((field, value) -> {
                if (field.equals("name")) {
                    ((NamedElement) element).setName(value);
                } else {
                    StereotypesHelper.setStereotypePropertyValue(element, stereotype, TAGS.get(field), value);
                }
            });
        }
    }

    private static List<Place> places(Model model, Request request) {
        List<Element> elements = new ArrayList<>();
        for (Item item : request.items()) {
            Element element = item.isNew() ? item.parentId() == null ? null : model.find(item.parentId())
                    : Writes.found(model, item.elementId());
            if (element == null && item.parentId() != null) {
                throw ApiError.parentNotFound(item.parentId());
            }
            elements.add(element);
        }
        if (request.items().stream().anyMatch(Item::isNew) && model.sysmlStereotype(REQUIREMENT) == null) {
            throw ApiError.profileMissing(REQUIREMENT);
        }
        List<Place> places = new ArrayList<>();
        for (Item item : request.items()) {
            Element element = elements.get(places.size());
            places.add(element == null ? null : place(model, item, element));
        }
        for (int i = 0; i < places.size(); i++) {
            for (Map.Entry<String, String> one : request.items().get(i).expected().entrySet()) {
                if (!Objects.equals(one.getValue(), places.get(i).read(one.getKey()))) {
                    throw ApiError.valueChanged(i, one.getKey());
                }
            }
        }
        return places;
    }

    private static Place place(Model model, Item item, Element element) {
        model.requireUnprotected(element);
        Specifications.requireEditable(model, element);
        Stereotype requirement = Tags.requirement(element);
        String type = model.type(element);
        if (requirement == null && !item.isNew()) {
            throw ApiError.notApplicable(type, REQUIREMENT);
        }
        if (requirement == null && !PARENTS.contains(type)) {
            throw ApiError.invalidParent(REQUIREMENT, type);
        }
        return new Place(element, requirement);
    }

    static Map<String, Object> preview(Request request) {
        places(Model.open(request.projectId()), request);
        return reply(request, List.of(), 0);
    }

    // Writing (B4).

    static Map<String, Object> run(Request request) {
        Model model = Model.open(request.projectId());
        List<Place> places = places(model, request);
        List<Item> items = request.items();
        if (items.stream().allMatch(item -> !item.isNew() && item.values().equals(item.expected()))) {
            return reply(request, List.of(), 0);
        }
        String about = places.get(0).element().getID();                        // the first item has no parent_item
        List<Place> made = new ArrayList<>();                                  // null for an item that is not new
        Writes.change(model, "MCP import requirements", about, () -> trace(places, items), () -> {
            for (int i = 0; i < items.size(); i++) {
                made.add(items.get(i).isNew() ? create(model, items.get(i), places.get(i), made) : null);
                if (!items.get(i).isNew()) {
                    places.get(i).write(items.get(i).values());
                }
            }
        });
        List<String> ids = made.stream().filter(Objects::nonNull).map(one -> one.element().getID()).toList();
        List<Integer> numbered = new ArrayList<>();
        for (int i = 0; i < items.size(); i++) {
            String wanted = items.get(i).values().get("id");
            if (items.get(i).isNew() && wanted != null && !wanted.equals(made.get(i).read("id"))) {
                numbered.add(i);
            }
        }
        if (numbered.isEmpty()) {
            return reply(request, ids, 1);
        }
        boolean done = false;
        try {                                                                  // Cameo overwrote them when the first session closed (P-STR-003)
            Writes.change(model, "MCP set requirement Ids", ids.get(0),
                    () -> Json.write(numbered.stream().map(i -> made.get(i).read("id")).toList()),
                    () -> numbered.forEach(i -> made.get(i).write(Map.of("id", items.get(i).values().get("id")))));
            done = true;
        } finally {
            if (!done) {
                model.project.getCommandHistory().undo();                      // the session that made them
            }
        }
        return reply(request, ids, 2);
    }

    private static Place create(Model model, Item item, Place parent, List<Place> made) throws ReadOnlyElementException {
        Element owner = parent != null ? parent.element() : made.get(item.parentItem()).element();
        var requirement = model.project.getElementsFactory().createClassInstance();
        requirement.setName(item.values().get("name"));
        ModelElementsManager.getInstance().addElement(requirement, owner);
        Place place = new Place(requirement, model.sysmlStereotype(REQUIREMENT));
        StereotypesHelper.addStereotype(requirement, place.stereotype());
        if (item.values().containsKey("text")) {
            place.write(Map.of("text", item.values().get("text")));
        }
        return place;
    }

    /** Differs after any part of the first session: the values that change, and what lies in each parent. */
    private static String trace(List<Place> places, List<Item> items) {
        List<Object> trace = new ArrayList<>();
        for (int i = 0; i < places.size(); i++) {
            Place place = places.get(i);
            if (place != null && items.get(i).isNew()) {
                trace.add(place.element().getOwnedElement().stream().map(Element::getID).toList());
            } else if (place != null) {
                items.get(i).values().keySet().forEach(field -> trace.add(place.read(field)));
            }
        }
        return Json.write(trace);
    }

    private static Map<String, Object> reply(Request request, List<String> ids, int undoSteps) {
        int added = (int) request.items().stream().filter(Item::isNew).count();
        return Json.object("preview", !request.allowWrite(), "created_count", added, "changed_count", request.items().size() - added,
                "created_ids", ids, "undo_steps", undoSteps);
    }
}
