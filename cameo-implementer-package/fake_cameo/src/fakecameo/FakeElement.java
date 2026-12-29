package fakecameo;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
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
import org.eclipse.emf.ecore.EClass;

/** The state behind one element. The element itself is a proxy for its UML interface. */
final class FakeElement implements InvocationHandler {
    final String id;
    final String kind;
    final Element self;
    final boolean named;
    final List<FakeElement> children = new ArrayList<>();
    final List<FakeElement> stereotypes = new ArrayList<>();
    /** What this element points at, by role: source, target, memberEnd, role, type, event, annotated. */
    final Map<String, List<FakeElement>> links = new LinkedHashMap<>();
    AggregationKind aggregation = AggregationKindEnum.NONE;              // P-REL-001
    String body;                                                        // a Comment's text
    String name = "";                                                   // CL-ELM-001 B8: never null
    FakeElement owner;
    boolean attached;                                                   // part of a used profile (P-ELM-021)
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
                return (EClass) () -> kind;
            case "isEditable":
                return !attached;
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
            default:
                return read(method.getName());
        }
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
                    return body;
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
                    return selves(linked("source"));
                case "getTarget":
                    return selves(linked("target"));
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
                case "getRole":
                    return one("role");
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
}
