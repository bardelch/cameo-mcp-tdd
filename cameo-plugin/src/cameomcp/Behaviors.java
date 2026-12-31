package cameomcp;

import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase;

import java.awt.Dimension;
import java.awt.Point;
import java.awt.Rectangle;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Lanes, pins, states in a state, use cases in their subject, and lifelines (contract 5.10, api_version 8). Cameo changes the model
 * when a shape is dropped into some of these, so a shape goes only where the model has its element already.
 */
final class Behaviors {
    static final Set<String> TYPES = Set.of("ActivityDiagram", "StateMachineDiagram", "UseCaseDiagram", "SequenceDiagram");
    private static final String ACTIVITY = "ActivityDiagram";
    private static final String PARTITION = "ActivityPartition";
    static final Set<String> NODES = Set.of("ActivityFinalNode", "CallBehaviorAction", "DecisionNode", "FlowFinalNode", "ForkNode",
            "InitialNode", "JoinNode", "MergeNode", "OpaqueAction");
    static final Set<String> STATES = Set.of("State", "Pseudostate");
    static final Set<String> PINS = Set.of("InputPin", "OutputPin");
    static final Set<String> SUBJECTS = Set.of("Block", "Class", "Component");
    /** A lane is as wide and as long as this, or the other way round (CL-DGM-015 B3). */
    private static final int LANE_WIDTH = 200;
    private static final int LANE_LENGTH = 600;
    /** Below the title that the diagram's frame has. */
    private static final int CORNER = 40;

    private Behaviors() {
    }

    // What the model says of the place of a shape (CL-DGM-013 B3, CL-DGM-014 B1).

    /** Why this element's shape cannot lie there, or null. {@code holder} is null for the diagram itself. The types fit. */
    static String misfit(Drawing drawing, Element element, Element holder) {
        Model model = drawing.model;
        String type = model.type(element);
        Element home = drawing.view.getDiagram().getOwner();
        if (STATES.contains(type)) {
            return misfit(model, element, holder == null ? home : holder);
        }
        boolean fits;
        if (holder == null) {
            fits = drawing.type().equals("UseCaseDiagram") || home.equals(element.getOwner());
        } else if (holder instanceof ActivityPartition) {
            fits = element instanceof ActivityNode node && node.getInPartition().contains(holder);
        } else if (element instanceof UseCase useCase) {
            fits = useCase.getSubject().contains(holder);
        } else {
            fits = holder.equals(element.getOwner());
        }
        return fits ? null : "not_inside";
    }

    /** Of two Regions Cameo always takes the first, and moves the state there in the model (B2). */
    private static String misfit(Model model, Element state, Element holder) {
        List<Element> regions = model.children(holder).stream().filter(child -> Model.metaclass(child).equals("Region")).toList();
        return !regions.contains(state.getOwner()) ? "not_inside" : regions.size() > 1 ? "several_regions" : null;
    }

    static boolean isPin(Element element) {
        return element != null && PINS.contains(Model.metaclass(element));
    }

    /** B4: a node beside the lanes may not lie over one. */
    static void requireBesideLanes(Drawing drawing, Point at) {
        if (drawing.lanes().stream().anyMatch(lane -> Drawing.bounds(lane).contains(at))) {
            throw ApiError.invalidShapeParent(null, "in_lane");
        }
    }

    /** What a write to a drawing could change in the model besides owners: a node's lanes and a use case's subjects (B5). */
    static String places(Element element) {
        Collection<? extends Element> in = element instanceof ActivityNode node ? node.getInPartition()
                : element instanceof UseCase useCase ? useCase.getSubject() : List.of();
        return in.isEmpty() ? "" : " " + Specifications.sorted(in.stream().map(Element::getID).toList());
    }

    // How Cameo draws it (P-DGM-036, P-DGM-037, P-DGM-043). Only the simple names of these views are known.

    private static boolean is(PresentationElement view, String name) {
        return view.getClass().getSimpleName().equals(name);
    }

    /** The part of a lane that shows its name. That is the one view with the partition as its element, so it stands for the lane. */
    static boolean isLane(PresentationElement view) {
        return is(view, "SwimlaneHeaderView");
    }

    /** The rest of a lane: as wide as the header and below it, or as high and beside it. */
    private static PresentationElement cell(PresentationElement header) {
        return other(header, "SwimlaneCellView");
    }

    /** The lane that a node lies in when it was moved there, or null. */
    static ShapeElement laneOf(PresentationElement view) {
        return is(view, "SwimlaneCellView") && other(view, "SwimlaneHeaderView") instanceof ShapeElement header ? header : null;
    }

    private static PresentationElement other(PresentationElement half, String name) {
        Rectangle one = Drawing.ownBounds(half);
        for (PresentationElement next : new ArrayList<>(half.getParent().getPresentationElements())) {
            if (is(next, name)) {
                Rectangle two = Drawing.ownBounds(next);
                if (one.x == two.x && one.width == two.width || one.y == two.y && one.height == two.height) {
                    return next;
                }
            }
        }
        throw new IllegalStateException("a lane without its other half");
    }

    static Rectangle laneBounds(PresentationElement header) {
        return Drawing.ownBounds(header).union(Drawing.ownBounds(cell(header)));
    }

    /**
     * What Cameo has to be told as the new parent. With a lane's header, or a State, it says nothing and moves the shape, but not into it.
     */
    static PresentationElement parentFor(Element element, ShapeElement outer) {
        if (isLane(outer)) {
            return cell(outer);
        }
        return is(outer, "StateView") ? region(outer, element.getOwner()) : outer;
    }

    private static PresentationElement region(PresentationElement in, Element region) {
        for (PresentationElement next : new ArrayList<>(in.getPresentationElements())) {
            if (is(next, "RegionView") && region.equals(next.getElement())) {
                return next;
            }
            if (is(next, "RegionsCompartmentView")) {
                return region(next, region);
            }
        }
        throw new IllegalStateException("a State without its Region");
    }

    /** A move out of a lane, or into one, changes the node's partitions; this puts them back, in the same session (B5). */
    static void restorePartitions(Element element, List<ActivityPartition> before) {
        if (element instanceof ActivityNode node) {
            Collection<ActivityPartition> now = node.getInPartition();
            new ArrayList<>(now).stream().filter(one -> !before.contains(one)).forEach(now::remove);
            before.stream().filter(one -> !now.contains(one)).forEach(now::add);
        }
    }

    static List<ActivityPartition> partitions(Element element) {
        return element instanceof ActivityNode node ? new ArrayList<>(node.getInPartition()) : List.of();
    }

    // What the other routes refuse (CL-DGM-014 B3, B5, CL-DGM-015 B4).

    static void refuseLane(PresentationElement shape, String name) {
        if (isLane(shape)) {
            throw ApiError.notApplicable(PARTITION, name);
        }
    }

    /** Taken out of its subject's shape, a use case would lose that subject. */
    static void requireSubjectKept(Element element, String outerId, String newOuterId) {
        if (element instanceof UseCase && outerId != null && !outerId.equals(newOuterId)) {
            throw ApiError.notApplicable("UseCase", "parent_shape_id");
        }
    }

    /** Cameo would move the lanes and leave the nodes behind. */
    static void requireNoLanes(Drawing drawing) {
        if (!drawing.lanes().isEmpty()) {
            throw ApiError.notApplicable(PARTITION, "layout");
        }
    }

    // CL-DGM-015: the lanes themselves.

    record Request(String projectId, List<String> partitionIds, boolean upright) {
    }

    static Map<String, Object> addLanes(String diagramId, Request request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        if (!drawing.type().equals(ACTIVITY)) {
            throw ApiError.notApplicable(drawing.type(), "swimlanes");
        }
        Element activity = drawing.view.getDiagram().getOwner();
        List<ActivityPartition> partitions = new ArrayList<>();
        for (String id : request.partitionIds()) {
            String name = "partition_ids[" + partitions.size() + "]";
            Element found = drawing.model.find(id);
            if (found == null) {
                throw ApiError.invalidValue(name, "not_found");
            }
            if (!(found instanceof ActivityPartition partition)) {
                throw ApiError.invalidValue(name, "wrong_element_type");
            }
            if (!activity.equals(partition.getOwner())) {
                throw ApiError.invalidValue(name, "other_activity");
            }
            partitions.add(partition);
        }
        int shown = drawing.placed().size();
        if (shown > 0) {
            throw ApiError.diagramNotEmpty(shown);
        }
        drawing.requireEditable();
        int across = LANE_WIDTH * partitions.size();
        Dimension size = request.upright() ? new Dimension(across, LANE_LENGTH) : new Dimension(LANE_LENGTH, across);
        PresentationElementsManager manager = PresentationElementsManager.getInstance();
        Tidying.edit(drawing, "MCP add swimlanes", () -> {
            SwimlaneView made = manager.createSwimlane(request.upright() ? List.of() : partitions,
                    request.upright() ? partitions : List.of(), drawing.view);
            if (made == null) {
                throw new IllegalStateException("Cameo made no lanes");
            }
            manager.reshapeShapeElement(made, new Rectangle(new Point(CORNER, CORNER), size));
        }, () -> inOrder(drawing, request.upright()).equals(partitions));
        return drawing.contents();
    }

    private static List<Element> inOrder(Drawing drawing, boolean upright) {
        List<ShapeElement> lanes = new ArrayList<>(drawing.lanes());
        lanes.sort((a, b) -> upright ? Drawing.bounds(a).x - Drawing.bounds(b).x : Drawing.bounds(a).y - Drawing.bounds(b).y);
        return lanes.stream().map(PresentationElement::getElement).toList();
    }
}
