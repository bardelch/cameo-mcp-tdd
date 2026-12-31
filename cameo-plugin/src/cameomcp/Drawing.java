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
import com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView;
import com.nomagic.magicdraw.uml.symbols.shapes.TreeView;
import com.nomagic.uml2.ext.jmi.helpers.ModelHelper;
import com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port;
import com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Lifeline;

import java.awt.Point;
import java.awt.Rectangle;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import javax.swing.SwingUtilities;

/** One diagram and what is drawn on it (CL-DGM-001 to CL-DGM-004, CL-DGM-010, CL-DGM-011, 5.10). The writes here run on the EDT. */
final class Drawing {
    /**
     * What Cameo draws for a shape inside another (P-DGM-027, P-DGM-033). Its header, compartments and rows are views of an element
     * too, and only their class says that they are no shapes (CL-DGM-011 B4). The classes are not in Cameo's API, so go by name.
     */
    private static final Set<String> VIEWS_OF_SHAPES = Set.of("ActorView", "ClassView", "ComponentView", "DataTypeView",
            "EnumerationView", "InterfaceView", "PackageView", "PartView", "PortView", "SignalView", "UseCaseView",
            "BarView", "CallBehaviorActionView", "DecisionView", "OpaqueActionView", "PinView", "PseudoNodeView", "PseudoStateView",
            "StateView");

    /** A shape, and the one it lies in, or null directly on the diagram. */
    record Placed(ShapeElement shape, ShapeElement outer) {
        String id() {
            return shape.getID();
        }

        String outerId() {
            return outer == null ? null : outer.getID();
        }
    }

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

    private static String type(DiagramPresentationElement view) {
        return DiagramTypes.token(view.getDiagramType().getType());
    }

    /** Our token, or Cameo's own name (CL-DGM-001 B5). */
    String type() {
        return type(view);
    }

    Map<String, Object> describe() {
        Diagram diagram = view.getDiagram();
        return Json.object("id", diagram.getID(), "type", type(view), "name", Model.name(diagram),
                "parent_id", diagram.getOwner().getID());
    }

    Map<String, Object> contents() {
        Map<String, Object> contents = describe();
        List<Placed> placed = placed();
        contents.put("shapes", new ArrayList<Object>(placed.stream().map(Drawing::describe).toList()));
        contents.put("paths", new ArrayList<Object>(paths().stream().map(path -> describe(path, placed)).toList()));
        return contents;
    }

    // What is drawn, by ID.

    /** Every shape, also those inside others from api_version 7 on. */
    List<Placed> placed() {
        List<Placed> found = new ArrayList<>();
        for (PresentationElement one : everything()) {
            if (one instanceof ShapeElement shape && !(one instanceof DiagramFrameView) && !(one instanceof TreeView)) {
                if (Api.VERSION >= 8 && one instanceof SwimlaneView) {         // it stands for nothing; its lanes do (CL-DGM-015)
                    for (PresentationElement part : new ArrayList<>(one.getPresentationElements())) {
                        ShapeElement lane = part instanceof ShapeElement half && Behaviors.isLane(half) ? half : Behaviors.laneOf(part);
                        if (part == lane) {
                            found.add(new Placed(lane, null));
                        }
                        if (lane != null) {
                            collect(part, lane, type(), found);
                        }
                    }
                    continue;
                }
                found.add(new Placed(shape, null));
                if (Api.VERSION >= 7) {
                    collect(shape, shape, type(), found);
                }
            }
        }
        found.sort((a, b) -> Model.codePointOrder(a.id(), b.id()));
        return found;
    }

    /** Between a shape and the one inside it there can be a compartment (P-DGM-027). */
    private void collect(PresentationElement in, ShapeElement outer, String diagramType, List<Placed> found) {
        for (PresentationElement one : new ArrayList<>(in.getPresentationElements())) {
            ShapeElement next = outer;
            if (one instanceof ShapeElement shape && VIEWS_OF_SHAPES.contains(shape.getClass().getSimpleName())
                    && shape.getElement() != null && outer.getElement() != null && DiagramTypes.canShow(diagramType,
                            model.type(outer.getElement()), model.type(shape.getElement()))) {
                found.add(new Placed(shape, outer));
                next = shape;
            }
            collect(one, next, diagramType, found);
        }
    }

    List<ShapeElement> shapes() {
        return placed().stream().map(Placed::shape).toList();
    }

    List<PathElement> paths() {
        List<PathElement> found = new ArrayList<>();
        collectPaths(view, found);
        found.sort((a, b) -> Model.codePointOrder(a.getID(), b.getID()));
        return found;
    }

    /** From api_version 7 on also those that Cameo keeps in a compartment, a Region or a swimlane (P-DGM-046). */
    private static void collectPaths(PresentationElement in, List<PathElement> found) {
        for (PresentationElement one : new ArrayList<>(in.getPresentationElements())) {
            if (one instanceof PathElement path) {
                found.add(path);
            } else if (Api.VERSION >= 7) {
                collectPaths(one, found);
            }
        }
    }

    /** The lanes, each as the view of its partition; none before api_version 8. */
    List<ShapeElement> lanes() {
        return Api.VERSION < 8 ? List.of() : shapes().stream().filter(Behaviors::isLane).toList();
    }

    /** The IDs of the shapes and paths that CL-DGM-004 lists. */
    List<String> ids() {
        List<String> ids = new ArrayList<>();
        placed().forEach(shape -> ids.add(shape.id()));
        paths().forEach(path -> ids.add(path.getID()));
        return ids;
    }

    /** One of those shapes and paths. */
    PresentationElement listed(String id) {
        List<PresentationElement> all = new ArrayList<>(shapes());
        all.addAll(paths());
        return all.stream().filter(one -> id.equals(one.getID())).findFirst()
                .orElseThrow(() -> ApiError.presentationNotFound(id));
    }

    /** Also the frame, and what else Cameo adds. */
    List<PresentationElement> everything() {
        return new ArrayList<>(view.getPresentationElements());
    }

    /** The first by ID, if a person has drawn the element more than once; or null. */
    private static <T extends PresentationElement> T of(Element element, List<T> drawn) {
        return drawn.stream().filter(one -> element.equals(one.getElement())).findFirst().orElse(null);
    }

    /** Of a lane, all of it. */
    static Rectangle bounds(PresentationElement shape) {
        return Behaviors.isLane(shape) ? Behaviors.laneBounds(shape) : ownBounds(shape);
    }

    static Rectangle ownBounds(PresentationElement shape) {
        try {
            return shape.getBounds();
        } catch (NoRectangleDefinedException e) {
            throw new IllegalStateException("a shape without bounds", e);
        }
    }

    private static String elementId(PresentationElement shown) {
        return shown.getElement() == null ? null : shown.getElement().getID();
    }

    private static Map<String, Object> describe(Placed shape) {
        Rectangle at = bounds(shape.shape());
        Map<String, Object> described = Json.object("id", shape.id(), "element_id", elementId(shape.shape()), "x", at.x,
                "y", at.y, "width", at.width, "height", at.height);
        if (Api.VERSION >= 7) {
            described.put("parent_shape_id", shape.outerId());
        }
        return described;
    }

    /** From the source to the target of the relationship, which is not always the way Cameo draws it (CL-DGM-003 B1). */
    private Map<String, Object> describe(PathElement path, List<Placed> placed) {
        boolean fromClient = startsAtClient(path, placed);
        PresentationElement source = fromClient ? path.getClient() : path.getSupplier();
        PresentationElement target = fromClient ? path.getSupplier() : path.getClient();
        Map<String, Object> described = Json.object("id", path.getID(), "relationship_id", elementId(path),
                "source_shape_id", listedId(source, placed), "target_shape_id", listedId(target, placed));
        if (Api.VERSION >= 4) {
            List<Object> points = new ArrayList<>();
            for (Point bend : path.getBreakPoints()) {                     // from the supplier to the client
                points.add(fromClient ? 0 : points.size(), Json.object("x", bend.x, "y", bend.y));
            }
            described.put("points", points);
        }
        return described;
    }

    boolean startsAtClient(PathElement path) {
        return startsAtClient(path, placed());
    }

    /** Is Cameo's client the source of the relationship? For a Composition it is not, unless someone drew it that way. */
    private boolean startsAtClient(PathElement path, List<Placed> placed) {
        Map<String, Object> relationship =
                path.getElement() == null ? null : Relations.describe(model, path.getElement());
        if (relationship == null || path.getClient() == null) {
            return true;
        }
        if (!relationship.get("source_id").equals(elementId(path.getClient()))) {
            return false;
        }
        // One port on two parts: the two shapes show the same element, and what they lie on tells them apart.
        String part = (String) relationship.get("source_part_id");
        if (part == null) {
            return true;
        }
        String client = path.getClient().getID();
        return placed.stream().noneMatch(shape -> shape.id().equals(client)) || placed.stream()
                .anyMatch(shape -> shape.id().equals(client) && isOn(shape, part));
    }

    private static boolean isOn(Placed shape, String partId) {
        return shape.outer() != null && partId.equals(elementId(shape.outer()));
    }

    private static String listedId(PresentationElement end, List<Placed> placed) {
        return end != null && placed.stream().anyMatch(shape -> shape.id().equals(end.getID())) ? end.getID() : null;
    }

    // The writes.

    static Map<String, Object> create(Requests.Draw request) {
        Model model = Model.open(request.projectId());
        String type = request.type();
        if (!DiagramTypes.isKnown(type)) {
            throw ApiError.unsupportedType(type);
        }
        Element parent = model.find(request.parentId());
        if (parent == null) {
            throw ApiError.parentNotFound(request.parentId());
        }
        model.requireUnprotected(parent);
        if (DiagramTypes.needsSysml(type) && model.sysmlStereotype("Block") == null) {
            throw ApiError.profileMissingForDiagram(type);         // Cameo would load SysML into the project, for good
        }
        String parentType = model.type(parent);
        if (!(parent instanceof Namespace namespace) || !DiagramTypes.canOwn(type, parentType)) {
            throw ApiError.invalidParent(type, parentType);        // Cameo would make up an owner (CL-DGM-010 B2)
        }
        if (!parent.isEditable()) {
            throw ApiError.readOnly(request.parentId());
        }
        Map<String, String> owners = Api.VERSION >= 7 ? Tidying.owners(model) : null;
        Writes.openSession(model, "MCP create diagram");
        boolean closed = false;
        String id = null;
        Diagram made;
        try {
            try {
                made = ModelElementsManager.getInstance().createDiagram(DiagramTypes.inCameo(type), namespace);
            } catch (IllegalArgumentException e) {
                throw ApiError.invalidParent(type, parentType);
            }
            id = made.getID();
            made.setName(request.name());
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
        if (owners != null) {                                      // the diagram, where it was asked for, and nothing else (B3)
            owners.put(id, request.parentId());
            requireOwners(model, owners);
        }
        return new Drawing(model, model.project.getDiagram(made)).describe();
    }

    /** After a session that must not have changed the model in any other way. If it did, it is undone (CL-DGM-011 B7). */
    private static void requireOwners(Model model, Map<String, String> owners) {
        if (!Tidying.owners(model).equals(owners)) {
            model.project.getCommandHistory().undo();
            throw new IllegalStateException("Cameo changed the model while drawing");
        }
    }

    private void requireKnownType() {
        if (!DiagramTypes.isKnown(type())) {
            throw ApiError.unsupportedType(type());
        }
    }

    void requireEditable() {
        if (!view.getDiagram().isEditable()) {
            throw ApiError.readOnly(view.getDiagram().getID());
        }
    }

    // Shapes inside shapes (CL-DGM-011).

    /** The outer shape that a request names; null for the diagram itself. */
    ShapeElement outer(String parentShapeId) {
        if (parentShapeId == null) {
            return null;
        }
        if (listed(parentShapeId) instanceof ShapeElement shape) {
            return shape;
        }
        throw ApiError.invalidShapeParent(parentShapeId, "type");          // a path (B8)
    }

    /** B2: a drawing may only say what the model says. */
    void requirePlace(Element element, ShapeElement outer, Point at) {
        String outerId = outer == null ? null : outer.getID();
        Element holder = outer == null ? null : outer.getElement();
        String type = element == null ? null : model.type(element);
        String holderType = holder == null ? null : model.type(holder);
        if (type == null || outer != null && holder == null || !DiagramTypes.canShow(type(), holderType, type)) {
            throw ApiError.invalidShapeParent(outerId, "type");
        }
        if (Behaviors.TYPES.contains(type())) {
            String reason = Behaviors.misfit(this, element, holder);
            if (reason != null) {
                throw ApiError.invalidShapeParent(outerId, reason);
            }
            if (outer == null) {
                Behaviors.requireBesideLanes(this, at);
            } else if (!isPlacedByCameo(element) && !bounds(outer).contains(at)) {
                throw ApiError.invalidShapeParent(outerId, "outside");
            }
            return;
        }
        boolean fits;
        if (DiagramTypes.FEATURES.contains(type)) {
            Element classifier = outer == null ? view.getDiagram().getOwner()
                    : holder instanceof Property part ? part.getType() : holder;
            fits = outer == null && !DiagramTypes.showsInside(type()) || Relations.hasFeature(classifier, element);
        } else {
            fits = outer == null || holder.equals(element.getOwner());
        }
        if (!fits) {
            throw ApiError.invalidShapeParent(outerId, "not_inside");
        }
        if (outer != null && !isPlacedByCameo(element) && !bounds(outer).contains(at)) {
            throw ApiError.invalidShapeParent(outerId, "outside");
        }
    }

    /** It lies on the border of its outer shape, wherever it was asked for: a port (B2), or an action's pin (CL-DGM-014 B3). */
    static boolean isOnBorder(Element element) {
        return element instanceof Port || Behaviors.isPin(element);
    }

    /** That, or a lifeline: all of them have the same height, and Cameo makes room between them (CL-SPC-005 B2). */
    static boolean isPlacedByCameo(Element element) {
        return isOnBorder(element) || element instanceof Lifeline;
    }

    /** B3: a part or a port once in each place, everything else once on the diagram. {@code moving} may be null. */
    void requireAbsent(Element element, ShapeElement outer, ShapeElement moving) {
        String outerId = outer == null ? null : outer.getID();
        boolean perPlace = Api.VERSION >= 7 && DiagramTypes.FEATURES.contains(model.type(element));
        for (Placed one : placed()) {
            if (element.equals(one.shape().getElement()) && (!perPlace || Objects.equals(one.outerId(), outerId))
                    && (moving == null || !one.id().equals(moving.getID()))) {
                throw ApiError.alreadyOnDiagram(element.getID(), one.id());
            }
        }
    }

    private Placed find(String id) {
        return placed().stream().filter(one -> one.id().equals(id)).findFirst().orElse(null);
    }

    static Map<String, Object> addShape(String diagramId, Requests.Shape request) {
        Model model = Model.open(request.projectId());
        Drawing drawing = open(model, diagramId);
        Element element = Writes.found(model, request.elementId());
        drawing.requireKnownType();
        if (!DiagramTypes.canShow(drawing.type(), model.type(element))) {
            throw ApiError.notAllowedOnDiagram(model.type(element), drawing.type());
        }
        Point at = new Point(request.x(), request.y());
        ShapeElement outer = drawing.outer(request.parentShapeId());
        drawing.requirePlace(element, outer, at);
        drawing.requireAbsent(element, outer, null);
        drawing.requireEditable();

        Map<String, String> owners = Api.VERSION >= 7 ? Tidying.owners(model) : null;
        PresentationElementsManager manager = PresentationElementsManager.getInstance();
        Writes.openSession(model, "MCP add shape");
        boolean closed = false;
        String id = null;
        Rectangle placed;
        try {
            // False: no lines come along (CL-DGM-003 B4).
            ShapeElement made =
                    manager.createShapeElement(element, outer == null ? drawing.view : outer, false, at);
            if (made == null) {
                throw new IllegalStateException("Cameo made no shape");
            }
            id = made.getID();
            if (request.width() != null) {
                manager.reshapeShapeElement(made,
                        new Rectangle(request.x(), request.y(), request.width(), request.height()));
            }
            placed = bounds(made);
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(diagramId);
        } finally {
            if (!closed) {                                          // only additions, so a cancel is exact
                String added = id;
                Writes.takeBack(model, () -> added != null && drawing.find(added) != null);
            }
        }
        if (owners != null) {
            requireOwners(model, owners);
        }
        boolean finished = false;
        try {
            Placed shape = drawing.find(id);
            if (shape == null || !Objects.equals(shape.outerId(), request.parentShapeId())) {
                throw new IllegalStateException("the new shape is not where it was asked for");
            }
            Point wanted = isPlacedByCameo(element) ? placed.getLocation() : at;
            Rectangle now = bounds(shape.shape());
            if (!now.getLocation().equals(wanted) && !(element instanceof Lifeline)) {     // the frame pushed it aside (CL-DGM-002 B2)
                drawing.move(shape.shape(), new Rectangle(wanted, now.getSize()));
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
        drawing.requireKnownType();
        Map<String, Object> relationship = Relations.describe(model, element);
        if (relationship == null) {
            throw ApiError.notAllowedOnDiagram(model.type(element), drawing.type());
        }
        PathElement there = of(element, drawing.paths());
        if (there != null) {
            throw ApiError.alreadyOnDiagram(element.getID(), there.getID());
        }
        List<Placed> placed = drawing.placed();
        ShapeElement source = end(relationship, "source", request.sourceShapeId(), placed);
        ShapeElement target = end(relationship, "target", request.targetShapeId(), placed);
        drawing.requireEditable();

        boolean fromSource;
        if (element instanceof Connector || element instanceof InformationFlow) {      // P-REL-013, P-REL-014
            fromSource = true;
        } else {
            Element client = ModelHelper.getClientElement(element);
            fromSource = client != null && client.equals(source.getElement());
        }
        Map<String, String> owners = Api.VERSION >= 7 ? Tidying.owners(model) : null;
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
        if (owners != null) {
            requireOwners(model, owners);
        }
        PathElement path = of(element, drawing.paths());
        Map<String, Object> reply = path == null ? null : drawing.describe(path, drawing.placed());
        if (reply == null || !source.getID().equals(reply.get("source_shape_id"))
                || !target.getID().equals(reply.get("target_shape_id"))) {
            model.project.getCommandHistory().undo();
            throw new IllegalStateException("the new path is not on the diagram, or does not join these two shapes");
        }
        return reply;
    }

    /** B6: the shape that a path joins at one end. A guess is never made, except before api_version 7: the first by ID. */
    private static ShapeElement end(Map<String, Object> relationship, String end, String given, List<Placed> placed) {
        String elementId = (String) relationship.get(end + "_id");
        String partId = (String) relationship.get(end + "_part_id");
        String field = end + "_shape_id";
        if (given != null && placed.stream().noneMatch(shape -> shape.id().equals(given))) {
            throw ApiError.presentationNotFound(given);
        }
        List<Placed> fitting = placed.stream().filter(shape -> elementId.equals(elementId(shape.shape()))
                && (partId == null || isOn(shape, partId))).toList();
        if (fitting.isEmpty()) {
            throw ApiError.endpointNotOnDiagram(elementId);
        }
        if (given != null) {
            return fitting.stream().filter(shape -> shape.id().equals(given)).findFirst()
                    .orElseThrow(() -> ApiError.invalidValue(field, "wrong_element")).shape();
        }
        if (fitting.size() > 1 && Api.VERSION >= 7) {
            throw ApiError.ambiguousShape(field, fitting.stream().map(Placed::id).toList());
        }
        return fitting.get(0).shape();
    }
}
