package cameomcp;

import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.properties.Property;
import com.nomagic.magicdraw.properties.PropertyManager;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.layout.Layouting;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;

import java.awt.Dimension;
import java.awt.Point;
import java.awt.Rectangle;
import java.awt.geom.Line2D;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.BooleanSupplier;

/** Moving, routing, removing and laying out what is on a diagram (CL-DGM-006 to CL-DGM-009, CL-DGM-012). All on the EDT. */
final class Tidying {
    private static final int LAYOUT_MAX = 500;
    private static final double NEAR = 10;
    private static final String LINE_STYLE = "LINK_LINE_STYLE";
    private static final Set<String> KEEP_BENDS = Set.of("OBLIQUE", "BEZIER");

    private Tidying() {
    }

    /**
     * One edit of a drawing, in one session. If it fails, does not do what was asked ({@code asAsked}), or changes the
     * model, it is undone: a cancel would leave the drawing changed (G-006).
     */
    static void edit(Drawing drawing, String name, Writes.Change change, BooleanSupplier asAsked) {
        Model model = drawing.model;
        Map<String, String> owners = owners(model);
        String before = whole(drawing);
        Writes.openSession(model, name);
        boolean done = false;
        try {
            change.run();
            done = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(drawing.id());
        } finally {
            Writes.closeOrUndo(model, done, () -> !whole(drawing).equals(before));
        }
        boolean good = false;
        try {
            if (!owners(model).equals(owners)) {
                throw new IllegalStateException("the model changed while the drawing was edited");
            }
            if (!asAsked.getAsBoolean()) {
                throw new IllegalStateException("the drawing is not as asked");
            }
            good = true;
        } finally {
            if (!good) {
                model.project.getCommandHistory().undo();
            }
        }
    }

    /**
     * Every element of the project's own with its owner, and from api_version 8 on with its lanes or subjects (CL-DGM-014 B5).
     * Cameo keeps notes of its own on a diagram; those do not count.
     */
    static Map<String, String> owners(Model model) {
        Map<String, String> owners = new HashMap<>();
        List<Element> open = new ArrayList<>(List.of(model.root));
        while (!open.isEmpty()) {
            Element element = open.remove(open.size() - 1);
            for (Element child : model.children(element)) {
                if (child.isEditable()) {
                    owners.put(child.getID(), element.getID() + (Api.VERSION >= 8 ? Behaviors.places(child) : ""));
                    open.add(child);
                }
            }
        }
        return owners;
    }

    /** Differs after any change the bridge makes to a drawing. */
    private static String whole(Drawing drawing) {
        return trace(drawing) + (Api.VERSION >= 9 ? Repairs.places(drawing.paths()) : "");
    }

    /** All but the labels of lines, which follow whatever happens to the line. */
    static String trace(Drawing drawing) {
        StringBuilder trace = new StringBuilder();
        List<PresentationElement> all = drawing.everything();
        drawing.placed().stream().filter(shape -> shape.outer() != null).forEach(shape -> all.add(shape.shape()));
        all.addAll(drawing.paths());
        for (PresentationElement one : all) {
            trace.append(one.getID()).append(' ');
            if (one instanceof ShapeElement shape) {
                trace.append(Drawing.bounds(shape));
            } else if (one instanceof PathElement path) {
                trace.append(path.getAllBreakPoints());
            }
            trace.append(Display.trace(one)).append('\n');
        }
        return trace.append(Display.trace(drawing.view)).toString();
    }

    static Map<String, Object> move(String diagramId, Tidy.Items<Tidy.Move> request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        Map<String, Tidy.Move> named = new HashMap<>();
        List<PresentationElement> found = new ArrayList<>();
        for (Tidy.Move move : request.items()) {
            found.add(drawing.listed(move.id()));
            named.put(move.id(), move);
        }
        if (!found.stream().allMatch(ShapeElement.class::isInstance)) {
            throw ApiError.notApplicable("path", "bounds");
        }
        found.forEach(shape -> Behaviors.refuseLane(shape, "bounds"));
        Map<String, Drawing.Placed> placed = new HashMap<>();
        drawing.placed().forEach(shape -> placed.put(shape.id(), shape));
        // The outer ones first: what is in them goes along, and then to its own place, if it is named itself.
        List<Drawing.Placed> order = new ArrayList<>();
        request.items().forEach(move -> order.add(placed.get(move.id())));
        order.sort(Comparator.comparingInt(shape -> depth(shape, placed)));
        for (Tidy.Move move : request.items()) {
            Drawing.Placed shape = placed.get(move.id());
            if (shape.outer() != null && !Drawing.isPlacedByCameo(shape.shape().getElement())
                    && !planned(placed.get(shape.outerId()), named, placed).contains(move.x(), move.y())) {
                throw ApiError.invalidShapeParent(shape.outerId(), "outside");
            }
        }
        for (Tidy.Move move : request.items()) {
            if (placed.get(move.id()).outer() == null) {
                Behaviors.requireBesideLanes(drawing, new Point(move.x(), move.y()));
            }
        }
        drawing.requireEditable();
        edit(drawing, "MCP move shapes", () -> {
            for (Drawing.Placed shape : order) {
                reshape(shape.shape(), named.get(shape.id()));
            }
            // An outer shape cannot get smaller than what was in it then, so ask again now that all is in its place.
            for (int i = order.size() - 1; i >= 0; i--) {
                Tidy.Move move = named.get(order.get(i).id());
                ShapeElement shape = order.get(i).shape();
                if (Api.VERSION >= 7 && move.width() != null
                        && !Drawing.bounds(shape).getSize().equals(new Dimension(move.width(), move.height()))
                        && placed.values().stream().anyMatch(inner -> shape.getID().equals(inner.outerId()))) {
                    reshape(shape, move);
                }
            }
        }, () -> outers(drawing).equals(outers(placed.values())) && order.stream()
                .filter(shape -> !Drawing.isPlacedByCameo(shape.shape().getElement())).allMatch(shape -> {
                    Tidy.Move move = named.get(shape.id());
                    return Drawing.bounds(shape.shape()).getLocation().equals(new Point(move.x(), move.y()));
                }));
        return drawing.contents();
    }

    private static void reshape(ShapeElement shape, Tidy.Move move) throws ReadOnlyElementException {
        Rectangle now = Drawing.bounds(shape);
        PresentationElementsManager.getInstance().reshapeShapeElement(shape, new Rectangle(move.x(), move.y(),
                move.width() == null ? now.width : move.width(), move.height() == null ? now.height : move.height()));
    }

    private static int depth(Drawing.Placed shape, Map<String, Drawing.Placed> placed) {
        return shape.outer() == null ? 0 : 1 + depth(placed.get(shape.outerId()), placed);
    }

    /** Where a shape will be: as asked for, or along with the one it lies in (CL-DGM-011 B5). */
    private static Rectangle planned(Drawing.Placed shape, Map<String, Tidy.Move> named, Map<String, Drawing.Placed> placed) {
        Rectangle place = new Rectangle(Drawing.bounds(shape.shape()));
        Tidy.Move move = named.get(shape.id());
        if (move != null) {
            place.setLocation(move.x(), move.y());
            if (move.width() != null) {
                place.setSize(move.width(), move.height());
            }
        } else if (shape.outer() != null) {
            Rectangle before = Drawing.bounds(shape.outer());
            Rectangle after = planned(placed.get(shape.outerId()), named, placed);
            place.translate(after.x - before.x, after.y - before.y);
        }
        return place;
    }

    private static Map<String, String> outers(Drawing drawing) {
        return outers(drawing.placed());
    }

    /** Which shape lies in which. */
    private static Map<String, String> outers(Collection<Drawing.Placed> placed) {
        Map<String, String> outers = new HashMap<>();
        placed.forEach(shape -> outers.put(shape.id(), shape.outerId()));
        return outers;
    }

    /** CL-DGM-012. Only the drawing changes: the element keeps its owner. */
    static Map<String, Object> reparent(String diagramId, Tidy.Reparent request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        if (!(drawing.listed(request.shapeId()) instanceof ShapeElement shape)) {
            throw ApiError.notApplicable("path", "parent_shape_id");
        }
        Behaviors.refuseLane(shape, "parent_shape_id");
        String outerId = request.parentShapeId();
        ShapeElement outer = drawing.outer(outerId);
        Map<String, String> outers = outers(drawing);
        Behaviors.requireSubjectKept(shape.getElement(), outers.get(request.shapeId()), outerId);
        for (String one = outerId; one != null; one = outers.get(one)) {
            if (one.equals(request.shapeId())) {
                throw ApiError.invalidShapeParent(outerId, "cycle");       // Cameo would say nothing (P-DGM-028)
            }
        }
        Point at = new Point(request.x(), request.y());
        Rectangle own = Drawing.bounds(shape);
        Rectangle whole = new Rectangle(own);
        drawing.placed().stream().filter(one -> request.shapeId().equals(one.outerId()) && Drawing.isOnBorder(one.shape().getElement()))
                .forEach(port -> whole.add(Drawing.bounds(port.shape())));
        Point corner = new Point(at.x + whole.x - own.x, at.y + whole.y - own.y);     // Cameo places the shape with its ports
        drawing.requirePlace(shape.getElement(), outer, at);
        drawing.requireAbsent(shape.getElement(), outer, shape);
        drawing.requireEditable();
        boolean moves = !Objects.equals(outers.put(request.shapeId(), outerId), outerId);
        Dimension size = Drawing.bounds(shape).getSize();
        List<ActivityPartition> partitions = Behaviors.partitions(shape.getElement());
        PresentationElementsManager manager = PresentationElementsManager.getInstance();
        edit(drawing, "MCP reparent shape", () -> {
            if (moves) {                                                   // false: the element keeps its owner in the model
                manager.movePresentationElement(shape, outer == null ? around(drawing, shape)
                        : Behaviors.parentFor(shape.getElement(), outer), corner, false);
                Behaviors.restorePartitions(shape.getElement(), partitions);
            }
            Rectangle now = Drawing.bounds(shape);
            if (!now.getSize().equals(size) || !now.getLocation().equals(at) && !Drawing.isPlacedByCameo(shape.getElement()) || !moves) {
                manager.reshapeShapeElement(shape, new Rectangle(at, size));
            }
        }, () -> outers(drawing).equals(outers) && (Drawing.isPlacedByCameo(shape.getElement())
                || Drawing.bounds(shape).getLocation().equals(at)));
        return drawing.contents();
    }

    /**
     * What Cameo keeps the shapes on a diagram in. Told the diagram itself, it leaves the shape inside and stretches the outer one
     * (P-DGM-034, P-DGM-040).
     */
    private static PresentationElement around(Drawing drawing, PresentationElement shape) {
        PresentationElement one = shape.getParent();
        while (one.getParent() != null && !one.getParent().equals(drawing.view)) {
            one = one.getParent();
        }
        return one;
    }

    static Map<String, Object> route(String diagramId, Tidy.Items<Tidy.Route> request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        List<PresentationElement> found = request.items().stream().map(route -> drawing.listed(route.id())).toList();
        List<PathElement> paths = new ArrayList<>();
        for (PresentationElement one : found) {
            if (!(one instanceof PathElement path)) {
                throw ApiError.notApplicable("shape", "points");
            }
            paths.add(path);
        }
        drawing.requireEditable();
        List<List<Point>> wanted = new ArrayList<>();
        for (int i = 0; i < paths.size(); i++) {
            List<Point> points = new ArrayList<>();
            request.items().get(i).points().forEach(at -> points.add(new Point(at.x(), at.y())));
            wanted.add(points);
        }
        edit(drawing, "MCP route paths", () -> {
            for (int i = 0; i < paths.size(); i++) {
                bend(drawing, paths.get(i), wanted.get(i));
            }
        }, () -> {
            for (int i = 0; i < paths.size(); i++) {
                if (!follows(paths.get(i), wanted.get(i))) {
                    return false;
                }
            }
            return true;
        });
        return drawing.contents();
    }

    /** Cameo wants the whole line, from the supplier to the client, in a style that leaves bends alone (CL-DGM-007 B1). */
    private static void bend(Drawing drawing, PathElement path, List<Point> points) throws ReadOnlyElementException {
        PresentationElementsManager manager = PresentationElementsManager.getInstance();
        Property style = Display.manager(path).getProperty(LINE_STYLE);
        if (style != null && !KEEP_BENDS.contains(String.valueOf(style.getValue()))) {
            PropertyManager changed = Display.manager(path).clone();
            changed.getProperty(LINE_STYLE).setValue("OBLIQUE");
            manager.setPresentationElementProperties(path, changed);
        }
        List<Point> line = new ArrayList<>(points);
        if (drawing.startsAtClient(path)) {
            Collections.reverse(line);
        }
        line.add(0, path.getSupplierPoint());
        line.add(path.getClientPoint());
        manager.changePathBreakPoints(path, line);
    }

    /** Cameo merges bends that make no difference, so lines are compared and not points (D-066). */
    private static boolean follows(PathElement path, List<Point> wanted) {
        List<Point> line = path.getAllBreakPoints();
        if (wanted.isEmpty()) {
            return line.size() <= 2;
        }
        return wanted.stream().allMatch(point -> {
            for (int i = 1; i < line.size(); i++) {
                if (Line2D.ptSegDist(line.get(i - 1).x, line.get(i - 1).y, line.get(i).x, line.get(i).y,
                        point.x, point.y) <= NEAR) {
                    return true;
                }
            }
            return false;
        });
    }

    static Map<String, Object> remove(String diagramId, Tidy.Items<String> request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        List<PresentationElement> asked = request.items().stream().map(drawing::listed).toList();
        Map<String, String> outers = outers(drawing);
        List<PresentationElement> alone = new ArrayList<>();
        for (PresentationElement one : asked) {
            if (Api.VERSION < 8 || !(one instanceof ShapeElement) || !Behaviors.isPin(one.getElement())) {
                alone.add(one);
            } else if (!goesWith(outers.get(one.getID()), request.items(), outers, drawing.lanes())) {
                throw ApiError.notApplicable(drawing.model.type(one.getElement()), "ids");        // CL-DGM-014 B3
            }
        }
        drawing.requireEditable();
        List<String> before = drawing.ids();
        edit(drawing, "MCP remove from diagram", () -> {
            for (PresentationElement one : alone) {
                if (drawing.ids().contains(one.getID())) {                 // a path may have gone with its shape
                    PresentationElementsManager.getInstance()
                            .deletePresentationElement(Behaviors.isLane(one) ? one.getParent() : one);     // all lanes, or none
                }
            }
        }, () -> Collections.disjoint(drawing.ids(), request.items()));
        List<String> removed = new ArrayList<>(before);
        removed.removeAll(new HashSet<>(drawing.ids()));
        Map<String, Object> reply = drawing.contents();
        reply.put("removed_ids", Specifications.sorted(removed));
        return reply;
    }

    /** Is this shape among those that go, or in one of them? All lanes go when one does (CL-DGM-015 B4). */
    private static boolean goesWith(String id, List<String> asked, Map<String, String> outers, List<ShapeElement> lanes) {
        boolean lanesGo = lanes.stream().anyMatch(lane -> asked.contains(lane.getID()));
        for (String one = id; one != null; one = outers.get(one)) {
            String shape = one;
            if (asked.contains(shape) || lanesGo && lanes.stream().anyMatch(lane -> lane.getID().equals(shape))) {
                return true;
            }
        }
        return false;
    }

    static Map<String, Object> previewLayout(String diagramId, Tidy.Layout request) {
        Drawing drawing = layoutable(diagramId, request);
        return Json.object("diagram_id", diagramId, "preview", true, "shape_count", drawing.placed().size(),
                "path_count", drawing.paths().size());
    }

    private static Drawing layoutable(String diagramId, Tidy.Layout request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        Behaviors.requireNoLanes(drawing);
        int count = drawing.ids().size();
        if (count > LAYOUT_MAX) {
            throw ApiError.diagramTooLarge(LAYOUT_MAX, count);
        }
        drawing.requireEditable();
        return drawing;
    }

    static Map<String, Object> layout(String diagramId, Tidy.Layout request) {
        Drawing drawing = layoutable(diagramId, request);
        Writes.requireNoSession(drawing.model.project);
        Set<String> before = new HashSet<>(drawing.ids());
        // Cameo lays out only what is selected, if anything is, so for that moment nothing may be (B5).
        List<PresentationElement> selected = new ArrayList<>(drawing.view.getSelected());
        if (!selected.isEmpty()) {
            drawing.view.setSelected(List.of());
        }
        try {
            edit(drawing, "MCP lay out diagram", () -> {
                if (!Layouting.layout(drawing.view)) {
                    throw new IllegalStateException("Cameo did not lay the diagram out");
                }
            }, () -> new HashSet<>(drawing.ids()).equals(before));
        } finally {
            if (!selected.isEmpty()) {
                drawing.view.setSelected(selected);
            }
        }
        Map<String, Object> reply = drawing.contents();
        reply.put("preview", false);
        return reply;
    }
}
