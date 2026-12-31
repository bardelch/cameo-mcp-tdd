package fakecameo;

import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.properties.BooleanProperty;
import com.nomagic.magicdraw.properties.ChoiceProperty;
import com.nomagic.magicdraw.properties.ColorProperty;
import com.nomagic.magicdraw.properties.FontProperty;
import com.nomagic.magicdraw.properties.NumberProperty;
import com.nomagic.magicdraw.properties.Property;
import com.nomagic.magicdraw.properties.PropertyManager;
import com.nomagic.magicdraw.ui.browser.Node;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue;
import java.awt.Color;
import java.awt.Font;
import java.awt.Point;
import java.awt.Rectangle;
import java.awt.image.BufferedImage;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;
import javax.swing.SwingUtilities;

/** Editing a drawing beyond placing shapes: lines, settings, layout and pictures; and what the user has selected. */
public final class Canvas {
    private static final long PIXELS_MAX = 25_000_000;                    // CL-DGM-005 B3
    private static String failNext;                                       // the next layout, route or picture
    private static String surprise;                                       // what the next edit of a drawing does to the model
    private static List<Object> selectedInTree = List.of();

    private Canvas() {
    }

    // ---- settings (P-DSP-001): some of the IDs and values that Cameo has

    static PropertyManager settings(String kind) {
        List<Property> list = new ArrayList<>();
        switch (kind) {
            case "diagram" -> {
                list.add(new BooleanProperty("SHOW_GRID", "Show Grid", false));
                list.add(new NumberProperty("GRID_SIZE", "Grid Size", 7));
                list.add(new ColorProperty("DIAGRAM_BACKGROUND_COLOR", "Background Color", Color.WHITE));
            }
            case "path" -> {
                list.add(new ChoiceProperty("LINK_LINE_STYLE", "Path Style", "RECTILINEAR", List.of("RECTILINEAR", "OBLIQUE", "BEZIER")));
                list.add(new ColorProperty("PEN_COLOR", "Pen Color", Color.BLACK));
                list.add(new BooleanProperty("SHOW_NAME", "Show Name", true));
            }
            default -> {
                list.add(new FontProperty("FONT", "Font", new Font(Font.DIALOG, Font.PLAIN, 11)));
                list.add(new ColorProperty("FILL_COLOR", "Fill Color", new Color(221, 205, 158)));
                list.add(new ColorProperty("PEN_COLOR", "Pen Color", null));
                list.add(new NumberProperty("LINE_WIDTH", "Line Width", 1));
                list.add(new BooleanProperty("AUTOSIZE", "Autosize", false));
                list.add(new BooleanProperty("SUPPRESS_CLASS_OPERATIONS", "Suppress Operations", true));
                list.add(new ChoiceProperty("STEREOTYPES_DISPLAY_MODE", "Show Stereotypes", "STEREOTYPE_DISPLAY_MODE_TEXT",
                        List.of("STEREOTYPE_DISPLAY_MODE_TEXT", "STEREOTYPE_DISPLAY_MODE_DO_NOT_DISPLAY_STEREOTYPES")));
            }
        }
        return new PropertyManager(list);
    }

    static Map<String, Object> changed(View view) {
        Map<String, Object> values = new TreeMap<>();
        view.settings.getProperties().forEach(p -> values.put(p.getID(), String.valueOf(p.getValue())));
        return values;
    }

    static boolean fitsItself(View shape) {
        return Boolean.TRUE.equals(shape.settings.getProperty("AUTOSIZE").getValue());
    }

    public static void set(PresentationElement of, PropertyManager wanted) throws ReadOnlyElementException {
        World.beforeEdit("setPresentationElementProperties");
        synchronized (World.LOCK) {
            View view = World.editable(of);
            PropertyManager before = view.settings;
            if (wanted == before || wanted.getProperties().stream().anyMatch(before.getProperties()::contains)) {
                throw World.notModeled("setting properties that are not clones");
            }
            view.settings = wanted;
            Rectangle old = new Rectangle(view.bounds == null ? new Rectangle() : view.bounds);
            if (view.isShape() && fitsItself(view)) {                     // P-DGM-020
                view.bounds = new Rectangle(old.getLocation(), World.smallest(view.element));
            }
            World.did(() -> {                                             // P-DGM-009: a cancel takes a setting back
                view.settings = before;
                view.bounds = view.parent == null ? null : old;
            });
            startle(view);
        }
    }

    // ---- lines

    static List<Point> copy(List<Point> points) {
        List<Point> copies = new ArrayList<>();
        points.forEach(p -> copies.add(new Point(p)));
        return copies;
    }

    static List<Point> line(View path) {
        List<Point> bends = path.bends;
        Point from = middle(path.supplier);
        Point to = middle(path.client);
        List<Point> all = copy(bends);
        all.add(0, border(path.supplier.bounds, bends.isEmpty() ? to : bends.get(0)));
        all.add(border(path.client.bounds, bends.isEmpty() ? from : bends.get(bends.size() - 1)));
        return all;
    }

    private static Point middle(View shape) {
        return new Point((int) shape.bounds.getCenterX(), (int) shape.bounds.getCenterY());
    }

    /** Where the line from the middle of a shape to a point leaves the shape. */
    private static Point border(Rectangle shape, Point to) {
        double dx = to.x - shape.getCenterX();
        double dy = to.y - shape.getCenterY();
        double out = Math.max(Math.abs(dx) / (shape.width / 2.0), Math.abs(dy) / (shape.height / 2.0));
        return out <= 1 ? new Point((int) shape.getCenterX(), (int) shape.getCenterY())
                : new Point((int) Math.round(shape.getCenterX() + dx / out), (int) Math.round(shape.getCenterY() + dy / out));
    }

    public static void route(PresentationElement of, List<Point> given) throws ReadOnlyElementException {
        World.beforeEdit("changePathBreakPoints");
        synchronized (World.LOCK) {
            View path = World.editable(of);
            List<Point> before = path.bends;
            String mode = take("elsewhere");
            List<Point> kept = new ArrayList<>();
            for (int i = 1; i < given.size() - 1; i++) {                  // P-DGM-007: the ends are not looked at
                kept.add(new Point(given.get(i)));
            }
            path.bends = kept;
            merge(path);
            if ("RECTILINEAR".equals(path.settings.getProperty("LINK_LINE_STYLE").getValue()) || mode != null) {
                path.bends.forEach(p -> p.translate(45, 45));             // P-DGM-012: they end up elsewhere
                if (path.bends.isEmpty() && middle(path.client).x != middle(path.supplier).x) {
                    path.bends = List.of(new Point(middle(path.client).x, middle(path.supplier).y));     // P-DGM-006
                }
            }
            World.did(() -> {
                if (!World.cancelling()) {                                // P-DGM-009
                    path.bends = before;
                }
            });
            startle(path);
        }
    }

    /** Puts a line's labels where Cameo would put them (P-DGM-047). */
    public static void resetLabels(PresentationElement of) throws ReadOnlyElementException {
        World.beforeEdit("resetLabelPositions");
        synchronized (World.LOCK) {
            View path = World.editable(of);
            Point dragged = path.dragged;
            List<Point> bends = path.bends;
            path.dragged = new Point();
            if (take("elsewhere") != null) {                              // made up: a version of Cameo that also touches the line
                path.bends = List.of(new Point(middle(path.supplier).x + 45, middle(path.supplier).y + 245));
            }
            World.did(() -> {
                if (!World.cancelling()) {                                // P-DGM-047: a cancel does not move a label back
                    path.dragged = dragged;
                    path.bends = bends;
                }
            });
            startle(path);
        }
    }

    /** The user drags the labels of this line; in no session here, and in no undo step. */
    static void dragLabels(String diagramId, String pathId, int dx, int dy) {
        synchronized (World.LOCK) {
            View drawing = World.drawing(diagramId);
            drawing.all().stream().filter(v -> v.id.equals(pathId)).findFirst().orElseThrow().dragged = new Point(dx, dy);
        }
    }

    /** P-DGM-023: bends that repeat, are close together or lie on the line anyway make no difference and go. */
    private static void merge(View path) {
        for (int i = 0; i < path.bends.size(); ) {
            List<Point> all = line(path);
            Point before = all.get(i);
            Point here = all.get(i + 1);
            if (before.distance(here) <= 3 || java.awt.geom.Line2D.ptSegDist(before.x, before.y, all.get(i + 2).x, all.get(i + 2).y, here.x, here.y) < 1) {
                path.bends.remove(i);
            } else {
                i++;
            }
        }
    }

    public static PropertyManager settings(PresentationElement of) {
        synchronized (World.LOCK) {
            return World.viewOf(of).settings();
        }
    }

    // ---- layout

    public static boolean layout(PresentationElement of, boolean useCommands) {
        World.beforeEdit("layout");
        synchronized (World.LOCK) {
            View drawing;
            try {
                drawing = World.editable(of);
            } catch (ReadOnlyElementException e) {
                throw World.notModeled("a layout of a read-only diagram");
            }
            if (!useCommands) {
                throw World.notModeled("a layout that cannot be undone");
            }
            if (take("false") != null) {
                return false;
            }
            if (drawing.children.stream().anyMatch(View::isSwimlane)) {
                throw World.notModeled("a layout with lanes, which moves them and leaves the nodes (P-DGM-040)");
            }
            List<View> shapes = drawing.children.stream().filter(View::isShape)
                    .filter(v -> drawing.selection.isEmpty() || drawing.selection.contains(v)).toList();
            Map<View, Rectangle> places = drawing.places();
            Map<View, List<Point>> bends = new LinkedHashMap<>();
            int y = 49;                                                   // P-DGM-008: one below the other, and wider
            for (View shape : shapes) {
                shape.moveTo(new Point(28, y));                            // with what is in it: assumed
                shape.bounds.width = Math.max(80, shape.bounds.width);
                y += shape.bounds.height + 30;
            }
            for (View path : drawing.all().stream().filter(View::isPath).toList()) {
                if (shapes.stream().anyMatch(s -> path.client.isIn(s) || path.supplier.isIn(s))) {
                    bends.put(path, path.bends);
                    path.bends = List.of();
                }
            }
            View tree = shapes.isEmpty() || drawing.children.stream().anyMatch(v -> v.describe().get("kind").equals("tree")) ? null
                    : drawing.child(World.newId(), null, "tree", new Rectangle(45, 100, 40, 0));       // P-DGM-016
            World.did(() -> {
                if (!World.cancelling()) {                                // P-DGM-009
                    View.putBack(places);
                    bends.forEach((path, points) -> path.bends = points);
                    drawing.children.remove(tree);
                }
            });
            startle(drawing);
            return true;
        }
    }

    // ---- pictures

    /** The frame, which wraps the content, with room for the header (P-DGM-005, P-DGM-016). */
    static Rectangle frame(View drawing) {
        int right = 258;
        int bottom = 53;
        for (View shown : drawing.all()) {
            if (shown.isShape()) {
                right = Math.max(right, shown.place().x + shown.place().width);
                bottom = Math.max(bottom, shown.place().y + shown.place().height);
            }
            for (Point bend : shown.bends) {
                right = Math.max(right, bend.x);
                bottom = Math.max(bottom, bend.y);
            }
        }
        return new Rectangle(5, 5, right + 15, bottom + 15);
    }

    public static BufferedImage picture(PresentationElement of, boolean justSelected, int scale) throws java.io.IOException {
        onScreen("a picture of a diagram");
        Rectangle frame;
        List<Rectangle> boxes = new ArrayList<>();
        synchronized (World.LOCK) {
            View drawing = World.viewOf(of);
            if (justSelected || !drawing.loaded) {
                throw World.notModeled("a picture of a selection, or of a diagram without ensureLoaded()");
            }
            if (take("null") != null) {
                return null;
            }
            frame = frame(drawing);
            drawing.all().stream().filter(View::isShape).forEach(v -> boxes.add(new Rectangle(v.bounds)));
        }
        long width = (frame.width + 10L) * scale / 100;                   // P-DGM-005, P-DGM-021
        long height = (frame.height + 10L) * scale / 100;
        if (width * height > PIXELS_MAX) {
            throw World.notModeled("a picture of more than 25,000,000 pixels, which could exhaust the memory");
        }
        BufferedImage image = new BufferedImage((int) width, (int) height, BufferedImage.TYPE_BYTE_GRAY);
        java.awt.Graphics2D pen = image.createGraphics();
        pen.scale(scale / 100.0, scale / 100.0);
        pen.setColor(Color.WHITE);
        pen.fillRect(0, 0, frame.width + 10, frame.height + 10);
        pen.setColor(Color.LIGHT_GRAY);
        boxes.forEach(b -> pen.fillRect(b.x, b.y, b.width, b.height));
        pen.dispose();
        if (take("noisy") != null) {
            new Random(1).nextBytes(((java.awt.image.DataBufferByte) image.getRaster().getDataBuffer()).getData());
        }
        return image;
    }

    // ---- what the user has selected

    /** The user interface is read where it lives (CL-GUI-001 B1). */
    static void onScreen(String what) {
        if (!SwingUtilities.isEventDispatchThread()) {
            throw World.notModeled(what + " on another thread than the user interface's");
        }
    }

    static void select(View drawing, List<PresentationElement> elements) {
        onScreen("selecting on a diagram");
        synchronized (World.LOCK) {
            drawing.selection = elements.stream().map(e -> anywhere(drawing, e)).toList();
        }
    }

    private static View anywhere(View in, PresentationElement wanted) {
        for (View child : in.children) {
            View found = child.self == wanted ? child : anywhere(child, wanted);
            if (found != null) {
                return found;
            }
        }
        return null;
    }

    public static Node[] selectedNodes() {
        onScreen("reading what is selected in the tree");
        return selectedInTree.stream().map(Node::new).toArray(Node[]::new);
    }

    // ---- what a test can arrange

    /** The user opens this diagram and selects these on it, by presentation ID. */
    static void show(String diagramId, List<String> selected) {
        synchronized (World.LOCK) {
            View drawing = World.drawing(diagramId);
            drawing.loaded = true;
            List<View> views = new ArrayList<>();
            collect(drawing, selected, views);
            drawing.selection = views;
            World.toFront(drawing);
        }
    }

    private static void collect(View in, List<String> ids, List<View> into) {
        for (View child : in.children) {
            if (ids.contains(child.id)) {
                into.add(child);
            }
            collect(child, ids, into);
        }
    }

    /** The user selects these in the containment tree; "-" is a line that stands for no element. */
    static void selectInTree(List<String> ids) {
        List<Object> objects = new ArrayList<>();
        ids.forEach(id -> objects.add(id.equals("-") ? "a line without an element" : World.byId(id)));
        selectedInTree = objects;
    }

    static List<Object> selection(View drawing) {
        return drawing.selection.stream().map(v -> (Object) v.id).toList();
    }

    static void failNext(String how) {
        synchronized (World.LOCK) {
            failNext = how;
        }
    }

    static String take(String how) {
        if (!how.equals(failNext)) {
            return null;
        }
        failNext = null;
        return how;
    }

    static void surprise(String how) {
        synchronized (World.LOCK) {
            surprise = how;
        }
    }

    /** Made up: an edit of a drawing that touches the model, as might happen on a kind of diagram nobody has tried. */
    static void startle(View view) {
        String how = surprise;
        surprise = null;
        if (how == null) {
            return;
        }
        FakeElement diagram = view.root().element;
        FakeElement home = diagram.owner;
        switch (how) {
            case "bookkeeping" -> add(StringTaggedValue.class, diagram);  // P-DGM-007: a diagram has tagged values
            case "adds" -> add(Package.class, home);
            case "loses" -> World.discard(bystander(home));
            case "moves" -> {
                FakeElement one = bystander(home);
                World.discard(one);
                World.attachTo(one, World.rootElement(), 0);
            }
            case "inPartition", "subject" -> Lanes.surprise(view.root(), how);
            default -> throw new IllegalArgumentException("surprise bookkeeping, adds, loses, moves, inPartition or subject");
        }
    }

    private static void add(Class<? extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> type, FakeElement owner) {
        World.attachTo(World.newElement(type), owner, owner.children.size());
    }

    /** An element beside the diagram that is not on it. */
    private static FakeElement bystander(FakeElement home) {
        return home.children.stream().filter(e -> e.name.equals("Bystander") && !(e.self instanceof Diagram)).findFirst().orElseThrow();
    }

    /** A diagram "Crowded" with this many text boxes on it, in the root. */
    static void plantCrowd(int count) {
        synchronized (World.LOCK) {
            View drawing = World.plantDiagram("Crowded");
            for (int i = 0; i < count; i++) {
                drawing.child(World.newId(), null, "shape", new Rectangle(100 + 10 * i, 100, 60, 20));
            }
        }
    }
}
