package fakecameo;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKindEnum;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.eclipse.emf.common.util.EList;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EStructuralFeature;

/** The state behind one element. The element itself is a proxy for its UML interface. */
final class FakeElement implements InvocationHandler {
    final String id;
    final String kind;
    final Element self;
    final boolean named;
    final List<FakeElement> children = new ArrayList<>();
    final List<FakeElement> stereotypes = new ArrayList<>();
    /** What this element points at, by role: source, target, memberEnd, role, type, event, annotated, guard and so on. */
    final Map<String, List<FakeElement>> links = new LinkedHashMap<>();
    /** Its other attributes, those that were set: value, derived, abstract, the texts of a behavior and so on. */
    final Map<String, Object> values = new LinkedHashMap<>();
    AggregationKind aggregation = AggregationKindEnum.NONE;              // P-REL-001
    String body;                                                        // a Comment's text
    String name = "";                                                   // CL-ELM-001 B8: never null
    FakeElement owner;
    boolean attached;                                                   // part of a used profile (P-ELM-021)
    boolean byHand;                                                     // somebody drew it so, whole or not
    boolean locked;                                                     // not to be edited, though not of a used project
    PseudostateKind pseudostateKind = PseudostateKindEnum.EXITPOINT; // what the factory gives (P-ELM-014)

    FakeElement(Class<? extends Element> type, String id) {
        this.id = id;
        this.kind = type.getSimpleName();                               // P-ELM-013: eClass is the metaclass name
        this.named = com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement.class.isAssignableFrom(type);
        this.self = (Element) Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, this);
    }

    static FakeElement of(Element element) {
        return element == null ? null : (FakeElement) Proxy.getInvocationHandler(element);
    }

    List<FakeElement> linked(String role) {
        return links.getOrDefault(role, List.of());
    }

    void link(String role, FakeElement... to) {
        links.computeIfAbsent(role, r -> new ArrayList<>()).addAll(List.of(to));
    }

    private static List<Element> selves(List<FakeElement> of) {
        List<Element> out = new ArrayList<>();
        of.forEach(e -> out.add(e.self));
        return out;
    }

    /** The elements in the model that point at this one. */
    private List<Element> pointing(String role, String... kinds) {
        return selves(World.pointingAt(this, role, kinds));
    }

    private Element one(String role) {
        List<FakeElement> to = linked(role);
        return to.isEmpty() ? null : to.get(0).self;
    }

    String qualifiedName() {
        return owner == null || owner.owner == null ? name : owner.qualifiedName() + "::" + name;   // P-VAL-003
    }

    @Override
    public Object invoke(Object proxy, Method method, Object[] args) {
        switch (method.getName()) {
            case "equals":
                return proxy == args[0];
            case "hashCode":
                return System.identityHashCode(proxy);
            case "toString":
                return kind + " " + name;
            case "getID":
                return id;
            case "eClass":
                return new Metaclass(self.getClass().getInterfaces()[0]);
            case "isEditable":
                return !attached && !locked;
            case "setName":
                World.setName(this, (String) args[0]);
                return null;
            case "setBody":
                World.setBody(this, (String) args[0]);
                return null;
            case "setType":
                World.setLink(this, "type", (Element) args[0]);
                return null;
            case "setSpecific":
                World.setLink(this, "source", (Element) args[0]);
                return null;
            case "setGeneral":
                World.setLink(this, "target", (Element) args[0]);
                return null;
            case "setAggregation":
                World.setAggregation(this, (AggregationKind) args[0]);
                return null;
            case "setKind":
                World.setKind(this, (PseudostateKind) args[0]);
                return null;
            case "setAppliedProfile":
                World.setLink(this, "target", (Element) args[0]);
                return null;
            case "setApplyingPackage":
                World.setLink(this, "source", (Element) args[0]);
                return null;
            case "setIncludingCase", "setExtension":
                World.setLink(this, "source", (Element) args[0]);
                return null;
            case "setAddition", "setExtendedCase":
                World.setLink(this, "target", (Element) args[0]);
                return null;
            case "setRole", "setPartWithPort", "setSource", "setTarget", "setEvent", "setSignal", "setBehavior", "setRepresents":
                if (kind.equals("Port")) {                              // there it is an attribute, and nothing to point at
                    Details.set(this, "behavior", args[0]);
                    return null;
                }
                World.setLink(this, property(method), (Element) args[0]);
                return null;
            case "setGuard", "setEffect", "setEntry", "setDoActivity", "setExit", "setSpecification", "setChangeExpression", "setWhen", "setExpr":
                Details.setPart(this, property(method), (Element) args[0]);
                return null;
            case "setValue", "setReadOnly", "setDerived", "setConjugated", "setAbstract", "setRelative", "setVisibility", "setOrdered", "setUnique",
                    "setService":
                Details.set(this, property(method), args[0]);
                return null;
            case "eIsSet":
                return ((Features.Feature) args[0]).of(this) != null;
            case "eGet":
                return ((Features.Feature) args[0]).of(this);
            default:
                return read(method.getName());
        }
    }

    /** setDoActivity: doActivity. */
    private static String property(Method setter) {
        return Character.toLowerCase(setter.getName().charAt(3)) + setter.getName().substring(4);
    }

    private Object read(String method) {
        synchronized (World.LOCK) {
            switch (method) {
                case "getName":
                    return name;
                case "getQualifiedName":
                    return qualifiedName();
                case "getOwner":
                    return owner == null ? null : owner.self;
                case "getKind":
                    return pseudostateKind;
                case "getOwnedElement": {                               // P-ELM-012: in the order added
                    List<Element> owned = new ArrayList<>();
                    children.forEach(c -> owned.add(c.self));
                    return owned;
                }
                case "getRegion": {
                    List<Region> regions = new ArrayList<>();
                    children.stream().filter(c -> c.kind.equals("Region")).forEach(c -> regions.add((Region) c.self));
                    return regions;
                }
                case "getBody":
                    return kind.startsWith("Opaque") ? Details.texts(this, "body") : body;
                case "getLanguage":
                    return Details.texts(this, "language");
                case "getLower":
                    return Details.bound(this, "lowerValue");
                case "getUpper":
                    return Details.bound(this, "upperValue");
                case "isReadOnly", "isDerived", "isConjugated", "isAbstract", "isRelative":
                    return values.getOrDefault(Character.toLowerCase(method.charAt(2)) + method.substring(3), false);
                case "isOrdered", "isBehavior":
                    return values.getOrDefault(Character.toLowerCase(method.charAt(2)) + method.substring(3), false);
                case "isUnique", "isService":                           // vendor's Javadoc
                    return values.getOrDefault(Character.toLowerCase(method.charAt(2)) + method.substring(3), true);
                case "getVisibility":                                   // assumed; P-SPC-003 is to show it
                    return values.containsKey("visibility") ? values.get("visibility") : VisibilityKindEnum.PUBLIC;
                case "getInclude":
                    return selves(children.stream().filter(c -> c.kind.equals("Include")).toList());
                case "getIncludingCase", "getExtension":
                    return one("source");
                case "getAddition", "getExtendedCase":
                    return one("target");
                case "getNavigableOwnedEnd":
                    return selves(linked("memberEnd").stream().filter(end -> end.owner == this && linked("navigable").contains(end)).toList());
                case "getValue": {
                    if (!kind.endsWith("TaggedValue")) {
                        return values.getOrDefault("value", kind.equals("LiteralString") ? null : (Object) 0);
                    }
                    List<Object> held = new ArrayList<>((List<?>) values.getOrDefault("value", List.of()));
                    held.addAll(selves(linked("value")));
                    return held;
                }
                case "getOwnedLiteral":
                    return selves(children.stream().filter(c -> c.kind.equals("EnumerationLiteral")).toList());
                case "getClient":
                    return Details.references(this, "source");
                case "getSupplier":
                    return Details.references(this, "target");
                case "getInformationSource":                            // P-REL-014
                    return Details.references(this, "source");
                case "getInformationTarget":
                    return Details.references(this, "target");
                case "getConveyed", "getRealizingConnector":
                    return Details.references(this, Character.toLowerCase(method.charAt(3)) + method.substring(4));
                case "getSubject":
                    return Details.references(this, "subject");
                case "getInPartition":
                    return Details.references(this, "inPartition");
                case "getNode":                                         // P-ENV-002's names; only an ActivityPartition has them here
                    return selves(World.pointingAt(this, "inPartition").stream().filter(e -> !List.of(World.EDGES).contains(e.kind)).toList());
                case "getEdge":
                    return pointing("inPartition", World.EDGES);
                case "getProfileApplication":
                    return selves(children.stream().filter(c -> c.kind.equals("ProfileApplication")).toList());
                case "getAppliedProfile":
                    return one("target");
                case "getApplyingPackage":
                    return one("source");
                case "getSpecification", "getGuard", "getEffect", "getEntry", "getDoActivity", "getExit", "getSignal", "getChangeExpression",
                        "getWhen", "getExpr", "getBehavior", "getRepresents":
                    return one(Character.toLowerCase(method.charAt(3)) + method.substring(4));
                case "getAnnotatedElement":                             // P-ELM-022
                    return selves(linked("annotated"));
                case "get_directedRelationshipOfSource":                // P-REL-006, and so on to getOutgoing
                    return pointing("source", World.DIRECTED);
                case "get_directedRelationshipOfTarget":
                    return pointing("target", World.DIRECTED);
                case "get_typedElementOfType":
                    return pointing("type");
                case "getIncoming":
                    return pointing("target", World.EDGES);
                case "getOutgoing":
                    return pointing("source", World.EDGES);
                case "get_relationshipOfRelatedElement": {              // P-REL-006: from either end, but no Transition
                    List<FakeElement> found = new ArrayList<>(World.pointingAt(this, "source", World.DIRECTED));
                    found.addAll(World.pointingAt(this, "target", World.DIRECTED));
                    World.pointingAt(this, "type").forEach(end -> found.addAll(World.pointingAt(end, "memberEnd")));
                    return selves(found.stream().distinct().toList());
                }
                case "getSpecific":
                    return one("source");
                case "getSource":
                    return List.of(World.EDGES).contains(kind) ? one("source") : selves(linked("source"));
                case "getTarget":
                    return List.of(World.EDGES).contains(kind) ? one("target") : selves(linked("target"));
                case "getGeneralization":
                    return pointing("source", "Generalization");
                case "get_generalizationOfGeneral":
                    return pointing("target", "Generalization");
                case "getAggregation":
                    return aggregation;
                case "isComposite":
                    return aggregation == AggregationKindEnum.COMPOSITE;
                case "getOwnedEnd":
                    return selves(linked("memberEnd").stream().filter(end -> end.owner == this).toList());
                case "getGeneral": {
                    if (kind.equals("Generalization")) {
                        return one("target");
                    }
                    List<Element> generals = new ArrayList<>();
                    World.pointingAt(this, "source", "Generalization").forEach(g -> generals.addAll(selves(g.linked("target"))));
                    return generals;
                }
                case "getEnd":
                    return kind.equals("Connector") ? selves(children) : pointing("role");
                case "getRole", "getPartWithPort":
                    return one(Character.toLowerCase(method.charAt(3)) + method.substring(4));
                case "get_connectorEndOfPartWithPort":                  // P-REL-013
                    return pointing("partWithPort");
                case "getType":
                    return one("type");
                case "getAssociation": {
                    List<Element> associations = pointing("memberEnd");
                    return associations.isEmpty() ? null : associations.get(0);
                }
                case "getMemberEnd":
                    return selves(linked("memberEnd"));
                case "getTrigger":
                    return selves(children.stream().filter(c -> c.kind.equals("Trigger")).toList());
                case "getEvent":
                    return one("event");
                case "get_triggerOfEvent":
                    return pointing("event");
                default:
                    throw World.notModeled(kind + "." + method + "()");
            }
        }
    }

    /** The fake's interfaces extend each other as Cameo's do, as far as they are here. */
    private record Metaclass(Class<?> type) implements EClass {
        @Override
        public String getName() {
            return type.getSimpleName();
        }

        @Override
        public EList<EClass> getEAllSuperTypes() {
            Supers all = new Supers();
            collect(type, all);
            return all;
        }

        @Override
        public EList<EStructuralFeature> getEAllStructuralFeatures() {
            return Features.of(type);
        }

        private static void collect(Class<?> type, Supers into) {
            for (Class<?> above : type.getInterfaces()) {
                if (into.stream().noneMatch(e -> e.getName().equals(above.getSimpleName()))) {
                    into.add(new Metaclass(above));
                    collect(above, into);
                }
            }
        }
    }

    private static final class Supers extends ArrayList<EClass> implements EList<EClass> {
        private static final long serialVersionUID = 1L;
    }
}
