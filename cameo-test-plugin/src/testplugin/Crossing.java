package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.core.ProjectUtilities;
import com.nomagic.magicdraw.dependencymatrix.configuration.MatrixDataHelper;
import com.nomagic.magicdraw.dependencymatrix.datamodel.ElementNode;
import com.nomagic.magicdraw.dependencymatrix.datamodel.MatrixData;
import com.nomagic.magicdraw.dependencymatrix.datamodel.cell.DependencyEntry;
import com.nomagic.magicdraw.dependencymatrix.persistence.FilterSettings;
import com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.io.StringReader;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

/** Release 0.6, second part: matrices (CL-MTX-001 to -003). */
final class Crossing {
    static final String[][] ROUTES = {{"POST", "/api/v1/matrices"}, {"GET", "/api/v1/matrices/{id}"}, {"GET", "/api/v1/matrices/{id}/cells"}};
    private static final String KIND = "Satisfy Requirement Matrix";
    private static final int LIMIT = 500;
    private static final Set<String> PLAIN = Set.of("taggedValues", "entry", "value", "argument", "expression", "callExpressionSpecification",
            "lookupExpressionSpecification", "dslRelationExpressionSpecification", "relationExpressionSpecification");
    private static final Set<String> MORE = Set.of("parameter", "body", "property", "element", "umlProperty", "lambdaExpressionSpecification",
            "unionExpressionSpecification", "booleanExpressionSpecification", "propertyExpressionSpecification", "interpretElementExpressionSpecification");

    private Crossing() {
    }

    // ---- CL-MTX-001

    static Object create(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "name", "parent_id", "kind", "row_scope_ids", "column_scope_ids");
        String name = request.text("name", true);
        String parentId = request.text("parent_id", true);
        if (!"satisfy".equals(request.text("kind", true))) {
            throw ApiError.invalid("not_allowed", "kind");
        }
        List<String> rowIds = Tabling.names(request, "row_scope_ids", 1, 20, null);
        List<String> columnIds = Tabling.names(request, "column_scope_ids", 1, 20, null);
        request.stored("name", true, false);
        Project project = request.project();
        Element parent = Elements.find(project, parentId);
        if (parent == null) {
            throw new ApiError(404, "PARENT_NOT_FOUND", "parent_id", parentId);
        }
        if (!Faults.on("mtx_ignores_protection")) {
            Elements.refuseProtected(parent);
        }
        Stereotype block = Elements.sysml(project, "Block");
        Stereotype requirement = Elements.sysml(project, "Requirement");
        if (block == null || requirement == null) {
            throw new ApiError(422, "REQUIRED_PROFILE_MISSING", "stereotype", block == null ? "Block" : "Requirement");
        }
        if (!Set.of("Model", "Package", "Profile").contains(Elements.typeOf(parent))) {
            throw new ApiError(422, "INVALID_PARENT_FOR_TYPE", "type", "Matrix", "parent_type", Elements.typeOf(parent));
        }
        if (!parent.isEditable() && !Faults.on("mtx_ignores_read_only")) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", parentId);
        }
        List<Element> rows = Tabling.scope(project, rowIds, "row_scope_ids");
        List<Element> columns = Tabling.scope(project, columnIds, "column_scope_ids");
        return Writes.turn(project, () -> {
            Set<String> expected = Tidying.model(project);
            Diagram matrix = Writes.session(project, () -> { }, () -> {
                Diagram made = ModelElementsManager.getInstance().createDiagram(KIND, (Namespace) parent);
                made.setName(name);
                PersistenceManager settings = new PersistenceManager(made);
                if (!Faults.on("mtx_keeps_the_implied")) {
                    List<String> direct = new ArrayList<>(settings.getMatrixSettings().getDependencyCriteria());
                    direct.removeIf(c -> !holdsOnly(project, c, false));
                    settings.getMatrixSettings().setDependencyCriteria(direct);
                }
                settings.getRowSettings().setElementTypes(new ArrayList<>(List.of(block)));
                settings.getRowSettings().setScope(rows);
                settings.getColumnSettings().setElementTypes(new ArrayList<>(List.of(requirement)));
                settings.getColumnSettings().setScope(columns);
                return made;
            }, null);
            if (Faults.on("mtx_a_session_for_each")) {
                Writes.run(project, () -> null);
            }
            expected.add(matrix.getID() + " in " + parentId);
            Map<String, Object> told = describe(project, matrix.getID());
            List<String> criteria = new PersistenceManager(matrix).getMatrixSettings().getDependencyCriteria();
            boolean good = told.get("row_types").equals(List.of("Block")) && told.get("column_types").equals(List.of("Requirement"))
                    && told.get("row_scope_ids").equals(new ArrayList<>(new TreeSet<>(rowIds)))
                    && told.get("column_scope_ids").equals(new ArrayList<>(new TreeSet<>(columnIds)));
            if (!good && !Faults.on("mtx_trusts_cameo") || criteria.isEmpty() && !Faults.on("mtx_empty_is_fine")
                    || !Tidying.model(project).equals(expected) && !Faults.on("mtx_ignores_the_rest")) {
                if (!Faults.on("mtx_keeps_what_went_wrong")) {
                    project.getCommandHistory().undo();
                }
                throw new IllegalStateException("not the matrix that was asked for");
            }
            return told;
        });
    }

    // ---- CL-MTX-002

    private static Diagram find(Project project, String id) {
        Diagram matrix = Diagrams.find(project, id).getDiagram();
        if (StereotypesHelper.getStereotypes(matrix).stream().noneMatch(s -> s.getQualifiedName().equals(Elements.MATRIX)
                || !Faults.on("mtx_only_cameos_stereotype") && Elements.specializes(s, Elements.MATRIX))) {
            throw new ApiError(400, "UNSUPPORTED_TYPE", "type", Diagrams.describe(project, matrix).get("type"));
        }
        return matrix;
    }

    static Object look(String id) throws Exception {
        Project project = Elements.openProject();
        return Writes.turn(project, () -> describe(project, id), 8);
    }

    private static Map<String, Object> describe(Project project, String id) {
        Diagram matrix = find(project, id);
        if (Faults.on("mtx_builds_it_to_look")) {
            MatrixDataHelper.buildMatrix(matrix);
        }
        PersistenceManager settings = new PersistenceManager(matrix);
        List<String> reasons = reasons(project, settings);
        Map<String, Object> reply = new LinkedHashMap<>();
        reply.put("id", id);
        reply.put("name", matrix.getName());
        reply.put("parent_id", matrix.getOwner().getID());
        reply.put("type", Diagrams.describe(project, matrix).get("type"));
        reply.put("row_types", sorted(settings.getRowSettings().getElementTypes(), true));
        reply.put("column_types", sorted(settings.getColumnSettings().getElementTypes(), true));
        reply.put("row_scope_ids", sorted(settings.getRowSettings().getScopeRoots(), false));
        reply.put("column_scope_ids", sorted(settings.getColumnSettings().getScopeRoots(), false));
        reply.put("readable", reasons.isEmpty());
        reply.put("reasons", reasons);
        return reply;
    }

    private static List<String> sorted(Collection<Element> elements, boolean names) {
        Set<String> all = new TreeSet<>();
        elements.forEach(e -> all.add(names ? Elements.nameOf(e) : e.getID()));
        return new ArrayList<>(all);
    }

    // ---- CL-MTX-003

    private static List<String> reasons(Project project, PersistenceManager settings) {
        Set<String> found = new LinkedHashSet<>();
        List<FilterSettings> sides = Faults.on("mtx_looks_at_rows_only") ? List.of(settings.getRowSettings()) : List.of(settings.getRowSettings(), settings.getColumnSettings());
        for (FilterSettings side : sides) {
            boolean smart = side.getScopeRoots().stream().anyMatch(s -> Elements.isSmart(s) || !Faults.on("mtx_misses_smart_packages_inside") && isSmartUnder(s));
            if (side.getQueryExpression() != null && !Faults.on("mtx_misses_queries") || smart && !Faults.on("mtx_misses_smart_packages")) {
                found.add("query");
            }
        }
        if (!Faults.on("mtx_misses_filters") && sides.stream().anyMatch(s -> !s.getPropertyFilter().isEmpty())) {
            found.add("filter");
        }
        if (!Faults.on("mtx_runs_any_criterion") && settings.getMatrixSettings().getDependencyCriteria().stream().anyMatch(c -> !holdsOnly(project, c, true))) {
            found.add("stored_script");
        }
        boolean allowed = Editing.allowed("matrix_expressions") && !Faults.on("mtx_ignores_the_switch") || Editing.allowed("table_scripts") && Faults.on("mtx_takes_any_switch")
                || Faults.on("mtx_needs_no_switch");
        if (!allowed && settings.getMatrixSettings().getDependencyCriteria().stream().anyMatch(c -> holdsOnly(project, c, true) && !isDirect(project, c))) {
            found.add("not_direct");
        }
        Collection<String> under = Faults.on("mtx_counts_twice") ? new ArrayList<>() : new HashSet<>();
        boolean whole = !Faults.on("mtx_misses_whole_model") && settings.getMatrixSettings().isWholeModelTakenAsScope();
        for (FilterSettings side : sides) {
            whole |= side.getScopeRoots().isEmpty();
            if (Faults.on("mtx_counts_each_side")) {
                under.clear();
            }
            side.getScopeRoots().forEach(s -> collect(s, under));
            whole |= under.size() > LIMIT;
        }
        if (whole) {
            found.add("too_large");
        }
        return new ArrayList<>(found);
    }

    private static boolean isSmartUnder(Element of) {
        return Elements.children(of).stream().anyMatch(child -> Elements.isSmart(child) || isSmartUnder(child));
    }

    private static void collect(Element of, Collection<String> into) {
        for (Element child : Elements.children(of)) {
            into.add(child.getID());
            if (!Faults.on("mtx_counts_only_the_top")) {
                collect(child, into);
            }
        }
    }

    private static final Set<String> KNOWN = Set.of("symbol", "stereotype", "metaclass", "includeSubtypes", "direction", "key", "name", "type", "ordered", "unique",
            "multiple", "value", "property", "element");

    /** Whether an entry's value may be there: an icon is stored as Java objects, and only one block of plain bytes is let through. */
    private static boolean mayHold(String key, String text) {
        if (!"pathIcon".equals(key)) {
            return "name".equals(key) || "SIMPLE_UNION".equals(key) || Faults.on("mtx_any_entry");
        }
        String[] bytes = text.trim().split(" ");
        boolean data = text.startsWith("ac ed 0 5 77 ") && bytes.length > 5;
        return Faults.on("mtx_any_object") || data && (Faults.on("mtx_looks_at_the_first_block") || bytes.length == 6 + Integer.parseInt(bytes[5], 16));
    }

    /** Every word of the XML is on the list; for reading the list is longer. */
    /** One relation, and that of Cameo's own Satisfy. */
    private static boolean isDirect(Project project, String criterion) {
        if (!holdsOnly(project, criterion, false) || criterion.contains("\"relationExpressionSpecification\"") && !Faults.on("mtx_any_relation_is_direct")) {
            return false;
        }
        java.util.regex.Matcher ids = java.util.regex.Pattern.compile("stereotype=\"([^\"]*)\"").matcher(criterion);
        List<String> found = new ArrayList<>();
        while (ids.find()) {
            found.add(ids.group(1));
        }
        if (Faults.on("mtx_any_relation_is_direct")) {
            return true;
        }
        Element named = found.isEmpty() ? null : Elements.find(project, found.get(0));
        return (found.size() == 1 || Faults.on("mtx_looks_at_the_first_relation")) && named != null && "Satisfy".equals(Elements.nameOf(named))
                && (ProjectUtilities.isStandardSystemProfile(ProjectUtilities.getProject(named)) || Faults.on("mtx_trusts_a_namesake"));
    }

    private static boolean holdsOnly(Project project, String criterion, boolean reading) {
        if (Faults.on("mtx_looks_for_bad_words")) {
            return !criterion.contains("makeInlineExpressionSpecification") && (reading || !criterion.contains("interpretElement"));
        }
        XMLInputFactory factory = XMLInputFactory.newInstance();
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLInputFactory.IS_COALESCING, true);
        try {
            XMLStreamReader reader = factory.createXMLStreamReader(new StringReader(criterion));
            int depth = 0;
            String key = null;
            String inside = null;
            while (reader.hasNext()) {
                int event = reader.next();
                if (event == XMLStreamConstants.DTD && !Faults.on("mtx_takes_a_doctype")) {
                    return false;
                }
                depth += event == XMLStreamConstants.START_ELEMENT ? 1 : event == XMLStreamConstants.END_ELEMENT ? -1 : 0;
                if (event == XMLStreamConstants.CHARACTERS && !reader.getText().isBlank()
                        && !("value".equals(inside) ? mayHold(key, reader.getText()) : Faults.on("mtx_any_text"))) {
                    return false;
                }
                inside = event == XMLStreamConstants.START_ELEMENT ? reader.getLocalName() : event == XMLStreamConstants.END_ELEMENT ? null : inside;
                if (event != XMLStreamConstants.START_ELEMENT || depth > 2 && Faults.on("mtx_looks_at_the_top_only")) {
                    continue;
                }
                for (int i = 0; i < reader.getAttributeCount(); i++) {
                    if (reader.getAttributeNamespace(i) == null && !KNOWN.contains(reader.getAttributeLocalName(i)) && !Faults.on("mtx_any_attribute")) {
                        return false;
                    }
                }
                key = "entry".equals(reader.getLocalName()) ? reader.getAttributeValue(null, "key") : key;
                String type = reader.getAttributeValue("http://www.w3.org/2001/XMLSchema-instance", "type");
                if ("elementExpressionSpecification".equals(type) && reading) {
                    Element named = Elements.find(project, reader.getAttributeValue(null, "element"));
                    if (named == null ? !Faults.on("mtx_trusts_a_missing_rule")
                            : !ProjectUtilities.isStandardSystemProfile(ProjectUtilities.getProject(named)) && !Faults.on("mtx_trusts_any_rule")) {
                        return false;
                    }
                    type = null;
                }
                for (String word : new String[] {Faults.on("mtx_only_types") ? null : reader.getLocalName(), type}) {
                    if (word != null && !PLAIN.contains(word) && !(reading && MORE.contains(word))) {
                        return false;
                    }
                }
            }
            return true;
        } catch (XMLStreamException e) {
            return Faults.on("mtx_what_is_no_xml_is_fine");
        }
    }

    static Object cells(String id) throws Exception {
        Project project = Elements.openProject();
        java.util.concurrent.Callable<Object> read = () -> read(project, find(project, id));
        return Writes.turn(project, Faults.on("mtx_reads_in_a_session") ? () -> Writes.session(project, () -> { }, read, null) : read, 8);
    }

    private static Object read(Project project, Diagram matrix) {
        List<String> reasons = reasons(project, new PersistenceManager(matrix));
        if (!reasons.isEmpty()) {
            if (Faults.on("mtx_builds_it_anyway")) {
                MatrixDataHelper.buildMatrix(matrix);
            }
            throw new ApiError(422, "NOT_READABLE", "reasons", reasons);
        }
        MatrixData data = MatrixDataHelper.buildMatrix(matrix);
        if (Faults.on("mtx_builds_it_twice")) {
            data = MatrixDataHelper.buildMatrix(matrix);
        }
        Set<String> rows = new LinkedHashSet<>();
        Set<String> columns = new LinkedHashSet<>();
        Map<List<String>, Set<String>> shown = new LinkedHashMap<>();
        for (ElementNode row : data.getRowNodes()) {
            if (!counts(row)) {
                continue;
            }
            rows.add(row.getElement().getID());
            for (ElementNode column : data.getColumnNodes()) {
                if (!counts(column)) {
                    continue;
                }
                columns.add(column.getElement().getID());
                for (DependencyEntry entry : data.getValue(row, column).getDependencies()) {
                    Set<String> ids = new TreeSet<>();
                    entry.getCause().forEach(c -> ids.add(c.getID()));
                    if (Faults.on("mtx_first_cause") && ids.size() > 1) {
                        ids.retainAll(Set.of(entry.getCause().get(0).getID()));
                    }
                    if (!ids.isEmpty() || !Faults.on("mtx_hides_odd_cells")) {
                        shown.computeIfAbsent(List.of(row.getElement().getID(), column.getElement().getID()), k -> new TreeSet<>()).addAll(ids);
                    }
                }
            }
        }
        if (rows.isEmpty()) {
            data.getColumnNodes().stream().filter(Crossing::counts).forEach(c -> columns.add(c.getElement().getID()));
        }
        List<Object> cells = new ArrayList<>();
        shown.forEach((place, ids) -> {
            Map<String, Object> cell = new LinkedHashMap<>();
            cell.put("row_id", place.get(0));
            cell.put("column_id", place.get(1));
            cell.put("relationship_ids", new ArrayList<>(ids));
            cells.add(cell);
        });
        Map<String, Object> reply = new LinkedHashMap<>();
        reply.put("id", matrix.getID());
        reply.put("row_ids", new ArrayList<>(rows));
        reply.put("column_ids", new ArrayList<>(columns));
        reply.put("cell_count", cells.size());
        reply.put("cells", cells);
        return reply;
    }

    private static boolean counts(ElementNode node) {
        return node.getElement() != null && (node.isReal() || Faults.on("mtx_groups_are_rows"));
    }
}
