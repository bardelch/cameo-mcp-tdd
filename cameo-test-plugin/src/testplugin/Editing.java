package testplugin;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.core.project.ProjectDescriptorsFactory;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.uml2.ext.jmi.helpers.CoreHelper;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.CallBehaviorAction;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralString;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.OpaqueExpression;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKindEnum;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.OpaqueBehavior;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.ChangeEvent;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.SignalEvent;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.TimeEvent;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Lifeline;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex;
import com.nomagic.uml2.impl.ElementsFactory;
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.Callable;

/** Phase 3: CL-SPC-001 to CL-PRJ-002 (contract 5.5). */
final class Editing {
    private static final Set<String> CLASSIFIERS = Set.of("Class", "Block", "Interface", "InterfaceBlock", "ConstraintBlock", "DataType",
            "ValueType", "Signal", "UseCase", "Actor", "Component", "Requirement", "Activity", "StateMachine", "Enumeration");
    private static final Set<String> FEATURES = Set.of("Property", "FlowProperty", "Port");
    private static final Map<String, Set<String>> PROPERTIES = new TreeMap<>(Map.ofEntries(
            Map.entry("aggregation", Set.of("Property")), Map.entry("behavior_id", Set.of("CallBehaviorAction")),
            Map.entry("body", Set.of("Comment")), Map.entry("expression", Set.of("Constraint")), Map.entry("is_abstract", CLASSIFIERS),
            Map.entry("is_conjugated", Set.of("Port")), Map.entry("is_derived", FEATURES), Map.entry("is_read_only", FEATURES),
            Map.entry("lower", FEATURES), Map.entry("metaclasses", Set.of("Stereotype")), Map.entry("represents_id", Set.of("ActivityPartition")),
            Map.entry("subject_ids", Set.of("UseCase")), Map.entry("type_id", FEATURES), Map.entry("upper", FEATURES)));
    private static final Map<String, String> BASE = Map.of("Block", "Class", "Requirement", "Class", "InterfaceBlock", "Class",
            "ConstraintBlock", "Class", "ValueType", "DataType", "FlowProperty", "Property");
    private static final String PLAIN_TIME = "(?:(?:after|at) +)?[0-9][0-9.:-]*(?: *[A-Za-z]{1,12})?";
    private static final BigInteger MOST = BigInteger.valueOf(Integer.MAX_VALUE);
    private static final List<String> SLOTS = List.of("entry", "do", "exit");

    /** G-025: read once, when Cameo starts the plugin, and on only for exactly "true". */
    private final Map<String, Boolean> switches = new LinkedHashMap<>();

    /** CL-SPC-003: what the bridge calls the text, and the Constraint that Cameo keeps it in. */
    private static final Map<String, String> CONDITIONS = Map.of("pre_condition", "Pre Condition", "post_condition", "Post Condition",
            "goal", "Goal", "assumption", "Assumption");

    static {
        if (TestPlugin.API >= 6) {
            Set<String> seen = new TreeSet<>(CLASSIFIERS);
            seen.addAll(FEATURES);
            seen.add("Operation");
            PROPERTIES.put("visibility", seen);
            PROPERTIES.put("guard", Set.of("ControlFlow", "ObjectFlow"));
            List.of("is_behavior", "is_service").forEach(name -> PROPERTIES.put(name, Set.of("Port")));
            List.of("is_ordered", "is_unique").forEach(name -> PROPERTIES.put(name, FEATURES));
            CONDITIONS.keySet().forEach(name -> PROPERTIES.put(name, Set.of("UseCase")));
        }
        if (Acting.ON) {
            PROPERTIES.put("represents_id", Set.of("ActivityPartition", "Lifeline"));
            PROPERTIES.put("partition_ids", Set.of(Acting.NODES.split(" ")));
        }
    }

    /** The first of its name, or null. */
    private static Constraint condition(Element useCase, String name) {
        List<Constraint> all = new ArrayList<>();
        for (Element e : useCase.getOwnedElement()) {
            if (e instanceof Constraint && CONDITIONS.get(name).equals(((Constraint) e).getName())) {
                all.add((Constraint) e);
            }
        }
        return all.isEmpty() ? null : all.get(Faults.on("cnd_takes_the_last") ? all.size() - 1 : 0);
    }

    static String guardOf(Element e) {
        if (e instanceof ActivityEdge) {
            return textOf(((ActivityEdge) e).getGuard());
        }
        Constraint held = e instanceof Transition ? ((Transition) e).getGuard() : null;
        return held == null ? null : textOf(held.getSpecification());
    }

    Editing() {
        for (String name : TestPlugin.API >= 12 ? List.of("save_project", "runnable_text", "model_suites", "table_scripts", "matrix_expressions")
                : TestPlugin.API >= 5 ? List.of("save_project", "runnable_text", "model_suites") : List.of("save_project", "runnable_text")) {
            String value = System.getProperty("cameo.mcp.allow." + name);
            switches.put(name, Faults.on("switch_in_any_case") ? "true".equalsIgnoreCase(value) : "true".equals(value));
        }
    }

    Map<String, Object> switches() {
        return new LinkedHashMap<>(switches);
    }

    /** For what only looks; read when its class is loaded, so no later than the first request. */
    static boolean allowed(String name) {
        return "true".equals(System.getProperty("cameo.mcp.allow." + name));
    }

    void require(String name, boolean needed) {
        if (needed && !switches.get(name)) {
            throw new ApiError(403, "SWITCHED_OFF", "switch", name);
        }
    }

    // ---- shared by the writes

    private static ApiError badValue(String name, String reason) {
        return new ApiError(422, "INVALID_VALUE", "name", name, "reason", reason);
    }

    private static ApiError notApplicable(Element e, String name) {
        return new ApiError(422, "NOT_APPLICABLE", "type", Elements.typeOf(e), "name", name);
    }

    private static void requireEditable(Element e) {
        if (!e.isEditable() && !Faults.on("p3_ignores_read_only")) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", e.getID());
        }
    }

    private static Element target(Project project, String id) {
        Element e = Elements.mustFind(project, id);
        Elements.refuseProtected(e);
        return e;
    }

    /** One session. Whether a failed close left something is told by everything the element owns, and by its reply. */
    private static <T> T session(Project project, Element of, Callable<T> work) throws Exception {
        String before = trace(of);
        return Writes.session(project, () -> { }, work, () -> !trace(of).equals(before));
    }

    private static String trace(Element of) {
        List<Object> all = new ArrayList<>();
        all.add(describe(of));
        collect(of, all);
        if (of.getOwner() != null) {
            of.getOwner().getOwnedElement().forEach(e -> all.add(e.getID()));
        }
        return Json.write(all);
    }

    private static void collect(Element e, List<Object> into) {
        into.add(e.getID());
        e.getOwnedElement().forEach(c -> collect(c, into));
    }

    private static <T extends Element> T made(T element, String name) {
        if (element instanceof NamedElement) {
            ((NamedElement) element).setName(name);
        }
        return element;
    }

    private static LiteralString text(ElementsFactory factory, String text) {
        LiteralString held = factory.createLiteralStringInstance();
        held.setValue(text);
        return held;
    }

    /** CL-SPC-001 B5 */
    private static void oneLanguage(String name, Object held) {
        List<String> texts = held instanceof OpaqueExpression ? ((OpaqueExpression) held).getBody()
                : held instanceof OpaqueBehavior ? ((OpaqueBehavior) held).getBody() : List.of();
        if (texts.size() > 1 && !Faults.on("spc_replaces_every_language")) {
            throw badValue(name, "several_languages");
        }
    }

    private static String textOf(ValueSpecification held) {
        if (held instanceof LiteralString) {
            return ((LiteralString) held).getValue();
        }
        return held instanceof OpaqueExpression ? first(((OpaqueExpression) held).getBody()) : null;
    }

    private static String first(List<String> texts) {
        return texts.isEmpty() || texts.get(0) == null || texts.get(0).isEmpty() ? null : texts.get(0);
    }

    private static Map<String, Object> nothingLeft(Elements.Request request) {
        request.body.remove("project_id");
        if (request.body.isEmpty()) {
            throw ApiError.invalid("nothing_to_set");
        }
        return request.body;
    }

    private static void nullableText(Object value, String field) {
        if (value != null && !(value instanceof String)) {
            throw ApiError.invalid("wrong_type", field);
        }
        if (value != null && ((String) value).isBlank()) {
            throw ApiError.invalid("blank", field);
        }
    }

    private static void requiredText(Map<?, ?> in, String prefix, String field) {
        if (!in.containsKey(field)) {
            throw ApiError.invalid("missing", prefix + "." + field);
        }
        if (in.get(field) == null) {
            throw ApiError.invalid("wrong_type", prefix + "." + field);
        }
        nullableText(in.get(field), prefix + "." + field);
    }

    private static void onlyFields(Map<?, ?> in, String prefix, String... allowed) {
        TreeSet<String> unknown = new TreeSet<>();
        in.keySet().forEach(k -> unknown.add((String) k));
        unknown.removeAll(Arrays.asList(allowed));
        if (!unknown.isEmpty()) {
            throw ApiError.invalid("unknown", prefix + "." + unknown.first());
        }
    }

    // ---- CL-SPC-001

    Object specification(String id) {
        return describe(Elements.mustFind(Elements.openProject(), id));
    }

    private static Map<String, Object> describe(Element e) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", e.getID());
        data.put("type", Elements.typeOf(e));
        data.put("name", Elements.nameOf(e));
        String documentation = CoreHelper.getComment(e);
        if (Faults.on("spc_documentation_is_any_comment")) {
            documentation = e.getOwnedElement().stream().filter(Comment.class::isInstance).map(c -> ((Comment) c).getBody()).findFirst().orElse("");
        }
        data.put("documentation", documentation == null || documentation.isEmpty() ? null : documentation);
        Map<String, Object> properties = new LinkedHashMap<>();
        PROPERTIES.forEach((name, types) -> {
            if (types.contains(Elements.typeOf(e))) {
                properties.put(name, property(e, name));
            }
        });
        data.put("properties", properties);
        List<Map<String, Object>> stereotypes = new ArrayList<>();
        for (Stereotype s : StereotypesHelper.getStereotypes(e)) {
            Map<String, Object> one = new LinkedHashMap<>();
            one.put("name", s.getName());
            one.put("profile", profileOf(s));
            Map<String, Object> values = new TreeMap<>();
            tags(s).forEach((name, tag) -> values.put(name, value(e, s, tag)));
            one.put("values", values);
            stereotypes.add(one);
        }
        stereotypes.sort(java.util.Comparator.comparing(s -> (String) s.get("name")));
        data.put("stereotypes", stereotypes);
        return data;
    }

    private static String idOf(Element e) {
        return e == null ? null : e.getID();
    }

    private static Object property(Element e, String name) {
        if (CONDITIONS.containsKey(name)) {
            Constraint held = condition(e, name);
            return held == null ? null : textOf(held.getSpecification());
        }
        switch (name) {
            case "guard":
                return guardOf(e);
            case "is_behavior":
                return ((Port) e).isBehavior();
            case "is_service":
                return ((Port) e).isService();
            case "is_ordered":
                return ((Property) e).isOrdered();
            case "is_unique":
                return ((Property) e).isUnique();
            case "visibility":
                return ((NamedElement) e).getVisibility() == null ? null : ((NamedElement) e).getVisibility().toString();
            case "aggregation":
                return ((Property) e).getAggregation().toString();
            case "behavior_id":
                return idOf(((CallBehaviorAction) e).getBehavior());
            case "body": {
                String body = ((Comment) e).getBody();
                return body == null || body.isEmpty() ? null : body;
            }
            case "expression":
                return textOf(((Constraint) e).getSpecification());
            case "is_abstract":
                return ((Classifier) e).isAbstract();
            case "is_conjugated":
                return ((Port) e).isConjugated();
            case "is_derived":
                return ((Property) e).isDerived();
            case "is_read_only":
                return ((Property) e).isReadOnly();
            case "lower":
                return ((Property) e).getLower();
            case "metaclasses":
                return StereotypesHelper.getBaseClasses((Stereotype) e).stream().map(NamedElement::getName).sorted().toList();
            case "represents_id":
                return idOf(e instanceof Lifeline ? ((Lifeline) e).getRepresents() : ((ActivityPartition) e).getRepresents());
            case "partition_ids":
                return Acting.ids(((ActivityNode) e).getInPartition());
            case "subject_ids":
                return ((UseCase) e).getSubject().stream().map(Element::getID).sorted().toList();
            case "type_id":
                return idOf(((Property) e).getType());
            default:
                return ((Property) e).getUpper() == -1 ? "*" : (Object) ((Property) e).getUpper();
        }
    }

    // ---- CL-SPC-002

    private static void checkProperty(String name, Object value) {
        String field = "properties." + name;
        boolean fits;
        if (name.equals("body") || name.equals("expression") || name.equals("guard") || CONDITIONS.containsKey(name)) {
            nullableText(value, field);
            Stored.of(value, name.equals("body"), field);
            return;
        } else if (name.startsWith("is_")) {
            fits = value instanceof Boolean;
        } else if (name.endsWith("_id")) {
            fits = value == null || value instanceof String;
        } else if (name.endsWith("_ids") || name.equals("metaclasses")) {
            fits = value instanceof List && ((List<?>) value).stream().allMatch(String.class::isInstance);
        } else if (name.equals("aggregation") || name.equals("visibility")) {
            fits = value instanceof String;
        } else {
            fits = value instanceof BigInteger || name.equals("upper") && value instanceof String;
        }
        if (!fits) {
            throw ApiError.invalid("wrong_type", field);
        }
        if (name.equals("aggregation") && !List.of("none", "shared", "composite").contains(value)) {
            throw ApiError.invalid("not_allowed", field);
        }
        if (name.equals("visibility") && !List.of("public", "private", "protected", "package").contains(value)) {
            throw ApiError.invalid("not_allowed", field);
        }
        if ((name.equals("lower") || name.equals("upper")) && !"*".equals(value) && (!(value instanceof BigInteger)
                || ((BigInteger) value).compareTo(MOST) > 0 || ((BigInteger) value).signum() < (name.equals("lower") ? 0 : 1))) {
            throw ApiError.invalid("out_of_range", field);
        }
    }

    static List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> metaclasses(Project project, List<?> names) {
        List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> found = new ArrayList<>();
        for (Object name : new TreeSet<>(names)) {
            com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class one = StereotypesHelper.getMetaClassByName(project, (String) name);
            if (one == null) {
                throw badValue("metaclasses", "not_found");
            }
            found.add(one);
        }
        return found;
    }

    private static Element reference(Project project, Element of, String name, Object id) {
        if (id == null) {
            return null;
        }
        Element found = Elements.find(project, (String) id);
        if (found == null) {
            throw badValue(name, "not_found");
        }
        String type = Elements.typeOf(found);
        boolean fits = name.equals("partition_ids") ? type.equals("ActivityPartition")
                : of instanceof Lifeline ? List.of("Property", "Port").contains(type)
                : name.equals("behavior_id") ? List.of("Activity", "StateMachine").contains(type)
                : CLASSIFIERS.contains(type) || name.equals("represents_id") && type.equals("Property");
        if (!fits) {
            throw badValue(name, "wrong_element_type");
        }
        if (name.equals("partition_ids") && Acting.activity(found) != Acting.activity(of)) {
            throw badValue(name, "other_activity");
        }
        return found;
    }

    Object setSpecification(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "name", "documentation", "properties");
        request.stored("name", false, false);
        nullableText(request.body.get("documentation"), "documentation");
        Stored.of(request.body.get("documentation"), true, "documentation");
        if (request.body.containsKey("properties")) {
            if (!(request.body.get("properties") instanceof Map)) {
                throw ApiError.invalid("wrong_type", "properties");
            }
            onlyFields((Map<?, ?>) request.body.get("properties"), "properties", PROPERTIES.keySet().toArray(new String[0]));
        }
        Map<String, Object> wanted = new TreeMap<>();
        ((Map<?, ?>) request.body.getOrDefault("properties", Map.of())).forEach((k, v) -> wanted.put((String) k, v));
        wanted.forEach(Editing::checkProperty);
        if (wanted.isEmpty()) {
            request.body.remove("properties");
        }
        Project project = request.projectAfter(() -> nothingLeft(request));
        require("runnable_text", wanted.get("expression") != null || wanted.get("guard") != null
                || CONDITIONS.keySet().stream().anyMatch(name -> wanted.get(name) != null));
        return Writes.turn(project, () -> {
            Element e = target(project, id);
            Map<String, Object> resolved = checkSpecification(project, e, request.body, wanted);
            if (request.body.containsKey("documentation")) {
                Stored.keepFormatting("documentation", CoreHelper.getComment(e), request.body.get("documentation"));
            }
            if (wanted.containsKey("body")) {
                Stored.keepFormatting("body", ((Comment) e).getBody(), wanted.get("body"));
            }
            requireEditable(e);
            for (String name : wanted.keySet()) {
                Constraint held = CONDITIONS.containsKey(name) ? condition(e, name) : null;
                if (held != null && !Faults.on("cnd_ignores_read_only")) {
                    requireEditable(held);
                }
            }
            return session(project, e, () -> {
                writeSpecification(project, e, request.body, resolved);
                return e;
            });
        }) == null ? null : specification(id);
    }

    private static Map<String, Object> checkSpecification(Project project, Element e, Map<String, Object> body, Map<String, Object> wanted) {
        if (body.containsKey("name") && !(e instanceof NamedElement)) {
            throw notApplicable(e, "name");
        }
        for (String name : wanted.keySet()) {
            if (!PROPERTIES.get(name).contains(Elements.typeOf(e))) {
                throw notApplicable(e, name);
            }
        }
        Map<String, Object> resolved = new TreeMap<>(wanted);
        wanted.forEach((name, value) -> {
            if (name.endsWith("_id")) {
                resolved.put(name, reference(project, e, name, value));
            } else if (name.endsWith("_ids")) {
                resolved.put(name, new TreeSet<>((List<?>) value).stream().map(one -> reference(project, e, name, one)).toList());
            } else if (name.equals("metaclasses")) {
                resolved.put(name, metaclasses(project, (List<?>) value));
            }
        });
        if (wanted.containsKey("lower") || wanted.containsKey("upper")) {
            int lower = wanted.containsKey("lower") ? ((BigInteger) wanted.get("lower")).intValue() : ((Property) e).getLower();
            Object upper = wanted.containsKey("upper") ? wanted.get("upper") : property(e, "upper");
            if (!upper.equals("*") && lower > ((Number) upper).intValue()) {
                throw badValue("lower", "above_upper");
            }
            resolved.remove("upper");
            resolved.put("lower", lower + ".." + upper);
        }
        if (e.getOwner() instanceof Package && List.of("protected", "package").contains(wanted.getOrDefault("visibility", ""))) {
            throw badValue("visibility", "not_in_package");
        }
        for (String name : wanted.keySet()) {
            Constraint held = CONDITIONS.containsKey(name) ? condition(e, name) : null;
            if (held != null && !Faults.on("cnd_ignores_protection")) {
                Elements.refuseProtected(held);
            }
        }
        for (String name : wanted.keySet()) {
            Constraint held = CONDITIONS.containsKey(name) ? condition(e, name) : name.equals("expression") ? (Constraint) e : null;
            if (held != null) {
                oneLanguage(name, held.getSpecification());
            } else if (name.equals("guard")) {
                oneLanguage(name, ((com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge) e).getGuard());
            }
        }
        return resolved;
    }

    @SuppressWarnings("unchecked")
    private static void writeSpecification(Project project, Element e, Map<String, Object> body, Map<String, Object> resolved) throws Exception {
        if (body.containsKey("name")) {
            ((NamedElement) e).setName((String) body.get("name"));
        }
        if (Faults.on("spc_in_two_sessions")) {
            SessionManager.getInstance().closeSession(project);
            SessionManager.getInstance().createSession(project, "Cameo MCP Bridge");
        }
        if (body.containsKey("documentation")) {
            CoreHelper.setComment(e, (String) body.get("documentation"));
        }
        boolean fresh = false;
        for (String name : resolved.keySet()) {
            String text = CONDITIONS.containsKey(name) ? (String) resolved.get(name) : null;
            Constraint held = CONDITIONS.containsKey(name) ? condition(e, name) : null;
            if (held == null && text != null) {
                if (fresh && Faults.on("cnd_each_in_its_own_session")) {
                    Linking.anotherSession(project);
                }
                fresh = true;
                held = made(project.getElementsFactory().createConstraintInstance(), CONDITIONS.get(name));
                ModelElementsManager.getInstance().addElement(held, e);
            }
            if (held != null) {
                held.setSpecification(text == null ? null : text(project.getElementsFactory(), text));
            }
        }
        resolved.forEach((name, value) -> {
            if (CONDITIONS.containsKey(name)) {
                return;
            }
            switch (name) {
                case "guard":
                    Linking.guard(project, (ActivityEdge) e, (String) value);
                    break;
                case "is_behavior":
                    ((Port) e).setBehavior((Boolean) value);
                    break;
                case "is_service":
                    ((Port) e).setService((Boolean) value);
                    break;
                case "is_ordered":
                    ((Property) e).setOrdered((Boolean) value);
                    break;
                case "is_unique":
                    ((Property) e).setUnique((Boolean) value);
                    break;
                case "visibility":
                    ((NamedElement) e).setVisibility(value.equals("public") ? VisibilityKindEnum.PUBLIC : value.equals("private")
                            ? VisibilityKindEnum.PRIVATE : value.equals("package") ? VisibilityKindEnum.PACKAGE : VisibilityKindEnum.PROTECTED);
                    break;
                case "aggregation":
                    ((Property) e).setAggregation(value.equals("none") ? AggregationKindEnum.NONE
                            : value.equals("shared") ? AggregationKindEnum.SHARED : AggregationKindEnum.COMPOSITE);
                    break;
                case "behavior_id":
                    ((CallBehaviorAction) e).setBehavior((Behavior) value);
                    break;
                case "body":
                    ((Comment) e).setBody((String) value);
                    break;
                case "expression":
                    ((Constraint) e).setSpecification(value == null ? null : text(project.getElementsFactory(), (String) value));
                    break;
                case "is_abstract":
                    ((Classifier) e).setAbstract((Boolean) value);
                    break;
                case "is_conjugated":
                    ((Port) e).setConjugated((Boolean) value);
                    break;
                case "is_derived":
                    ((Property) e).setDerived((Boolean) value);
                    break;
                case "is_read_only":
                    ((Property) e).setReadOnly((Boolean) value);
                    break;
                case "lower":
                    CoreHelper.setMultiplicity((String) value, (Property) e);
                    break;
                case "metaclasses":
                    StereotypesHelper.setBaseClasses((Stereotype) e, (List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class>) value);
                    break;
                case "represents_id":
                    if (e instanceof Lifeline) {
                        ((Lifeline) e).setRepresents((com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement) value);
                    } else {
                        ((ActivityPartition) e).setRepresents((Element) value);
                    }
                    break;
                case "partition_ids":
                    ((ActivityNode) e).getInPartition().clear();
                    ((ActivityNode) e).getInPartition().addAll((List<ActivityPartition>) value);
                    break;
                case "subject_ids": {
                    Collection<Classifier> subjects = ((UseCase) e).getSubject();
                    subjects.clear();
                    subjects.addAll((List<Classifier>) value);
                    break;
                }
                default:
                    ((Property) e).setType((Type) value);
            }
        });
    }

    // ---- CL-STR-001

    /** CL-SPC-001 B4: the tags a user can set, by name. */
    static Map<String, Property> tags(Stereotype stereotype) {
        Map<String, Property> tags = new TreeMap<>();
        for (Property p : StereotypesHelper.getPropertiesWithDerived(stereotype)) {
            if ((!p.isDerived() || Faults.on("cat_lists_computed_tags")) && !(p.getAssociation() instanceof Extension)) {
                tags.putIfAbsent(p.getName(), p);
            }
        }
        return tags;
    }

    private static Object value(Element e, Stereotype stereotype, Property tag) {
        List<Object> values = new ArrayList<>();
        for (Object one : StereotypesHelper.getStereotypePropertyValue(e, stereotype, tag.getName())) {
            values.add(one instanceof EnumerationLiteral ? ((EnumerationLiteral) one).getName() : one instanceof Element ? ((Element) one).getID() : one);
        }
        return values.isEmpty() ? null : values.size() > 1 || tag.getUpper() != 1 ? values : values.get(0);
    }

    /** The value as Cameo takes it. */
    private static Object converted(Project project, Property tag, Object value) {
        Type type = tag.getType();
        String name = tag.getName();
        if (type instanceof Enumeration && value instanceof String) {
            if (((Enumeration) type).getOwnedLiteral().stream().noneMatch(l -> l.getName().equals(value))) {
                throw badValue(name, "unknown_literal");
            }
            return value;                                                 // P-STR-001: Cameo takes the literal's name
        }
        String kind = type == null ? "" : type.getName();
        if (type instanceof com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class && value instanceof String) {
            Element found = Elements.find(project, (String) value);
            if (found == null) {
                throw badValue(name, "not_found");
            }
            boolean fits = found.eClass().getName().equals(kind) || found.eClass().getEAllSuperTypes().stream().anyMatch(s -> s.getName().equals(kind));
            if (!fits && !Faults.on("str_any_element")) {
                throw badValue(name, "wrong_element_type");
            }
            return found;
        }
        if (kind.equals("String") && value instanceof String) {
            return value;
        }
        if (kind.equals("Boolean") && value instanceof Boolean) {
            return value;
        }
        if (kind.equals("Integer") && value instanceof BigInteger && ((BigInteger) value).bitLength() < 32) {
            return ((BigInteger) value).intValue();
        }
        if (kind.equals("Real") && value instanceof Number) {
            return ((Number) value).doubleValue();
        }
        throw badValue(name, "wrong_type");
    }

    /** Null for one that is in no profile. */
    static String profileOf(Stereotype s) {
        Package profile = StereotypesHelper.getProfileForStereotype(s);
        return profile == null ? null : profile.getName();
    }

    private static Stereotype stereotype(Project project, String name, String profile) {
        List<Stereotype> found = new ArrayList<>();
        List<String> profiles = new ArrayList<>();
        for (Stereotype s : StereotypesHelper.getAllStereotypes(project)) {
            String in = profileOf(s);
            if (s.getName().equals(name) && (profile == null || profile.equals(in))) {
                found.add(s);
                profiles.add(in == null ? "" : in);
            }
        }
        if (found.isEmpty()) {
            throw new ApiError(404, "STEREOTYPE_NOT_FOUND", "stereotype", name, "profile", profile);
        }
        if (found.size() > 1 && !Faults.on("str_takes_the_first")) {
            profiles.sort(null);
            throw new ApiError(409, "AMBIGUOUS_STEREOTYPE", "stereotype", name, "profiles", profiles);
        }
        if (Elements.isRefused(found.get(0))) {
            throw new ApiError(422, "PROTECTED_STEREOTYPE", "stereotype", name, "id", null);
        }
        return found.get(0);
    }

    private static boolean fits(Element e, Stereotype s) {
        if (StereotypesHelper.getStereotypes(e).contains(s)) {
            return true;
        }
        return BASE.containsKey(s.getName()) && "SysML".equals(profileOf(s))
                ? Elements.typeOf(e).equals(BASE.get(s.getName())) : StereotypesHelper.canApplyStereotype(e, s);
    }

    Object applyStereotype(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, TestPlugin.API >= 6
                ? new String[] {"stereotype", "profile", "values", "check_only"} : new String[] {"stereotype", "profile", "values"});
        String name = request.text("stereotype", true);
        String profile = request.text("profile", false);
        if (!(request.body.getOrDefault("values", Map.of()) instanceof Map)) {
            throw ApiError.invalid("wrong_type", "values");
        }
        Map<String, Object> values = new TreeMap<>();
        ((Map<?, ?>) request.body.getOrDefault("values", Map.of())).forEach((k, v) -> values.put((String) k, v));
        values.forEach((tag, value) -> (value instanceof List ? (List<?>) value : Collections.singletonList(value))
                .forEach(one -> Stored.of(one, true, "values." + tag)));
        boolean checkOnly = checkOnly(request);
        Project project = request.project();
        Object checked = Writes.turn(project, () -> {
            Element e = target(project, id);
            Stereotype s = stereotype(project, name, profile);
            if (!fits(e, s)) {
                throw notApplicable(e, name);
            }
            Map<String, Property> tags = tags(s);
            Map<String, Object> later = new TreeMap<>();
            values.forEach((tag, value) -> {
                Property known = tags.get(tag);
                if (known == null) {
                    throw badValue(tag, "unknown_tag");
                }
                boolean many = known.getUpper() != 1;
                if (value != null && many != value instanceof List) {
                    throw badValue(tag, "wrong_type");
                }
                Object ready = value == null ? null : many ? ((List<?>) value).stream().map(one -> converted(project, known, one)).toList()
                        : converted(project, known, value);
                values.put(tag, List.of().equals(ready) ? null : ready);
            });
            if (StereotypesHelper.getStereotypes(e).contains(s)) {
                values.forEach((tag, value) -> Stored.keepFormatting(tag,
                        StereotypesHelper.getStereotypePropertyValue(e, s, tag).stream().findFirst().orElse(null), value));
            }
            requireEditable(e);
            boolean add = !StereotypesHelper.getStereotypes(e).contains(s);
            if (add && values.containsKey("Id") && !Faults.on("str_id_in_the_first_session")) {
                later.put("Id", values.remove("Id"));                                          // B6 (D-054)
            }
            if (checkOnly) {
                return checked(project, id, add || !values.isEmpty() || !later.isEmpty());
            }
            if (!add && values.isEmpty() && !Faults.on("str_opens_a_session_anyway")) {
                return e;
            }
            session(project, e, () -> {
                if (add) {
                    StereotypesHelper.addStereotype(e, s);
                }
                set(e, s, values);
                return e;
            });
            if (!later.isEmpty()) {
                boolean done = false;
                try {
                    session(project, e, () -> {
                        set(e, s, later);
                        return e;
                    });
                    done = true;
                } finally {
                    if (!done && !Faults.on("str_keeps_the_first_half")) {
                        project.getCommandHistory().undo();
                    }
                }
            }
            return e;
        });
        return checkOnly ? checked : specification(id);
    }

    /** CL-STR-004; the last field to be checked. */
    private static boolean checkOnly(Elements.Request request) {
        Object asked = request.body.getOrDefault("check_only", false);
        if (!(asked instanceof Boolean)) {
            throw ApiError.invalid("wrong_type", "check_only");
        }
        return (Boolean) asked;
    }

    private static Object checked(Project project, String id, boolean wouldChange) {
        SessionManager sessions = SessionManager.getInstance();
        if (sessions.isSessionCreated(project)) {
            if (Faults.on("chk_reports_their_session")) {
                throw new ApiError(409, "SESSION_CONFLICT");
            }
        } else if (Faults.on("chk_opens_a_session")) {
            sessions.createSession(project, "Cameo MCP Bridge");
            sessions.cancelSession(project);
        }
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", id);
        data.put("check_only", true);
        data.put("would_change", wouldChange || Faults.on("chk_always_says_yes"));
        return data;
    }

    private static void set(Element e, Stereotype s, Map<String, Object> values) {
        values.forEach((tag, value) -> {
            if (value == null) {
                StereotypesHelper.clearStereotypeProperty(e, s, tag);
            } else {
                StereotypesHelper.setStereotypePropertyValue(e, s, tag, value);
            }
        });
    }

    // ---- CL-STR-002

    Object applyProfile(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, TestPlugin.API >= 6 ? new String[] {"profile_id", "check_only"} : new String[] {"profile_id"});
        String profileId = request.text("profile_id", true);
        boolean checkOnly = checkOnly(request);
        Project project = request.project();
        return Writes.turn(project, () -> {
            Element e = target(project, id);
            if (!(e instanceof Package)) {
                throw notApplicable(e, "profile_id");
            }
            Element profile = Elements.find(project, profileId);
            if (!(profile instanceof Profile)) {
                throw badValue("profile_id", profile == null ? "not_found" : "wrong_element_type");
            }
            requireEditable(e);
            Package to = (Package) e;
            if (checkOnly) {
                return checked(project, id, to.getProfileApplication().stream().noneMatch(a -> a.getAppliedProfile() == profile));
            }
            if (to.getProfileApplication().stream().noneMatch(a -> a.getAppliedProfile() == profile) || Faults.on("str_applies_a_profile_again")) {
                session(project, e, () -> {
                    ProfileApplication made = project.getElementsFactory().createProfileApplicationInstance();
                    made.setAppliedProfile((Profile) profile);
                    made.setApplyingPackage(to);
                    ModelElementsManager.getInstance().addElement(made, to);
                    return made;
                });
            }
            Map<String, Object> data = new LinkedHashMap<>();
            data.put("id", id);
            data.put("applied_profile_ids", to.getProfileApplication().stream().map(ProfileApplication::getAppliedProfile)
                    .filter(Objects::nonNull).map(Element::getID).distinct().sorted().toList());
            return data;
        });
    }

    // ---- CL-STM-001

    static Element createTransition(Project project, Element source, Element target, String name) throws Exception {
        boolean start = source instanceof Pseudostate && ((Pseudostate) source).getKind() == PseudostateKindEnum.INITIAL;
        String[] types = {Elements.typeOf(source), Elements.typeOf(target)};
        if (!(source instanceof State || start || source instanceof Pseudostate && Faults.on("stm_from_any_pseudostate")) || !(target instanceof State)) {
            throw Relationships.badEnds("Transition", types[0], types[1], "type");
        }
        Element region = source.getOwner();
        if (!(region instanceof Region) || region != target.getOwner()) {
            throw Relationships.badEnds("Transition", types[0], types[1], "region");
        }
        requireEditable(region);
        return Writes.run(project, () -> {
            Transition made = made(project.getElementsFactory().createTransitionInstance(),
                    name != null ? name : ((NamedElement) source).getName() + " to " + ((NamedElement) target).getName());
            ModelElementsManager.getInstance().addElement(made, region);
            made.setSource((Vertex) source);
            made.setTarget((Vertex) target);
            return made;
        });
    }

    Object transition(String id) {
        Element e = Elements.mustFind(Elements.openProject(), id);
        if (!(e instanceof Transition)) {
            throw notApplicable(e, "transition");
        }
        Transition t = (Transition) e;
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", id);
        data.put("name", t.getName());
        data.put("source_id", idOf(t.getSource()));
        data.put("target_id", idOf(t.getTarget()));
        List<Object> triggers = new ArrayList<>();
        t.getTrigger().forEach(trigger -> triggers.add(describe(trigger)));
        data.put("triggers", triggers);
        boolean hidden = Faults.on("stm_hides_text_when_off") && !switches.get("runnable_text");
        data.put("guard", hidden || t.getGuard() == null ? null : textOf(t.getGuard().getSpecification()));
        data.put("effect", code(t.getEffect(), false));
        return data;
    }

    private static Map<String, Object> describe(Trigger trigger) {
        Event event = trigger.getEvent();
        Map<String, Object> one = new LinkedHashMap<>();
        one.put("kind", event instanceof SignalEvent ? "signal" : event instanceof ChangeEvent ? "change" : event instanceof TimeEvent ? "time" : null);
        one.put("name", trigger.getName());
        one.put("signal_id", event instanceof SignalEvent ? idOf(((SignalEvent) event).getSignal()) : null);
        TimeExpression when = event instanceof TimeEvent ? ((TimeEvent) event).getWhen() : null;
        one.put("expression", event instanceof ChangeEvent ? textOf(((ChangeEvent) event).getChangeExpression()) : when == null ? null : textOf(when.getExpr()));
        return one;
    }

    private static Map<String, Object> code(Behavior behavior, boolean named) {
        if (behavior == null) {
            return null;
        }
        Map<String, Object> data = new LinkedHashMap<>();
        if (named) {
            data.put("name", behavior.getName());
        }
        boolean opaque = behavior instanceof OpaqueBehavior;
        data.put("language", opaque ? first(((OpaqueBehavior) behavior).getLanguage()) : null);
        data.put("body", opaque ? first(((OpaqueBehavior) behavior).getBody()) : null);
        return data;
    }

    private static void checkCode(Object value, String field) {
        if (value == null) {
            return;
        }
        if (!(value instanceof Map)) {
            throw ApiError.invalid("wrong_type", field);
        }
        onlyFields((Map<?, ?>) value, field, "language", "body");
        requiredText((Map<?, ?>) value, field, "language");
        Stored.of(((Map<?, ?>) value).get("language"), false, field + ".language");
        requiredText((Map<?, ?>) value, field, "body");
        Stored.of(((Map<?, ?>) value).get("body"), false, field + ".body");
    }

    private static boolean checkTriggers(Object list) {
        if (!(list instanceof List)) {
            throw ApiError.invalid("wrong_type", "triggers");
        }
        boolean runnable = false;
        for (int i = 0; i < ((List<?>) list).size(); i++) {
            String where = "triggers[" + i + "]";
            if (!(((List<?>) list).get(i) instanceof Map)) {
                throw ApiError.invalid("wrong_type", where);
            }
            Map<?, ?> trigger = (Map<?, ?>) ((List<?>) list).get(i);
            onlyFields(trigger, where, "kind", "name", "signal_id", "expression");
            requiredText(trigger, where, "kind");
            Object kind = trigger.get("kind");
            if (!List.of("signal", "change", "time").contains(kind)) {
                throw ApiError.invalid("not_allowed", where + ".kind");
            }
            requiredText(trigger, where, kind.equals("signal") ? "signal_id" : "expression");
            Stored.of(trigger.get("expression"), false, where + ".expression");
            if (trigger.containsKey("name")) {
                requiredText(trigger, where, "name");
                Stored.of(trigger.get("name"), false, where + ".name");
            }
            String other = kind.equals("signal") ? "expression" : "signal_id";
            if (trigger.containsKey(other)) {
                throw ApiError.invalid("not_allowed", where + "." + other);
            }
            runnable |= kind.equals("change") || kind.equals("time") && !((String) trigger.get("expression")).matches(PLAIN_TIME);
        }
        return runnable;
    }

    Object setTransition(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "triggers", "guard", "effect");
        boolean runnable = request.body.containsKey("triggers") && checkTriggers(request.body.get("triggers"));
        nullableText(request.body.get("guard"), "guard");
        Stored.of(request.body.get("guard"), false, "guard");
        checkCode(request.body.get("effect"), "effect");
        Project project = request.projectAfter(() -> nothingLeft(request));
        Map<String, Object> body = request.body;
        require("runnable_text", runnable || body.get("guard") != null || body.get("effect") != null);
        Writes.turn(project, () -> {
            Element e = target(project, id);
            if (!(e instanceof Transition)) {
                throw notApplicable(e, "transition");
            }
            List<?> triggers = (List<?>) body.getOrDefault("triggers", List.of());
            List<Signal> signals = new ArrayList<>();
            for (int i = 0; i < triggers.size(); i++) {
                Object signalId = ((Map<?, ?>) triggers.get(i)).get("signal_id");
                Element signal = signalId == null ? null : Elements.find(project, (String) signalId);
                if (signalId != null && !(signal instanceof Signal)) {
                    throw badValue("triggers[" + i + "].signal_id", signal == null ? "not_found" : "wrong_element_type");
                }
                signals.add((Signal) signal);
            }
            Transition t = (Transition) e;
            if (body.containsKey("guard") && t.getGuard() != null) {
                oneLanguage("guard", t.getGuard().getSpecification());
            }
            if (body.containsKey("effect")) {
                oneLanguage("effect", t.getEffect());
            }
            for (Trigger old : body.containsKey("triggers") && !Faults.on("stm_replaces_every_language_of_a_trigger") ? t.getTrigger() : List.<Trigger>of()) {
                if (old.getEvent() instanceof ChangeEvent) {
                    oneLanguage("triggers", ((ChangeEvent) old.getEvent()).getChangeExpression());
                } else if (old.getEvent() instanceof TimeEvent && ((TimeEvent) old.getEvent()).getWhen() != null) {
                    oneLanguage("triggers", ((TimeEvent) old.getEvent()).getWhen().getExpr());
                }
            }
            requireEditable(e);
            return session(project, e, () -> {
                write(project, (Transition) e, body, triggers, signals);
                return e;
            });
        });
        return transition(id);
    }

    private static void write(Project project, Transition t, Map<String, Object> body, List<?> triggers, List<Signal> signals) throws Exception {
        ElementsFactory factory = project.getElementsFactory();
        ModelElementsManager manager = ModelElementsManager.getInstance();
        if (body.containsKey("triggers")) {
            for (Trigger old : List.copyOf(t.getTrigger())) {
                Event event = old.getEvent();
                manager.removeElement(old);
                if (Faults.on("stm_deletes_a_shared_event") && event != null && event.getOwner() != null) {
                    manager.removeElement(event);
                }
            }
            Element pkg = t;
            while (!(pkg instanceof Package)) {
                pkg = pkg.getOwner();
            }
            for (int i = 0; i < triggers.size(); i++) {
                Map<?, ?> wanted = (Map<?, ?>) triggers.get(i);
                Signal signal = signals.get(i);
                String expression = (String) wanted.get("expression");
                String name = signal != null && !wanted.containsKey("name") ? signal.getName()
                        : wanted.containsKey("name") ? (String) wanted.get("name") : expression;
                Event event;
                if (signal != null) {
                    SignalEvent made = made(factory.createSignalEventInstance(), name);
                    made.setSignal(signal);
                    event = made;
                } else if (wanted.get("kind").equals("change")) {
                    ChangeEvent made = made(factory.createChangeEventInstance(), name);
                    made.setChangeExpression(text(factory, expression));
                    event = made;
                } else {
                    TimeEvent made = made(factory.createTimeEventInstance(), name);
                    TimeExpression when = factory.createTimeExpressionInstance();
                    when.setExpr(text(factory, expression));
                    made.setWhen(when);
                    made.setRelative(!expression.startsWith("at ") || Faults.on("stm_always_relative"));
                    event = made;
                }
                manager.addElement(event, pkg);
                Trigger made = made(factory.createTriggerInstance(), Faults.on("stm_unnamed_triggers") ? "" : name);
                made.setEvent(event);
                manager.addElement(made, t);
            }
        }
        if (body.containsKey("guard")) {
            Constraint old = t.getGuard();
            Constraint made = null;
            if (body.get("guard") != null) {
                made = made(factory.createConstraintInstance(), t.getName() + " guard");
                made.setSpecification(text(factory, (String) body.get("guard")));
            }
            t.setGuard(made);
            if (old != null && old.getOwner() == t && !Faults.on("stm_keeps_the_old_guard")) {        // P-STM-002: Cameo leaves it
                manager.removeElement(old);
            }
        }
        if (body.containsKey("effect")) {
            t.setEffect(opaque(factory, t.getName() + " effect", body.get("effect")));
        }
    }

    private static OpaqueBehavior opaque(ElementsFactory factory, String name, Object code) {
        if (code == null) {
            return null;
        }
        OpaqueBehavior made = made(factory.createOpaqueBehaviorInstance(), name);
        made.getLanguage().add((String) ((Map<?, ?>) code).get("language"));
        made.getBody().add((String) ((Map<?, ?>) code).get("body"));
        return made;
    }

    // ---- CL-STM-002

    Object behaviors(String id) {
        Element e = Elements.mustFind(Elements.openProject(), id);
        if (!(e instanceof State)) {
            throw notApplicable(e, "behaviors");
        }
        State state = (State) e;
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", id);
        data.put("entry", code(state.getEntry(), true));
        data.put("do", code(state.getDoActivity(), true));
        data.put("exit", code(state.getExit(), true));
        return data;
    }

    Object setBehaviors(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "entry", "do", "exit");
        SLOTS.forEach(slot -> checkCode(request.body.get(slot), slot));
        Project project = request.projectAfter(() -> nothingLeft(request));
        Map<String, Object> body = request.body;
        require("runnable_text", SLOTS.stream().anyMatch(slot -> body.get(slot) != null));
        Writes.turn(project, () -> {
            Element e = target(project, id);
            if (!(e instanceof State)) {
                throw notApplicable(e, "behaviors");
            }
            State state = (State) e;
            for (String slot : SLOTS) {
                if (body.containsKey(slot)) {
                    oneLanguage(slot, slot.equals("entry") ? state.getEntry() : slot.equals("do") ? state.getDoActivity() : state.getExit());
                }
            }
            requireEditable(e);
            return session(project, e, () -> {
                for (String slot : SLOTS) {
                    if (body.containsKey(slot)) {
                        OpaqueBehavior made = opaque(project.getElementsFactory(), state.getName() + " " + slot, body.get(slot));
                        if (slot.equals("entry")) {
                            state.setEntry(made);
                        } else if (slot.equals("do")) {
                            state.setDoActivity(made);
                        } else {
                            state.setExit(made);
                        }
                    }
                }
                return e;
            });
        });
        return behaviors(id);
    }

    // ---- CL-PRJ-002

    Object save(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "allow_write");
        Object allow = request.body.getOrDefault("allow_write", false);
        if (!(allow instanceof Boolean)) {
            throw ApiError.invalid("wrong_type", "allow_write");
        }
        Project project = request.project();
        require("save_project", true);
        boolean commit = (Boolean) allow;
        if (project.isRemote() && !Faults.on("prj_saves_remote")) {
            throw new ApiError(409, "PROJECT_NOT_SAVABLE", "reason", "remote");
        }
        String file = project.getFileName();
        if ((file == null || !java.nio.file.Path.of(file).isAbsolute()) && !Faults.on("prj_trusts_the_file_name")) {
            throw new ApiError(409, "PROJECT_NOT_SAVABLE", "reason", "no_file");
        }
        if (commit) {
            Writes.turn(project, () -> {
                if (Application.getInstance().getProject() != project) {
                    throw new ApiError(409, "PROJECT_CHANGED");
                }
                if (Faults.on("prj_saves_in_a_session")) {
                    SessionManager.getInstance().createSession(project, "save");
                } else if (SessionManager.getInstance().isSessionCreated(project) && !Faults.on("prj_ignores_a_session")) {
                    throw new ApiError(409, "SESSION_CONFLICT");
                }
                boolean saved = Application.getInstance().getProjectsManager()
                        .saveProject(ProjectDescriptorsFactory.getDescriptorForProject(project), !Faults.on("prj_may_show_a_dialog"));
                if (!saved && !Faults.on("prj_ignores_a_failed_save")) {
                    throw new IllegalStateException("Cameo did not save the project");
                }
                return null;
            });
        }
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("preview", !commit);
        data.put("saved", commit);
        data.put("file_path", file);
        data.put("unsaved_changes", project.isDirty());
        return data;
    }
}
