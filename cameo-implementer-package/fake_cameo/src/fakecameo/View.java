package fakecameo;

import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.NoRectangleDefinedException;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.magicdraw.uml.symbols.shapes.DiagramFrameView;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView;
import com.nomagic.magicdraw.uml.symbols.shapes.TreeView;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.magicdraw.properties.PropertyManager;
import com.nomagic.magicdraw.uml.DiagramType;
import java.awt.Point;
import java.awt.Rectangle;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** The state behind something drawn. Only the fake makes these; a plugin sees the presentation element. */
public final class View {
    final String id;
    final FakeElement element;                    // null for a text box
    final String kind;                            // diagram, frame, tree, path, shape, or inner for what a shape consists of itself
    View parent;                                  // null for a diagram
    final PresentationElement self;
    final List<View> children = new ArrayList<>();
    final String type;                            // a diagram's type
    Rectangle bounds;
    private View container;                       // a diagram's
    View client;
    View supplier;
    List<Point> bends = List.of();                // a path's, from the supplier to the client
    List<View> selection = List.of();             // a diagram's
    PropertyManager settings;
    View cell;                                    // a lane's header: the rest of the lane
    View lane;                                    // a lane's cell: its header
    private final List<View> labels = new ArrayList<>();                 // a path's, in the order of LABELS
    Point dragged = new Point();                  // how far the user has moved a path's labels
    boolean loaded = true;
    boolean settled;                              // the first close with a shape on it is over (P-DGM-015)

    private View(String id, FakeElement element, View parent, String kind, String type) {
        this.id = id;
        this.element = element;
        this.parent = parent;
        this.type = type;
        this.kind = kind;
        this.self = switch (kind) {
            case "diagram" -> new DiagramPresentationElement(this, new DiagramType(type));
            case "frame" -> new DiagramFrameView(this);
            case "tree" -> new TreeView(this);
            case "path" -> new PathElement(this) { };
            case "inner" -> Look.inner(this, type);
            default -> Look.of(this);
        };
        this.settings = Canvas.settings(kind);
    }

    static View diagram(String id, FakeElement element, String type) {
        View made = new View(id, element, null, "diagram", type);
        made.child(World.newId(), element, "frame", new Rectangle(5, 5, 1262, 753));             // P-DGM-002
        return made;
    }

    /** Adds something drawn on or in this. */
    View child(String childId, FakeElement shown, String kind, Rectangle place) {
        View made = new View(childId, shown, this, kind, null);
        made.bounds = place;
        children.add(made);
        if (made.isPath()) {
            LABELS.forEach(look -> made.labels.add(new View(made.id + "_" + look, null, made, "inner", look)));
        }
        return made;
    }

    // ---- a line's labels (P-DGM-047, P-DGM-048): what they show and how large they are is probed, their exact place is not

    private static final List<String> LABELS = List.of("TextBoxView", "TextBoxWithIconView", "TextBoxView of flows", "RoleView");

    /** Which of LABELS this is, or -1. */
    private int which() {
        return type == null ? -1 : LABELS.indexOf(type);
    }

    /** What Cameo shows on this line now. */
    private List<View> labels() {
        return labels.stream().filter(label -> switch (label.which()) {
            case 0 -> element != null && !element.name.isEmpty() && Boolean.TRUE.equals(settings.getProperty("SHOW_NAME").getValue());
            case 1 -> element != null && List.of("Include", "Extend").contains(element.kind);
            default -> element != null && element.kind.equals("Connector");                  // an empty one for the flows, and what is no label at all
        }).toList();
    }

    private Rectangle labelPlace() {
        int which = which();
        List<Point> line = Canvas.line(parent);
        Point a = line.get((line.size() - 1) / 2);
        Point b = line.get(line.size() / 2);
        int width = which == 2 ? 0 : which == 3 ? 10 : 6 * name().length();
        Rectangle place = new Rectangle((a.x + b.x - width) / 2, (a.y + b.y) / 2 - (which == 1 ? 30 : 15), width, which == 2 ? 0 : 12);
        if (which < 2) {
            place.translate(parent.dragged.x, parent.dragged.y);
        }
        return place;
    }

    /** The text of a label. What Cameo says for other things was not probed. */
    public String name() {
        synchronized (World.LOCK) {
            return switch (which()) {
                case 0 -> parent.element.name;
                case 1 -> "\u00ab" + parent.element.kind.toLowerCase(java.util.Locale.ROOT) + "\u00bb";
                case 2 -> "";
                default -> throw World.notModeled("the name of something drawn that is not a label");
            };
        }
    }

    /** One of the parts that Cameo makes a shape of: its header, a compartment, a row. */
    View inner(String look, FakeElement shown) {
        View made = new View(World.newId(), shown, this, "inner", look);
        made.bounds = new Rectangle(bounds == null ? new Rectangle() : bounds);
        children.add(made);
        return made;
    }

    boolean isShape() {
        return kind.equals("shape");
    }

    /** On the border of its outer shape: a port, or an action's pin. */
    boolean isPort() {
        return isShape() && element != null && (element.kind.equals("Port") || isPin());
    }

    private boolean isPin() {
        return Lanes.PINS.contains(element.kind);
    }

    /** What holds all lanes of a diagram. */
    boolean isSwimlane() {
        return self instanceof SwimlaneView;
    }

    boolean isLifeline() {
        return isShape() && element != null && element.kind.equals("Lifeline");
    }

    /** With a lane's cell. */
    Rectangle place() {
        return cell == null ? bounds : bounds.union(cell.bounds);
    }

    /** Everything drawn on or in this, at any depth. */
    List<View> all() {
        List<View> all = new ArrayList<>();
        for (View child : children) {
            all.add(child);
            all.addAll(child.all());
        }
        return all;
    }

    /** The shapes that lie directly in this one, or directly on this diagram, whatever compartment is between. */
    List<View> shapes() {
        List<View> found = new ArrayList<>();
        for (View child : children) {
            if (child.isShape()) {
                found.add(child);
            } else if (child.lane == null) {                              // what is in a lane's cell is in the lane
                found.addAll(child.shapes());
            }
        }
        if (cell != null) {
            found.addAll(cell.shapes());
        }
        return found;
    }

    /** The shape it lies in, or null. */
    View outer() {
        View above = parent;
        while (above != null && !above.isShape()) {
            above = above.lane != null ? above.lane : above.parent;
        }
        return above;
    }

    /** In it, or in the lane that it is the header of. */
    boolean isOn(View other) {
        return isIn(other) || other.cell != null && isIn(other.cell);
    }

    boolean isIn(View other) {
        return this == other || parent != null && parent.isIn(other);
    }

    /** What a new shape has in it from the start (P-DGM-027). A row for an attribute or a port is a view of that element too. */
    void furnish() {
        switch (self.getClass().getSimpleName()) {
            case "ClassView" -> {
                View header = inner("ClassHeaderView", element);
                for (FakeElement owned : element.children) {
                    if (owned.kind.equals("Property")) {
                        header.inner("CustomCompartmentView", element).inner("AttributeView", owned);
                    } else if (owned.kind.equals("Port")) {
                        header.inner("PortsCompartmentView", element).inner("AttributeView", owned);
                    }
                }
                inner("StructureCompartmentView", element);
            }
            case "PartView" -> {
                inner("PartHeaderView", element);
                inner("StructureCompartmentView", element.linked("type").isEmpty() ? null : element.linked("type").get(0));
            }
            case "PortView" -> inner("AbstractShapeWithLabelsInsideHeader", element);
            case "PackageView" -> {
                inner("PackageHeaderView", element);
                inner("InnerElementsCompartmentView", element);
            }
            case "OpaqueActionView", "CallBehaviorActionView" -> element.children.stream().filter(e -> Lanes.PINS.contains(e.kind)).forEach(pin -> Lanes.addPin(this, pin));
            case "StateView" -> {
                inner("RegionsCompartmentView", element);
                if (element.children.stream().anyMatch(e -> e.kind.equals("Region"))) {
                    Lanes.region(this);
                }
            }
            default -> {
            }
        }
    }

    /** Where Cameo puts a shape for this element: a part in a part and a state in a State go into a compartment, all else into the shape itself (P-DGM-027). */
    View holder(FakeElement shown) {
        return isShape() && element != null && element.kind.equals("State") ? Lanes.region(this) : !shown.kind.equals("Property") ? this
                : children.stream().filter(v -> v.self.getClass().getSimpleName().equals("StructureCompartmentView")).findFirst().orElse(this);
    }

    // ---- places

    Map<View, Rectangle> places() {
        Map<View, Rectangle> places = new LinkedHashMap<>();
        all().stream().filter(v -> v.bounds != null).forEach(v -> places.put(v, new Rectangle(v.bounds)));
        return places;
    }

    static void putBack(Map<View, Rectangle> places) {
        places.forEach((view, place) -> view.bounds = place);
    }

    /** With all that is in it, by the same distance (P-DGM-028). */
    void moveTo(Point at) {
        int dx = at.x - bounds.x;
        int dy = at.y - bounds.y;
        all().forEach(v -> v.bounds.translate(dx, dy));
        bounds.translate(dx, dy);
    }

    /** What Cameo does after a change: a port goes to the border, and a shape is large enough for what is in it (P-DGM-027, P-DGM-028). */
    void settle() {
        View outer = outer();
        if (cell != null) {
            return;                                                       // a lane does not grow (P-DGM-036)
        }
        if (isPort()) {
            if (outer != null) {
                moveTo(atBorder(outer.bounds));
            }
            return;
        }
        for (View inside : shapes()) {
            if (inside.isPort()) {
                inside.moveTo(inside.atBorder(bounds));
            } else {
                Rectangle room = new Rectangle(inside.bounds);
                room.setSize(room.width + 4, room.height + 4);
                bounds.add(room);
            }
        }
        if (outer != null) {
            outer.settle();
        }
    }

    /** The place on the nearest border, half outside. */
    private Point atBorder(Rectangle of) {
        if (isPin()) {                                                    // P-DGM-044: right outside; that the action can grow is not modeled
            int across = Math.max(of.x, Math.min(of.x + of.width - 12, bounds.x));
            int down = Math.max(of.y, Math.min(of.y + of.height - 12, bounds.y));
            return bounds.x < of.x ? new Point(of.x - 12, down) : bounds.x >= of.x + of.width ? new Point(of.x + of.width, down)
                    : new Point(across, bounds.y < of.y ? of.y - 12 : of.y + of.height);
        }
        int x = Math.max(of.x, Math.min(of.x + of.width, bounds.x + 7));
        int y = Math.max(of.y, Math.min(of.y + of.height, bounds.y + 7));
        int left = x - of.x;
        int right = of.x + of.width - x;
        int top = y - of.y;
        int bottom = of.y + of.height - y;
        int least = Math.min(Math.min(left, right), Math.min(top, bottom));
        if (least == left || least == right) {
            return new Point(least == left ? of.x - 7 : of.x + of.width - 8, y - 7);
        }
        return new Point(x - 7, least == top ? of.y - 7 : of.y + of.height - 8);
    }

    boolean isPath() {
        return self instanceof PathElement;
    }

    View root() {
        return parent == null ? this : parent.root();
    }

    // ---- what a plugin can ask, through the presentation element

    public String id() {
        return id;
    }

    public Element element() {
        return element == null ? null : element.self;
    }

    public List<PresentationElement> shown() {
        synchronized (World.LOCK) {
            List<PresentationElement> list = new ArrayList<>();
            if (root().loaded) {
                (isPath() ? labels() : children).forEach(c -> list.add(c.self));
            }
            return list;
        }
    }

    public Rectangle bounds() throws NoRectangleDefinedException {
        synchronized (World.LOCK) {
            if (parent == null) {
                return Canvas.frame(this);
            }
            if (which() >= 0) {
                return labelPlace();
            }
            if (bounds == null) {
                throw new NoRectangleDefinedException();
            }
            return new Rectangle(bounds);
        }
    }

    public DiagramPresentationElement diagram() {
        return (DiagramPresentationElement) root().self;
    }

    /** Null for a diagram. Between a shape on the diagram and the diagram itself Cameo has a container without an element (P-DGM-027). */
    public PresentationElement parent() {
        synchronized (World.LOCK) {
            if (parent == null) {
                return null;
            }
            return parent.parent != null || !isShape() && !isSwimlane() ? parent.self : parent.container();
        }
    }

    /** Whether this is what holds the shapes directly on this diagram. */
    boolean isContainer(PresentationElement one) {
        return container != null && container.self == one;
    }

    private PresentationElement container() {
        if (container == null) {
            container = new View(id + "_shapes", null, this, "inner", switch (type) {                 // P-DGM-035
                case "SysML Activity Diagram" -> "ActivityObjectViewContainer";
                case "SysML State Machine Diagram" -> "StateObjectViewContainer";
                case "SysML Sequence Diagram" -> "SequenceObjectViewContainer";
                default -> "DiagramObjectViewContainer";
            });
            container.bounds = bounds;
        }
        return container.self;
    }

    public PresentationElement client() {
        return client == null ? null : client.self;
    }

    public PresentationElement supplier() {
        return supplier == null ? null : supplier.self;
    }

    public List<Point> bends() {
        synchronized (World.LOCK) {
            return Canvas.copy(bends);
        }
    }

    /** With its two ends, which lie on the borders of the shapes. */
    public List<Point> line() {
        synchronized (World.LOCK) {
            return Canvas.line(this);
        }
    }

    public PropertyManager settings() {
        return settings;
    }

    public List<PresentationElement> selected() {
        Canvas.onScreen("reading what is selected on a diagram");
        List<PresentationElement> list = new ArrayList<>();
        selection.forEach(v -> list.add(v.self));
        return list;
    }

    public void select(List<PresentationElement> elements) {
        Canvas.select(this, elements);
    }

    public boolean isEditable() {
        return !root().element.attached;
    }

    public boolean isLoaded() {
        synchronized (World.LOCK) {
            return root().loaded;
        }
    }

    public void load() {
        synchronized (World.LOCK) {
            if (!loaded && !javax.swing.SwingUtilities.isEventDispatchThread()) {
                throw World.notModeled("loading a diagram on another thread than the EDT (CL-DGM-004 B5)");
            }
            loaded = true;
        }
    }

    // ---- for the tests

    Map<String, Object> describe() {
        Map<String, Object> one = new LinkedHashMap<>();
        one.put("id", id);
        one.put("kind", self instanceof DiagramFrameView ? "frame" : self instanceof TreeView ? "tree" : isPath() ? "path" : "shape");
        one.put("element", element == null ? null : element.id);
        if (bounds != null) {
            Rectangle place = place();
            one.put("bounds", List.of(place.x, place.y, place.width, place.height));
        }
        one.put("inside", children.stream().map(v -> (Object) v.id).toList());
        one.put("shapes", shapes().stream().map(v -> (Object) v.describe()).toList());
        one.put("settings", Canvas.changed(this));
        if (isPath()) {
            one.put("bends", bends.stream().map(p -> (Object) List.of(p.x, p.y)).toList());
            one.put("client", client.id);
            one.put("labels", labels().stream().filter(v -> !v.type.equals("RoleView")).map(v -> {
                Rectangle at = v.labelPlace();
                return (Object) Map.of("id", v.id, "text", v.name(), "bounds", List.of(at.x, at.y, at.width, at.height));
            }).toList());
            one.put("supplier", supplier.id);
        }
        return one;
    }
}
