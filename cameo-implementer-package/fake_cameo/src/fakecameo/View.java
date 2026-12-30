package fakecameo;

import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.NoRectangleDefinedException;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.magicdraw.uml.symbols.shapes.DiagramFrameView;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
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
    final View parent;                            // null for a diagram
    final PresentationElement self;
    final List<View> children = new ArrayList<>();
    final String type;                            // a diagram's type
    Rectangle bounds;
    View client;
    View supplier;
    List<Point> bends = List.of();                // a path's, from the supplier to the client
    List<View> selection = List.of();             // a diagram's
    PropertyManager settings;
    boolean loaded = true;
    boolean settled;                              // the first close with a shape on it is over (P-DGM-015)

    private View(String id, FakeElement element, View parent, String kind, String type) {
        this.id = id;
        this.element = element;
        this.parent = parent;
        this.type = type;
        this.self = switch (kind) {
            case "diagram" -> new DiagramPresentationElement(this, new DiagramType(type));
            case "frame" -> new DiagramFrameView(this);
            case "tree" -> new TreeView(this);
            case "path" -> new PathElement(this) { };
            default -> new ShapeElement(this) { };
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
        return made;
    }

    boolean isShape() {
        return self instanceof ShapeElement && !(self instanceof DiagramFrameView) && !(self instanceof TreeView);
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
                children.forEach(c -> list.add(c.self));
            }
            return list;
        }
    }

    public Rectangle bounds() throws NoRectangleDefinedException {
        synchronized (World.LOCK) {
            if (parent == null) {
                return Canvas.frame(this);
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
            one.put("bounds", List.of(bounds.x, bounds.y, bounds.width, bounds.height));
        }
        one.put("inside", children.stream().map(v -> (Object) v.id).toList());
        one.put("settings", Canvas.changed(this));
        if (isPath()) {
            one.put("bends", bends.stream().map(p -> (Object) List.of(p.x, p.y)).toList());
            one.put("client", client.id);
            one.put("supplier", supplier.id);
        }
        return one;
    }
}
