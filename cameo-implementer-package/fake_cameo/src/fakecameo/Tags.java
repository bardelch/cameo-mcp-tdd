package fakecameo;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.BooleanTaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ElementTaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.IntegerTaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.RealTaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ExtensionEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Stereotypes as Cameo's helper shows them: which fit, their metaclasses and their tagged values. */
public final class Tags {
    /** What canApplyStereotype was asked about, and what else than the metaclass itself fits it (P-STR-005). */
    private static final Set<String> ASKED = Set.of("Class", "DataType", "Package", "Interface", "Activity", "Signal", "Enumeration",
            "Property", "Port");
    private static final Map<String, String> ALSO = Map.of("Activity", "Class", "Enumeration", "DataType", "Port", "Property");

    private Tags() {
    }

    public static Collection<Stereotype> stereotypes(Project of) {
        synchronized (World.LOCK) {
            List<Stereotype> all = new ArrayList<>();
            World.everything().stream().filter(e -> e.kind.equals("Stereotype")).forEach(e -> all.add((Stereotype) e.self));
            return all;
        }
    }

    public static Collection<Profile> profiles(Project of) {
        synchronized (World.LOCK) {
            List<Profile> all = new ArrayList<>();
            World.everything().stream().filter(e -> e.kind.equals("Profile")).forEach(e -> all.add((Profile) e.self));
            return all;
        }
    }

    /** The stereotype, and then what it specializes, nearest first. */
    private static List<FakeElement> line(FakeElement stereotype) {
        Set<FakeElement> all = new LinkedHashSet<>(List.of(stereotype));
        for (List<FakeElement> next = List.of(stereotype); !next.isEmpty();) {
            List<FakeElement> above = new ArrayList<>();
            next.forEach(s -> World.pointingAt(s, "source", "Generalization").forEach(g -> above.addAll(g.linked("target"))));
            next = above.stream().filter(all::add).toList();
        }
        return new ArrayList<>(all);
    }

    private static boolean isBase(FakeElement property) {
        return World.pointingAt(property, "memberEnd", "Extension").size() == 1;
    }

    private static List<FakeElement> attributes(FakeElement stereotype) {
        return stereotype.children.stream().filter(c -> c.kind.equals("Property")).toList();
    }

    public static boolean canApply(Element element, Stereotype stereotype) {
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of(element);
            if (!ASKED.contains(e.kind)) {
                throw World.notModeled("canApplyStereotype for a " + e.kind + " (not probed)");
            }
            return line(FakeElement.of(stereotype)).stream().flatMap(s -> attributes(s).stream()).filter(Tags::isBase)
                    .map(p -> p.linked("type").get(0).name).anyMatch(base -> base.equals(e.kind) || base.equals(ALSO.get(e.kind)));
        }
    }

    // ---- metaclasses

    public static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class metaclass(Project of, String name) {
        synchronized (World.LOCK) {
            FakeElement found = World.metaclass(name);
            return found == null ? null : (com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class) found.self;
        }
    }

    public static List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> baseClasses(Stereotype stereotype) {
        synchronized (World.LOCK) {
            List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> bases = new ArrayList<>();
            attributes(FakeElement.of(stereotype)).stream().filter(Tags::isBase)
                    .forEach(p -> bases.add((com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class) p.linked("type").get(0).self));
            return bases;
        }
    }

    /** Makes a property base_X in the stereotype and an Extension with its other end next to it (P-STR-002). */
    static void extend(FakeElement stereotype, FakeElement metaclass, FakeElement property, FakeElement extension, FakeElement end) {
        property.name = "base_" + metaclass.name;
        property.link("type", metaclass);
        end.name = "extension_" + stereotype.name;
        end.link("type", stereotype);
        extension.link("memberEnd", property, end);
    }

    public static void setBaseClasses(Stereotype stereotype, Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> metaclasses) {
        World.beforeEdit("setBaseClasses");
        synchronized (World.LOCK) {
            FakeElement s = FakeElement.of(stereotype);
            World.mustBeOurs(s, "setBaseClasses");
            List<FakeElement> wanted = new ArrayList<>();
            metaclasses.forEach(m -> wanted.add(FakeElement.of(m)));
            for (FakeElement property : attributes(s)) {
                if (isBase(property) && !wanted.remove(property.linked("type").get(0))) {
                    World.pointingAt(property, "memberEnd", "Extension").forEach(World::discard);
                    World.discard(property);
                }
            }
            for (FakeElement metaclass : wanted) {
                FakeElement property = World.newElement(Property.class);
                FakeElement extension = World.newElement(Extension.class);
                FakeElement end = World.newElement(ExtensionEnd.class);
                extend(s, metaclass, property, extension, end);
                World.attachTo(property, s, s.children.size());
                World.attachTo(end, extension, 0);
                World.attachTo(extension, s.owner, s.owner.children.size());
            }
        }
    }

    // ---- tagged values

    public static Set<Property> tags(Stereotype stereotype) {
        synchronized (World.LOCK) {
            Set<Property> tags = new LinkedHashSet<>();
            line(FakeElement.of(stereotype)).forEach(s -> attributes(s).forEach(p -> tags.add((Property) p.self)));
            return tags;
        }
    }

    private static FakeElement tag(FakeElement e, FakeElement stereotype, String name) {
        if (!e.stereotypes.contains(stereotype)) {
            throw World.notModeled("a tag of a stereotype that the element does not have");
        }
        return line(stereotype).stream().flatMap(s -> attributes(s).stream()).filter(p -> p.name.equals(name)).findFirst().orElse(null);
    }

    private static FakeElement valueOf(FakeElement e, FakeElement tag) {
        return e.children.stream().filter(c -> c.linked("tag").contains(tag)).findFirst().orElse(null);
    }

    public static List<Object> tagValue(Element element, Stereotype stereotype, String name) {
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of(element);
            FakeElement tag = tag(e, FakeElement.of(stereotype), name);
            if (tag == null || isBase(tag) || Boolean.TRUE.equals(tag.values.get("derived"))) {
                throw World.notModeled("reading the tag " + name + ", which is unknown, computed or internal");
            }
            FakeElement held = valueOf(e, tag);
            List<Object> values = new ArrayList<>();
            if (held != null) {
                values.addAll((List<?>) held.values.getOrDefault("value", List.of()));
                held.linked("value").forEach(v -> values.add(v.self));
            }
            return values;
        }
    }

    public static void setTagValue(Element element, Stereotype stereotype, String name, Object value) {
        World.beforeEdit("setStereotypePropertyValue");
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of(element);
            World.mustBeOurs(e, "a change of its tags");
            FakeElement tag = tag(e, FakeElement.of(stereotype), name);
            if (tag == null) {
                return;                                                   // P-STR-001: it says nothing
            }
            if (value == null || isBase(tag) || Boolean.TRUE.equals(tag.values.get("derived"))) {
                throw World.notModeled("setting a tag to null, or one that is computed or internal");
            }
            List<?> given = value instanceof Collection ? new ArrayList<>((Collection<?>) value) : List.of(value);
            if (given.isEmpty() || given.size() > 1 && Details.bound(tag, "upperValue") == 1) {
                throw World.notModeled("no value, or several for a tag that takes one");
            }
            FakeElement type = tag.linked("type").isEmpty() ? null : tag.linked("type").get(0);
            Class<? extends Element> holder = ElementTaggedValue.class;
            List<Object> plain = new ArrayList<>();
            List<FakeElement> elements = new ArrayList<>();
            for (Object one : given) {
                switch (type == null ? "" : type.kind + " " + type.name) {
                    case "PrimitiveType String":
                        holder = StringTaggedValue.class;
                        plain.add(String.valueOf(one));                   // P-STR-001: also a number
                        break;
                    case "PrimitiveType Boolean":
                        holder = BooleanTaggedValue.class;
                        plain.add(must(one, Boolean.class));
                        break;
                    case "PrimitiveType Integer":
                        holder = IntegerTaggedValue.class;
                        plain.add(must(one, Integer.class));
                        break;
                    case "PrimitiveType Real":
                        holder = RealTaggedValue.class;
                        plain.add(must(one, Double.class));
                        break;
                    default:
                        if (type != null && type.kind.equals("Enumeration") && one instanceof String) {
                            elements.add(type.children.stream().filter(l -> l.name.equals(one)).findFirst()
                                    .orElseThrow(() -> World.notModeled("a literal that the enumeration does not have")));
                        } else if (type != null && type.kind.equals("Class") && one instanceof Element) {
                            elements.add(FakeElement.of((Element) one));
                        } else {
                            throw World.notModeled("this value for the tag " + name);
                        }
                }
            }
            write(e, tag, holder, plain, elements);
        }
    }

    private static Object must(Object value, Class<?> type) {
        if (!type.isInstance(value)) {
            throw new IllegalArgumentException();                         // P-STR-004: text for an integer tag
        }
        return value;
    }

    /** Also what Cameo itself writes. */
    static void write(FakeElement e, FakeElement tag, Class<? extends Element> holder, List<Object> plain, List<FakeElement> elements) {
        FakeElement held = valueOf(e, tag);
        if (held != null) {
            World.discard(held);
        }
        FakeElement made = World.newElement(holder);
        made.link("tag", tag);
        if (!plain.isEmpty()) {
            made.values.put("value", plain);
        }
        if (!elements.isEmpty()) {
            made.links.put("value", new ArrayList<>(elements));
        }
        World.attachTo(made, e, e.children.size());
    }

    public static void clearTagValue(Element element, Stereotype stereotype, String name) {
        World.beforeEdit("clearStereotypeProperty");
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of(element);
            World.mustBeOurs(e, "a change of its tags");
            FakeElement tag = tag(e, FakeElement.of(stereotype), name);
            FakeElement held = tag == null ? null : valueOf(e, tag);
            if (held != null) {
                World.discard(held);
            }
        }
    }

    /** P-STR-003: closing the session that applied Requirement gives it an Id, over any that was set in that session. */
    static void number(FakeElement e, FakeElement requirement, int number) {
        FakeElement tag = tag(e, requirement, "Id");
        if (tag != null) {
            write(e, tag, StringTaggedValue.class, List.of(String.valueOf(number)), List.of());
        }
    }
}
