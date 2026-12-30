package cameomcp;

import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.NoRectangleDefinedException;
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
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.swing.SwingUtilities;

/** One diagram and what is drawn on it (CL-DGM-001 to CL-DGM-004). The writes here run on the EDT. */
final class Drawing {
    static final String BDD = "BDD";
    static final List<String> TYPES = List.of(BDD);
    private static final String BDD_IN_CAMEO = "SysML Block Definition Diagram";
    private static final Set<String> SHOWN_AS_SHAPES = Set.of("Block", "InterfaceBlock", "ConstraintBlock", "ValueType");

    final Model model;
    final DiagramPresentationElement view;

    private Drawing(Model model, DiagramPresentationElement view) {
        this.model = model;
        this.view = view;
    }

    /** Loaded, because Cameo shows nothing on a diagram that nobody has opened since the project was. */
    static Drawing open(Model model, String id) {
        Drawing drawing = ifFound(model, id);
        if (drawing == null) {
            throw ApiError.diagramNotFound(id);
        }
        drawing.load();
        return drawing;
    }

    /**
     * On the EDT, unless it is loaded already (CL-DGM-004 B5): elsewhere a load gets stuck while a write runs, and until it is
     * done Cameo refuses every session (P-DGM-024). Reads go through {@link Reads}, which sees to that.
     */
    void load() {
        if (!view.isLoaded()) {
            if (!SwingUtilities.isEventDispatchThread()) {
                throw new IllegalStateException("a diagram must be loaded on the EDT");
            }
            view.ensureLoaded();
        }
    }

    /** Null for anything that is not a diagram. It may not be loaded. */
    static Drawing ifFound(Model model, String id) {
        DiagramPresentationElement view =
                model.find(id) instanceof Diagram diagram ? model.project.getDiagram(diagram) : null;
        return view == null ? null : new Drawing(model, view);
    }

    String id() {
        return view.getDiagram().getID();
    }

    /** The diagrams of the project, of one type if that is given, by ID. */
    static List<Map<String, Object>> all(Model model, String type) {
        List<Map<String, Object>> found = new ArrayList<>();
        for (DiagramPresentationElement view : new ArrayList<>(model.project.getDiagrams())) {
            Diagram diagram = view.getDiagram();
            if (diagram != null && diagram.getOwner() != null && (type == null || type.equals(type(view)))) {
                found.add(new Drawing(model, view).describe());
            }
        }
        found.sort((a, b) -> Model.codePointOrder((String) a.get("id"), (String) b.get("id")));
        return found;
    }

    /** Our token, or Cameo's own name for a type that has none (CL-DGM-001 B5). */
    private static String type(DiagramPresentationElement view) {
        String type = view.getDiagramType().getType();
        return BDD_IN_CAMEO.equals(type) ? BDD : type;
    }

    Map<String, Object> describe() {
        Diagram diagram = view.getDiagram();
        return Json.object("id", diagram.getID(), "type", type(view), "name", Model.name(diagram),
                "parent_id", diagram.getOwner().getID());
    }

    Map<String, Object> contents() {
        Map<String, Object> contents = describe();
        contents.put("shapes", new ArrayList<Object>(shapes().stream().map(Drawing::describe).toList()));
        contents.put("paths", new ArrayList<Object>(paths().stream().map(this::describe).toList()));
        return contents;
    }

    // What is drawn directly on the diagram, by ID.

    private <T extends PresentationElement> List<T> drawn(Class<T> kind) {
        List<T> found = new ArrayList<>();
        for (PresentationElement one : new ArrayList<>(view.getPresentationElements())) {
            if (kind.isInstance(one) && !(one instanceof DiagramFrameView) && !(one instanceof TreeView)) {
                found.add(kind.cast(one));
            }
        }
        found.sort((a, b) -> Model.codePointOrder(a.getID(), b.getID()));
        return found;
    }

    List<ShapeElement> shapes() {
        return drawn(ShapeElement.class);
    }

    List<PathElement> paths() {
        return drawn(PathElement.class);
    }

    /** The IDs of the shapes and paths that CL-DGM-004 lists. */
    List<String> ids() {
        List<String> ids = new ArrayList<>();
        shapes().forEach(shape -> ids.add(shape.getID()));
        paths().forEach(path -> ids.add(path.getID()));
        return ids;
    }

    /** One of those shapes and paths. */
    PresentationElement listed(String id) {
        for (PresentationElement one : new ArrayList<>(view.getPresentationElements())) {
            if (id.equals(one.getID()) && ids().contains(id)) {
                return one;
            }
        }
        throw ApiError.presentationNotFound(id);
    }

    /** Also the frame, and what else Cameo adds. */
    List<PresentationElement> everything() {
        return new ArrayList<>(view.getPresentationElements());
    }

    /** The first by ID, if a person has drawn the element more than once; or null. */
    private static <T extends PresentationElement> T of(Element element, List<T> drawn) {
        return drawn.stream().filter(one -> element.equals(one.getElement())).findFirst().orElse(null);
    }

    static Rectangle bounds(PresentationElement shape) {
        try {
            return shape.getBounds();
        } catch (NoRectangleDefinedException e) {
            throw new IllegalStateException("a shape without bounds", e);
        }
    }

    private static String elementId(PresentationElement shown) {
        return shown.getElement() == null ? null : shown.getElement().getID();
    }

    private static Map<String, Object> describe(ShapeElement shape) {
        Rectangle at = bounds(shape);
        return Json.object("id", shape.getID(), "element_id", elementId(shape), "x", at.x, "y", at.y,
                "width", at.width, "height", at.height);
    }

    /** From the source to the target of the relationship, which is not always the way Cameo draws it (CL-DGM-003 B1). */
    private Map<String, Object> describe(PathElement path) {
        boolean fromClient = startsAtClient(path);
        PresentationElement source = fromClient ? path.getClient() : path.getSupplier();
        PresentationElement target = fromClient ? path.getSupplier() : path.getClient();
        Map<String, Object> described = Json.object("id", path.getID(), "relationship_id", elementId(path),
                "source_shape_id", listedId(source), "target_shape_id", listedId(target));
        if (Api.VERSION >= 4) {
            List<Object> points = new ArrayList<>();
            for (Point bend : path.getBreakPoints()) {                     // from the supplier to the client
                points.add(fromClient ? 0 : points.size(), Json.object("x", bend.x, "y", bend.y));
            }
            described.put("points", points);
        }
        return described;
    }

    /** Is Cameo's client the source of the relationship? For a Composition it is not, unless someone drew it that way. */
    boolean startsAtClient(PathElement path) {
        Map<String, Object> relationship =
                path.getElement() == null ? null : Relations.describe(model, path.getElement());
        return relationship == null || path.getClient() == null
                || relationship.get("source_id").equals(elementId(path.getClient()));
    }

    private String listedId(PresentationElement end) {
        return end != null && shapes().stream().anyMatch(shape -> shape.getID().equals(end.getID())) ? end.getID() : null;
    }

    // The writes.

    static Map<String, Object> create(Requests.Draw request) {
        Model model = Model.open(request.projectId());
        if (!TYPES.contains(request.type())) {
            throw ApiError.unsupportedType(request.type());
        }
        Element parent = model.find(request.parentId());
        if (parent == null) {
            throw ApiError.parentNotFound(request.parentId());
        }
        model.requireUnprotected(parent);
        if (model.sysmlStereotype("Block") == null) {              // Cameo would load SysML into the project (B2)
            throw ApiError.profileMissingForDiagram(request.type());
        }
        String parentType = model.type(parent);
        if (!(parent instanceof Namespace namespace)) {
            throw ApiError.invalidParent(request.type(), parentType);
        }
        if (!parent.isEditable()) {
            throw ApiError.readOnly(request.parentId());
        }
        Writes.openSession(model, "MCP create diagram");
        boolean closed = false;
        String id = null;
        try {
            Diagram made;
            try {
                made = ModelElementsManager.getInstance().createDiagram(BDD_IN_CAMEO, namespace);
            } catch (IllegalArgumentException e) {
                throw ApiError.invalidParent(request.type(), parentType);
            }
            id = made.getID();
            made.setName(request.name());
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
            return new Drawing(model, model.project.getDiagram(made)).describe();
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(request.parentId());
        } finally {
            if (!closed) {
                String added = id;
                Writes.takeBack(model, () -> added != null && model.project.getElementByID(added) != null);
            }
        }
    }

    private void requireBdd() {
        if (!type(view).equals(BDD)) {
            throw ApiError.unsupportedType(type(view));
        }
    }

    private static void requireAbsent(Element element, List<? extends PresentationElement> drawn) {
        PresentationElement there = of(element, drawn);
        if (there != null) {
            throw ApiError.alreadyOnDiagram(element.getID(), there.getID());
        }
    }

    void requireEditable() {
        if (!view.getDiagram().isEditable()) {
            throw ApiError.readOnly(view.getDiagram().getID());
        }
    }

    static Map<String, Object> addShape(String diagramId, Requests.Shape request) {
        Model model = Model.open(request.projectId());
        Drawing drawing = open(model, diagramId);
        Element element = Writes.found(model, request.elementId());
        drawing.requireBdd();
        if (!SHOWN_AS_SHAPES.contains(model.type(element))) {
            throw ApiError.notAllowedOnDiagram(model.type(element), BDD);
        }
        requireAbsent(element, drawing.shapes());
        drawing.requireEditable();

        PresentationElementsManager manager = PresentationElementsManager.getInstance();
        Writes.openSession(model, "MCP add shape");
        boolean closed = false;
        try {
            // False: no lines come along (CL-DGM-003 B4).
            ShapeElement made =
                    manager.createShapeElement(element, drawing.view, false, new Point(request.x(), request.y()));
            if (made == null) {
                throw new IllegalStateException("Cameo made no shape");
            }
            if (request.width() != null) {
                manager.reshapeShapeElement(made,
                        new Rectangle(request.x(), request.y(), request.width(), request.height()));
            }
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(diagramId);
        } finally {
            if (!closed) {                                          // only additions, so a cancel is exact
                Writes.takeBack(model, () -> of(element, drawing.shapes()) != null);
            }
        }
        boolean finished = false;
        try {
            ShapeElement shape = of(element, drawing.shapes());
            if (shape == null) {
                throw new IllegalStateException("the new shape is not on the diagram");
            }
            Rectangle at = bounds(shape);
            if (at.x != request.x() || at.y != request.y()) {       // the frame pushed it aside (CL-DGM-002 B2)
                drawing.move(shape, new Rectangle(request.x(), request.y(), at.width, at.height));
            }
            Map<String, Object> reply = describe(shape);
            finished = true;
            return reply;
        } finally {
            if (!finished) {
                model.project.getCommandHistory().undo();           // the session that added it
            }
        }
    }

    /** In a session of its own. Cancelling would not move a shape back, so a failed one is closed and undone (G-006). */
    private void move(ShapeElement shape, Rectangle to) {
        Rectangle before = bounds(shape);
        Writes.openSession(model, "MCP place shape");
        boolean moved = false;
        try {
            PresentationElementsManager.getInstance().reshapeShapeElement(shape, to);
            moved = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(view.getDiagram().getID());
        } finally {
            Writes.closeOrUndo(model, moved, () -> !bounds(shape).equals(before));
        }
    }

    static Map<String, Object> addPath(String diagramId, Requests.Path request) {
        Model model = Model.open(request.projectId());
        Drawing drawing = open(model, diagramId);
        Element element = Writes.found(model, request.relationshipId());
        drawing.requireBdd();
        Map<String, Object> relationship = Relations.describe(model, element);
        if (relationship == null) {
            throw ApiError.notAllowedOnDiagram(model.type(element), BDD);
        }
        requireAbsent(element, drawing.paths());
        ShapeElement source = drawing.end((String) relationship.get("source_id"));
        ShapeElement target = drawing.end((String) relationship.get("target_id"));
        drawing.requireEditable();

        Element client = ModelHelper.getClientElement(element);
        boolean fromSource = client != null && client.equals(source.getElement());
        Writes.openSession(model, "MCP add path");
        boolean closed = false;
        try {
            PathElement made = PresentationElementsManager.getInstance().createPathElement(element,
                    fromSource ? source : target, fromSource ? target : source);
            if (made == null) {
                throw new IllegalStateException("Cameo made no path");
            }
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(diagramId);
        } finally {
            if (!closed) {
                Writes.takeBack(model, () -> of(element, drawing.paths()) != null);
            }
        }
        PathElement path = of(element, drawing.paths());
        if (path == null) {
            model.project.getCommandHistory().undo();
            throw new IllegalStateException("the new path is not on the diagram");
        }
        return drawing.describe(path);
    }

    private ShapeElement end(String elementId) {
        return shapes().stream().filter(shape -> elementId.equals(elementId(shape))).findFirst()
                .orElseThrow(() -> ApiError.endpointNotOnDiagram(elementId));
    }
}
