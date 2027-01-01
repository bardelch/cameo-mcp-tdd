package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.uml2.ext.jmi.helpers.CoreHelper;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.awt.Rectangle;
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.Callable;

/** Release 0.5: CL-LBL-001, CL-LBL-002, CL-DSP-003 and CL-TXT-001. */
final class Mending {
    static final String[][] ROUTES = {{"POST", "/api/v1/diagrams/{id}/labels/query"}, {"POST", "/api/v1/diagrams/{id}/labels/reset"},
        {"POST", "/api/v1/diagrams/{id}/display/batch"}, {"POST", "/api/v1/texts/replace"}};

    private Mending() {
    }

    private static Map<String, Object> map(Object... pairs) {
        Map<String, Object> map = new LinkedHashMap<>();
        for (int i = 0; i < pairs.length; i += 2) {
            map.put((String) pairs[i], pairs[i + 1]);
        }
        return map;
    }

    /** 1 to 500 things. */
    static List<?> several(Elements.Request request, String field) {
        List<?> given = Tidying.list(request.body, field, "", 500);
        if (given.isEmpty()) {
            throw ApiError.invalid("nothing_to_set");
        }
        return given;
    }

    static void once(List<?> keys, String field, String suffix) {
        for (int i = 0; i < keys.size(); i++) {
            if (keys.indexOf(keys.get(i)) < i) {
                throw ApiError.invalid("duplicate", field + "[" + i + "]" + suffix);
            }
        }
    }

    private static ApiError changed(int index, String name) {
        return new ApiError(409, "VALUE_CHANGED", "index", index, "name", name);
    }

    // ---- CL-LBL-001, CL-LBL-002

    private static List<String> pathIds(Elements.Request request) {
        List<String> ids = new ArrayList<>();
        for (Object one : several(request, "path_ids")) {
            ids.add(Tidying.text(one, "path_ids[" + ids.size() + "]"));
        }
        once(ids, "path_ids", "");
        return ids;
    }

    static List<Object> labels(PathElement path) {
        Map<String, Object> labels = new TreeMap<>();
        for (PresentationElement part : path.getPresentationElements()) {
            String look = part.getClass().getSimpleName();
            Rectangle at = part.getBounds();
            if ((look.equals("TextBoxView") || look.equals("TextBoxWithIconView") && !Faults.on("lbl_forgets_stereotypes") || Faults.on("lbl_lists_every_part") && at.width == 10)
                    && (!at.isEmpty() || Faults.on("lbl_lists_empty_ones"))) {
                labels.put(part.getID(), map("id", part.getID(), "text", at.width == 10 ? "" : part.getName(), "x", at.x, "y", at.y, "width", at.width, "height", at.height));
            }
        }
        return new ArrayList<>(labels.values());
    }

    private static List<PathElement> lines(DiagramPresentationElement drawing, List<String> ids) {
        if (ids == null) {
            return Diagrams.paths(drawing);
        }
        List<PresentationElement> found = ids.stream().map(id -> Tidying.on(drawing, id)).toList();
        if (!found.stream().allMatch(PathElement.class::isInstance)) {
            throw new ApiError(422, "NOT_APPLICABLE", "type", "shape", "name", "labels");
        }
        return found.stream().map(PathElement.class::cast).toList();
    }

    private static Object describe(DiagramPresentationElement drawing, List<String> ids) {
        Map<String, Object> paths = new TreeMap<>();
        for (PathElement path : lines(drawing, ids)) {
            String name = path.getElement() == null ? null : Elements.nameOf(path.getElement());
            Map<String, Object> shown = Tidying.settings(path).get("SHOW_NAME");
            paths.put(path.getID(), map("id", path.getID(), "name", name == null || name.isEmpty() ? null : name,
                    "name_shown", shown == null ? null : shown.get("value"), "labels", labels(path)));
        }
        return map("diagram_id", drawing.getDiagram().getID(), "paths", new ArrayList<>(paths.values()));
    }

    static Object query(String id, byte[] raw) {
        Elements.Request request = new Elements.Request(raw, "path_ids");
        List<String> ids = request.body.containsKey("path_ids") ? pathIds(request) : null;
        return describe(Diagrams.find(Elements.openProject(), id), ids);
    }

    /** Bends of every line, and labels of the lines that were not named. */
    private static String rest(DiagramPresentationElement drawing, List<String> ids) {
        StringBuilder rest = new StringBuilder();
        for (PathElement path : Diagrams.paths(drawing)) {
            rest.append(path.getAllBreakPoints()).append(ids.contains(path.getID()) ? "" : labels(path));
        }
        return rest.toString();
    }

    static Object reset(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "path_ids");
        List<String> ids = pathIds(request);
        Project project = request.project();
        DiagramPresentationElement drawing = Diagrams.find(project, id);
        List<PathElement> lines = lines(drawing, ids);
        Diagrams.requireEditable(drawing);
        String before = rest(drawing, ids);
        return Tidying.edit(project, drawing, () -> {
            for (PathElement line : Faults.on("rst_resets_every_line") ? Diagrams.paths(drawing) : lines) {
                anotherSession(project, "rst_a_session_for_each", line != lines.get(0));
                PresentationElementsManager.getInstance().resetLabelPositions(line);
            }
            return null;
        }, () -> rest(drawing, ids).equals(before) || Faults.on("rst_trusts_cameo") || Faults.on("rst_resets_every_line"), () -> describe(drawing, ids));
    }

    private static void anotherSession(Project project, String fault, boolean later) {
        if (later && Faults.on(fault)) {
            Linking.anotherSession(project);
        }
    }

    // ---- CL-DSP-003

    private static Map<String, Object> values(Object given, String where) {
        if (!(given instanceof Map)) {
            throw ApiError.invalid("wrong_type", where);
        }
        Map<String, Object> values = new TreeMap<>();
        ((Map<?, ?>) given).forEach((k, v) -> values.put((String) k, v));
        return values;
    }

    static Object batch(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "items");
        List<String> ids = new ArrayList<>();
        List<Map<String, Object>> wanted = new ArrayList<>();
        List<Map<String, Object>> expected = new ArrayList<>();
        for (Object one : several(request, "items")) {
            String where = "items[" + ids.size() + "]";
            Map<String, Object> item = Tidying.object(one, where, "presentation_id", "values", "expected");
            Object what = Tidying.need(item, "presentation_id", where + ".");
            ids.add(what == null ? null : Tidying.text(what, where + ".presentation_id"));
            Map<String, Object> values = values(Tidying.need(item, "values", where + "."), where + ".values");
            if (values.isEmpty()) {
                throw ApiError.invalid("nothing_to_set", where + ".values");
            }
            Map<String, Object> there = item.containsKey("expected") ? values(item.get("expected"), where + ".expected") : Map.of();
            for (String name : there.keySet()) {
                if (!values.containsKey(name)) {
                    throw ApiError.invalid("not_allowed", where + ".expected." + name);
                }
            }
            wanted.add(values);
            expected.add(there);
        }
        once(ids, "items", ".presentation_id");
        Project project = request.project();
        DiagramPresentationElement drawing = Diagrams.find(project, id);
        List<PresentationElement> all = new ArrayList<>();
        ids.forEach(one -> all.add(one == null ? drawing : Tidying.on(drawing, one)));
        for (int i = 0; i < all.size(); i++) {
            Map<String, Map<String, Object>> settings = Tidying.settings(all.get(i));
            for (String name : wanted.get(i).keySet()) {
                if (!settings.containsKey(name)) {
                    throw new ApiError(422, "NOT_APPLICABLE", "type", all.get(i) == drawing ? "diagram" : all.get(i) instanceof PathElement ? "path" : "shape", "name", name);
                }
            }
            for (Map.Entry<String, Object> one : wanted.get(i).entrySet()) {
                String wrong = Tidying.misfit(settings.get(one.getKey()), one.getValue());
                if (wrong != null) {
                    throw new ApiError(422, "INVALID_VALUE", "name", one.getKey(), "reason", wrong);
                }
            }
        }
        if (!Faults.on("bat_compares_first")) {
            Diagrams.requireEditable(drawing);
        }
        Runnable compare = () -> {
            for (int i = 0; i < all.size(); i++) {
                for (Map.Entry<String, Object> one : expected.get(i).entrySet()) {
                    if (!same(all.get(i), one)) {
                        throw changed(i, one.getKey());
                    }
                }
            }
        };
        if (Faults.on("bat_compares_too_early") || Faults.on("bat_compares_first")) {
            compare.run();
        }
        Diagrams.requireEditable(drawing);
        Callable<Object> reply = () -> {
            List<Object> items = new ArrayList<>();
            for (int i = 0; i < all.size(); i++) {
                Map<String, Object> now = new TreeMap<>(wanted.get(i));
                Map<String, Map<String, Object>> settings = Tidying.settings(all.get(i));
                now.replaceAll((name, value) -> settings.get(name).get("value"));
                items.add(map("presentation_id", ids.get(i), "values", now));
            }
            return map("diagram_id", id, "items", items);
        };
        return Writes.turn(project, () -> {
            if (!Faults.on("bat_compares_too_early")) {
                compare.run();
            }
            boolean nothing = true;
            for (int i = 0; i < all.size(); i++) {
                PresentationElement one = all.get(i);
                nothing &= wanted.get(i).entrySet().stream().allMatch(value -> same(one, value));
            }
            return nothing && !Faults.on("bat_always_a_session") ? reply.call() : Tidying.edit(project, drawing, () -> {
                for (int i = 0; i < all.size(); i++) {
                    anotherSession(project, "bat_a_session_for_each", i > 0);
                    Tidying.write(all.get(i), wanted.get(i));
                }
                return null;
            }, () -> true, reply);
        });
    }

    private static boolean same(PresentationElement one, Map.Entry<String, Object> wanted) {
        Object there = Tidying.settings(one).get(wanted.getKey()).get("value");
        return java.util.Objects.equals(there instanceof Integer ? BigInteger.valueOf((Integer) there) : there, wanted.getValue());
    }

    // ---- CL-TXT-001

    private static final List<String> FIELDS = List.of("element_id", "field", "expected", "value");

    private static boolean isRequirement(Classifier stereotype) {
        return "Requirement".equals(stereotype.getName()) || !Faults.on("txt_only_sysml_requirements") && stereotype.getGeneral().stream().anyMatch(Mending::isRequirement);
    }

    static Stereotype requirement(Element e) {
        return StereotypesHelper.getStereotypes(e).stream().filter(Mending::isRequirement).findFirst().orElse(null);
    }

    private static String read(Element e, String field) {
        Object text = field.equals("name") ? Elements.nameOf(e) : field.equals("documentation") ? CoreHelper.getComment(e)
                : StereotypesHelper.getStereotypePropertyValue(e, requirement(e), "Text").stream().findFirst().orElse(null);
        return text == null || text.equals("") && !Faults.on("txt_nothing_equals_nothing") ? null : text.toString();
    }

    static Object replace(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "items", "allow_write");
        Object allowed = request.body.getOrDefault("allow_write", false);
        if (!(allowed instanceof Boolean)) {
            throw ApiError.invalid("wrong_type", "allow_write");
        }
        List<Map<String, Object>> items = new ArrayList<>();
        for (Object one : several(request, "items")) {
            String where = "items[" + items.size() + "]";
            Map<String, Object> item = Tidying.object(one, where, FIELDS.toArray(String[]::new));
            for (String field : FIELDS) {
                Object value = Tidying.need(item, field, where + ".");
                if (field.equals("element_id") || field.equals("value")) {
                    Tidying.text(value, where + "." + field);
                } else if (!(value instanceof String)) {
                    throw ApiError.invalid("wrong_type", where + "." + field);
                } else if (field.equals("field") && !List.of("name", "documentation", "requirement_text").contains(value)) {
                    throw ApiError.invalid("not_allowed", where + ".field");
                }
            }
            item.put("value", Stored.of((String) item.get("value"), !"name".equals(item.get("field"))));
            items.add(item);
        }
        once(items.stream().map(i -> List.of(i.get("element_id"), i.get("field"))).toList(), "items", ".field");
        Project project = request.project();
        Callable<List<Element>> check = () -> {
            List<Element> all = new ArrayList<>();
            for (Map<String, Object> item : items) {
                all.add(Elements.mustFind(project, (String) item.get("element_id")));
            }
            for (int i = 0; i < all.size(); i++) {
                Element e = all.get(i);
                String field = (String) items.get(i).get("field");
                if (!Faults.on("txt_ignores_protection")) {
                    Elements.refuseProtected(e);
                }
                if (!e.isEditable() && (Boolean.TRUE.equals(allowed) || !Faults.on("txt_previews_what_is_read_only"))) {
                    throw new ApiError(422, "ELEMENT_READ_ONLY", "id", e.getID());
                }
                if (field.equals("name") && !(e instanceof NamedElement) || field.equals("requirement_text") && requirement(e) == null) {
                    throw new ApiError(422, "NOT_APPLICABLE", "type", Elements.typeOf(e), "name", field);
                }
            }
            for (int i = 0; i < all.size(); i++) {
                if (!items.get(i).get("expected").equals(read(all.get(i), (String) items.get(i).get("field")))) {
                    throw changed(i, (String) items.get(i).get("field"));
                }
            }
            return all;
        };
        List<Element> early = check.call();
        if (!Boolean.TRUE.equals(allowed)) {
            if (Faults.on("txt_previews_in_a_session")) {
                Writes.run(project, () -> null);
            }
            return map("preview", true, "count", items.size());
        }
        return Writes.turn(project, () -> {
            if (com.nomagic.magicdraw.core.Application.getInstance().getProject() != project) {
                throw new ApiError(409, "PROJECT_CHANGED");
            }
            List<Element> all = Faults.on("txt_compares_too_early") ? early : check.call();
            java.util.function.Supplier<List<String>> now = () -> {
                List<String> texts = new ArrayList<>();
                all.forEach(e -> texts.add(read(e, (String) items.get(texts.size()).get("field"))));
                return texts;
            };
            List<String> before = now.get();
            if (items.stream().anyMatch(i -> !i.get("value").equals(i.get("expected"))) || Faults.on("txt_always_a_session")) {
                Writes.session(project, () -> { }, () -> {
                    for (int i = 0; i < all.size(); i++) {
                        anotherSession(project, "txt_a_session_for_each", i > 0);
                        write(all.get(i), (String) items.get(i).get("field"), (String) items.get(i).get("value"));
                    }
                    return null;
                }, () -> !now.get().equals(before) && !Faults.on("txt_failed_close_is_kept"));
            }
            return map("preview", false, "count", items.size());
        });
    }

    private static void write(Element e, String field, String value) {
        if (field.equals("name")) {
            ((NamedElement) e).setName(value);
        } else if (field.equals("documentation")) {
            CoreHelper.setComment(e, value);
        } else {
            StereotypesHelper.setStereotypePropertyValue(e, requirement(e), "Text", value);
        }
    }
}
