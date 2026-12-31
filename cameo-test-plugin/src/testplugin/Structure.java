package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.awt.Point;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/** Release 0.3 (api_version 7): kinds of diagram, shapes inside shapes, Connectors and flows (contract 5.9). */
final class Structure {
    static final boolean ON = TestPlugin.API >= 7;
    static final List<String> LINES = List.of("Connector", "InformationFlow", "ItemFlow");

    /** One kind of diagram. Lists of types are written with spaces; an empty owner means that Cameo decides. */
    record Kind(String token, String cameo, boolean sysml, String owners, String shows, String outer, String inner) {
        private static boolean has(String list, String type) {
            return Arrays.asList(list.split(" ")).contains(type);
        }

        boolean owns(String type) {
            return owners.isEmpty() || has(owners, type);
        }

        boolean takes(String outerType, String type) {
            return outerType == null ? has(shows, type) : has(outer, outerType) && has(inner, type)
                    && (!shows.equals(Acting.NODES) || has(Acting.PINS, type) == has(Acting.ACTIONS, outerType));
        }

        boolean inside() {
            return shows.equals(FEATURES);
        }
    }

    private static final String FEATURES = "Property Port";
    private static final String PACKAGES = "Model Package Profile";
    private static final String MOST = "Activity Actor Block Class Component ConstraintBlock DataType Enumeration Interface"
            + " InterfaceBlock Package Requirement Signal StateMachine UseCase ValueType";
    private static final List<Kind> KINDS = List.of(
            new Kind("BDD", "SysML Block Definition Diagram", true, "", "Block InterfaceBlock ConstraintBlock ValueType", "Block InterfaceBlock", "Port"),
            new Kind("IBD", "SysML Internal Block Diagram", true, "Block Class", FEATURES, "Property", FEATURES),
            new Kind("RequirementDiagram", "Requirement Diagram", true, PACKAGES, MOST, "", ""),
            new Kind("ParametricDiagram", "SysML Parametric Diagram", true, "Block Class ConstraintBlock", FEATURES, "Property", FEATURES),
            new Kind("PackageDiagram", "SysML Package Diagram", true, PACKAGES, MOST, "Package", MOST),
            new Kind("ClassDiagram", "Class Diagram", false, PACKAGES, "Class Component DataType Enumeration Interface Package Signal", "Class Component", "Port"),
            new Kind("ComponentDiagram", "Component Diagram", false, PACKAGES, "Class Component Interface Package", "Class Component", "Port"),
            new Kind("CompositeStructureDiagram", "Composite Structure Diagram", false, "Block Class Component", FEATURES, "Property", FEATURES),
            new Kind("DeploymentDiagram", "Deployment Diagram", false, PACKAGES, "Artifact Component Device ExecutionEnvironment Node", "", ""),
            new Kind("ObjectDiagram", "Object Diagram", false, PACKAGES, "InstanceSpecification", "", ""),
            new Kind("ProfileDiagram", "Profile Diagram", false, "Profile", "DataType Enumeration Stereotype", "", ""),
            new Kind("ActivityDiagram", "SysML Activity Diagram", true, "Activity", Acting.NODES, "ActivityPartition " + Acting.ACTIONS, Acting.NODES + " " + Acting.PINS),
            new Kind("StateMachineDiagram", "SysML State Machine Diagram", true, "StateMachine", Acting.STATES, "State", Acting.STATES),
            new Kind("UseCaseDiagram", "SysML Use Case Diagram", true, PACKAGES, "Actor UseCase " + Acting.SUBJECTS, Acting.SUBJECTS, "UseCase"),
            new Kind("SequenceDiagram", "SysML Sequence Diagram", true, "Interaction", "Lifeline", "", ""));
    private static final List<Kind> KNOWN = KINDS.subList(0, Acting.ON ? KINDS.size() : ON ? KINDS.size() - 4 : 1);

    private Structure() {
    }

    static List<String> diagramTypes() {
        return KNOWN.stream().map(Kind::token).toList();
    }

    /** By our token or by Cameo's name; null for a kind that this version does not know. */
    static Kind kind(String name) {
        return KNOWN.stream().filter(k -> k.token().equals(name) || k.cameo().equals(name)).findFirst().orElse(null);
    }

    static Kind kind(DiagramPresentationElement drawing) {
        String cameo = drawing.getDiagramType().getType();
        return KNOWN.stream().filter(k -> k.cameo().equals(cameo)).findFirst().orElse(null);
    }

    /** The ID of a shape; null is the same as leaving it out. */
    static String shapeId(Elements.Request request, String field) {
        return request.body.get(field) == null ? null : request.text(field, false);
    }

    // ---- shapes inside shapes

    /** Every listed shape with the one it lies in, or null (CL-DGM-011 B4). */
    static Map<ShapeElement, ShapeElement> places(DiagramPresentationElement drawing, List<ShapeElement> top) {
        Map<ShapeElement, ShapeElement> all = new LinkedHashMap<>();
        for (ShapeElement one : top) {
            if (Acting.ON && one instanceof com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView) {
                Acting.lanes(one, (lane, view) -> {
                    all.put(lane, null);
                    within(kind(drawing), view, lane, all);
                });
                continue;
            }
            all.put(one, null);
            if (ON) {
                within(kind(drawing), one, one, all);
            }
        }
        return all;
    }

    private static void within(Kind kind, PresentationElement view, ShapeElement outer, Map<ShapeElement, ShapeElement> all) {
        for (PresentationElement one : view.getPresentationElements()) {
            boolean shape = kind != null && one instanceof ShapeElement && one.getElement() != null && outer.getElement() != null
                    && (Faults.on("nst_lists_headers") || isWhole(one))
                    && kind.takes(Elements.typeOf(outer.getElement()), Elements.typeOf(one.getElement()))
                    && (!Faults.on("nst_hides_what_does_not_fit") || belongs(outer.getElement(), one.getElement()));
            if (shape) {
                all.put((ShapeElement) one, outer);
            }
            within(kind, one, shape ? (ShapeElement) one : outer, all);
        }
    }

    /** Not a header, a compartment or a row in one: only the name of its class tells (P-DGM-027). */
    private static boolean isWhole(PresentationElement one) {
        String kind = one.getElement().eClass().getName();
        String view = one.getClass().getSimpleName();
        return kind.equals("Property") ? view.equals("PartView") : kind.equals("Port") ? view.equals("PortView")
                : !view.contains("Header") && !view.contains("Compartment") && !view.equals("AttributeView");
    }

    static boolean belongs(Element outer, Element inner) {
        if (Acting.ON && Acting.has(Acting.NODES + " " + Acting.PINS + " " + Acting.STATES + " UseCase", Elements.typeOf(inner)) && !(outer instanceof Package)) {
            return Acting.belongs(outer, inner);
        }
        Element of = outer instanceof Property ? ((Property) outer).getType() : outer;
        return FEATURES.contains(Elements.typeOf(inner)) ? has(of, inner) : inner.getOwner() == outer;
    }

    static boolean has(Element classifier, Element feature) {
        return classifier instanceof Classifier && has((Classifier) classifier, feature, new HashSet<>());
    }

    private static boolean has(Classifier classifier, Element feature, Set<Classifier> seen) {
        return feature.getOwner() == classifier || seen.add(classifier) && classifier.getGeneral().stream().anyMatch(g -> has(g, feature, seen));
    }

    static ApiError badPlace(ShapeElement outer, String reason) {
        return new ApiError(422, "INVALID_SHAPE_PARENT", "parent_shape_id", outer == null ? null : outer.getID(), "reason", reason);
    }

    /** CL-DGM-011 B2. */
    static void check(DiagramPresentationElement drawing, Element element, ShapeElement outer, Point at) {
        Kind kind = kind(drawing);
        Element holder = outer == null ? null : outer.getElement();
        if (element == null || kind == null || outer != null && holder == null
                || !kind.takes(outer == null ? null : Elements.typeOf(holder), Elements.typeOf(element))) {
            throw badPlace(outer, "type");
        }
        if (kind.has("ActivityDiagram StateMachineDiagram UseCaseDiagram SequenceDiagram", kind.token())) {
            String wrong = Acting.astray(element, outer == null ? drawing.getDiagram().getOwner() : holder, outer == null);
            if (wrong != null) {
                throw badPlace(outer, wrong);
            }
            if (outer == null) {
                Acting.requireBeside(drawing, element, at);
            }
        } else if (outer != null ? !belongs(holder, element) : kind.inside() && !has(drawing.getDiagram().getOwner(), element)) {
            throw badPlace(outer, "not_inside");
        }
        if (outer != null && !isPort(element) && !Diagrams.bounds(outer).contains(at)) {
            throw badPlace(outer, "outside");
        }
    }

    static boolean isPort(Element element) {
        return element != null && element.eClass().getName().equals("Port") || Acting.isPin(element);
    }

    static boolean oncePerPlace(Element element) {
        return ON && Arrays.asList(FEATURES.split(" ")).contains(Elements.typeOf(element));
    }

    // ---- Connectors and flows (CL-REL-008, CL-REL-009)

    static void fields(Elements.Request request, String type) {
        for (String field : List.of("context_id", "source_part_id", "target_part_id", "connector_id")) {
            boolean mine = LINES.contains(type) && type.equals("Connector") != field.equals("connector_id");
            if (request.body.containsKey(field) && !mine) {
                throw ApiError.invalid("not_allowed", field);
            }
            request.text(field, type.equals("Connector") && field.equals("context_id"));
        }
        boolean flow = LINES.contains(type) && !type.equals("Connector");
        if (request.body.containsKey("conveyed_ids") != flow) {
            throw ApiError.invalid(flow ? "missing" : "not_allowed", "conveyed_ids");
        }
        if (flow) {
            conveyed(request);
        }
    }

    private static List<String> conveyed(Elements.Request request) {
        if (!(request.body.get("conveyed_ids") instanceof List)) {
            throw ApiError.invalid("wrong_type", "conveyed_ids");
        }
        List<?> given = (List<?>) request.body.get("conveyed_ids");
        if (given.isEmpty() || given.size() > 100) {
            throw ApiError.invalid("out_of_range", "conveyed_ids");
        }
        List<String> ids = new ArrayList<>();
        for (int i = 0; i < given.size(); i++) {
            if (!(given.get(i) instanceof String) || ((String) given.get(i)).isBlank()) {
                throw ApiError.invalid(given.get(i) instanceof String ? "blank" : "wrong_type", "conveyed_ids[" + i + "]");
            }
            ids.add((String) given.get(i));
        }
        for (int i = 0; i < ids.size(); i++) {
            if (ids.indexOf(ids.get(i)) != i) {
                throw ApiError.invalid("duplicate", "conveyed_ids[" + i + "]");
            }
        }
        return ids;
    }

    private static Element other(Project project, String field, String id, String types) {
        if (id == null) {
            return null;
        }
        Element found = Elements.find(project, id);
        if (found == null || !Kind.has(types, Elements.typeOf(found))) {
            throw new ApiError(422, "INVALID_VALUE", "name", field, "reason", found == null ? "not_found" : "wrong_element_type");
        }
        return found;
    }

    static Element create(Project project, Elements.Request request, String type, Element source, Element target, String name) throws Exception {
        String from = Elements.typeOf(source);
        String to = Elements.typeOf(target);
        String called = name != null ? name : Elements.nameOf(source) + " to " + Elements.nameOf(target);
        if (type.equals("Connector")) {
            Element context = other(project, "context_id", request.text("context_id", true), "Block Class Component ConstraintBlock InterfaceBlock");
            Elements.refuseProtected(context);
            Property one = (Property) other(project, "source_part_id", request.text("source_part_id", false), "Property");
            Property two = (Property) other(project, "target_part_id", request.text("target_part_id", false), "Property");
            String wrong = !Kind.has(FEATURES, from) || !Kind.has(FEATURES, to) ? "type" : astray(context, one, source);
            wrong = wrong != null ? wrong : astray(context, two, target);
            if (wrong != null || source == target && one == two) {
                throw Relationships.badEnds(type, from, to, wrong != null ? wrong : "cycle");
            }
            requireEditable(context, source);
            return Writes.run(project, () -> connect(project, context, source, target, one, two, called));
        }
        List<Classifier> conveyed = new ArrayList<>();
        for (String id : conveyed(request)) {
            conveyed.add((Classifier) other(project, "conveyed_ids[" + conveyed.size() + "]", id,
                    "Block Class Component DataType Enumeration Interface InterfaceBlock Signal ValueType"));
        }
        Connector over = (Connector) other(project, "connector_id", request.text("connector_id", false), "Connector");
        String ends = FEATURES + " Activity ActivityPartition Actor Block Class Component Interface InterfaceBlock Package UseCase";
        Set<Element> joined = new HashSet<>();
        if (over != null) {
            over.getEnd().forEach(end -> joined.add(end.getRole()));
        }
        String wrong = !Kind.has(ends, from) || !Kind.has(ends, to) ? "type" : source == target ? "cycle"
                : over != null && !joined.equals(Set.of(source, target)) ? "not_at_connector" : null;
        if (wrong != null) {
            throw Relationships.badEnds(type, from, to, wrong);
        }
        Stereotype mark = type.equals("ItemFlow") ? Elements.sysml(project, "ItemFlow") : null;
        if (type.equals("ItemFlow") && mark == null) {
            throw new ApiError(422, "REQUIRED_PROFILE_MISSING", "stereotype", "ItemFlow");
        }
        Element home = source;
        while (!(home instanceof Package) && !Faults.on("inf_owned_beside_the_source")) {
            home = home.getOwner();
        }
        requireEditable(home, source);
        Element owner = Faults.on("inf_owned_beside_the_source") ? source.getOwner() : home;
        return Writes.run(project, () -> {
            InformationFlow made = project.getElementsFactory().createInformationFlowInstance();
            made.setName(called);
            made.getInformationSource().add((NamedElement) source);
            made.getInformationTarget().add((NamedElement) target);
            made.getConveyed().addAll(conveyed);
            ModelElementsManager.getInstance().addElement(made, owner);
            if (over != null && !Faults.on("inf_forgets_the_connector")) {
                made.getRealizingConnector().add(over);
            }
            if (Faults.on("inf_two_sessions")) {
                Linking.anotherSession(project);
            }
            if (mark != null) {
                StereotypesHelper.addStereotype(made, mark);
            }
            return made;
        });
    }

    private static void requireEditable(Element owner, Element end) {
        for (Element one : Faults.on("con_needs_editable_ends") ? List.of(owner, end) : List.of(owner)) {
            if (!one.isEditable() && !Faults.on("con_ignores_read_only")) {
                throw new ApiError(422, "ELEMENT_READ_ONLY", "id", one.getID());
            }
        }
    }

    private static String astray(Element context, Property part, Element end) {
        return !has(context, part == null ? end : part) ? "not_in_context" : part != null && !has(part.getType(), end) ? "not_in_part" : null;
    }

    private static Element connect(Project project, Element context, Element source, Element target, Property one, Property two, String name)
            throws Exception {
        Connector made = project.getElementsFactory().createConnectorInstance();
        made.setName(name);
        ModelElementsManager.getInstance().addElement(made, Faults.on("con_owned_by_the_package") ? context.getOwner() : context);
        boolean turned = Faults.on("con_backwards");
        List<ConnectorEnd> ends = made.getEnd();
        ends.get(turned ? 1 : 0).setRole((ConnectableElement) source);
        ends.get(turned ? 0 : 1).setRole((ConnectableElement) target);
        if (one != null) {
            ends.get(turned ? 1 : 0).setPartWithPort(one);
        }
        if (Faults.on("con_two_sessions")) {
            Linking.anotherSession(project);
        }
        if (two != null) {
            ends.get(turned ? 0 : 1).setPartWithPort(two);
        }
        return made;
    }

    /** The ends of a Connector or a flow, its type, and what it says besides; null for anything else. */
    record Read(String type, Element source, Element target, Map<String, Object> more) {
    }

    static Read read(Element e) {
        Map<String, Object> more = none();
        if (e instanceof Connector) {
            List<ConnectorEnd> ends = ((Connector) e).getEnd();
            if (ends.size() != 2 && !(ends.size() > 2 && Faults.on("con_takes_the_first_ends"))) {
                return null;
            }
            more.put("source_part_id", part(e, ends.get(0)));
            more.put("target_part_id", part(e, ends.get(1)));
            return new Read("Connector", ends.get(0).getRole(), ends.get(1).getRole(), more);
        }
        if (!(e instanceof InformationFlow)) {
            return null;
        }
        InformationFlow flow = (InformationFlow) e;
        Collection<NamedElement> from = flow.getInformationSource();
        if (from.size() != 1 && !(from.size() > 1 && Faults.on("inf_takes_the_first_source")) || flow.getInformationTarget().size() != 1) {
            return null;
        }
        List<Object> conveyed = new ArrayList<>(flow.getConveyed().stream().map(Element::getID).sorted().toList());
        List<String> over = flow.getRealizingConnector().stream().map(Element::getID).sorted().toList();
        more.put("conveyed_ids", conveyed);
        more.put("connector_id", over.isEmpty() ? null : over.get(Faults.on("inf_names_the_last_connector") ? over.size() - 1 : 0));
        boolean item = StereotypesHelper.getStereotypes(e).stream().anyMatch(s -> s.getName().equals("ItemFlow")
                && "SysML".equals(StereotypesHelper.getProfileForStereotype(s).getName()));
        return new Read(item ? "ItemFlow" : "InformationFlow", from.iterator().next(), flow.getInformationTarget().iterator().next(), more);
    }

    static Map<String, Object> none() {
        Map<String, Object> more = new LinkedHashMap<>();
        List.of("source_part_id", "target_part_id", "conveyed_ids", "connector_id").forEach(field -> more.put(field, null));
        return more;
    }

    private static String part(Element connector, ConnectorEnd end) {
        Property part = end.getPartWithPort();
        return part == null || !has(connector.getOwner(), part) && !Faults.on("con_names_any_part") ? null : part.getID();
    }

    /** What a query for this element has to look at besides the element's relationships. */
    static List<Element> joined(Element element) {
        Set<Element> all = new HashSet<>();
        if (element instanceof ConnectableElement) {
            ((ConnectableElement) element).getEnd().forEach(end -> all.add(end.getOwner()));
        }
        if (element instanceof Property) {
            ((Property) element).get_connectorEndOfPartWithPort().forEach(end -> all.add(end.getOwner()));
        }
        return all.stream().filter(Objects::nonNull).toList();
    }
}
