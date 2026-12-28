package fakecameo;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import org.eclipse.emf.ecore.EClass;

/** The state behind one element. The element itself is a proxy for its UML interface. */
final class FakeElement implements InvocationHandler {
    final String id;
    final String kind;
    final Element self;
    final boolean named;
    final List<FakeElement> children = new ArrayList<>();
    final List<FakeElement> stereotypes = new ArrayList<>();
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
                default:
                    throw World.notModeled(kind + "." + method + "()");
            }
        }
    }
}
