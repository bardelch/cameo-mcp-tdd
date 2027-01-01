package cameomcp;

import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.uml2.ext.jmi.helpers.CoreHelper;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.CallBehaviorAction;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralString;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.OpaqueExpression;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.OpaqueBehavior;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKind;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKindEnum;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port;
import com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Lifeline;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedMap;
import java.util.TreeMap;
import java.util.TreeSet;

/** What the bridge can read and set on an element (CL-SPC-001 to CL-SPC-003). */
final class Specifications {
    /** An upper bound without a limit, as Cameo gives it (P-SPC-001). */
    static final Integer MANY = -1;

    private static final Set<String> CLASSIFIERS = Set.of("Class", "Block", "Interface", "InterfaceBlock",
            "ConstraintBlock", "DataType", "ValueType", "Signal", "UseCase", "Actor", "Component", "Requirement",
            "Activity", "StateMachine", "Enumeration");
    private static final Set<String> FEATURES = Set.of("Property", "FlowProperty", "Port");

    /** The names of the Constraints that hold a use case's conditions (CL-SPC-003 B3). */
    private static final Map<String, String> CONDITIONS = Map.of("pre_condition", "Pre Condition",
            "post_condition", "Post Condition", "goal", "Goal", "assumption", "Assumption");
    static final Map<String, VisibilityKind> VISIBILITIES = Map.of("public", VisibilityKindEnum.PUBLIC,
            "private", VisibilityKindEnum.PRIVATE, "protected", VisibilityKindEnum.PROTECTED,
            "package", VisibilityKindEnum.PACKAGE);
    /** Text that Cameo might run (G-025). */
    static final Set<String> RUNNABLE = Set.of("expression", "guard", "pre_condition", "post_condition", "goal",
            "assumption");

    /** Which types have each property (CL-SPC-001 B1), in alphabetical order. */
    static final SortedMap<String, Set<String>> PROPERTIES = new TreeMap<>(Map.ofEntries(
            Map.entry("aggregation", Set.of("Property")),
            Map.entry("behavior_id", Set.of("CallBehaviorAction")),
            Map.entry("body", Set.of("Comment")),
            Map.entry("expression", Set.of("Constraint")),
            Map.entry("is_abstract", CLASSIFIERS),
            Map.entry("is_conjugated", Set.of("Port")),
            Map.entry("is_derived", FEATURES),
            Map.entry("is_read_only", FEATURES),
            Map.entry("lower", FEATURES),
            Map.entry("metaclasses", Set.of("Stereotype")),
            Map.entry("represents_id", Set.of("ActivityPartition")),
            Map.entry("subject_ids", Set.of("UseCase")),
            Map.entry("type_id", FEATURES),
            Map.entry("upper", FEATURES)));

    static {
        if (Api.VERSION >= 6) {                                    // CL-SPC-003
            PROPERTIES.put("guard", Set.copyOf(Relations.FLOWS));
            PROPERTIES.put("is_behavior", Set.of("Port"));
            PROPERTIES.put("is_ordered", FEATURES);
            PROPERTIES.put("is_service", Set.of("Port"));
            PROPERTIES.put("is_unique", FEATURES);
            CONDITIONS.keySet().forEach(name -> PROPERTIES.put(name, Set.of("UseCase")));
            Set<String> visible = new HashSet<>(CLASSIFIERS);
            visible.addAll(FEATURES);
            visible.add("Operation");
            PROPERTIES.put("visibility", visible);
        }
        if (Api.VERSION >= 8) {                                    // CL-SPC-005
            PROPERTIES.put("partition_ids", Behaviors.NODES);
            PROPERTIES.put("represents_id", Set.of("ActivityPartition", "Lifeline"));
        }
    }

    private Specifications() {
    }

    // Reading.

    static Map<String, Object> describe(Model model, Element element) {
        String type = model.type(element);
        String documentation = CoreHelper.getComment(element);
        Map<String, Object> properties = Json.object();
        PROPERTIES.forEach((name, types) -> {
            if (types.contains(type)) {
                properties.put(name, value(element, name));
            }
        });
        return Json.object("id", element.getID(), "type", type, "name", Model.name(element),
                "documentation", emptyToNull(documentation), "properties", properties,
                "stereotypes", Tags.describe(element));
    }

    private static String emptyToNull(String text) {
        return text == null || text.isEmpty() ? null : text;
    }

    private static String id(Element element) {
        return element == null ? null : element.getID();
    }

    private static Object value(Element element, String property) {
        return switch (property) {
            case "aggregation" -> aggregation(((Property) element).getAggregation());
            case "behavior_id" -> id(((CallBehaviorAction) element).getBehavior());
            case "body" -> emptyToNull(((Comment) element).getBody());
            case "expression" -> text(((Constraint) element).getSpecification());
            case "guard" -> text(((ActivityEdge) element).getGuard());
            case "is_abstract" -> ((Classifier) element).isAbstract();
            case "is_behavior" -> ((Port) element).isBehavior();
            case "is_ordered" -> ((Property) element).isOrdered();
            case "is_service" -> ((Port) element).isService();
            case "is_unique" -> ((Property) element).isUnique();
            case "pre_condition", "post_condition", "goal", "assumption" -> {
                Constraint condition = condition(element, property);
                yield condition == null ? null : text(condition.getSpecification());
            }
            case "visibility" -> visibility(((NamedElement) element).getVisibility());
            case "is_conjugated" -> ((Port) element).isConjugated();
            case "is_derived" -> ((Property) element).isDerived();
            case "is_read_only" -> ((Property) element).isReadOnly();
            case "lower" -> ((Property) element).getLower();
            case "metaclasses" -> sorted(StereotypesHelper.getBaseClasses((Stereotype) element).stream()
                    .map(Model::name).toList());
            case "partition_ids" -> sorted(((ActivityNode) element).getInPartition().stream().map(Element::getID).toList());
            case "represents_id" -> id(element instanceof Lifeline lifeline ? lifeline.getRepresents()
                    : ((ActivityPartition) element).getRepresents());
            case "subject_ids" -> sorted(((UseCase) element).getSubject().stream().map(Element::getID).toList());
            case "type_id" -> id(((Property) element).getType());
            case "upper" -> ((Property) element).getUpper() < 0 ? "*" : (Object) ((Property) element).getUpper();
            default -> throw new IllegalStateException(property);
        };
    }

    /** The first Constraint of the use case that has the condition's name, or null (CL-SPC-003 B3). */
    private static Constraint condition(Element useCase, String property) {
        for (Element child : useCase.getOwnedElement()) {
            if (child instanceof Constraint constraint && CONDITIONS.get(property).equals(Model.name(constraint))) {
                return constraint;
            }
        }
        return null;
    }

    private static String visibility(VisibilityKind kind) {
        return VISIBILITIES.entrySet().stream().filter(one -> one.getValue().equals(kind)).map(Map.Entry::getKey)
                .findFirst().orElse(null);
    }

    private static String aggregation(AggregationKind kind) {
        return AggregationKindEnum.COMPOSITE.equals(kind) ? "composite"
                : AggregationKindEnum.SHARED.equals(kind) ? "shared" : "none";
    }

    static List<String> sorted(List<String> texts) {
        List<String> list = new ArrayList<>(texts);
        list.sort(Model::codePointOrder);
        return list;
    }

    /** The text of a guard, an expression or a time, or null (CL-SPC-001 B5). */
    static String text(ValueSpecification value) {
        if (value instanceof LiteralString literal) {
            return emptyToNull(literal.getValue());
        }
        return value instanceof OpaqueExpression expression ? first(expression.getBody()) : null;
    }

    /** The first of several texts in different languages, or null. */
    static String first(List<String> texts) {
        return texts.isEmpty() ? null : emptyToNull(texts.get(0));
    }

    // Writing.

    /** A text that a person stored in several languages is not replaced: the others would be lost (CL-SPC-001 B5). */
    static void requireOneLanguage(String name, Object holder) {
        List<String> texts = holder instanceof OpaqueExpression expression ? expression.getBody()
                : holder instanceof OpaqueBehavior behavior ? behavior.getBody() : List.of();
        if (texts.size() > 1) {
            throw ApiError.invalidValue(name, "several_languages");
        }
    }

    static LiteralString literal(Model model, String text) {
        LiteralString literal = model.project.getElementsFactory().createLiteralStringInstance();
        literal.setValue(text);
        return literal;
    }

    /** The element a writing request is about: it exists, and nothing protects it (G-019). */
    static Element target(Model model, String id) {
        Element element = Writes.found(model, id);
        model.requireUnprotected(element);
        return element;
    }

    static void requireEditable(Model model, Element element) {
        if (model.isReadOnly(element)) {
            throw ApiError.readOnly(element.getID());
        }
    }

    /** Duplicates count once; an unknown name is refused (CL-SPC-002 B4, B5). */
    static List<Class> metaclasses(Model model, Collection<String> names) {
        List<Class> found = new ArrayList<>();
        for (String name : new TreeSet<>(names)) {
            Class metaclass = StereotypesHelper.getMetaClassByName(model.project, name);
            if (metaclass == null) {
                throw ApiError.invalidValue("metaclasses", "not_found");
            }
            found.add(metaclass);
        }
        return found;
    }

    private static Element reference(Model model, Element of, String property, String id) {
        Element element = model.find(id);
        if (element == null) {
            throw ApiError.invalidValue(property, "not_found");
        }
        String type = model.type(element);
        boolean fits = switch (property) {
            case "behavior_id" -> type.equals("Activity") || type.equals("StateMachine");
            case "partition_ids" -> element instanceof ActivityPartition;
            case "represents_id" -> of instanceof Lifeline ? type.equals("Property") || type.equals("Port") : CLASSIFIERS.contains(type) || type.equals("Property");
            default -> CLASSIFIERS.contains(type);
        };
        if (!fits) {
            throw ApiError.invalidValue(property, "wrong_element_type");
        }
        if (property.equals("partition_ids") && !activity(element).equals(of.getOwner())) {
            throw ApiError.invalidValue(property, "other_activity");
        }
        return element;
    }

    /** What a partition is in, past the partitions around it. */
    private static Element activity(Element partition) {
        Element owner = partition.getOwner();
        return owner instanceof ActivityPartition ? activity(owner) : owner;
    }

    /** The value as Cameo takes it: elements for IDs, metaclasses for names. */
    private static Object resolve(Model model, Element of, String property, Object value) {
        switch (property) {
            case "behavior_id", "represents_id", "type_id":
                return value == null ? null : reference(model, of, property, (String) value);
            case "partition_ids", "subject_ids":
                List<Element> found = new ArrayList<>();
                for (String id : new TreeSet<>(strings(value))) {
                    found.add(reference(model, of, property, id));
                }
                return found;
            case "metaclasses":
                return metaclasses(model, strings(value));
            default:
                return value;
        }
    }

    private static List<String> strings(Object list) {
        return ((List<?>) list).stream().map(one -> (String) one).toList();
    }

    static Map<String, Object> set(String id, Edits.Specification request, Switches switches) {
        Model model = Model.open(request.projectId());
        if (request.isRunnable()) {
            switches.require(Switches.RUNNABLE_TEXT);
        }
        Element element = target(model, id);
        String type = model.type(element);
        if (request.name() != null && !(element instanceof NamedElement)) {
            throw ApiError.notApplicable(type, "name");
        }
        for (String property : request.properties().keySet()) {
            if (!PROPERTIES.get(property).contains(type)) {
                throw ApiError.notApplicable(type, property);
            }
        }
        SortedMap<String, Object> ready = new TreeMap<>(request.properties());
        ready.replaceAll((property, value) -> resolve(model, element, property, value));
        String multiplicity = null;
        if (ready.containsKey("lower") || ready.containsKey("upper")) {
            int lower = ready.containsKey("lower") ? (Integer) ready.get("lower") : ((Property) element).getLower();
            int upper = ready.containsKey("upper") ? (Integer) ready.get("upper") : ((Property) element).getUpper();
            if (upper >= 0 && lower > upper) {
                throw ApiError.invalidValue("lower", "above_upper");
            }
            multiplicity = lower + ".." + (upper < 0 ? "*" : upper);
            ready.remove("lower");
            ready.remove("upper");
        }
        if (Set.of("protected", "package").contains(ready.getOrDefault("visibility", ""))
                && element.getOwner() instanceof Package) {        // Profile and Model are Packages too
            throw ApiError.invalidValue("visibility", "not_in_package");
        }
        List<Constraint> conditions = new ArrayList<>();
        for (String property : ready.keySet()) {
            Constraint condition = CONDITIONS.containsKey(property) ? condition(element, property) : null;
            if (condition != null) {
                model.requireUnprotected(condition);
                conditions.add(condition);
            }
        }
        for (String property : ready.keySet()) {
            Constraint holder = CONDITIONS.containsKey(property) ? condition(element, property)
                    : property.equals("expression") ? (Constraint) element : null;
            requireOneLanguage(property, holder != null ? holder.getSpecification()
                    : property.equals("guard") ? ((ActivityEdge) element).getGuard() : null);
        }
        if (request.documented()) {
            Stored.requireNotFormatted("documentation", CoreHelper.getComment(element), request.documentation());
        }
        if (ready.containsKey("body")) {
            Stored.requireNotFormatted("body", ((Comment) element).getBody(), (String) ready.get("body"));
        }
        requireEditable(model, element);
        for (Constraint condition : conditions) {
            requireEditable(model, condition);
        }

        String bounds = multiplicity;
        Writes.change(model, "MCP set specification", element, () -> {
            if (request.name() != null) {
                ((NamedElement) element).setName(request.name());
            }
            if (request.documented()) {
                CoreHelper.setComment(element, request.documentation());
            }
            if (bounds != null) {
                CoreHelper.setMultiplicity(bounds, (Property) element);
            }
            for (Map.Entry<String, Object> one : ready.entrySet()) {
                if (CONDITIONS.containsKey(one.getKey())) {
                    writeCondition(model, element, one.getKey(), (String) one.getValue());
                } else {
                    write(model, element, one.getKey(), one.getValue());
                }
            }
        });
        return describe(model, element);
    }

    /** Clearing one leaves its Constraint, without a text: only a delete removes an element (CL-SPC-003 B4). */
    private static void writeCondition(Model model, Element useCase, String property, String text)
            throws ReadOnlyElementException {
        Constraint condition = condition(useCase, property);
        if (condition == null && text != null) {
            condition = model.project.getElementsFactory().createConstraintInstance();
            condition.setName(CONDITIONS.get(property));
            ModelElementsManager.getInstance().addElement(condition, useCase);
        }
        if (condition != null) {
            condition.setSpecification(text == null ? null : literal(model, text));
        }
    }

    private static void write(Model model, Element element, String property, Object value) {
        switch (property) {
            case "aggregation" -> ((Property) element).setAggregation(value.equals("composite")
                    ? AggregationKindEnum.COMPOSITE
                    : value.equals("shared") ? AggregationKindEnum.SHARED : AggregationKindEnum.NONE);
            case "behavior_id" -> ((CallBehaviorAction) element).setBehavior((Behavior) value);
            case "body" -> ((Comment) element).setBody((String) value);
            case "expression" -> ((Constraint) element).setSpecification(
                    value == null ? null : literal(model, (String) value));
            case "guard" -> ((ActivityEdge) element).setGuard(value == null ? null : literal(model, (String) value));
            case "is_abstract" -> ((Classifier) element).setAbstract((Boolean) value);
            case "is_behavior" -> ((Port) element).setBehavior((Boolean) value);
            case "is_ordered" -> ((Property) element).setOrdered((Boolean) value);
            case "is_service" -> ((Port) element).setService((Boolean) value);
            case "is_unique" -> ((Property) element).setUnique((Boolean) value);
            case "visibility" -> ((NamedElement) element).setVisibility(VISIBILITIES.get(value));
            case "is_conjugated" -> ((Port) element).setConjugated((Boolean) value);
            case "is_derived" -> ((Property) element).setDerived((Boolean) value);
            case "is_read_only" -> ((Property) element).setReadOnly((Boolean) value);
            case "metaclasses" -> StereotypesHelper.setBaseClasses((Stereotype) element,
                    ((List<?>) value).stream().map(one -> (Class) one).toList());
            case "partition_ids" -> {
                Collection<ActivityPartition> partitions = ((ActivityNode) element).getInPartition();
                partitions.clear();
                ((List<?>) value).forEach(one -> partitions.add((ActivityPartition) one));
            }
            case "represents_id" -> {
                if (element instanceof Lifeline lifeline) {
                    lifeline.setRepresents((ConnectableElement) value);
                } else {
                    ((ActivityPartition) element).setRepresents((Element) value);
                }
            }
            case "subject_ids" -> {
                Collection<Classifier> subjects = ((UseCase) element).getSubject();
                subjects.clear();
                ((List<?>) value).forEach(one -> subjects.add((Classifier) one));
            }
            case "type_id" -> ((Property) element).setType((Type) value);
            default -> throw new IllegalStateException(property);
        }
    }
}
