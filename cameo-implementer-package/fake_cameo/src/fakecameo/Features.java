package fakecameo;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;
import org.eclipse.emf.common.util.EList;
import org.eclipse.emf.ecore.EReference;
import org.eclipse.emf.ecore.EStructuralFeature;

/**
 * What an element holds, the way EMF tells it: a few of Cameo's many features, enough to have one of every sort.
 * The names are UML's; that Cameo's are the same is assumed (P-SPC-003 is to show it).
 */
final class Features {
    /** The next reads of the feature with this name throw. */
    private static volatile String broken;

    private Features() {
    }

    static void fail(String name) {
        broken = name;
    }

    /** What a feature gives for an element, or null when it is not set. */
    interface Feature extends EStructuralFeature {
        Object of(FakeElement element);
    }

    private record Attribute(String getName, boolean isDerived, Function<FakeElement, Object> read) implements Feature {
        @Override
        public Object of(FakeElement element) {
            return held(this, read, element);
        }
    }

    private record Reference(String getName, boolean isDerived, boolean isContainment, boolean isContainer, Function<FakeElement, Object> read)
            implements Feature, EReference {
        @Override
        public Object of(FakeElement element) {
            return held(this, read, element);
        }
    }

    private static Object held(EStructuralFeature feature, Function<FakeElement, Object> read, FakeElement element) {
        if (feature.getName().equals(broken)) {
            throw new IllegalStateException("fake Cameo: reading " + broken + " was told to fail");
        }
        synchronized (World.LOCK) {
            Object value = read.apply(element);
            return value instanceof List<?> list && list.isEmpty() ? null : value;
        }
    }

    private static List<Element> selves(List<FakeElement> of) {
        return new ArrayList<>(of.stream().map(e -> e.self).toList());
    }

    private static Feature attribute(String name, Function<FakeElement, Object> read) {
        return new Attribute(name, false, read);
    }

    private static Feature points(String name, String role, boolean several) {
        return new Reference(name, false, false, false, e -> several ? selves(e.linked(role))
                : e.linked(role).isEmpty() ? null : e.linked(role).get(0).self);
    }

    static EList<EStructuralFeature> of(Class<?> type) {
        List<Feature> all = new ArrayList<>();
        String kind = type.getSimpleName();
        all.add(new Reference("ownedElement", true, true, false, e -> selves(e.children)));
        all.add(new Reference("owner", true, false, true, e -> e.owner == null ? null : e.owner.self));
        all.add(new Reference("_commentOfAnnotatedElement", false, false, false, e -> selves(World.pointingAt(e, "annotated"))));
        if (NamedElement.class.isAssignableFrom(type)) {
            all.add(attribute("visibility", e -> e.values.get("visibility")));
            all.add(attribute("name", e -> e.name.isEmpty() ? null : e.name));                     // not sorted, as in Cameo
            all.add(new Attribute("qualifiedName", true, FakeElement::qualifiedName));
        }
        switch (kind) {
            case "Property", "Port" -> {
                all.add(points("type", "type", false));
                all.add(attribute("aggregation", e -> e.aggregation == AggregationKindEnum.NONE ? null : e.aggregation));
                all.add(attribute("isDerived", e -> e.values.get("derived")));
                all.add(new Reference("upperValue", false, true, false, e -> selves(e.linked("upperValue"))));
            }
            case "Class" -> all.add(new Reference("ownedAttribute", false, true, false,         // not derived, and owned all the same
                    e -> selves(e.children.stream().filter(c -> c.self instanceof Property).toList())));
            case "UseCase" -> all.add(points("subject", "subject", true));
            case "Comment" -> {
                all.add(attribute("body", e -> e.body));
                all.add(points("annotatedElement", "annotated", true));
            }
            case "Association" -> all.add(points("memberEnd", "memberEnd", true));
            case "Dependency", "Abstraction" -> {
                all.add(points("supplier", "target", true));
                all.add(points("client", "source", true));
            }
            default -> {
            }
        }
        Listed listed = new Listed();
        listed.addAll(all);
        return listed;
    }

    private static final class Listed extends ArrayList<EStructuralFeature> implements EList<EStructuralFeature> {
        private static final long serialVersionUID = 1L;
    }
}
