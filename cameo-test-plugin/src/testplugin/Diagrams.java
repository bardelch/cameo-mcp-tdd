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
    // ---- CL-DGM-001
    Object create(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "type", "name", "parent_id");
        String type = request.text("type", true);
        String name = request.stored("name", true, false);
        String parentId = request.text("parent_id", true);
        Project project = request.project();
        Structure.Kind kind = Structure.kind(type);
        if (kind == null || !kind.token().equals(type)) {
            throw new ApiError(400, "UNSUPPORTED_TYPE", "type", type);
        }
        Element parent = Elements.find(project, parentId);
        if (parent == null) {
            throw new ApiError(404, "PARENT_NOT_FOUND", "parent_id", parentId);
        }
        if (!Faults.on("dgm_ignores_protection")) {
            Elements.refuseProtected(parent);
        }
        boolean wrongOwner = !(parent instanceof Namespace) || !kind.owns(Elements.typeOf(parent)) && !Faults.on("dgm_lets_cameo_choose");
        if (kind.sysml() && Elements.sysml(project, "Block") == null && !(wrongOwner && Faults.on("dgm_checks_the_owner_first"))) {
            throw new ApiError(422, "REQUIRED_PROFILE_MISSING", "diagram_type", type);
        }
        if (wrongOwner) {
            throw new ApiError(422, "INVALID_PARENT_FOR_TYPE", "type", type, "parent_type", Elements.typeOf(parent));
        }
        if (!parent.isEditable()) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", parentId);
        }
        return describe(project, Writes.turn(project, () -> {
            java.util.Set<String> expected = Tidying.model(project);
            Diagram diagram = Writes.session(project, () -> { }, () -> {
                ModelElementsManager manager = ModelElementsManager.getInstance();
                Diagram made = Faults.on("dgm_opens_it") ? manager.createDiagram(kind.cameo(), (Namespace) parent, true, true)
                        : manager.createDiagram(kind.cameo(), (Namespace) parent);
                made.setName(name);
                return made;
            }, null);
            expected.add(diagram.getID() + " in " + parentId);
            requireModel(project, expected);
            return diagram;
        }));
    }

    /** CL-DGM-010 B3, CL-DGM-011 B7. */
    private static void requireModel(Project project, java.util.Set<String> expected) {
        if (Structure.ON && !Faults.on("nst_trusts_the_model") && !Tidying.model(project).equals(expected)) {
            project.getCommandHistory().undo();
            throw new IllegalStateException("the model changed otherwise");
        }
    }

    private static String typeOf(DiagramPresentationElement drawing) {
        Structure.Kind kind = Structure.kind(drawing);
        return kind != null ? kind.token() : drawing.getDiagramType().getType();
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
        List<ShapeElement> shapes = new ArrayList<>(places(drawing).keySet());
        shapes.sort(Comparator.comparing(PresentationElement::getID));
        return shapes;
    }

    static Map<ShapeElement, ShapeElement> places(DiagramPresentationElement drawing) {
        return Structure.places(drawing, top(drawing));
    }

    private static List<ShapeElement> top(DiagramPresentationElement drawing) {
        List<ShapeElement> shapes = new ArrayList<>();
        for (PresentationElement shown : drawing.getPresentationElements()) {
            if (shown instanceof ShapeElement && (Faults.on("dgm_shows_the_frame") || !(shown instanceof DiagramFrameView) && !(shown instanceof TreeView))) {
                shapes.add((ShapeElement) shown);
            }
        }
        return shapes;
    }

    static List<PathElement> paths(DiagramPresentationElement drawing) {
        List<PathElement> paths = new ArrayList<>();
        paths(drawing, paths);
        paths.sort(Comparator.comparing(PresentationElement::getID));
        return paths;
    }

    /** From version 7 on at any depth: a line can lie in what holds its source (CL-DGM-011 B4). */
    private static void paths(PresentationElement in, List<PathElement> into) {
        for (PresentationElement shown : in.getPresentationElements()) {
            if (shown instanceof PathElement) {
                into.add((PathElement) shown);
            } else if (Structure.ON && !Faults.on("nst_lists_top_lines")) {
                paths(shown, into);
            }
        }
    }

    private static Map<String, Object> describe(DiagramPresentationElement drawing, ShapeElement shape) throws Exception {
        Rectangle at = bounds(shape);
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", shape.getID());
        data.put("element_id", shape.getElement() == null ? null : shape.getElement().getID());
        data.put("x", at.x);
        data.put("y", at.y);
        data.put("width", at.width);
        data.put("height", at.height);
        if (Structure.ON) {
            ShapeElement outer = places(drawing).get(shape);
            data.put("parent_shape_id", outer == null ? null : outer.getID());
        }
        return data;
    }

    private static Map<String, Object> describe(DiagramPresentationElement drawing, PathElement path) {
        Element element = path.getElement();
        PresentationElement source = path.getClient();
        PresentationElement target = path.getSupplier();
        Map<String, Object> relationship = element == null ? null : Relationships.relationship(element);
        if (relationship != null && !Faults.on("dgm_client_is_the_source") && !clientIsSource(drawing, path)) {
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
            if (clientIsSource(drawing, path) && !Faults.on("rte_never_reverses")) {
                java.util.Collections.reverse(points);
            }
            data.put("points", points);
        }
        return data;
    }

    static boolean clientIsSource(DiagramPresentationElement drawing, PathElement path) {
        Map<String, Object> relationship = path.getElement() == null ? null : Relationships.relationship(path.getElement());
        if (relationship == null || !path.getClient().getElement().getID().equals(relationship.get("source_id"))) {
            return relationship == null;
        }
        Object part = relationship.get("source_part_id");
        ShapeElement client = path.getClient() instanceof ShapeElement ? (ShapeElement) path.getClient() : null;
        return part == null || client == null || isOn(places(drawing).get(client), part) || Faults.on("nst_goes_by_the_port");
    }

    private static boolean isOn(ShapeElement outer, Object partId) {
        return outer != null && outer.getElement() != null && outer.getElement().getID().equals(partId);
    }

    Object get(String id) throws Exception {
        Project project = Elements.openProject();
        DiagramPresentationElement drawing = find(project, id);
        Map<String, Object> data = describe(project, drawing.getDiagram());
        List<Object> shapes = new ArrayList<>();
        for (ShapeElement shape : shapes(drawing)) {
            shapes.add(describe(drawing, shape));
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

    private static ApiError notAllowed(DiagramPresentationElement drawing, Element element) {
        return new ApiError(422, "ELEMENT_NOT_ALLOWED_ON_DIAGRAM", "element_type", Elements.typeOf(element), "diagram_type", typeOf(drawing));
    }

    static void requireKnown(DiagramPresentationElement drawing) {
        if (Structure.kind(drawing) == null) {
            throw new ApiError(400, "UNSUPPORTED_TYPE", "type", typeOf(drawing));
        }
    }

    /** CL-DGM-011 B3. The shape that is being moved, if any, does not count. */
    static void requireAbsent(DiagramPresentationElement drawing, Element element, ShapeElement outer, ShapeElement moving) {
        List<ShapeElement> same = new ArrayList<>();
        places(drawing).forEach((shape, around) -> {
            if (shape != moving && (around == outer || !Structure.oncePerPlace(element))) {
                same.add(shape);
            }
        });
        same.sort(Comparator.comparing(PresentationElement::getID));
        requireAbsent(same, element);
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
        if (!shapes(drawing).contains(made) && !paths(drawing).contains(made) && !Faults.on("dgm_trusts_cameo")) {
            project.getCommandHistory().undo();
            throw new IllegalStateException("Cameo did not draw it");
        }
    }

    Object addShape(String id, byte[] raw) throws Exception {
        Elements.Request request = Structure.ON
                ? Elements.Request.changing(raw, "element_id", "x", "y", "width", "height", "parent_shape_id")
                : Elements.Request.changing(raw, "element_id", "x", "y", "width", "height");
        String elementId = request.text("element_id", true);
        int x = number(request, "x", 0, 100000);
        int y = number(request, "y", 0, 100000);
        boolean sized = request.body.containsKey("width") || request.body.containsKey("height");
        Integer width = sized ? number(request, "width", 1, 10000) : null;
        Integer height = sized ? number(request, "height", 1, 10000) : null;
        String outerId = Structure.shapeId(request, "parent_shape_id");
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        Element element = Elements.mustFind(project, elementId);
        requireKnown(drawing);
        Structure.Kind kind = Structure.kind(drawing);
        String type = Elements.typeOf(element);
        if (!kind.takes(null, type) && !(Structure.ON && Acting.has(kind.inner(), type))
                || Faults.on("dgm_only_what_it_creates") && !java.util.Arrays.asList(Elements.TYPES).contains(type)) {
            throw notAllowed(drawing, element);
        }
        ShapeElement outer = outer(drawing, outerId);
        Structure.check(drawing, element, outer, new Point(x, y));
        requireAbsent(drawing, element, outer, null);
        requireEditable(drawing);
        PresentationElementsManager manager = PresentationElementsManager.getInstance();
        return Writes.turn(project, () -> {
            java.util.Set<String> model = Tidying.model(project);
            Rectangle[] first = new Rectangle[1];
            int had = shapes(drawing).size();
            ShapeElement made = Writes.session(project, () -> { }, () -> {
                ShapeElement shape = Objects.requireNonNull(manager.createShapeElement(element, outer == null ? drawing : outer, Faults.on("dgm_draws_lines"), new Point(x, y)));
                if (sized) {
                    manager.reshapeShapeElement(shape, new Rectangle(x, y, width, height));
                }
                first[0] = bounds(shape);
                return shape;
            }, () -> shapes(drawing).size() > had);
            requireShown(project, drawing, made);
            requireModel(project, model);
            if (places(drawing).get(made) != outer) {
                project.getCommandHistory().undo();
                throw new IllegalStateException("it lies in another shape");
            }
            Point goal = Acting.isPlacedByCameo(element) && !Faults.on("nst_moves_ports_back") ? first[0].getLocation() : new Point(x, y);
            Rectangle at = made.getBounds();
            if (!at.getLocation().equals(goal) && !Faults.on("dgm_leaves_it_shifted")) {
                try {
                    Writes.session(project, () -> { }, () -> {
                        manager.reshapeShapeElement(made, new Rectangle(goal, at.getSize()));
                        return made;
                    }, () -> !bounds(made).equals(at));
                } catch (Exception e) {
                    if (!Faults.on("dgm_keeps_the_first_half")) {
                        project.getCommandHistory().undo();
                    }
                    throw e;
                }
            }
            return describe(drawing, made);
        });
    }

    static ShapeElement outer(DiagramPresentationElement drawing, String id) {
        if (id == null) {
            return null;
        }
        for (ShapeElement shape : shapes(drawing)) {
            if (shape.getID().equals(id)) {
                return shape;
            }
        }
        for (PathElement path : paths(drawing)) {
            if (path.getID().equals(id)) {
                throw new ApiError(422, "INVALID_SHAPE_PARENT", "parent_shape_id", id, "reason", "type");
            }
        }
        throw new ApiError(404, "PRESENTATION_NOT_FOUND", "presentation_id", id);
    }

    static Rectangle bounds(PresentationElement shape) {
        return Acting.isLane(shape) ? Acting.bounds(shape) : Acting.own(shape);
    }

    // ---- CL-DGM-003
    Object addPath(String id, byte[] raw) throws Exception {
        Elements.Request request = Structure.ON
                ? Elements.Request.changing(raw, "relationship_id", "source_shape_id", "target_shape_id")
                : Elements.Request.changing(raw, "relationship_id");
        String relationshipId = request.text("relationship_id", true);
        String sourceId = Structure.shapeId(request, "source_shape_id");
        String targetId = Structure.shapeId(request, "target_shape_id");
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        Element element = Elements.mustFind(project, relationshipId);
        requireKnown(drawing);
        Map<String, Object> relationship = Relationships.relationship(element);
        if (relationship == null) {
            throw notAllowed(drawing, element);
        }
        requireAbsent(paths(drawing), element);
        ShapeElement source = shapeOf(drawing, relationship, "source", sourceId);
        ShapeElement target = shapeOf(drawing, relationship, "target", targetId);
        requireEditable(drawing);
        boolean sourceIsClient = Faults.on("dgm_client_is_the_source") || Structure.LINES.contains(relationship.get("type"))
                || ModelHelper.getClientElement(element) == source.getElement();
        return Writes.turn(project, () -> {
            java.util.Set<String> model = Tidying.model(project);
            PathElement made = Writes.session(project, () -> { }, () -> Objects.requireNonNull(PresentationElementsManager.getInstance()
                    .createPathElement(element, sourceIsClient ? source : target, sourceIsClient ? target : source)),
                    () -> paths(drawing).stream().anyMatch(p -> p.getElement() == element));
            requireShown(project, drawing, made);
            requireModel(project, model);
            return describe(drawing, made);
        });
    }

    /** CL-DGM-011 B6. */
    private static ShapeElement shapeOf(DiagramPresentationElement drawing, Map<String, Object> relationship, String end, String given) {
        Object elementId = relationship.get(end + "_id");
        Object partId = relationship.get(end + "_part_id");
        if (given != null && shapes(drawing).stream().noneMatch(s -> s.getID().equals(given))) {
            throw new ApiError(404, "PRESENTATION_NOT_FOUND", "presentation_id", given);
        }
        Map<ShapeElement, ShapeElement> places = places(drawing);
        List<ShapeElement> fits = new ArrayList<>(shapes(drawing));
        fits.removeIf(s -> s.getElement() == null || !s.getElement().getID().equals(elementId) || partId != null && !isOn(places.get(s), partId));
        if (fits.isEmpty()) {
            throw new ApiError(422, "ENDPOINT_NOT_ON_DIAGRAM", "element_id", elementId);
        }
        if (given != null) {
            fits.removeIf(s -> !s.getID().equals(given));
            if (fits.isEmpty()) {
                throw new ApiError(422, "INVALID_VALUE", "name", end + "_shape_id", "reason", "wrong_element");
            }
        } else if (fits.size() > 1 && Structure.ON) {
            throw new ApiError(409, "AMBIGUOUS_SHAPE", "field", end + "_shape_id", "shape_ids", fits.stream().map(ShapeElement::getID).toList());
        }
        return fits.get(0);
    }
}
