package cameomcp;

import com.nomagic.generictable.GenericTableManager;
import com.nomagic.magicdraw.core.ProjectUtilities;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.magicdraw.properties.Property;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Release 0.6, second part (contract 5.14): generic tables. A model may come from somebody else, and what a table shows may be a stored
 * query or script. So the set-up is read from what is stored, without Cameo's table calls, and the cells only if nothing stands in the way.
 */
final class Tables {
    private static final List<String> TYPES = List.of("Requirement", "Block");
    private static final Set<String> PARENTS = Set.of("Model", "Package", "Profile");
    /** What a client may ask for, with Cameo's column for it. */
    private static final Map<String, Object> COLUMNS = Json.object(
            "owner", "QPROP:Element:owner", "id", "QPROP:Element:Id", "text", "QPROP:Element:Text");
    private static final Set<String> OF_REQUIREMENTS = Set.of("id", "text");
    /** A table that nobody has added a column to has these, and stores none. */
    private static final List<String> AT_FIRST = List.of("_NUMBER_", "QPROP:Element:name");
    private static final List<String> SMART_PACKAGE = List.of("SmartPackage");
    private static final int MOST_SCOPES = 20;
    private static final int MOST_ELEMENTS = 2000;

    private Tables() {
    }

    record Request(String projectId, String name, String parentId, List<String> types, List<String> scopeIds, List<String> columns) {
    }

    // Reading the request (CL-TAB-001 B6).

    static Request request(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "name", "parent_id", "types", "scope_ids", "columns"));
        String name = Requests.required(map, "name");
        String parentId = Requests.required(map, "parent_id");
        List<String> types = choices(map, "types", 1, TYPES.size(), TYPES);
        List<String> scopeIds = scopeIds(map, "scope_ids");
        List<String> fitting = COLUMNS.keySet().stream()
                .filter(column -> types.contains("Requirement") || !OF_REQUIREMENTS.contains(column)).toList();
        List<String> columns = map.containsKey("columns") ? choices(map, "columns", 0, COLUMNS.size(), fitting) : List.of();
        return new Request((String) map.get("project_id"), Stored.plain(name, "name"), parentId, types, scopeIds, columns);
    }

    private static List<String> choices(Map<?, ?> map, String field, int least, int most, List<String> allowed) {
        if (!map.containsKey(field)) {
            throw ApiError.invalid(field, "missing");
        }
        if (!(map.get(field) instanceof List<?> given)) {
            throw ApiError.invalid(field, "wrong_type");
        }
        if (given.size() < least || given.size() > most) {
            throw ApiError.invalid(field, "out_of_range");
        }
        List<String> items = new ArrayList<>();
        for (Object one : given) {
            String where = field + "[" + items.size() + "]";
            if (!(one instanceof String text)) {
                throw ApiError.invalid(where, "wrong_type");
            }
            if (allowed == null ? Requests.isBlank(text) : !allowed.contains(text)) {
                throw ApiError.invalid(where, allowed == null ? "blank" : "not_allowed");
            }
            items.add(text);
        }
        for (int i = 0; i < items.size(); i++) {
            if (items.indexOf(items.get(i)) < i) {
                throw ApiError.invalid(field + "[" + i + "]", "duplicate");
            }
        }
        return items;
    }

    static List<String> scopeIds(Map<?, ?> map, String field) {
        return choices(map, field, 1, MOST_SCOPES, null);
    }

    // What tables and matrices ask of the place, the types and the scope (CL-TAB-001 B5, CL-MTX-001 B5).

    static Element parent(Model model, String id) {
        Element parent = model.find(id);
        if (parent == null) {
            throw ApiError.parentNotFound(id);
        }
        model.requireUnprotected(parent);
        return parent;
    }

    static Stereotype sysml(Model model, String name) {
        Stereotype stereotype = model.sysmlStereotype(name);
        if (stereotype == null) {
            throw ApiError.profileMissing(name);
        }
        return stereotype;
    }

    static void requireRoom(Model model, Element parent, String what) {
        if (!PARENTS.contains(model.type(parent))) {
            throw ApiError.invalidParent(what, model.type(parent));
        }
        if (!parent.isEditable()) {
            throw ApiError.readOnly(parent.getID());
        }
    }

    static List<Element> scope(Model model, List<String> ids, String field) {
        List<Element> scope = new ArrayList<>();
        for (String id : ids) {
            Element element = model.find(id);
            if (element == null) {
                throw ApiError.invalidValue(field + "[" + scope.size() + "]", "not_found");
            }
            scope.add(element);
        }
        return scope;
    }

    /** What is in a smart package comes from a stored expression. */
    static boolean isSmartAny(Collection<Element> elements) {
        return elements.stream().anyMatch(one -> Model.stereotypes(one).stream().anyMatch(stereotype -> Model.isPlacedAs(stereotype, SMART_PACKAGE)));
    }

    // Making one (CL-TAB-001).

    static Map<String, Object> create(Request request, Switches switches) {
        Model model = Model.open(request.projectId());
        Element parent = parent(model, request.parentId());
        List<Stereotype> types = new ArrayList<>();
        request.types().forEach(type -> types.add(sysml(model, type)));
        requireRoom(model, parent, "Table");
        List<Element> scope = scope(model, request.scopeIds(), "scope_ids");
        List<String> columns = request.columns().stream().map(column -> (String) COLUMNS.get(column)).toList();

        Map<String, String> owners = Tidying.owners(model);
        Writes.openSession(model, "MCP create table");
        boolean closed = false;
        String id = null;
        try {
            Diagram table = GenericTableManager.createGenericTable(model.project, "MCP table " + UUID.randomUUID());      // in the root model (B1)
            id = table.getID();
            if (!model.root.equals(parent)) {
                ModelElementsManager.getInstance().moveElement(table, parent);        // it refuses a second one of the same name there
            }
            table.setName(request.name());
            GenericTableManager.setTableElementTypes(table, new ArrayList<>(types));
            GenericTableManager.setScope(table, scope);
            if (!columns.isEmpty()) {
                List<String> shown = new ArrayList<>(AT_FIRST);                       // the first ones added take the place of the name (B2)
                shown.addAll(columns);
                GenericTableManager.addColumnsById(table, shown);
            }
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(request.parentId());
        } finally {
            if (!closed) {
                String added = id;
                Writes.takeBack(model, () -> added != null && model.project.getElementByID(added) != null);
            }
        }
        boolean asAsked = false;
        try {
            owners.put(id, request.parentId());
            Map<String, Object> made = describe(model, id, switches);
            List<String> wanted = new ArrayList<>(AT_FIRST);
            wanted.addAll(columns);
            if (!Tidying.owners(model).equals(owners) || !request.name().equals(made.get("name"))
                    || !Specifications.sorted(request.types()).equals(made.get("types"))
                    || !Specifications.sorted(request.scopeIds()).equals(made.get("scope_ids")) || !wanted.equals(made.get("columns"))) {
                throw new IllegalStateException("the table is not as asked, or Cameo changed more than that");
            }
            asAsked = true;
            return made;
        } finally {
            if (!asAsked) {
                model.project.getCommandHistory().undo();
            }
        }
    }

    // How one is set up (CL-TAB-002).

    /** A diagram and its stereotype DiagramTable, or one that specializes it. */
    private record Table(Model model, Diagram diagram, Stereotype stereotype) {
        List<?> held(String tag) {
            return StereotypesHelper.getStereotypePropertyValue(diagram, stereotype, tag);
        }

        List<Element> elements(String tag) {
            return held(tag).stream().filter(Element.class::isInstance).map(Element.class::cast).toList();
        }

        /** Those it shows. Cameo also lists every other column that fits its types, and names them as hidden. */
        List<String> columns() {
            List<String> hidden = held("hideColumns").stream().map(String::valueOf).toList();
            return allColumns().stream().filter(column -> !hidden.contains(column)).toList();
        }

        private List<String> allColumns() {
            List<String> stored = held("columnIds").stream().map(String::valueOf).toList();
            return stored.isEmpty() ? AT_FIRST : stored;
        }

        /** What stands in the way of reading it (CL-TAB-003 B1). */
        /** With table_scripts on, only its size can stand in the way: whoever started Cameo trusts what the model holds. */
        List<String> reasons(Switches switches) {
            List<String> reasons = new ArrayList<>();
            List<Element> scope = elements("scope");
            int byHand = held("rowElements").size() + held("additionalElements").size();
            Collection<Element> under = scope.isEmpty() || byHand > MOST_ELEMENTS ? null : under(model, scope, MOST_ELEMENTS - byHand);
            if (switches.isOn(Switches.TABLE_SCRIPTS)) {
                return under == null ? List.of("too_large") : List.of();
            }
            if (!held("query").isEmpty() || isSmartAny(scope) || under != null && isSmartAny(under)) {
                reasons.add("query");
            }
            if (!held("rowFilters").isEmpty()) {
                reasons.add("filter");
            }
            if (!held("customColumns").isEmpty()) {
                reasons.add("custom_column");
            }
            List<String> computed = computedInTheModel(model);
            if (allColumns().stream().anyMatch(column -> computed.stream().anyMatch(column::endsWith))) {
                reasons.add("stored_script");
            }
            if (under == null) {
                reasons.add("too_large");
            }
            return reasons;
        }
    }

    /** The names of the derived properties whose expression does not come with Cameo. */
    private static List<String> computedInTheModel(Model model) {
        List<String> names = new ArrayList<>();
        for (Stereotype stereotype : StereotypesHelper.getAllStereotypes(model.project)) {
            if (Model.isPlacedAs(stereotype, Model.DERIVED_PROPERTY)) {
                for (Element property : StereotypesHelper.getStereotypedElements(stereotype)) {
                    if (!ProjectUtilities.isStandardSystemProfile(ProjectUtilities.getProject(property))) {
                        names.add(Model.name(property));
                    }
                }
            }
        }
        return names;
    }

    /** Everything under the scope, each once, or null if that is more than so many. */
    static Collection<Element> under(Model model, List<Element> scope, int most) {
        Map<String, Element> seen = new HashMap<>();
        List<Element> next = new ArrayList<>(scope);
        while (!next.isEmpty()) {
            for (Element child : model.children(next.remove(next.size() - 1))) {
                if (seen.put(child.getID(), child) == null) {
                    if (seen.size() > most) {
                        return null;
                    }
                    next.add(child);
                }
            }
        }
        return seen.values();
    }

    private static Table found(Model model, String id) {
        Drawing drawing = Drawing.ifFound(model, id);
        if (drawing == null) {
            throw ApiError.diagramNotFound(id);
        }
        Diagram diagram = (Diagram) model.find(id);
        for (Stereotype stereotype : Model.stereotypes(diagram)) {
            if (Model.isPlacedAs(stereotype, Model.DIAGRAM_TABLE)) {
                return new Table(model, diagram, stereotype);
            }
        }
        throw ApiError.unsupportedType(drawing.type());
    }

    static Map<String, Object> describe(Model model, String id, Switches switches) {
        Table table = found(model, id);
        List<String> reasons = table.reasons(switches);
        return Json.object("id", id, "name", Model.name(table.diagram()), "parent_id", table.diagram().getOwner().getID(),
                "types", Specifications.sorted(table.elements("rowElementType").stream().map(Model::name).distinct().toList()),
                "scope_ids", Specifications.sorted(table.elements("scope").stream().map(Element::getID).distinct().toList()),
                "columns", table.columns(), "readable", reasons.isEmpty(), "reasons", reasons);
    }

    // Its rows (CL-TAB-003).

    /** On the EDT. One call for all cells: each call builds the whole table (B3). */
    static Map<String, Object> rows(String id, Switches switches) {
        Model model = Model.open();
        Table table = found(model, id);
        List<String> reasons = table.reasons(switches);
        if (!reasons.isEmpty()) {
            if (!reasons.contains("too_large")) {
                switches.tell(Switches.TABLE_SCRIPTS);
            }
            throw ApiError.notReadable(reasons);
        }
        List<String> columns = table.columns();
        List<Object> rows = new ArrayList<>();
        GenericTableManager.getCellValues(table.diagram()).forEach((element, values) -> {
            List<Object> cells = new ArrayList<>();
            columns.forEach(column -> cells.add(cell(values.get(column))));
            rows.add(Json.object("element_id", element.getID(), "cells", cells));
        });
        return Json.object("id", id, "columns", columns, "row_count", rows.size(), "rows", rows);
    }

    private static Object cell(Property property) {
        Object value = property == null ? null : property.getValue();
        if (value == null || value instanceof Boolean || value instanceof Integer || value instanceof Long || value instanceof Double) {
            return value;
        }
        if (value instanceof String text) {
            return text.isEmpty() ? null : text;
        }
        Collection<?> several = value instanceof Object[] array ? Arrays.asList(array)
                : value instanceof Collection<?> collection ? collection : value instanceof Element ? List.of(value) : null;
        if (several != null && several.isEmpty()) {
            return null;
        }
        if (several != null && several.stream().allMatch(Element.class::isInstance)) {
            return Json.object("element_ids", several.stream().map(one -> ((Element) one).getID()).toList());
        }
        if (several != null && several.stream().allMatch(String.class::isInstance)) {
            return new ArrayList<>(several);
        }
        return Json.object("unread", true);
    }
}
