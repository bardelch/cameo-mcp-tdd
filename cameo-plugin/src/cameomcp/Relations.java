package cameomcp;

import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity;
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
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** Generalizations, Compositions and Transitions: what counts as one, and how to build one (CL-REL-001, CL-REL-002). */
final class Relations {
    static final String GENERALIZATION = "Generalization";
    static final String COMPOSITION = "Composition";
    static final String TRANSITION = "Transition";

    private static final Map<String, Set<String>> ENDS = Map.of(
            GENERALIZATION, Set.of("Class", "Block", "Interface", "InterfaceBlock", "ConstraintBlock", "DataType",
                    "ValueType", "Signal", "UseCase", "Actor", "Component"),
            COMPOSITION, Set.of("Class", "Block"));

    /** CL-REL-003 and CL-REL-004, from api_version 5 on. */
    static final List<String> TRACES = List.of("Satisfy", "Verify", "DeriveReqt", "Refine", "Trace", "Allocate");
    static final List<String> FLOWS = List.of("ControlFlow", "ObjectFlow");
    private static final Set<String> STEPS = Set.of("CallBehaviorAction", "OpaqueAction", "DecisionNode", "MergeNode",
            "ForkNode", "JoinNode");
    private static final Set<String> CONTROL = Set.of("DecisionNode", "MergeNode", "ForkNode", "JoinNode");
    private static final Set<String> FINAL = Set.of("ActivityFinalNode", "FlowFinalNode");

    private Relations() {
    }

    private static boolean canTrace(String type, String source, String target) {
        boolean fromRequirement = source.equals("Requirement");
        boolean toRequirement = target.equals("Requirement");
        return isTraceable(source) && isTraceable(target) && switch (type) {
            case "Satisfy", "Verify" -> !fromRequirement && toRequirement;
            case "DeriveReqt" -> fromRequirement && toRequirement;
            case "Refine" -> toRequirement;
            case "Allocate" -> !fromRequirement && !toRequirement;
            default -> true;
        };
    }

    private static boolean isTraceable(String type) {
        return Api.ELEMENT_TYPES.contains(type) && !type.equals("Comment");
    }

    private static boolean canFlow(String type, String source, String target) {
        return type.equals("ControlFlow")
                ? (STEPS.contains(source) || source.equals("InitialNode")) && (STEPS.contains(target) || FINAL.contains(target))
                : (CONTROL.contains(source) || source.equals("OutputPin"))
                        && (CONTROL.contains(target) || FINAL.contains(target) || target.equals("InputPin"));
    }

    /** The Activity that an action, node or pin belongs to, or null. */
    private static Element activity(Element node) {
        Element owner = node.getOwner();
        while (owner != null && !(owner instanceof Activity)) {
            owner = owner.getOwner();
        }
        return owner;
    }

    /** Would the requirement end up derived from itself? */
    private static boolean derivesFrom(Element start, Element wanted) {
        Set<Element> seen = new HashSet<>();
        List<Element> open = new ArrayList<>(List.of(start));
        while (!open.isEmpty()) {
            Element next = open.remove(open.size() - 1);
            if (next.equals(wanted)) {
                return true;
            }
            if (!seen.add(next)) {
                continue;
            }
            for (Element line : next.get_directedRelationshipOfSource()) {
                if (line instanceof Abstraction derive && "DeriveReqt".equals(traceType(derive))) {
                    open.addAll(derive.getSupplier());
                }
            }
        }
        return false;
    }

    /** The first of the six SysML stereotypes that it has, or null. */
    private static String traceType(Abstraction trace) {
        List<String> applied = new ArrayList<>();
        for (Stereotype stereotype : Model.stereotypes(trace)) {
            if (Model.isSysml(stereotype)) {
                applied.add(Model.name(stereotype));
            }
        }
        return TRACES.stream().filter(applied::contains).findFirst().orElse(null);
    }

    /** What the new relationship will lie in; it must be editable. */
    static Element home(String type, Element source) {
        if (FLOWS.contains(type)) {
            return activity(source);
        }
        Element home = source;
        while (!(home instanceof Package)) {                      // Profile and Model are Packages too
            home = home.getOwner();
        }
        return home;
    }

    private static String nameOf(Element source, Element target) {
        return Model.name(source) + " to " + Model.name(target);
    }

    /** In an open session (CL-REL-003 B1). The stereotype goes on once it is in the model. */
    static void addTrace(Abstraction made, Stereotype kind, NamedElement source, NamedElement target)
            throws ReadOnlyElementException {
        made.setName(nameOf(source, target));
        made.getClient().add(source);
        made.getSupplier().add(target);
        ModelElementsManager.getInstance().addElement(made, home(Model.name(kind), source));
        StereotypesHelper.addStereotype(made, kind);
    }

    /** In an open session (CL-REL-004 B1). */
    static void addFlow(ActivityEdge made, ActivityNode source, ActivityNode target) throws ReadOnlyElementException {
        made.setName(nameOf(source, target));
        ModelElementsManager.getInstance().addElement(made, activity(source));
        made.setSource(source);
        made.setTarget(target);
    }

    static List<String> types(int version) {
        if (version >= 5) {
            List<String> all = new ArrayList<>(List.of(GENERALIZATION, COMPOSITION, TRANSITION));
            all.addAll(TRACES);
            all.addAll(FLOWS);
            return all;
        }
        return version >= 3 ? List.of(GENERALIZATION, COMPOSITION, TRANSITION) : List.of(GENERALIZATION, COMPOSITION);
    }

    /** Both ends report the same, permitted type, and no element becomes its own ancestor (CL-REL-001 B4, B5). */
    static void requireEnds(Model model, String type, Element source, Element target) {
        String sourceType = model.type(source);
        String targetType = model.type(target);
        if (type.equals(TRANSITION)) {                             // CL-STM-001 B1
            boolean start = source instanceof Pseudostate pseudostate
                    && PseudostateKindEnum.INITIAL.equals(pseudostate.getKind());
            if (!(source instanceof State || start) || !(target instanceof State)) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "type");
            }
            if (!(source.getOwner() instanceof Region region) || !region.equals(target.getOwner())) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "region");
            }
            return;
        }
        if (FLOWS.contains(type)) {
            if (!canFlow(type, sourceType, targetType)) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "type");
            }
            if (activity(source) == null || !activity(source).equals(activity(target))) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "activity");
            }
            return;
        }
        if (TRACES.contains(type)) {
            // When both are wrong, the type is what the reply names.
            if (!canTrace(type, sourceType, targetType)) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "type");
            }
            if (source.equals(target) || type.equals("DeriveReqt") && derivesFrom(target, source)) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "cycle");
            }
            return;
        }
        if (!sourceType.equals(targetType) || !ENDS.get(type).contains(sourceType)) {
            throw ApiError.invalidEndpoints(type, sourceType, targetType, "type");
        }
        if (type.equals(GENERALIZATION) && isOrInherits((Classifier) target, (Classifier) source)) {
            throw ApiError.invalidEndpoints(type, sourceType, targetType, "cycle");
        }
    }

    private static boolean isOrInherits(Classifier start, Classifier ancestor) {
        Set<Classifier> seen = new HashSet<>();
        List<Classifier> open = new ArrayList<>(List.of(start));
        while (!open.isEmpty()) {
            Classifier next = open.remove(open.size() - 1);
            if (next.equals(ancestor)) {
                return true;
            }
            if (seen.add(next)) {
                open.addAll(next.getGeneral());
            }
        }
        return false;
    }

    /** In an open session. Puts the relationship into the model, which is also the way to notice what is missing. */
    static void addGeneralization(Generalization made, Classifier specific, Classifier general)
            throws ReadOnlyElementException {
        made.setSpecific(specific);
        made.setGeneral(general);
        ModelElementsManager.getInstance().addElement(made, specific);
    }

    /** In an open session (CL-REL-001 B3). The new Association already has both its ends. */
    static void addComposition(Association made, Type whole, Type part, String partName)
            throws ReadOnlyElementException {
        List<Property> ends = new ArrayList<>(made.getMemberEnd());
        Property wholeEnd = ends.get(0);
        Property partEnd = ends.get(1);
        wholeEnd.setName(uncapitalized(Model.name(whole)));
        wholeEnd.setType(whole);
        partEnd.setName(partName);
        partEnd.setType(part);
        partEnd.setAggregation(AggregationKindEnum.COMPOSITE);
        made.setName("A_" + wholeEnd.getName() + "_" + partName);
        Element home = whole.getOwner();
        while (!(home instanceof Package)) {                      // Profile and Model are Packages too
            home = home.getOwner();
        }
        ModelElementsManager.getInstance().addElement(made, home);
        // addElement, not moveElement, which is documented to refuse a second part of the same name.
        ModelElementsManager.getInstance().addElement(partEnd, whole);
    }

    /** In an open session (CL-STM-001 B1). */
    static void addTransition(Transition made, Vertex source, Vertex target) throws ReadOnlyElementException {
        made.setName(Model.name(source) + " to " + Model.name(target));
        ModelElementsManager.getInstance().addElement(made, source.getOwner());
        made.setSource(source);
        made.setTarget(target);
    }

    private static String uncapitalized(String name) {
        if (name.isEmpty()) {
            return name;
        }
        int first = name.offsetByCodePoints(0, 1);
        return name.substring(0, first).toLowerCase(Locale.ROOT) + name.substring(first);
    }

    /** The relationship object, or null for anything that is not one of the kinds this version knows (CL-REL-002 B2). */
    static Map<String, Object> describe(Model model, Element element) {
        String type;
        Element source;
        Element target;
        Property part = null;
        if (element instanceof Generalization generalization) {
            type = GENERALIZATION;
            source = generalization.getSpecific();
            target = generalization.getGeneral();
        } else if (element instanceof Transition transition) {
            type = TRANSITION;
            source = transition.getSource();
            target = transition.getTarget();
        } else if (Api.VERSION >= 5 && element instanceof Abstraction trace) {
            type = traceType(trace);
            if (type == null || trace.getClient().size() != 1 || trace.getSupplier().size() != 1) {
                return null;
            }
            source = trace.getClient().iterator().next();
            target = trace.getSupplier().iterator().next();
        } else if (Api.VERSION >= 5 && element instanceof ActivityEdge flow) {
            type = element instanceof ControlFlow ? "ControlFlow" : "ObjectFlow";
            source = flow.getSource();
            target = flow.getTarget();
        } else if (element instanceof Association association && !model.isBookkeeping(association)) {
            List<Property> ends = new ArrayList<>(association.getMemberEnd());
            if (ends.size() != 2 || ends.get(0).isComposite() == ends.get(1).isComposite()) {
                return null;
            }
            type = COMPOSITION;
            part = ends.get(ends.get(0).isComposite() ? 0 : 1);
            source = ends.get(ends.get(0).isComposite() ? 1 : 0).getType();
            target = part.getType();
        } else {
            return null;
        }
        if (source == null || target == null || element.getOwner() == null) {
            return null;
        }
        return Json.object("id", element.getID(), "type", type, "name", Model.name(element),
                "parent_id", element.getOwner().getID(), "source_id", source.getID(), "target_id", target.getID(),
                "part_property_id", part == null ? null : part.getID());
    }

    /** Every relationship at this element that the request asks for, by ID. */
    static List<Map<String, Object>> of(Model model, Element element, Requests.Related asked, int version) {
        List<Map<String, Object>> found = new ArrayList<>();
        Set<Object> seen = new HashSet<>();
        List<Element> joined = new ArrayList<>(element.get_relationshipOfRelatedElement());
        if (version >= 3 && element instanceof Vertex vertex) {    // not among the related ones (P-REL-006)
            joined.addAll(vertex.getIncoming());
            joined.addAll(vertex.getOutgoing());
        }
        if (version >= 5 && element instanceof ActivityNode node) {
            joined.addAll(node.getIncoming());
            joined.addAll(node.getOutgoing());
        }
        for (Element relationship : joined) {
            Map<String, Object> described = seen.add(relationship) ? describe(model, relationship) : null;
            if (described == null || asked.type() != null && !asked.type().equals(described.get("type"))) {
                continue;
            }
            boolean out = !asked.direction().equals("in") && asked.elementId().equals(described.get("source_id"));
            boolean in = !asked.direction().equals("out") && asked.elementId().equals(described.get("target_id"));
            if (out || in) {
                found.add(described);
            }
        }
        found.sort((a, b) -> Model.codePointOrder((String) a.get("id"), (String) b.get("id")));
        return found;
    }
}
