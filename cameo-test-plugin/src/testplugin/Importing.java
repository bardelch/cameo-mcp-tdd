package testplugin;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

/** Release 0.6: CL-REQ-003. */
final class Importing {
    static final String[][] ROUTES = {{"POST", "/api/v1/requirements/import"}};
    private static final List<String> FIELDS = List.of("name", "text", "id");

    private Importing() {
    }

    // ---- the request (B8)

    @SuppressWarnings("unchecked")
    private static Map<String, Object> existing(Object given, String where) {
        Map<String, Object> item = Tidying.object(given, where, "element_id", "values", "expected");
        Tidying.text(item.get("element_id"), where + ".element_id");
        Map<String, Object> values = Tidying.object(Tidying.need(item, "values", where + "."), where + ".values", "name", "text", "id");
        if (values.isEmpty()) {
            throw ApiError.invalid("nothing_to_set", where + ".values");
        }
        List<String> fields = FIELDS.stream().filter(values::containsKey).toList();
        fields.forEach(field -> Stored.of(Tidying.text(values.get(field), where + ".values." + field), !field.equals("name"), where + ".values." + field));
        if (!(Tidying.need(item, "expected", where + ".") instanceof Map)) {
            throw ApiError.invalid("wrong_type", where + ".expected");
        }
        Map<String, Object> expected = new TreeMap<>((Map<String, Object>) item.get("expected"));
        for (String field : expected.keySet()) {
            if (!fields.contains(field)) {
                throw ApiError.invalid("not_allowed", where + ".expected." + field);
            }
        }
        for (String field : fields) {
            Object there = Tidying.need(expected, field, where + ".expected.");
            if (there != null && !(there instanceof String)) {
                throw ApiError.invalid("wrong_type", where + ".expected." + field);
            }
        }
        item.put("expected", expected);
        item.put("values", values);
        return item;
    }

    private static Map<String, Object> added(Object given, String where, List<Map<String, Object>> earlier) {
        Map<String, Object> item = Tidying.object(given, where, "name", "text", "id", "parent_id", "parent_item");
        Stored.of(Tidying.text(Tidying.need(item, "name", where + "."), where + ".name"), false, where + ".name");
        for (String field : List.of("text", "id")) {
            if (item.get(field) != null) {
                Stored.of(Tidying.text(item.get(field), where + "." + field), true, where + "." + field);
            }
        }
        if (item.containsKey("parent_id") || !item.containsKey("parent_item")) {
            Tidying.text(Tidying.need(item, "parent_id", where + "."), where + ".parent_id");
            if (item.containsKey("parent_item")) {
                throw ApiError.invalid("not_allowed", where + ".parent_item");
            }
            return item;
        }
        if (!(item.get("parent_item") instanceof BigInteger)) {
            throw ApiError.invalid("wrong_type", where + ".parent_item");
        }
        BigInteger index = (BigInteger) item.get("parent_item");
        if (index.signum() < 0 || index.compareTo(BigInteger.valueOf(earlier.size())) >= 0) {
            throw ApiError.invalid("out_of_range", where + ".parent_item");
        }
        if (!isNew(earlier.get(index.intValue()))) {
            throw ApiError.invalid("not_allowed", where + ".parent_item");
        }
        return item;
    }

    private static boolean isNew(Map<String, Object> item) {
        return !item.containsKey("element_id");
    }

    // ---- the model

    private static Stereotype requirement(Element e) {
        if (!Faults.on("imp_only_sysml_requirements")) {
            return Mending.requirement(e);
        }
        return StereotypesHelper.getStereotypes(e).stream().filter(s -> "Requirement".equals(s.getName())).findFirst().orElse(null);
    }

    private static String read(Element e, String field) {
        Object value = field.equals("name") ? Elements.nameOf(e)
                : StereotypesHelper.getStereotypePropertyValue(e, requirement(e), field.equals("text") ? "Text" : "Id").stream().findFirst().orElse(null);
        return value == null || value.equals("") ? null : value.toString();
    }

    private static void write(Element e, String field, Object value) {
        if (field.equals("name")) {
            ((NamedElement) e).setName((String) value);
        } else {
            StereotypesHelper.setStereotypePropertyValue(e, requirement(e), field.equals("text") ? "Text" : "Id", value);
        }
    }

    /** B7: the element of each item, or the parent of a new one; null if that is new too. */
    private static List<Element> check(Project project, List<Map<String, Object>> items, boolean allowed) {
        List<Element> all = new ArrayList<>();
        for (Map<String, Object> item : items) {
            Object parent = item.get("parent_id");
            Element e = !isNew(item) ? Elements.mustFind(project, (String) item.get("element_id"))
                    : parent == null ? null : (Element) project.getElementByID((String) parent);
            if (e == null && parent != null) {
                throw new ApiError(404, "PARENT_NOT_FOUND", "parent_id", parent);
            }
            all.add(e);
        }
        if (items.stream().anyMatch(Importing::isNew) && Elements.sysml(project, "Requirement") == null) {
            throw new ApiError(422, "REQUIRED_PROFILE_MISSING", "stereotype", "Requirement");
        }
        for (int i = 0; i < all.size(); i++) {
            Element e = all.get(i);
            if (e == null) {
                continue;
            }
            if (!Faults.on("imp_ignores_protection") && !(isNew(items.get(i)) && Faults.on("imp_ignores_protected_parents"))) {
                Elements.refuseProtected(e);
            }
            if (!e.isEditable() && (allowed || !Faults.on("imp_previews_what_is_read_only"))) {
                throw new ApiError(422, "ELEMENT_READ_ONLY", "id", e.getID());
            }
            if (requirement(e) == null && !isNew(items.get(i))) {
                throw new ApiError(422, "NOT_APPLICABLE", "type", Elements.typeOf(e), "name", "Requirement");
            }
            if (requirement(e) == null && !List.of("Model", "Package", "Profile").contains(Elements.typeOf(e))) {
                throw new ApiError(422, "INVALID_PARENT_FOR_TYPE", "type", "Requirement", "parent_type", Elements.typeOf(e));
            }
        }
        for (int i = 0; i < all.size(); i++) {
            Map<?, ?> expected = (Map<?, ?>) items.get(i).getOrDefault("expected", Map.of());
            for (String field : FIELDS) {
                if (expected.containsKey(field) && !java.util.Objects.equals(expected.get(field), read(all.get(i), field))) {
                    throw new ApiError(409, "VALUE_CHANGED", "index", i, "name", field);
                }
            }
        }
        return all;
    }

    private static Element make(Project project, Map<String, Object> item, Element owner) throws Exception {
        Class made = project.getElementsFactory().createClassInstance();
        made.setName((String) item.get("name"));
        ModelElementsManager.getInstance().addElement(made, owner);
        StereotypesHelper.addStereotype(made, Elements.sysml(project, "Requirement"));
        if (item.get("text") != null) {
            write(made, "text", item.get("text"));
        }
        if (item.get("id") != null && Faults.on("imp_ids_in_the_first_session")) {
            write(made, "id", item.get("id"));
        }
        return made;
    }

    // ---- the route

    private static Object reply(boolean preview, List<Map<String, Object>> items, List<Element> made, int steps) {
        int added = (int) items.stream().filter(Importing::isNew).count();
        Map<String, Object> reply = new LinkedHashMap<>();
        reply.put("preview", preview);
        reply.put("created_count", added);
        reply.put("changed_count", items.size() - added);
        reply.put("created_ids", made.stream().filter(e -> e != null).map(Element::getID).toList());
        reply.put("undo_steps", steps);
        return reply;
    }

    static Object run(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "items", "allow_write");
        Object given = request.body.getOrDefault("allow_write", false);
        if (!(given instanceof Boolean)) {
            throw ApiError.invalid("wrong_type", "allow_write");
        }
        boolean allowed = (Boolean) given;
        List<Map<String, Object>> items = new ArrayList<>();
        for (Object one : Mending.several(request, "items")) {
            String where = "items[" + items.size() + "]";
            items.add(one instanceof Map && ((Map<?, ?>) one).containsKey("element_id") ? existing(one, where) : added(one, where, items));
        }
        Mending.once(items.stream().map(i -> isNew(i) ? new Object() : i.get("element_id")).toList(), "items", ".element_id");
        Project project = request.project();
        List<Element> early = check(project, items, allowed);
        if (!allowed) {
            if (Faults.on("imp_previews_in_a_session")) {
                Writes.run(project, () -> null);
            }
            return reply(true, items, List.of(), 0);
        }
        return Writes.turn(project, () -> {
            if (Application.getInstance().getProject() != project) {
                throw new ApiError(409, "PROJECT_CHANGED");
            }
            return write(project, items, Faults.on("imp_compares_too_early") ? early : check(project, items, true));
        });
    }

    private static Object write(Project project, List<Map<String, Object>> items, List<Element> all) throws Exception {
        if (items.stream().allMatch(i -> !isNew(i) && i.get("values").equals(i.get("expected"))) && !Faults.on("imp_always_a_session")) {
            return reply(false, items, List.of(), 0);
        }
        List<Element> made = new ArrayList<>();
        Supplier<List<Object>> look = () -> {
            List<Object> seen = new ArrayList<>();
            for (int i = 0; i < all.size(); i++) {
                Element e = all.get(i);
                if (e != null && isNew(items.get(i))) {
                    seen.add(e.getOwnedElement().size());
                } else if (e != null) {
                    seen.add(FIELDS.stream().map(field -> String.valueOf(read(e, field))).toList());
                }
            }
            return seen;
        };
        session(project, look, () -> {
            for (int i = 0; i < items.size(); i++) {
                if (i > 0 && Faults.on("imp_a_session_for_each")) {
                    Linking.anotherSession(project);
                }
                Map<String, Object> item = items.get(i);
                if (!isNew(item)) {
                    Element e = all.get(i);
                    ((Map<?, ?>) item.get("values")).forEach((field, value) -> write(e, (String) field, value));
                }
                made.add(!isNew(item) ? null : make(project, item, all.get(i) != null ? all.get(i) : made.get(((BigInteger) item.get("parent_item")).intValue())));
            }
            return null;
        });
        List<Integer> later = new ArrayList<>();
        for (int i = 0; i < items.size(); i++) {
            Object wanted = isNew(items.get(i)) ? items.get(i).get("id") : null;
            boolean differs = wanted != null && (!wanted.equals(read(made.get(i), "id")) || Faults.on("imp_ids_twice"));
            if (differs && !Faults.on("imp_ids_in_the_first_session")) {
                later.add(i);
            }
        }
        if (later.isEmpty() && !Faults.on("imp_always_two_sessions")) {
            return reply(false, items, made, 1);
        }
        boolean done = false;
        try {
            session(project, () -> later.stream().map(i -> (Object) String.valueOf(read(made.get(i), "id"))).toList(), () -> {
                later.forEach(i -> write(made.get(i), "id", items.get(i).get("id")));
                return null;
            });
            done = true;
        } finally {
            if (!done && !Faults.on("imp_keeps_the_first_half")) {
                project.getCommandHistory().undo();
            }
        }
        return reply(false, items, made, 2);
    }

    private static void session(Project project, Supplier<List<Object>> look, Callable<Object> work) throws Exception {
        List<Object> before = look.get();
        Writes.session(project, () -> { }, work, () -> !look.get().equals(before) && !Faults.on("imp_failed_close_is_kept"));
    }
}
