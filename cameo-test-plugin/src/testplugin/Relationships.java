package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Relationship;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/** CL-REL-001 and CL-REL-002; the types of version 5 are in Tracing. */
final class Relationships {
    private static final Map<String, List<String>> ENDS = Map.of(
            "Generalization", List.of("Class", "Block", "Interface", "InterfaceBlock", "ConstraintBlock", "DataType", "ValueType",
                    "Signal", "UseCase", "Actor", "Component"),
            "Composition", List.of("Class", "Block"));

    private final Editing editing;

    Relationships(Editing editing) {
        this.editing = editing;
    }

    static boolean isClassifier(String type) {
        return ENDS.get("Generalization").contains(type);
    }

    Object create(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, Structure.ON
                ? new String[] {"type", "source_id", "target_id", "part_name", "end_name", "name", "guard", "context_id", "source_part_id",
                    "target_part_id", "conveyed_ids", "connector_id"}
                : TestPlugin.API >= 6
                ? new String[] {"type", "source_id", "target_id", "part_name", "end_name", "name", "guard"}
                : new String[] {"type", "source_id", "target_id", "part_name"});
        String type = request.text("type", true);
        String sourceId = request.text("source_id", true);
        String targetId = request.text("target_id", true);
        boolean composition = type.equals("Composition");
        if (!composition && request.body.containsKey("part_name")) {
            throw ApiError.invalid("not_allowed", "part_name");
        }
        String partName = composition ? request.stored("part_name", true, false) : null;
        for (String field : List.of("end_name", "name", "guard")) {
            if (request.body.containsKey(field) && !Linking.takes(type, field)) {
                throw ApiError.invalid("not_allowed", field);
            }
            Stored.code(field.equals("guard") ? request.text(field, false) : request.stored(field, false, false), field);
        }
        if (Structure.ON) {
            Structure.fields(request, type);
        }
        String endName = request.stored("end_name", false, false);
        String name = request.stored("name", false, false);
        String guard = request.text("guard", false);
        Project project = request.project();
        editing.require("runnable_text", guard != null);
        boolean transition = type.equals("Transition") && TestPlugin.API >= 3;
        boolean traced = TestPlugin.API >= 5 && (Tracing.TRACES.contains(type) || Tracing.FLOWS.contains(type));
        boolean linked = TestPlugin.API >= 6 && Linking.TYPES.contains(type);
        if (!ENDS.containsKey(type) && !transition && !traced && !linked && !(Structure.ON && Structure.LINES.contains(type))) {
            throw new ApiError(400, "UNSUPPORTED_TYPE", "type", type);
        }
        Element source = Elements.mustFind(project, sourceId);
        Element target = Elements.mustFind(project, targetId);
        Elements.refuseProtected(source);
        if (traced) {
            return relationship(Tracing.create(project, type, source, target, name, guard));
        }
        if (Structure.LINES.contains(type)) {
            return relationship(Structure.create(project, request, type, source, target, name));
        }
        if (linked) {
            return relationship(Linking.create(project, type, source, target, endName, name));
        }
        if (transition) {
            return relationship(Editing.createTransition(project, source, target, name));
        }
        if (Faults.on("rel_checks_in_a_session")) {
            return Writes.run(project, () -> {
                check(type, source, target);
                return relationship(relate(project, type, source, target, partName, name));
            });
        }
        check(type, source, target);
        return relationship(Writes.run(project, () -> relate(project, type, source, target, partName, name)));
    }

    private static void check(String type, Element source, Element target) {
        String sourceType = Elements.typeOf(source);
        String targetType = Elements.typeOf(target);
        if (!sourceType.equals(targetType) || !ENDS.get(type).contains(sourceType)) {
            throw badEnds(type, sourceType, targetType, "type");
        }
        if (type.equals("Generalization") && inherits((Classifier) target, (Classifier) source, new HashSet<>())) {
            throw badEnds(type, sourceType, targetType, "cycle");
        }
        if (!source.isEditable() && !Faults.on("rel_ignores_read_only")) {                 // B9
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", source.getID());
        }
        if (!target.isEditable() && Faults.on("rel_needs_an_editable_target")) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", target.getID());
        }
    }

    static ApiError badEnds(String type, String source, String target, String reason) {
        return new ApiError(422, "INVALID_ENDPOINTS", "type", type, "source_type", source, "target_type", target, "reason", reason);
    }

    private static boolean inherits(Classifier from, Classifier ancestor, Set<Classifier> seen) {
        return from == ancestor || seen.add(from) && from.getGeneral().stream().anyMatch(g -> inherits(g, ancestor, seen));
    }

    private static Element relate(Project project, String type, Element source, Element target, String partName, String name) throws Exception {
        ModelElementsManager manager = ModelElementsManager.getInstance();
        if (type.equals("Generalization")) {
            Generalization made = project.getElementsFactory().createGeneralizationInstance();
            made.setSpecific((Classifier) source);
            made.setGeneral((Classifier) target);
            manager.addElement(made, source);
            return made;
        }
        String wholeName = ((NamedElement) source).getName();
        String whole = wholeName.isEmpty() ? "" : wholeName.substring(0, wholeName.offsetByCodePoints(0, 1)).toLowerCase(java.util.Locale.ROOT)
                + wholeName.substring(wholeName.offsetByCodePoints(0, 1));
        Element parent = source;
        while (!(parent instanceof Package) && !(Faults.on("rel_parent_is_the_owner") && parent != source)) {
            parent = parent.getOwner();
        }
        Association made = project.getElementsFactory().createAssociationInstance();
        made.setName(name != null ? name : "A_" + whole + "_" + partName);
        List<Property> ends = new ArrayList<>(made.getMemberEnd());
        ends.get(0).setName(whole);
        ends.get(0).setType((Type) source);
        ends.get(1).setName(partName);
        ends.get(1).setType((Type) target);
        if (!Faults.on("rel_part_not_composite")) {
            ends.get(1).setAggregation(AggregationKindEnum.COMPOSITE);
        }
        manager.addElement(made, parent);
        if (Faults.on("rel_in_two_sessions")) {
            com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance().closeSession(project);
            com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance().createSession(project, "Cameo MCP Bridge");
        }
        if (Faults.on("rel_uses_move")) {
            manager.moveElement(ends.get(1), source);
        } else {
            manager.addElement(ends.get(1), source);
        }
        return made;
    }

    // ---- reading

    /** The relationship object, or null for anything but a Generalization or a Composition (CL-REL-002 B2). */
    static Map<String, Object> relationship(Element e) {
        Element source;
        Element target;
        Property part = null;
        String type = null;
        Property end = null;
        Structure.Read read = Structure.ON ? Structure.read(e) : null;
        Linking.Line line = TestPlugin.API >= 6 ? Linking.read(e) : null;
        if (read != null) {
            type = read.type();
            source = read.source();
            target = read.target();
        } else if (line != null) {
            type = line.type();
            source = line.source();
            target = line.target();
            end = line.end();
        } else if (e instanceof Generalization) {
            source = ((Generalization) e).getSpecific();
            target = ((Generalization) e).getGeneral();
        } else if (e instanceof Transition && TestPlugin.API >= 3) {
            source = ((Transition) e).getSource();
            target = ((Transition) e).getTarget();
        } else if (TestPlugin.API >= 5 && (e instanceof Abstraction || e instanceof ActivityEdge) && Tracing.typeOf(e) != null) {
            type = Tracing.typeOf(e);
            source = Tracing.end(e, true);
            target = Tracing.end(e, false);
        } else if (e instanceof Association && ((Association) e).getMemberEnd().size() == 2) {
            List<Property> ends = ((Association) e).getMemberEnd();
            List<Property> composite = ends.stream().filter(Property::isComposite).toList();
            if (composite.size() != 1 && !Faults.on("rel_reports_every_association")) {
                return null;
            }
            part = Faults.on("rel_second_end_is_the_part") || composite.isEmpty() ? ends.get(1) : composite.get(0);
            source = ends.get(part == ends.get(0) ? 1 : 0).getType();
            target = part.getType();
        } else {
            return null;
        }
        if (source == null || target == null) {
            return null;
        }
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", e.getID());
        data.put("type", type != null ? type : e instanceof Transition ? "Transition" : part == null ? "Generalization" : "Composition");
        data.put("name", Elements.nameOf(e));
        data.put("parent_id", e.getOwner().getID());
        data.put("source_id", source.getID());
        data.put("target_id", target.getID());
        data.put("part_property_id", part == null ? null : part.getID());
        if (TestPlugin.API >= 6) {
            Property far = part != null ? part : end;
            data.put("target_end_id", far == null ? null : far.getID());
            data.put("guard", Editing.guardOf(e));
        }
        if (Structure.ON) {
            data.putAll(read != null ? read.more() : Structure.none());
        }
        return data;
    }

    private static boolean isAt(String id, Map<String, Object> relationship, String end) {
        return id.equals(relationship.get(end + "_id")) || id.equals(relationship.get(end + "_part_id"));
    }

    Object query(byte[] raw) {
        Elements.Request request = new Elements.Request(raw, "element_id", "direction", "type", "limit", "cursor");
        String id = request.text("element_id", true);
        Object direction = request.body.getOrDefault("direction", "both");
        if (!(direction instanceof String)) {
            throw ApiError.invalid("wrong_type", "direction");
        }
        if (!List.of("in", "out", "both").contains(direction)) {
            throw ApiError.invalid("not_allowed", "direction");
        }
        String type = request.text("type", false);
        int limit = request.limit();
        String cursor = request.cursor();
        Element element = Elements.mustFind(Elements.openProject(), id);
        List<Map<String, Object>> hits = new ArrayList<>();
        for (Relationship r : new java.util.LinkedHashSet<>(element.get_relationshipOfRelatedElement())) {
            hits.add(relationship(r));
        }
        if (element instanceof Vertex) {
            Set<Transition> joined = new java.util.LinkedHashSet<>(((Vertex) element).getIncoming());
            joined.addAll(((Vertex) element).getOutgoing());
            joined.forEach(t -> hits.add(relationship(t)));
        }
        if (element instanceof ActivityNode) {
            List<ActivityEdge> joined = new ArrayList<>(((ActivityNode) element).getIncoming());
            joined.addAll(((ActivityNode) element).getOutgoing());
            joined.forEach(flow -> hits.add(relationship(flow)));
        }
        if (Structure.ON) {
            Structure.joined(element).forEach(e -> hits.add(relationship(e)));
        }
        hits.removeIf(Objects::isNull);
        hits.removeIf(r -> type != null && !type.equals(r.get("type"))
                || !(!direction.equals("in") && isAt(id, r, "source") || !direction.equals("out") && isAt(id, r, "target")));
        hits.sort(Comparator.comparing(r -> (String) r.get("id")));
        return Elements.page(hits, limit, cursor, Json.write(Arrays.asList("relationships", id, direction, type)));
    }
}
