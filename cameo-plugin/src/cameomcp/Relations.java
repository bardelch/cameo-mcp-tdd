package cameomcp;

import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.mdusecases.Extend;
import com.nomagic.uml2.ext.magicdraw.mdusecases.Include;
import com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/** Relationships of every kind: what counts as one, and how to build one (CL-REL-001 to CL-REL-009). */
final class Relations {
    static final String GENERALIZATION = "Generalization";
    static final String COMPOSITION = "Composition";
    static final String TRANSITION = "Transition";

    /** CL-REL-005 and CL-REL-006, from api_version 6 on. */
    static final String DIRECTED = "DirectedAssociation";
    static final String DEPENDENCY = "Dependency";
    static final String INCLUDE = "Include";
    static final String EXTEND = "Extend";
    static final List<String> ASSOCIATIONS = List.of("Association", DIRECTED);

    /** CL-REL-008 and CL-REL-009, from api_version 7 on. */
    static final String CONNECTOR = "Connector";
    static final String ITEM_FLOW = "ItemFlow";
    static final List<String> INFORMATION = List.of("InformationFlow", ITEM_FLOW);
    private static final Set<String> CONTEXTS = Set.of("Block", "Class", "Component", "ConstraintBlock", "InterfaceBlock");
    private static final Set<String> INFORMS = Set.of("Activity", "ActivityPartition", "Actor", "Block", "Class", "Component",
            "Interface", "InterfaceBlock", "Package", "Port", "Property", "UseCase");
    private static final Set<String> CONVEYED = Set.of("Block", "Class", "Component", "DataType", "Enumeration", "Interface",
            "InterfaceBlock", "Signal", "ValueType");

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
            if (version >= 6) {
                all.addAll(ASSOCIATIONS);
                all.addAll(List.of(DEPENDENCY, INCLUDE, EXTEND));
            }
            if (version >= 7) {
                all.add(CONNECTOR);
                all.addAll(INFORMATION);
            }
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
        if (ASSOCIATIONS.contains(type)) {                         // CL-REL-005 B6
            Set<String> classifiers = ENDS.get(GENERALIZATION);
            boolean canOwnAnEnd = !type.equals(DIRECTED) || !Set.of("UseCase", "Actor").contains(sourceType);
            if (!classifiers.contains(sourceType) || !classifiers.contains(targetType) || !canOwnAnEnd) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "type");
            }
            return;
        }
        if (Set.of(DEPENDENCY, INCLUDE, EXTEND).contains(type)) {
            boolean fits = type.equals(DEPENDENCY) ? isTraceable(sourceType) && isTraceable(targetType)
                    : source instanceof UseCase && target instanceof UseCase;
            if (!fits) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "type");
            }
            if (source.equals(target) || type.equals(INCLUDE) && includes((UseCase) target, (UseCase) source)) {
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

    /** What a Connector or a flow refers to besides its ends. What is null was not given. */
    record Refers(Classifier context, Property sourcePart, Property targetPart, List<Classifier> conveyed, Connector over) {
    }

    /** CL-REL-008 B3, CL-REL-009 B6: every other ID, before the ends are looked at. */
    static Refers refers(Model model, Requests.Joined asked) {
        Element context = other(model, "context_id", asked.contextId(), CONTEXTS);
        if (context != null) {
            model.requireUnprotected(context);
        }
        Element sourcePart = other(model, "source_part_id", asked.sourcePartId(), Set.of("Property"));
        Element targetPart = other(model, "target_part_id", asked.targetPartId(), Set.of("Property"));
        List<Classifier> conveyed = new ArrayList<>();
        for (String id : asked.conveyedIds()) {
            conveyed.add((Classifier) other(model, "conveyed_ids[" + conveyed.size() + "]", id, CONVEYED));
        }
        Element over = other(model, "connector_id", asked.connectorId(), Set.of(CONNECTOR));
        return new Refers((Classifier) context, (Property) sourcePart, (Property) targetPart, conveyed, (Connector) over);
    }

    private static Element other(Model model, String field, String id, Set<String> types) {
        if (id == null) {
            return null;
        }
        Element found = model.find(id);
        if (found == null) {
            throw ApiError.invalidValue(field, "not_found");
        }
        if (!types.contains(model.type(found))) {
            throw ApiError.invalidValue(field, "wrong_element_type");
        }
        return found;
    }

    /** Does the classifier own the feature, or inherit it? */
    static boolean hasFeature(Element classifier, Element feature) {
        return classifier instanceof Classifier start && feature.getOwner() instanceof Classifier owner
                && isOrInherits(start, owner);
    }

    /** CL-REL-008 B2: each end is a feature of the context, or of a part that the context has. */
    static void requireJoinable(Model model, Element source, Element target, Refers with) {
        String sourceType = model.type(source);
        String targetType = model.type(target);
        if (!DiagramTypes.FEATURES.contains(sourceType) || !DiagramTypes.FEATURES.contains(targetType)) {
            throw ApiError.invalidEndpoints(CONNECTOR, sourceType, targetType, "type");
        }
        String reason = misplaced(with.context(), with.sourcePart(), source);
        if (reason == null) {
            reason = misplaced(with.context(), with.targetPart(), target);
        }
        if (reason != null) {
            throw ApiError.invalidEndpoints(CONNECTOR, sourceType, targetType, reason);
        }
        if (source.equals(target) && Objects.equals(with.sourcePart(), with.targetPart())) {
            throw ApiError.invalidEndpoints(CONNECTOR, sourceType, targetType, "cycle");
        }
    }

    private static String misplaced(Classifier context, Property part, Element end) {
        if (!hasFeature(context, part == null ? end : part)) {
            return "not_in_context";
        }
        return part == null || hasFeature(part.getType(), end) ? null : "not_in_part";
    }

    /** CL-REL-009 B3 and B4. */
    static void requireFlow(Model model, String type, Element source, Element target, Connector over) {
        String sourceType = model.type(source);
        String targetType = model.type(target);
        if (!INFORMS.contains(sourceType) || !INFORMS.contains(targetType)) {
            throw ApiError.invalidEndpoints(type, sourceType, targetType, "type");
        }
        if (source.equals(target)) {
            throw ApiError.invalidEndpoints(type, sourceType, targetType, "cycle");
        }
        if (over != null) {
            Set<Object> joined = new HashSet<>();
            over.getEnd().forEach(end -> joined.add(end.getRole()));
            if (!joined.equals(Set.of(source, target))) {
                throw ApiError.invalidEndpoints(type, sourceType, targetType, "not_at_connector");
            }
        }
    }

    /** In an open session (CL-REL-008 B1). The first end is the source. */
    static void addConnector(Connector made, Refers with, ConnectableElement source, ConnectableElement target)
            throws ReadOnlyElementException {
        made.setName(nameOf(source, target));
        ModelElementsManager.getInstance().addElement(made, with.context());
        List<ConnectorEnd> ends = new ArrayList<>(made.getEnd());
        if (ends.size() != 2) {
            throw new IllegalStateException("a new Connector has " + ends.size() + " ends");
        }
        ends.get(0).setRole(source);
        ends.get(1).setRole(target);
        if (with.sourcePart() != null) {
            ends.get(0).setPartWithPort(with.sourcePart());
        }
        if (with.targetPart() != null) {
            ends.get(1).setPartWithPort(with.targetPart());
        }
    }

    /** In an open session (CL-REL-009 B1). {@code itemFlow} is null for a plain InformationFlow. */
    static void addInformation(InformationFlow made, Stereotype itemFlow, Refers with, NamedElement source,
            NamedElement target) throws ReadOnlyElementException {
        made.setName(nameOf(source, target));
        made.getInformationSource().add(source);
        made.getInformationTarget().add(target);
        made.getConveyed().addAll(with.conveyed());
        ModelElementsManager.getInstance().addElement(made, home("InformationFlow", source));
        if (with.over() != null) {
            made.getRealizingConnector().add(with.over());
        }
        if (itemFlow != null) {
            StereotypesHelper.addStereotype(made, itemFlow);
        }
    }

    /** Is it the wanted one, or does it include that one over any number of steps? */
    private static boolean includes(UseCase start, UseCase wanted) {
        Set<UseCase> seen = new HashSet<>();
        List<UseCase> open = new ArrayList<>(List.of(start));
        while (!open.isEmpty()) {
            UseCase next = open.remove(open.size() - 1);
            if (next.equals(wanted)) {
                return true;
            }
            if (seen.add(next)) {
                next.getInclude().stream().map(Include::getAddition).filter(Objects::nonNull).forEach(open::add);
            }
        }
        return false;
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

    /** An end is named after the classifier there, or after its type if that has no name (CL-REL-005 B3). */
    private static String endName(Model model, Type at) {
        return uncapitalized(Requests.isBlank(Model.name(at)) ? model.type(at) : Model.name(at));
    }

    /** In an open session (CL-REL-005 B1, B2). The new Association already has both its ends, and owns them. */
    static void addAssociation(Model model, Association made, String type, Type source, Type target, String targetName)
            throws ReadOnlyElementException {
        List<Property> ends = new ArrayList<>(made.getMemberEnd());
        Property near = ends.get(0);
        Property far = ends.get(1);
        near.setName(endName(model, source));
        near.setType(source);
        far.setName(targetName == null ? endName(model, target) : targetName);
        far.setType(target);
        made.setName("A_" + near.getName() + "_" + far.getName());
        ModelElementsManager.getInstance().addElement(made, home(type, source));
        if (type.equals(DIRECTED)) {
            ModelElementsManager.getInstance().addElement(far, source);
            made.getNavigableOwnedEnd().remove(near);                      // Cameo lists every end that it owns (P-REL-012)
        }
    }

    /** In an open session (CL-REL-005). */
    static void addDependency(Dependency made, NamedElement source, NamedElement target) throws ReadOnlyElementException {
        made.setName(nameOf(source, target));
        made.getClient().add(source);
        made.getSupplier().add(target);
        ModelElementsManager.getInstance().addElement(made, home(DEPENDENCY, source));
    }

    /** In an open session (CL-REL-006 B1). */
    static void addInclude(Include made, UseCase source, UseCase target) throws ReadOnlyElementException {
        made.setName(nameOf(source, target));
        made.setIncludingCase(source);
        made.setAddition(target);
        ModelElementsManager.getInstance().addElement(made, source);
    }

    /** In an open session (CL-REL-006 B2). */
    static void addExtend(Extend made, UseCase source, UseCase target) throws ReadOnlyElementException {
        made.setName(nameOf(source, target));
        made.setExtension(source);
        made.setExtendedCase(target);
        ModelElementsManager.getInstance().addElement(made, source);
    }

    /** Can one get to this end from the other side (CL-REL-005 B7)? */
    private static boolean isNavigable(Association association, Property end) {
        return !association.getOwnedEnd().contains(end) || association.getNavigableOwnedEnd().contains(end);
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
        Property far = null;
        ValueSpecification guard = null;
        String sourcePart = null;
        String targetPart = null;
        List<Object> conveyed = null;
        String over = null;
        if (element instanceof Generalization generalization) {
            type = GENERALIZATION;
            source = generalization.getSpecific();
            target = generalization.getGeneral();
        } else if (element instanceof Transition transition) {
            type = TRANSITION;
            source = transition.getSource();
            target = transition.getTarget();
            guard = transition.getGuard() == null ? null : transition.getGuard().getSpecification();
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
            guard = flow.getGuard();
        } else if (Api.VERSION >= 6 && Model.metaclass(element).equals(DEPENDENCY)) {
            Dependency dependency = (Dependency) element;
            if (dependency.getClient().size() != 1 || dependency.getSupplier().size() != 1) {
                return null;
            }
            type = DEPENDENCY;
            source = dependency.getClient().iterator().next();
            target = dependency.getSupplier().iterator().next();
        } else if (Api.VERSION >= 6 && element instanceof Include include) {
            type = INCLUDE;
            source = include.getIncludingCase();
            target = include.getAddition();
        } else if (Api.VERSION >= 6 && element instanceof Extend extend) {
            type = EXTEND;
            source = extend.getExtension();
            target = extend.getExtendedCase();
        } else if (Api.VERSION >= 7 && element instanceof Connector connector) {
            List<ConnectorEnd> ends = new ArrayList<>(connector.getEnd());
            if (ends.size() != 2) {
                return null;
            }
            type = CONNECTOR;
            source = ends.get(0).getRole();
            target = ends.get(1).getRole();
            sourcePart = partId(connector, ends.get(0));
            targetPart = partId(connector, ends.get(1));
        } else if (Api.VERSION >= 7 && element instanceof InformationFlow flow) {
            if (flow.getInformationSource().size() != 1 || flow.getInformationTarget().size() != 1) {
                return null;
            }
            type = Model.stereotypes(flow).stream().anyMatch(s -> ITEM_FLOW.equals(Model.name(s)) && Model.isSysml(s))
                    ? ITEM_FLOW : "InformationFlow";
            source = flow.getInformationSource().iterator().next();
            target = flow.getInformationTarget().iterator().next();
            conveyed = ids(flow.getConveyed());
            List<Object> connectors = ids(flow.getRealizingConnector());
            over = connectors.isEmpty() ? null : (String) connectors.get(0);
        } else if (element instanceof Association association && !model.isBookkeeping(association)) {
            List<Property> ends = new ArrayList<>(association.getMemberEnd());
            if (ends.size() != 2) {
                return null;
            }
            boolean composition = ends.get(0).isComposite() != ends.get(1).isComposite();
            if (!composition && (Api.VERSION < 6 || ends.get(0).isComposite())) {
                return null;
            }
            boolean oneWay = isNavigable(association, ends.get(0)) != isNavigable(association, ends.get(1));
            // Which end is the target's: the part, the one that can be navigated to, or else the second.
            far = ends.get((composition ? ends.get(0).isComposite() : oneWay && isNavigable(association, ends.get(0))) ? 0 : 1);
            type = composition ? COMPOSITION : oneWay ? DIRECTED : "Association";
            part = composition ? far : null;
            source = ends.get(far == ends.get(0) ? 1 : 0).getType();
            target = far.getType();
        } else {
            return null;
        }
        if (source == null || target == null || element.getOwner() == null) {
            return null;
        }
        Map<String, Object> described = Json.object("id", element.getID(), "type", type, "name", Model.name(element),
                "parent_id", element.getOwner().getID(), "source_id", source.getID(), "target_id", target.getID(),
                "part_property_id", part == null ? null : part.getID());
        if (Api.VERSION >= 6) {                                    // CL-REL-005 T2
            described.put("target_end_id", far == null ? null : far.getID());
            described.put("guard", Specifications.text(guard));
        }
        if (Api.VERSION >= 7) {
            described.put("source_part_id", sourcePart);
            described.put("target_part_id", targetPart);
            described.put("conveyed_ids", conveyed);
            described.put("connector_id", over);
        }
        return described;
    }

    private static List<Object> ids(Collection<? extends Element> elements) {
        return new ArrayList<>(Specifications.sorted(elements.stream().map(Element::getID).toList()));
    }

    /** The part that the end lies on, unless that is itself a part of a part (CL-REL-008 B4). */
    private static String partId(Connector connector, ConnectorEnd end) {
        Property part = end.getPartWithPort();
        return part == null || !hasFeature(connector.getOwner(), part) ? null : part.getID();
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
        if (version >= 7 && element instanceof ConnectableElement role) {
            role.getEnd().forEach(end -> joined.add(end.getOwner()));
        }
        if (version >= 7 && element instanceof Property part) {
            part.get_connectorEndOfPartWithPort().forEach(end -> joined.add(end.getOwner()));
        }
        for (Element relationship : joined) {
            Map<String, Object> described = seen.add(relationship) ? describe(model, relationship) : null;
            if (described == null || asked.type() != null && !asked.type().equals(described.get("type"))) {
                continue;
            }
            boolean out = !asked.direction().equals("in") && isAt(asked.elementId(), described, "source");
            boolean in = !asked.direction().equals("out") && isAt(asked.elementId(), described, "target");
            if (out || in) {
                found.add(described);
            }
        }
        found.sort((a, b) -> Model.codePointOrder((String) a.get("id"), (String) b.get("id")));
        return found;
    }

    /** Is the element this end, or the part that the end lies on? */
    private static boolean isAt(String id, Map<String, Object> described, String end) {
        return id.equals(described.get(end + "_id")) || id.equals(described.get(end + "_part_id"));
    }
}
