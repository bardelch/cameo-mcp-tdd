package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.NoRectangleDefinedException;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import java.awt.Point;
import java.awt.Rectangle;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

/** Release 0.4 (api_version 8): activities with lanes and pins, states, use cases and lifelines (contract 5.10). */
final class Acting {
    static final boolean ON = TestPlugin.API >= 8;
    static final String NODES = "ActivityFinalNode CallBehaviorAction DecisionNode FlowFinalNode ForkNode InitialNode JoinNode MergeNode OpaqueAction";
    static final String ACTIONS = "OpaqueAction CallBehaviorAction";
    static final String PINS = "InputPin OutputPin";
    static final String STATES = "State Pseudostate";
    static final String SUBJECTS = "Block Class Component";
    private static final int ACROSS = 200;
    private static final int ALONG = 600;

    private Acting() {
    }

    static boolean has(String list, String type) {
        return Arrays.asList(list.split(" ")).contains(type);
    }

    static boolean isPin(Element e) {
        return ON && e != null && has(PINS, Elements.typeOf(e));
    }

    /** Cameo itself says where these lie. */
    static boolean isPlacedByCameo(Element e) {
        return Structure.isPort(e) || ON && e != null && Elements.typeOf(e).equals("Lifeline");
    }

    // ---- lanes: a header with the partition as its element, and a cell that belongs to nobody

    static boolean isLane(PresentationElement one) {
        return ON && one.getClass().getSimpleName().equals("SwimlaneHeaderView");
    }

    static Rectangle own(PresentationElement one) {
        try {
            return one.getBounds();
        } catch (NoRectangleDefinedException e) {
            throw new IllegalStateException(e);
        }
    }

    /** From a header to its cell and back: they share an edge. */
    private static PresentationElement half(PresentationElement one, String kind) {
        Rectangle a = own(one);
        for (PresentationElement other : one.getParent().getPresentationElements()) {
            Rectangle b = other.getClass().getSimpleName().equals(kind) ? own(other) : null;
            if (b != null && (a.x == b.x && a.width == b.width || a.y == b.y && a.height == b.height)) {
                return other;
            }
        }
        throw new IllegalStateException("half a lane");
    }

    static Rectangle bounds(PresentationElement header) {
        return Faults.on("act_lane_is_its_header") ? own(header) : own(header).union(own(half(header, "SwimlaneCellView")));
    }

    /** The lanes of a swimlane, each with the views whose shapes lie in it. */
    static void lanes(PresentationElement swimlane, java.util.function.BiConsumer<ShapeElement, PresentationElement> to) {
        for (PresentationElement one : swimlane.getPresentationElements()) {
            if (isLane(one)) {
                to.accept((ShapeElement) one, one);
            }
        }
        for (PresentationElement one : swimlane.getPresentationElements()) {
            if (one.getClass().getSimpleName().equals("SwimlaneCellView") && !Faults.on("act_forgets_the_cells")) {
                to.accept((ShapeElement) half(one, "SwimlaneHeaderView"), one);
            }
        }
    }

    static List<ShapeElement> lanes(DiagramPresentationElement drawing) {
        return Diagrams.shapes(drawing).stream().filter(Acting::isLane).toList();
    }

    static void refuseLane(PresentationElement one, String name) {
        if (isLane(one)) {
            throw new ApiError(422, "NOT_APPLICABLE", "type", "ActivityPartition", "name", name);
        }
    }

    // ---- what the model says

    /** For the shapes of this release: why the element does not belong into this holder, or null. The types fit already. */
    static String astray(Element element, Element holder, boolean onTheDiagram) {
        if (has(STATES, Elements.typeOf(element))) {
            List<Element> regions = new ArrayList<>(holder.getOwnedElement());
            regions.removeIf(e -> !(e instanceof Region));
            return !regions.contains(element.getOwner()) ? "not_inside" : regions.size() > 1 ? "several_regions" : null;
        }
        if (onTheDiagram && has("Actor UseCase " + SUBJECTS, Elements.typeOf(element))) {
            return null;
        }
        return belongs(holder, element) ? null : "not_inside";
    }

    static boolean belongs(Element holder, Element element) {
        return holder instanceof ActivityPartition ? ((ActivityNode) element).getInPartition().contains(holder)
                : element instanceof UseCase ? ((UseCase) element).getSubject().contains(holder)
                : element.getOwner() == holder || element.getOwner() instanceof Region && element.getOwner().getOwner() == holder;
    }

    static void requireBeside(DiagramPresentationElement drawing, Element element, Point at) {
        if (ON && element instanceof ActivityNode && lanes(drawing).stream().anyMatch(lane -> bounds(lane).contains(at))) {
            throw Structure.badPlace(null, "in_lane");
        }
    }

    /** What is in the model of a node's lanes and a use case's subjects. */
    static String more(Element e) {
        if (!ON || Faults.on("act_looks_only_at_owners")) {
            return "";
        }
        return e instanceof ActivityNode ? ids(((ActivityNode) e).getInPartition()).toString() : e instanceof UseCase ? ids(((UseCase) e).getSubject()).toString() : "";
    }

    static List<String> ids(java.util.Collection<? extends Element> all) {
        return all.stream().map(Element::getID).sorted().toList();
    }

    // ---- moving into and out of

    /** The view that Cameo takes as a new parent for this. */
    static PresentationElement parent(Element element, ShapeElement outer) {
        if (isLane(outer) && !Faults.on("act_moves_into_the_header")) {
            return half(outer, "SwimlaneCellView");
        }
        if (!ON || !has(STATES, Elements.typeOf(element)) || Faults.on("act_moves_into_the_state")) {
            return outer;
        }
        return Objects.requireNonNull(region(outer, element.getOwner()));
    }

    private static PresentationElement region(PresentationElement in, Element region) {
        for (PresentationElement one : in.getPresentationElements()) {
            if (one.getElement() == region && one.getClass().getSimpleName().equals("RegionView")) {
                return one;
            }
            PresentationElement deeper = one.getClass().getSimpleName().startsWith("Region") ? region(one, region) : null;
            if (deeper != null) {
                return deeper;
            }
        }
        return null;
    }

    static List<ActivityPartition> partitions(Element e) {
        return ON && e instanceof ActivityNode ? List.copyOf(((ActivityNode) e).getInPartition()) : null;
    }

    static void putBack(Element e, List<ActivityPartition> partitions) {
        if (partitions != null && !Faults.on("act_lets_cameo_change_lanes") && !ids(partitions).equals(ids(((ActivityNode) e).getInPartition()))) {
            ((ActivityNode) e).getInPartition().clear();
            ((ActivityNode) e).getInPartition().addAll(partitions);
        }
    }

    // ---- CL-DGM-015

    static Object addLanes(Diagrams diagrams, String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "partition_ids", "orientation");
        Object given = request.body.get("partition_ids");
        if (!(given instanceof List)) {
            throw ApiError.invalid(request.body.containsKey("partition_ids") ? "wrong_type" : "missing", "partition_ids");
        }
        List<?> ids = (List<?>) given;
        if (ids.isEmpty() || ids.size() > 20) {
            throw ApiError.invalid("out_of_range", "partition_ids");
        }
        for (int i = 0; i < ids.size(); i++) {
            if (!(ids.get(i) instanceof String) || ((String) ids.get(i)).isBlank()) {
                throw ApiError.invalid(ids.get(i) instanceof String ? "blank" : "wrong_type", "partition_ids[" + i + "]");
            }
        }
        for (int i = 0; i < ids.size(); i++) {
            if (ids.indexOf(ids.get(i)) != i) {
                throw ApiError.invalid("duplicate", "partition_ids[" + i + "]");
            }
        }
        String orientation = request.text("orientation", false);
        if (orientation != null && !List.of("vertical", "horizontal").contains(orientation)) {
            throw ApiError.invalid("not_allowed", "orientation");
        }
        boolean upright = !"horizontal".equals(orientation);
        Project project = request.project();
        DiagramPresentationElement drawing = Diagrams.find(project, id);
        Structure.Kind kind = Structure.kind(drawing);
        if (kind == null || !kind.token().equals("ActivityDiagram")) {
            throw new ApiError(422, "NOT_APPLICABLE", "type", kind == null ? drawing.getDiagramType().getType() : kind.token(), "name", "swimlanes");
        }
        List<ActivityPartition> partitions = new ArrayList<>();
        for (Object one : ids) {
            Element found = Elements.find(project, (String) one);
            String wrong = found == null ? "not_found" : !(found instanceof ActivityPartition) ? "wrong_element_type"
                    : found.getOwner() != drawing.getDiagram().getOwner() ? "other_activity" : null;
            if (wrong != null) {
                throw new ApiError(422, "INVALID_VALUE", "name", "partition_ids[" + partitions.size() + "]", "reason", wrong);
            }
            partitions.add((ActivityPartition) found);
        }
        int count = Diagrams.shapes(drawing).size();
        if (count > 0) {
            throw new ApiError(409, "DIAGRAM_NOT_EMPTY", "shape_count", count);
        }
        Diagrams.requireEditable(drawing);
        PresentationElementsManager manager = PresentationElementsManager.getInstance();
        return Tidying.edit(project, drawing, () -> {
            SwimlaneView made = Objects.requireNonNull(manager.createSwimlane(upright ? List.of() : partitions, upright ? partitions : List.of(), drawing));
            if (Faults.on("act_sizes_in_a_second_session")) {
                Linking.anotherSession(project);
            }
            int all = ACROSS * partitions.size();
            manager.reshapeShapeElement(made, new Rectangle(40, 40, upright ? all : ALONG, upright ? ALONG : all));
            return null;
        }, () -> lanes(drawing).size() == partitions.size() || Faults.on("act_trusts_cameo_with_lanes"), () -> diagrams.get(id));
    }

    // ---- CL-SPC-005

    static Element activity(Element e) {
        Element one = e;
        while (one != null && !Elements.typeOf(one).equals("Activity")) {
            one = one.getOwner();
        }
        return one;
    }
}
