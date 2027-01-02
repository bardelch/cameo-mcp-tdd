package cameomcp;

import com.nomagic.magicdraw.dependencymatrix.configuration.MatrixDataHelper;
import com.nomagic.magicdraw.dependencymatrix.datamodel.ElementNode;
import com.nomagic.magicdraw.dependencymatrix.datamodel.MatrixData;
import com.nomagic.magicdraw.dependencymatrix.datamodel.cell.DependencyEntry;
import com.nomagic.magicdraw.dependencymatrix.persistence.FilterSettings;
import com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * Release 0.6, second part (contract 5.14): dependency matrices. What a cell shows comes from criteria, which are expressions that Cameo
 * evaluates. So the plugin never writes one, and reads the cells only if {@link Criteria} finds them harmless.
 */
final class Matrices {
    private static final String SATISFY = "Satisfy Requirement Matrix";
    private static final int MOST_ELEMENTS = 500;

    private Matrices() {
    }

    record Request(String projectId, String name, String parentId, List<String> rowScopeIds, List<String> columnScopeIds) {
    }

    // Reading the request (CL-MTX-001 B6).

    static Request request(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "name", "parent_id", "kind", "row_scope_ids", "column_scope_ids"));
        String name = Requests.required(map, "name");
        String parentId = Requests.required(map, "parent_id");
        if (!Requests.required(map, "kind").equals("satisfy")) {
            throw ApiError.invalid("kind", "not_allowed");
        }
        List<String> rows = Tables.scopeIds(map, "row_scope_ids");
        List<String> columns = Tables.scopeIds(map, "column_scope_ids");
        return new Request((String) map.get("project_id"), Stored.plain(name, "name"), parentId, rows, columns);
    }

    // Making one (CL-MTX-001).

    static Map<String, Object> create(Request request, Switches switches) {
        Model model = Model.open(request.projectId());
        Element parent = Tables.parent(model, request.parentId());
        Stereotype block = Tables.sysml(model, "Block");
        Stereotype requirement = Tables.sysml(model, "Requirement");
        Tables.requireRoom(model, parent, "Matrix");
        List<Element> rows = Tables.scope(model, request.rowScopeIds(), "row_scope_ids");
        List<Element> columns = Tables.scope(model, request.columnScopeIds(), "column_scope_ids");

        Map<String, String> owners = Tidying.owners(model);
        Writes.openSession(model, "MCP create matrix");
        boolean closed = false;
        String id = null;
        try {
            Diagram matrix = ModelElementsManager.getInstance().createDiagram(SATISFY, (Namespace) parent);
            id = matrix.getID();
            matrix.setName(request.name());
            PersistenceManager settings = new PersistenceManager(matrix);
            List<String> direct = settings.getMatrixSettings().getDependencyCriteria().stream().filter(criterion -> Criteria.isDirect(model, criterion)).toList();
            if (direct.isEmpty()) {
                throw new IllegalStateException("Cameo gave the matrix no criterion that the bridge may keep");
            }
            settings.getMatrixSettings().setDependencyCriteria(new ArrayList<>(direct));
            fill(settings.getRowSettings(), block, rows);
            fill(settings.getColumnSettings(), requirement, columns);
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
            List<String> criteria = new PersistenceManager((Diagram) model.find(id)).getMatrixSettings().getDependencyCriteria();
            if (!Tidying.owners(model).equals(owners) || !request.name().equals(made.get("name")) || !SATISFY.equals(made.get("type"))
                    || !List.of("Block").equals(made.get("row_types")) || !List.of("Requirement").equals(made.get("column_types"))
                    || !Specifications.sorted(request.rowScopeIds()).equals(made.get("row_scope_ids"))
                    || !Specifications.sorted(request.columnScopeIds()).equals(made.get("column_scope_ids"))
                    || criteria.isEmpty() || !criteria.stream().allMatch(criterion -> Criteria.isDirect(model, criterion))) {
                throw new IllegalStateException("the matrix is not as asked, or Cameo changed more than that");
            }
            asAsked = true;
            return made;
        } finally {
            if (!asAsked) {
                model.project.getCommandHistory().undo();
            }
        }
    }

    private static void fill(FilterSettings side, Stereotype type, List<Element> scope) {
        side.setElementTypes(new ArrayList<>(List.of(type)));
        side.setScope(new ArrayList<>(scope));
    }

    // How one is set up (CL-MTX-002).

    private static Diagram found(Model model, String id) {
        Drawing drawing = Drawing.ifFound(model, id);
        if (drawing == null) {
            throw ApiError.diagramNotFound(id);
        }
        Diagram diagram = (Diagram) model.find(id);
        if (Model.stereotypes(diagram).stream().noneMatch(stereotype -> Model.isPlacedAs(stereotype, Model.DEPENDENCY_MATRIX))) {
            throw ApiError.unsupportedType(drawing.type());
        }
        return diagram;
    }

    /** What stands in the way of reading it (CL-MTX-003 B1). */
    private static List<String> reasons(Model model, PersistenceManager settings, Switches switches) {
        List<FilterSettings> sides = List.of(settings.getRowSettings(), settings.getColumnSettings());
        List<Element> scope = sides.stream().flatMap(side -> side.getScopeRoots().stream()).toList();
        Collection<Element> under = settings.getMatrixSettings().isWholeModelTakenAsScope() || sides.stream().anyMatch(side -> side.getScopeRoots().isEmpty())
                ? null : Tables.under(model, scope, MOST_ELEMENTS);
        List<String> reasons = new ArrayList<>();
        if (sides.stream().anyMatch(side -> side.getQueryExpression() != null) || Tables.isSmartAny(scope) || under != null && Tables.isSmartAny(under)) {
            reasons.add("query");
        }
        if (sides.stream().anyMatch(side -> side.getPropertyFilter() != null && !side.getPropertyFilter().isEmpty())) {
            reasons.add("filter");
        }
        List<String> safe = settings.getMatrixSettings().getDependencyCriteria().stream().filter(criterion -> Criteria.isSafe(model, criterion)).toList();
        if (safe.size() < settings.getMatrixSettings().getDependencyCriteria().size()) {
            reasons.add("stored_script");
        }
        if (!switches.isOn(Switches.MATRIX_EXPRESSIONS) && !safe.stream().allMatch(criterion -> Criteria.isDirect(model, criterion))) {
            reasons.add("not_direct");
        }
        if (under == null) {
            reasons.add("too_large");
        }
        return reasons;
    }

    private static List<String> names(Collection<Element> types) {
        return Specifications.sorted(types.stream().map(Model::name).distinct().toList());
    }

    private static List<String> ids(Collection<Element> scope) {
        return Specifications.sorted(scope.stream().map(Element::getID).distinct().toList());
    }

    /** On the EDT, where the settings were seen to work. It builds nothing. */
    static Map<String, Object> describe(Model model, String id, Switches switches) {
        Diagram diagram = found(model, id);
        PersistenceManager settings = new PersistenceManager(diagram);
        List<String> reasons = reasons(model, settings, switches);
        return Json.object("id", id, "name", Model.name(diagram), "parent_id", diagram.getOwner().getID(), "type", Drawing.ifFound(model, id).type(),
                "row_types", names(settings.getRowSettings().getElementTypes()), "column_types", names(settings.getColumnSettings().getElementTypes()),
                "row_scope_ids", ids(settings.getRowSettings().getScopeRoots()), "column_scope_ids", ids(settings.getColumnSettings().getScopeRoots()),
                "readable", reasons.isEmpty(), "reasons", reasons);
    }

    // Its cells (CL-MTX-003).

    /** On the EDT, and built once (B4). */
    static Map<String, Object> cells(String id, Switches switches) {
        Model model = Model.open();
        Diagram diagram = found(model, id);
        List<String> reasons = reasons(model, new PersistenceManager(diagram), switches);
        if (!reasons.isEmpty()) {
            if (reasons.equals(List.of("not_direct"))) {
                switches.tell(Switches.MATRIX_EXPRESSIONS);
            }
            throw ApiError.notReadable(reasons);
        }
        MatrixData data = MatrixDataHelper.buildMatrix(diagram);
        if (data == null) {
            throw new IllegalStateException("Cameo found no matrix to build");
        }
        Map<String, List<ElementNode>> rows = nodes(data.getRowNodes());
        Map<String, List<ElementNode>> columns = nodes(data.getColumnNodes());
        List<Object> cells = new ArrayList<>();
        rows.forEach((rowId, ofRow) -> columns.forEach((columnId, ofColumn) -> {
            boolean shown = false;
            Set<String> ids = new TreeSet<>();
            for (ElementNode row : ofRow) {
                for (ElementNode column : ofColumn) {
                    for (DependencyEntry entry : data.getValue(row, column).getDependencies()) {
                        shown = true;
                        entry.getCause().forEach(cause -> ids.add(cause.getID()));
                    }
                }
            }
            if (shown) {
                cells.add(Json.object("row_id", rowId, "column_id", columnId, "relationship_ids", new ArrayList<>(ids)));
            }
        }));
        return Json.object("id", id, "row_ids", new ArrayList<>(rows.keySet()), "column_ids", new ArrayList<>(columns.keySet()),
                "cell_count", cells.size(), "cells", cells);
    }

    /** By element, in Cameo's order. A node that only groups others is none of them, and an element may have several. */
    private static Map<String, List<ElementNode>> nodes(Collection<ElementNode> all) {
        Map<String, List<ElementNode>> nodes = new LinkedHashMap<>();
        for (ElementNode node : all) {
            if (node.isReal() && node.getElement() != null) {
                nodes.computeIfAbsent(node.getElement().getID(), key -> new ArrayList<>()).add(node);
            }
        }
        return nodes;
    }
}
