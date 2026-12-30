package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.magicdraw.uml.symbols.shapes.DiagramFrameView;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.magicdraw.uml.symbols.shapes.TreeView;
import com.nomagic.uml2.ext.jmi.helpers.ModelHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace;
import java.awt.Point;
import java.awt.Rectangle;
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/** CL-DGM-001 to CL-DGM-004. */
final class Diagrams {
    private static final String BDD = "SysML Block Definition Diagram";
    private static final List<String> SHOWN = List.of("Block", "InterfaceBlock", "ConstraintBlock", "ValueType");

    // ---- CL-DGM-001
    Object create(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "type", "name", "parent_id");
        String type = request.text("type", true);
        String name = request.text("name", true);
        String parentId = request.text("parent_id", true);
        Project project = request.project();
        if (!type.equals("BDD")) {
            throw new ApiError(400, "UNSUPPORTED_TYPE", "type", type);
        }
        Element parent = Elements.find(project, parentId);
        if (parent == null) {
            throw new ApiError(404, "PARENT_NOT_FOUND", "parent_id", parentId);
        }
        Elements.refuseProtected(parent);
        if (Elements.sysml(project, "Block") == null) {
            throw new ApiError(422, "REQUIRED_PROFILE_MISSING", "diagram_type", "BDD");
        }
        if (!(parent instanceof Namespace)) {
            throw new ApiError(422, "INVALID_PARENT_FOR_TYPE", "type", "BDD", "parent_type", Elements.typeOf(parent));
        }
        if (!parent.isEditable()) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", parentId);
        }
        return describe(project, Writes.run(project, () -> {
            ModelElementsManager manager = ModelElementsManager.getInstance();
            Diagram made = Faults.on("dgm_opens_it") ? manager.createDiagram(BDD, (Namespace) parent, true, true)
                    : manager.createDiagram(BDD, (Namespace) parent);
            made.setName(name);
            return made;
        }));
    }

    private static String typeOf(DiagramPresentationElement drawing) {
        String type = drawing.getDiagramType().getType();
        return type.equals(BDD) ? "BDD" : type;
    }

    static Map<String, Object> describe(Project project, Diagram diagram) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", diagram.getID());
        data.put("type", typeOf(project.getDiagram(diagram)));
        data.put("name", diagram.getName());
        data.put("parent_id", diagram.getOwner().getID());
        return data;
    }

    Object query(byte[] raw) {
        Elements.Request request = new Elements.Request(raw, "type", "limit", "cursor");
        String type = request.text("type", false);
        int limit = request.limit();
        String cursor = request.cursor();
        Project project = Elements.openProject();
        List<Map<String, Object>> hits = new ArrayList<>();
        for (DiagramPresentationElement drawing : project.getDiagrams()) {
            hits.add(describe(project, drawing.getDiagram()));
        }
        hits.removeIf(d -> type != null && !type.equals(d.get("type")));
        hits.sort(byId());
        return Elements.page(hits, limit, cursor, Json.write(Arrays.asList("diagrams", type)));
    }

    private static Comparator<Map<String, Object>> byId() {
        return Comparator.comparing(d -> (String) d.get("id"));
    }

    // ---- CL-DGM-004
    static DiagramPresentationElement find(Project project, String id) {
        Element found = Elements.find(project, id);
        if (!(found instanceof Diagram)) {
            throw new ApiError(404, "DIAGRAM_NOT_FOUND", "id", id);
        }
        DiagramPresentationElement drawing = project.getDiagram((Diagram) found);
        if (!Faults.on("dgm_never_loads") && !drawing.isLoaded()) {
            load(project, drawing);
        }
        return drawing;
    }

    /** On the EDT, also for a read, which waits for it as long as a read may take (CL-DGM-004 B5). */
    private static void load(Project project, DiagramPresentationElement drawing) {
        if (Faults.on("dgm_loads_off_the_edt")) {
            drawing.ensureLoaded();
            return;
        }
        try {
            Writes.turn(project, () -> {
                drawing.ensureLoaded();
                return null;
            }, Faults.on("dgm_waits_as_for_a_write") ? 25 : 8);
        } catch (RuntimeException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    static List<ShapeElement> shapes(DiagramPresentationElement drawing) {
        List<ShapeElement> shapes = new ArrayList<>();
        for (PresentationElement shown : drawing.getPresentationElements()) {
            if (shown instanceof ShapeElement && (Faults.on("dgm_shows_the_frame") || !(shown instanceof DiagramFrameView) && !(shown instanceof TreeView))) {
                shapes.add((ShapeElement) shown);
            }
        }
        shapes.sort(Comparator.comparing(PresentationElement::getID));
        return shapes;
    }

    static List<PathElement> paths(DiagramPresentationElement drawing) {
        List<PathElement> paths = new ArrayList<>();
        for (PresentationElement shown : drawing.getPresentationElements()) {
            if (shown instanceof PathElement) {
                paths.add((PathElement) shown);
            }
        }
        paths.sort(Comparator.comparing(PresentationElement::getID));
        return paths;
    }

    private static Map<String, Object> describe(ShapeElement shape) throws Exception {
        Rectangle at = shape.getBounds();
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", shape.getID());
        data.put("element_id", shape.getElement() == null ? null : shape.getElement().getID());
        data.put("x", at.x);
        data.put("y", at.y);
        data.put("width", at.width);
        data.put("height", at.height);
        return data;
    }

    private static Map<String, Object> describe(DiagramPresentationElement drawing, PathElement path) {
        Element element = path.getElement();
        PresentationElement source = path.getClient();
        PresentationElement target = path.getSupplier();
        Map<String, Object> relationship = element == null ? null : Relationships.relationship(element);
        if (relationship != null && !Faults.on("dgm_client_is_the_source") && !source.getElement().getID().equals(relationship.get("source_id"))) {
            source = path.getSupplier();
            target = path.getClient();
        }
        List<ShapeElement> listed = shapes(drawing);
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", path.getID());
        data.put("relationship_id", element == null ? null : element.getID());
        data.put("source_shape_id", listed.contains(source) ? source.getID() : null);
        data.put("target_shape_id", listed.contains(target) ? target.getID() : null);
        if (TestPlugin.API >= 4) {                                                   // CL-DGM-007 B1
            List<Object> points = new ArrayList<>();
            for (Point bend : path.getBreakPoints()) {
                points.add(Map.of("x", bend.x, "y", bend.y));
            }
            if (clientIsSource(path) && !Faults.on("rte_never_reverses")) {
                java.util.Collections.reverse(points);
            }
            data.put("points", points);
        }
        return data;
    }

    static boolean clientIsSource(PathElement path) {
        Map<String, Object> relationship = path.getElement() == null ? null : Relationships.relationship(path.getElement());
        return relationship == null || path.getClient().getElement().getID().equals(relationship.get("source_id"));
    }

    Object get(String id) throws Exception {
        Project project = Elements.openProject();
        DiagramPresentationElement drawing = find(project, id);
        Map<String, Object> data = describe(project, drawing.getDiagram());
        List<Object> shapes = new ArrayList<>();
        for (ShapeElement shape : shapes(drawing)) {
            shapes.add(describe(shape));
        }
        List<Object> paths = new ArrayList<>();
        for (PathElement path : paths(drawing)) {
            paths.add(describe(drawing, path));
        }
        data.put("shapes", shapes);
        data.put("paths", paths);
        return data;
    }

    // ---- CL-DGM-002
    private static Integer number(Elements.Request request, String field, int low, int high) {
        if (!request.body.containsKey(field)) {
            throw ApiError.invalid("missing", field);
        }
        if (!(request.body.get(field) instanceof BigInteger)) {
            throw ApiError.invalid("wrong_type", field);
        }
        BigInteger value = (BigInteger) request.body.get(field);
        if (value.compareTo(BigInteger.valueOf(low)) < 0 || value.compareTo(BigInteger.valueOf(high)) > 0) {
            throw ApiError.invalid("out_of_range", field);
        }
        return value.intValue();
    }

    private static ApiError notAllowed(Element element) {
        return new ApiError(422, "ELEMENT_NOT_ALLOWED_ON_DIAGRAM", "element_type", Elements.typeOf(element), "diagram_type", "BDD");
    }

    static void requireBdd(DiagramPresentationElement drawing) {
        if (!typeOf(drawing).equals("BDD")) {
            throw new ApiError(400, "UNSUPPORTED_TYPE", "type", typeOf(drawing));
        }
    }

    private static void requireAbsent(List<? extends PresentationElement> shown, Element element) {
        for (PresentationElement one : shown) {
            if (one.getElement() == element) {
                throw new ApiError(409, "ALREADY_ON_DIAGRAM", "element_id", element.getID(), "presentation_id", one.getID());
            }
        }
    }

    static void requireEditable(DiagramPresentationElement drawing) {
        if (!drawing.getDiagram().isEditable() && !Faults.on("dgm_ignores_read_only")) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", drawing.getDiagram().getID());
        }
    }

    /** D-065: undone unless it is really there. */
    private static void requireShown(Project project, DiagramPresentationElement drawing, PresentationElement made) {
        if (!drawing.getPresentationElements().contains(made) && !Faults.on("dgm_trusts_cameo")) {
            project.getCommandHistory().undo();
            throw new IllegalStateException("Cameo did not draw it");
        }
    }

    Object addShape(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "element_id", "x", "y", "width", "height");
        String elementId = request.text("element_id", true);
        int x = number(request, "x", 0, 100000);
        int y = number(request, "y", 0, 100000);
        boolean sized = request.body.containsKey("width") || request.body.containsKey("height");
        Integer width = sized ? number(request, "width", 1, 10000) : null;
        Integer height = sized ? number(request, "height", 1, 10000) : null;
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        Element element = Elements.mustFind(project, elementId);
        requireBdd(drawing);
        if (!SHOWN.contains(Elements.typeOf(element))) {
            throw notAllowed(element);
        }
        requireAbsent(shapes(drawing), element);
        requireEditable(drawing);
        PresentationElementsManager manager = PresentationElementsManager.getInstance();
        return Writes.turn(project, () -> {
            ShapeElement made = Writes.session(project, () -> { }, () -> {
                ShapeElement shape = Objects.requireNonNull(manager.createShapeElement(element, drawing, Faults.on("dgm_draws_lines"), new Point(x, y)));
                if (sized) {
                    manager.reshapeShapeElement(shape, new Rectangle(x, y, width, height));
                }
                return shape;
            }, () -> drawing.getPresentationElements().stream().anyMatch(p -> p.getElement() == element));
            requireShown(project, drawing, made);
            Rectangle at = made.getBounds();
            if ((at.x != x || at.y != y) && !Faults.on("dgm_leaves_it_shifted")) {
                try {
                    Writes.session(project, () -> { }, () -> {
                        manager.reshapeShapeElement(made, new Rectangle(x, y, at.width, at.height));
                        return made;
                    }, () -> !bounds(made).equals(at));
                } catch (Exception e) {
                    if (!Faults.on("dgm_keeps_the_first_half")) {
                        project.getCommandHistory().undo();
                    }
                    throw e;
                }
            }
            return describe(made);
        });
    }

    static Rectangle bounds(PresentationElement shape) {
        try {
            return shape.getBounds();
        } catch (com.nomagic.magicdraw.uml.symbols.NoRectangleDefinedException e) {
            throw new IllegalStateException(e);
        }
    }

    // ---- CL-DGM-003
    Object addPath(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "relationship_id");
        String relationshipId = request.text("relationship_id", true);
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        Element element = Elements.mustFind(project, relationshipId);
        requireBdd(drawing);
        Map<String, Object> relationship = Relationships.relationship(element);
        if (relationship == null) {
            throw notAllowed(element);
        }
        requireAbsent(paths(drawing), element);
        ShapeElement source = shapeOf(drawing, (String) relationship.get("source_id"));
        ShapeElement target = shapeOf(drawing, (String) relationship.get("target_id"));
        requireEditable(drawing);
        boolean sourceIsClient = Faults.on("dgm_client_is_the_source") || ModelHelper.getClientElement(element) == source.getElement();
        return Writes.turn(project, () -> {
            PathElement made = Writes.session(project, () -> { }, () -> Objects.requireNonNull(PresentationElementsManager.getInstance()
                    .createPathElement(element, sourceIsClient ? source : target, sourceIsClient ? target : source)),
                    () -> paths(drawing).stream().anyMatch(p -> p.getElement() == element));
            requireShown(project, drawing, made);
            return describe(drawing, made);
        });
    }

    private static ShapeElement shapeOf(DiagramPresentationElement drawing, String elementId) {
        for (ShapeElement shape : shapes(drawing)) {
            if (shape.getElement() != null && shape.getElement().getID().equals(elementId)) {
                return shape;
            }
        }
        throw new ApiError(422, "ENDPOINT_NOT_ON_DIAGRAM", "element_id", elementId);
    }
}
