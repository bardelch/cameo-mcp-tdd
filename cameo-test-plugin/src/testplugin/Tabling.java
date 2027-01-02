package testplugin;

import com.nomagic.generictable.GenericTableManager;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.core.ProjectUtilities;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.properties.Property;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/** Release 0.6, second part: tables (CL-TAB-001 to -003). */
final class Tabling {
    static final String[][] ROUTES = {{"POST", "/api/v1/tables"}, {"GET", "/api/v1/tables/{id}"}, {"GET", "/api/v1/tables/{id}/rows"}};
    private static final int LIMIT = 2000;
    private static final Map<String, String> COLUMNS = new LinkedHashMap<>();

    static {
        COLUMNS.put("owner", "QPROP:Element:owner");
        COLUMNS.put("id", "QPROP:Element:Id");
        COLUMNS.put("text", "QPROP:Element:Text");
    }

    private Tabling() {
    }

    // ---- CL-TAB-001

    static List<String> names(Elements.Request request, String field, int low, int high, Set<String> allowed) {
        Object given = request.body.get(field);
        if (given == null && !request.body.containsKey(field)) {
            if (low == 0) {
                return List.of();
            }
            throw ApiError.invalid("missing", field);
        }
        if (!(given instanceof List)) {
            throw ApiError.invalid("wrong_type", field);
        }
        List<String> names = new ArrayList<>();
        int size = ((List<?>) given).size();
        if (size < low || size > high) {
            throw ApiError.invalid("out_of_range", field);
        }
        for (Object one : (List<?>) given) {
            String where = field + "[" + names.size() + "]";
            if (allowed == null) {
                names.add(Tidying.text(one, where));
            } else if (!(one instanceof String)) {
                throw ApiError.invalid("wrong_type", where);
            } else if (!allowed.contains(one)) {
                throw ApiError.invalid("not_allowed", where);
            } else {
                names.add((String) one);
            }
        }
        for (int i = 1; i < size; i++) {
            if (names.subList(0, i).contains(names.get(i))) {
                throw ApiError.invalid("duplicate", field + "[" + i + "]");
            }
        }
        return names;
    }

    static Object create(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "name", "parent_id", "types", "scope_ids", "columns");
        String name = request.text("name", true);
        String parentId = request.text("parent_id", true);
        List<String> types = names(request, "types", 1, 2, Set.of("Requirement", "Block"));
        List<String> scopeIds = names(request, "scope_ids", 1, 20, null);
        List<String> columns = names(request, "columns", 0, 3, types.contains("Requirement") ? COLUMNS.keySet() : Set.of("owner"));
        request.stored("name", true, false);
        Project project = request.project();
        Element parent = Elements.find(project, parentId);
        if (parent == null) {
            throw new ApiError(404, "PARENT_NOT_FOUND", "parent_id", parentId);
        }
        if (!Faults.on("tab_ignores_protection")) {
            Elements.refuseProtected(parent);
        }
        List<Stereotype> kinds = new ArrayList<>();
        for (String type : types) {
            kinds.add(Elements.sysml(project, type));
            if (kinds.contains(null)) {
                throw new ApiError(422, "REQUIRED_PROFILE_MISSING", "stereotype", type);
            }
        }
        if (!Set.of("Model", "Package", "Profile").contains(Elements.typeOf(parent))) {
            throw new ApiError(422, "INVALID_PARENT_FOR_TYPE", "type", "Table", "parent_type", Elements.typeOf(parent));
        }
        if (!parent.isEditable() && !Faults.on("tab_ignores_read_only")) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", parentId);
        }
        List<Element> scope = scope(project, scopeIds, "scope_ids");
        return Writes.turn(project, () -> {
            Set<String> expected = Tidying.model(project);
            Diagram table = Writes.session(project, () -> { }, () -> make(project, name, parent, kinds, scope, columns), null);
            if (Faults.on("tab_a_session_for_each")) {
                Writes.run(project, () -> null);
            }
            expected.add(table.getID() + " in " + parentId);
            Map<String, Object> made = describe(project, table.getID());
            List<String> wanted = new ArrayList<>(List.of("_NUMBER_", "QPROP:Element:name"));
            columns.forEach(c -> wanted.add(COLUMNS.get(c)));
            boolean good = made.get("types").equals(new ArrayList<>(new TreeSet<>(types))) && made.get("scope_ids").equals(new ArrayList<>(new TreeSet<>(scopeIds)))
                    && made.get("columns").equals(wanted);
            if (!good && !Faults.on("tab_trusts_cameo") || !Tidying.model(project).equals(expected) && !Faults.on("tab_ignores_the_rest")) {
                if (!Faults.on("tab_keeps_what_went_wrong")) {
                    project.getCommandHistory().undo();
                }
                throw new IllegalStateException("not the table that was asked for");
            }
            return made;
        });
    }

    static List<Element> scope(Project project, List<String> ids, String field) {
        List<Element> scope = new ArrayList<>();
        for (String id : ids) {
            scope.add(Elements.find(project, id));
            if (scope.contains(null)) {
                throw new ApiError(422, "INVALID_VALUE", "name", field + "[" + (scope.size() - 1) + "]", "reason", "not_found");
            }
        }
        return scope;
    }

    private static Diagram make(Project project, String name, Element parent, List<Stereotype> kinds, List<Element> scope, List<String> columns) throws Exception {
        Diagram table = GenericTableManager.createGenericTable(project, "New table " + System.nanoTime());
        if (!parent.equals(project.getPrimaryModel())) {
            ModelElementsManager.getInstance().moveElement(table, parent);
        }
        table.setName(name);
        GenericTableManager.setTableElementTypes(table, new ArrayList<>(kinds));
        GenericTableManager.setScope(table, scope);
        if (!columns.isEmpty()) {
            List<String> all = new ArrayList<>(Faults.on("tab_loses_the_name") ? List.of() : List.of("_NUMBER_", "QPROP:Element:name"));
            columns.forEach(c -> all.add(COLUMNS.get(c)));
            GenericTableManager.addColumnsById(table, all);
        }
        return table;
    }

    // ---- CL-TAB-002

    private static boolean is(Stereotype stereotype) {
        return stereotype.getQualifiedName().equals(Elements.TABLE)
                || !Faults.on("tab_only_cameos_stereotype") && Elements.specializes(stereotype, Elements.TABLE);
    }

    /** The values of a tag of the table. */
    private static List<Object> tag(Diagram table, String name) {
        Stereotype kind = StereotypesHelper.getStereotypes(table).stream().filter(Tabling::is).findFirst().orElseThrow();
        return StereotypesHelper.getStereotypePropertyValue(table, kind, name);
    }

    private static Diagram find(Project project, String id) {
        Diagram table = Diagrams.find(project, id).getDiagram();
        if (StereotypesHelper.getStereotypes(table).stream().noneMatch(Tabling::is)) {
            throw new ApiError(400, "UNSUPPORTED_TYPE", "type", Diagrams.describe(project, table).get("type"));
        }
        return table;
    }

    private static List<String> columns(Diagram table) {
        List<String> shown = new ArrayList<>(stored(table));
        if (!Faults.on("tab_shows_what_is_hidden")) {
            shown.removeAll(tag(table, "hideColumns"));
        }
        return shown;
    }

    private static List<String> stored(Diagram table) {
        List<String> columns = new ArrayList<>();
        tag(table, "columnIds").forEach(c -> columns.add((String) c));
        return columns.isEmpty() ? List.of("_NUMBER_", "QPROP:Element:name") : columns;
    }

    static Map<String, Object> describe(Project project, String id) {
        Diagram table = find(project, id);
        if (Faults.on("tab_builds_it_to_look")) {
            GenericTableManager.getCellValue(table, table, "_NUMBER_");
        }
        Set<String> types = new TreeSet<>();
        tag(table, "rowElementType").forEach(t -> types.add(Elements.nameOf((Element) t)));
        Set<String> scope = new TreeSet<>();
        tag(table, "scope").forEach(s -> scope.add(((Element) s).getID()));
        List<String> reasons = reasons(project, table);
        Map<String, Object> reply = new LinkedHashMap<>();
        reply.put("id", id);
        reply.put("name", table.getName());
        reply.put("parent_id", table.getOwner().getID());
        reply.put("types", new ArrayList<>(types));
        reply.put("scope_ids", new ArrayList<>(scope));
        reply.put("columns", columns(table));
        reply.put("readable", reasons.isEmpty());
        reply.put("reasons", reasons);
        return reply;
    }

    // ---- CL-TAB-003

    private static List<String> reasons(Project project, Diagram table) {
        List<String> reasons = new ArrayList<>();
        List<Object> scope = tag(table, "scope");
        int byHand = Faults.on("tab_misses_rows_by_hand") ? 0 : tag(table, "rowElements").size() + tag(table, "additionalElements").size();
        boolean large = scope.isEmpty() ? !Faults.on("tab_reads_the_whole_project") : byHand + count(scope) > LIMIT;
        Collection<Element> under = new java.util.HashSet<>();
        if (!large && !Faults.on("tab_misses_smart_packages_inside")) {
            scope.forEach(one -> collect((Element) one, under));
        }
        boolean smart = scope.stream().anyMatch(s -> Elements.isSmart((Element) s)) || under.stream().anyMatch(Elements::isSmart);
        if (Editing.allowed("table_scripts") && !Faults.on("tab_ignores_the_switch")
                || Editing.allowed("matrix_expressions") && Faults.on("tab_takes_any_switch")) {
            return large && !Faults.on("tab_switch_lifts_the_limit") ? List.of("too_large") : List.of();
        }
        if (!tag(table, "query").isEmpty() && !Faults.on("tab_misses_queries") || smart && !Faults.on("tab_misses_smart_packages")) {
            reasons.add("query");
        }
        if (!tag(table, "rowFilters").isEmpty() && !Faults.on("tab_misses_filters")) {
            reasons.add("filter");
        }
        if (!tag(table, "customColumns").isEmpty() && !Faults.on("tab_misses_custom_columns")) {
            reasons.add("custom_column");
        }
        if (!Faults.on("tab_misses_scripts") && (Faults.on("tab_misses_hidden_scripts") ? columns(table) : stored(table)).stream().anyMatch(column -> scripted(project, column))) {
            reasons.add("stored_script");
        }
        if (large) {
            reasons.add("too_large");
        }
        return Faults.on("tab_gives_one_reason") && !reasons.isEmpty() ? reasons.subList(0, 1) : reasons;
    }

    private static boolean scripted(Project project, String column) {
        for (Stereotype derived : StereotypesHelper.getAllStereotypes(project)) {
            if (!derived.getQualifiedName().equals(Elements.DERIVED) && !Elements.specializes(derived, Elements.DERIVED)) {
                continue;
            }
            for (Element property : StereotypesHelper.getStereotypedElements(derived)) {
                boolean cameos = ProjectUtilities.isStandardSystemProfile(ProjectUtilities.getProject(property))
                        || Faults.on("tab_trusts_used_projects") && ProjectUtilities.isElementInAttachedProject(property);
                if ((!cameos || Faults.on("tab_mistrusts_cameo")) && (column.endsWith(Elements.nameOf(property)) || Faults.on("tab_any_script_will_do"))) {
                    return true;
                }
            }
        }
        return false;
    }

    private static int count(List<Object> scope) {
        Collection<Element> seen = Faults.on("tab_counts_twice") ? new ArrayList<>() : new java.util.HashSet<>();
        for (Object one : scope) {
            collect((Element) one, seen);
        }
        return seen.size();
    }

    private static void collect(Element of, Collection<Element> into) {
        for (Element child : Elements.children(of)) {
            into.add(child);
            if (into.size() > LIMIT * 2) {
                return;
            }
            if (!Faults.on("tab_counts_only_the_top")) {
                collect(child, into);
            }
        }
    }

    static Object rows(String id) throws Exception {
        Project project = Elements.openProject();
        java.util.concurrent.Callable<Object> look = () -> read(project, find(project, id));
        return Writes.turn(project, Faults.on("tab_reads_in_a_session") ? () -> Writes.session(project, () -> { }, look, null) : look, 8);
    }

    private static Object read(Project project, Diagram table) {
        List<String> reasons = reasons(project, table);
        if (Faults.on("tab_reads_first")) {
            GenericTableManager.getCellValues(table);
        }
        if (!reasons.isEmpty()) {
            throw new ApiError(422, "NOT_READABLE", "reasons", reasons);
        }
        List<String> columns = columns(table);
        List<Object> rows = new ArrayList<>();
        Map<Element, Map<String, Property>> all = GenericTableManager.getCellValues(table);
        for (Element row : all.keySet()) {
            Map<String, Property> values = Faults.on("tab_asks_for_each_row") ? GenericTableManager.getCellValues(table).get(row) : all.get(row);
            List<Object> cells = new ArrayList<>();
            columns.forEach(c -> cells.add(values.get(c) == null ? null : cell(values.get(c).getValue())));
            Map<String, Object> one = new LinkedHashMap<>();
            one.put("element_id", row.getID());
            one.put("cells", cells);
            rows.add(one);
        }
        Map<String, Object> reply = new LinkedHashMap<>();
        reply.put("id", table.getID());
        reply.put("columns", columns);
        reply.put("row_count", rows.size());
        reply.put("rows", rows);
        return reply;
    }

    private static Object cell(Object value) {
        if (value == null || "".equals(value)) {
            return null;
        }
        if (value instanceof String || value instanceof Number || value instanceof Boolean) {
            return Faults.on("tab_everything_is_text") ? value.toString() : value;
        }
        List<Object> items = new ArrayList<>();
        if (value instanceof Object[]) {
            items.addAll(List.of((Object[]) value));
        } else if (value instanceof Collection) {
            items.addAll((Collection<?>) value);
        } else {
            items.add(value);
        }
        if (items.isEmpty() && !Faults.on("tab_nothing_is_a_list")) {
            return null;
        }
        if (items.stream().allMatch(i -> i instanceof Element)) {
            return Map.of("element_ids", items.stream().map(i -> ((Element) i).getID()).toList());
        }
        if (items.stream().allMatch(i -> i instanceof String)) {
            return Faults.on("tab_joins_texts") ? String.join(", ", items.stream().map(String::valueOf).toList()) : items;
        }
        return Faults.on("tab_hides_the_unknown") ? null : Map.of("unread", true);
    }
}
