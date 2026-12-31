package fakecameo;

import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import java.awt.Point;
import java.awt.Rectangle;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/**
 * Behavior diagrams (P-DGM-035 to P-DGM-046): lanes, pins, states in a state, use cases in their subject, and lifelines.
 * What a drop into a shape changes in the model is here too.
 */
public final class Lanes {
    static final String ACTIVITY = "SysML Activity Diagram";
    static final Set<String> PINS = Set.of("InputPin", "OutputPin");
    static final Set<String> ACTIONS = Set.of("OpaqueAction", "CallBehaviorAction");
    private static final int HEADER = 21;
    private static final int WIDTH = 200;
    private static final int DEPTH = 60;
    private static final int LIFELINE_Y = 75;
    private static final int GRID = 7;

    private Lanes() {
    }

    public static SwimlaneView create(List<? extends ActivityPartition> lying, List<? extends ActivityPartition> standing, DiagramPresentationElement diagram)
            throws ReadOnlyElementException {
        World.beforeEdit("createSwimlane");
        synchronized (World.LOCK) {
            View drawing = World.editable(diagram);
            List<? extends ActivityPartition> of = standing.isEmpty() ? lying : standing;
            if (lying.isEmpty() == standing.isEmpty() || !drawing.type.equals(ACTIVITY) || drawing.all().stream().anyMatch(v -> v.isShape() || v.isSwimlane())) {
                throw World.notModeled("lanes in both directions, on another diagram than an activity's, or beside what is drawn there already");
            }
            List<FakeElement> partitions = new ArrayList<>();
            for (Element partition : of) {
                FakeElement e = FakeElement.of(partition);
                if (e == null || !World.inModel(e) || e.owner != drawing.element.owner) {
                    throw World.notModeled("a lane for a partition that is not directly in the diagram's activity");
                }
                partitions.add(e);
            }
            String mode = World.failDraw();
            if ("null".equals(mode)) {
                return null;
            }
            View lanes = plant(drawing, partitions, !standing.isEmpty());
            if ("vanishes".equals(mode)) {
                World.vanishes(lanes);
            }
            World.did(() -> drawing.children.remove(lanes));
            Canvas.startle(lanes);
            return (SwimlaneView) lanes.self;
        }
    }

    static View plant(View drawing, List<FakeElement> partitions, boolean upright) {
        View lanes = drawing.inner("SwimlaneView", null);
        int across = WIDTH * partitions.size();
        lanes.bounds = new Rectangle(5, 5, upright ? across : HEADER + DEPTH, upright ? HEADER + DEPTH : across);
        for (FakeElement e : partitions) {
            View header = lanes.child(World.newId(), e, "shape", upright ? new Rectangle(0, 0, WIDTH, HEADER) : new Rectangle(0, 0, HEADER, WIDTH));
            header.cell = lanes.inner("SwimlaneCellView", null);
            header.cell.lane = header;
        }
        arrange(lanes, upright);
        return lanes;
    }

    private static boolean isUpright(View lanes) {
        return lanes.shapes().get(0).bounds.height == HEADER;
    }

    static void resize(View lanes, java.awt.Dimension size) {
        boolean upright = isUpright(lanes);
        lanes.bounds.setSize(size);
        arrange(lanes, upright);
    }

    /** The last lane gets what is left; the nodes stay where they are. */
    private static void arrange(View lanes, boolean upright) {
        List<View> headers = lanes.shapes();
        Rectangle all = lanes.bounds;
        int at = upright ? all.x : all.y;
        int end = at + (upright ? all.width : all.height);
        for (View header : headers) {
            boolean last = header == headers.get(headers.size() - 1);
            int wide = last ? end - at : upright ? header.bounds.width : header.bounds.height;
            header.bounds = upright ? new Rectangle(at, all.y, wide, HEADER) : new Rectangle(all.x, at, HEADER, wide);
            header.cell.bounds = upright ? new Rectangle(at, all.y + HEADER, wide, all.height - HEADER)
                    : new Rectangle(all.x + HEADER, at, all.width - HEADER, wide);
            at += wide;
        }
    }

    /** After a lane's header has gone, its cell goes too, and its room to the last lane. An undo does not give the others their widths back. */
    static void tidy(View drawing) {
        for (View lanes : drawing.children.stream().filter(View::isSwimlane).toList()) {
            List<View> lost = lanes.children.stream().filter(v -> v.lane != null && !lanes.children.contains(v.lane)).toList();
            if (lost.isEmpty()) {
                continue;
            }
            boolean upright = lost.get(0).lane.bounds.height == HEADER;
            lost.forEach(World::eraseNow);
            if (lanes.shapes().isEmpty()) {
                World.eraseNow(lanes);
            } else {
                arrange(lanes, upright);
            }
        }
    }

    // ---- pins and lifelines

    /** An action shows all its pins, also those that it gets later. */
    static void drawPins(View drawing) {
        for (View action : drawing.all().stream().filter(v -> v.isShape() && v.element != null && ACTIONS.contains(v.element.kind)).toList()) {
            for (FakeElement pin : action.element.children) {
                if (PINS.contains(pin.kind) && action.shapes().stream().noneMatch(v -> v.element == pin)) {
                    View made = addPin(action, pin);
                    World.did(() -> action.children.remove(made));
                }
            }
        }
    }

    static View addPin(View action, FakeElement pin) {
        return action.child(World.newId(), pin, "shape", new Rectangle(action.bounds.x + 10 + 20 * action.shapes().size(),
                action.bounds.y + action.bounds.height, 12, 12));
    }

    /** Where Cameo puts it, whatever was asked for: at a height of its own, and across on the grid. */
    static void line(View lifeline) {
        lifeline.moveTo(new Point(Math.round(lifeline.bounds.x / (float) GRID) * GRID, LIFELINE_Y));
    }

    // ---- what a drop changes in the model

    /** The view inside a State that a state drawn there falls into: the first Region's, whatever Region the state is in. */
    static View region(View state) {
        View compartment = state.children.stream().filter(v -> v.self.getClass().getSimpleName().equals("RegionsCompartmentView")).findFirst().orElseThrow();
        for (FakeElement region : state.element.children) {
            if (region.kind.equals("Region") && compartment.children.stream().noneMatch(v -> v.element == region)) {
                compartment.inner("RegionView", region);
            }
        }
        if (compartment.children.isEmpty()) {
            throw World.notModeled("a state in a State without a Region");
        }
        return compartment.children.get(0);
    }

    /** A new shape there: a state goes into that Region, and a use case gets that subject. A lane's header changes nothing. */
    static void drawnIn(View holder, FakeElement e) {
        if (holder.element == null || holder.root() == holder) {
            return;
        }
        if (holder.element.kind.equals("Region") && e.owner != holder.element) {
            World.discard(e);
            World.attachTo(e, holder.element, holder.element.children.size());
        } else if (e.kind.equals("UseCase") && World.SUBJECTS.contains(holder.element.kind)) {
            link(e, "subject", holder.element, true);
        }
    }

    /** From one view into another, null for the diagram itself. A state keeps its Region (P-DGM-043). */
    static void moved(FakeElement e, View from, View to) {
        if (from == to) {
            return;
        }
        if (from.lane != null) {
            link(e, "inPartition", from.lane.element, false);
        }
        if (to.lane != null) {
            FakeElement partition = to.lane.element;
            link(e, "inPartition", partition, true);
            World.did(() -> {
                if (World.cancelling()) {                                 // P-DGM-044: a cancel takes the node out, even if it was in before
                    e.links.put("inPartition", new ArrayList<>(e.linked("inPartition").stream().filter(p -> p != partition).toList()));
                }
            });
        }
        if (e.kind.equals("UseCase")) {
            if (from.isShape() && World.SUBJECTS.contains(from.element.kind)) {
                link(e, "subject", from.element, false);
            }
            if (to.isShape() && World.SUBJECTS.contains(to.element.kind)) {
                link(e, "subject", to.element, true);
            }
        }
    }

    private static void link(FakeElement e, String role, FakeElement to, boolean in) {
        List<FakeElement> before = e.linked(role);
        if (before.contains(to) == in) {
            return;
        }
        List<FakeElement> now = new ArrayList<>(before);
        if (in) {
            now.add(to);
        } else {
            now.remove(to);
        }
        e.links.put(role, now);
        World.did(() -> e.links.put(role, new ArrayList<>(before)));
    }

    /** For the command "surprise": the next edit of a drawing puts an element on it into another partition, or takes its subject away. */
    static void surprise(View drawing, String role) {
        FakeElement e = drawing.all().stream().filter(v -> v.isShape() && !v.element.linked(role).isEmpty()).findFirst().orElseThrow().element;
        link(e, role, e.linked(role).get(0), false);
    }
}
