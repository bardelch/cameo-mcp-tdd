package fakecameo;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralInteger;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralUnlimitedNatural;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.MultiplicityElement;
import java.util.AbstractList;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** What an element holds besides its name, type and children: attributes, texts, references, documentation, multiplicity. */
public final class Details {
    private static final Pattern MULTIPLICITY = Pattern.compile("(\\d+)\\.\\.(\\d+|\\*)");
    /** The parts of which an element has one, and what each replaces goes with it. A guard is no such part (P-STM-002). */
    static final Set<String> PARTS = Set.of("effect", "entry", "doActivity", "exit", "specification", "changeExpression", "when", "expr",
            "lowerValue", "upperValue");

    private Details() {
    }

    // ---- attributes and references

    static void set(FakeElement e, String name, Object value) {
        World.beforeEdit("a change of " + name);
        synchronized (World.LOCK) {
            World.mustBeOurs(e, "a change of " + name);
            put(e, name, value);
        }
    }

    private static void put(FakeElement e, String name, Object value) {
        Object before = e.values.put(name, value);
        World.did(() -> {
            if (before == null) {
                e.values.remove(name);
            } else {
                e.values.put(name, before);
            }
        });
    }

    /** Puts an element into another as its only part of this kind; what was there before goes, or, a guard, stays without its role. */
    static void setPart(FakeElement e, String role, Element part) {
        World.beforeEdit("a change of the " + role);
        synchronized (World.LOCK) {
            World.mustBeOurs(e, "a change of the " + role);
            FakeElement to = FakeElement.of(part);
            if (to != null && to.owner != null) {
                throw World.notModeled("a " + role + " that belongs to something already");
            }
            List<FakeElement> before = e.links.get(role);
            if ((PARTS.contains(role) || e.kind.endsWith("Flow")) && before != null) {     // a flow holds its guard itself: assumed, P-SPC-003
                before.forEach(World::discard);
            }
            if (to != null) {
                World.attachTo(to, e, e.children.size());
            }
            e.links.put(role, new ArrayList<>(to == null ? List.of() : List.of(to)));
            World.did(() -> e.links.put(role, before == null ? new ArrayList<>() : before));
        }
    }

    /** A list of an element that a plugin changes in place, such as the texts of a behavior or the subjects of a use case. */
    static <T> List<T> texts(FakeElement e, String name) {
        return new Live<>(e, name);
    }

    static List<Element> references(FakeElement e, String role) {
        return new References(e, role);
    }

    /** An Association's own ends that one can navigate to; one that has moved to a classifier is not its own any more. */
    static List<Element> navigable(FakeElement line) {
        List<Element> all = references(line, "navigable");
        return new AbstractList<>() {
            private List<Element> now() {
                return all.stream().filter(end -> end.getOwner() == line.self).toList();
            }

            @Override
            public Element get(int index) {
                return now().get(index);
            }

            @Override
            public int size() {
                return now().size();
            }

            @Override
            public Element remove(int index) {
                Element end = get(index);
                all.remove(end);
                modCount++;
                return end;
            }
        };
    }

    private static class Live<T> extends AbstractList<T> {
        private final FakeElement of;
        private final String name;

        Live(FakeElement of, String name) {
            this.of = of;
            this.name = name;
        }

        @SuppressWarnings("unchecked")
        private List<T> now() {
            return (List<T>) of.values.getOrDefault(name, List.of());
        }

        @Override
        public T get(int index) {
            synchronized (World.LOCK) {
                return now().get(index);
            }
        }

        @Override
        public int size() {
            synchronized (World.LOCK) {
                return now().size();
            }
        }

        @Override
        public void add(int index, T value) {
            List<T> next = new ArrayList<>(now());
            next.add(index, value);
            Details.set(of, name, next);
            modCount++;
        }

        @Override
        public T remove(int index) {
            List<T> next = new ArrayList<>(now());
            T gone = next.remove(index);
            Details.set(of, name, next);
            modCount++;
            return gone;
        }
    }

    private static final class References extends AbstractList<Element> {
        private final FakeElement of;
        private final String role;

        References(FakeElement of, String role) {
            this.of = of;
            this.role = role;
        }

        @Override
        public Element get(int index) {
            synchronized (World.LOCK) {
                return of.linked(role).get(index).self;
            }
        }

        @Override
        public int size() {
            synchronized (World.LOCK) {
                return of.linked(role).size();
            }
        }

        private void replace(List<FakeElement> next) {
            World.beforeEdit("a change of the " + role);
            synchronized (World.LOCK) {
                World.mustBeOurs(of, "a change of the " + role);
                List<FakeElement> before = of.links.get(role);
                of.links.put(role, next);
                World.did(() -> of.links.put(role, before == null ? new ArrayList<>() : before));
            }
            modCount++;
        }

        @Override
        public void add(int index, Element value) {
            List<FakeElement> next = new ArrayList<>(of.linked(role));
            next.add(index, FakeElement.of(value));
            replace(next);
        }

        @Override
        public Element remove(int index) {
            List<FakeElement> next = new ArrayList<>(of.linked(role));
            Element gone = next.remove(index).self;
            replace(next);
            return gone;
        }
    }

    // ---- documentation

    /** The owned Comment that annotates its owner (P-ELM-022). */
    private static FakeElement documentationOf(FakeElement e) {
        return e.children.stream().filter(c -> c.kind.equals("Comment") && c.linked("annotated").contains(e)).findFirst().orElse(null);
    }

    public static String documentation(Element element) {
        synchronized (World.LOCK) {
            FakeElement found = documentationOf(FakeElement.of(element));
            return found == null || found.body == null ? "" : found.body;
        }
    }

    public static void setDocumentation(Element element, String text) {
        World.beforeEdit("setComment");
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of(element);
            World.mustBeOurs(e, "setComment");
            FakeElement comment = documentationOf(e);
            if (text == null || text.isEmpty()) {
                if (comment != null) {
                    World.discard(comment);
                }
                return;
            }
            if (comment == null) {
                comment = World.newElement(Comment.class);
                comment.link("annotated", e);
                World.attachTo(comment, e, 0);                            // P-SPC-001: before an ordinary one
            }
            FakeElement it = comment;
            String before = it.body;
            it.body = text;
            World.did(() -> it.body = before);
        }
    }

    // ---- multiplicity

    /** An int, or for the upper bound -1 for "*" (P-SPC-001). */
    static int bound(FakeElement e, String which) {
        List<FakeElement> bound = e.linked(which);
        return bound.isEmpty() ? 1 : (Integer) bound.get(0).values.get("value");
    }

    public static void setMultiplicity(MultiplicityElement element, String expression) {
        World.beforeEdit("setMultiplicity");
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of(element);
            World.mustBeOurs(e, "setMultiplicity");
            Matcher m = MULTIPLICITY.matcher(expression);
            if (!m.matches()) {
                throw World.notModeled("the multiplicity \"" + expression + "\"");
            }
            FakeElement lower = World.newElement(LiteralInteger.class);
            lower.values.put("value", Integer.parseInt(m.group(1)));
            boolean many = m.group(2).equals("*");
            FakeElement upper = World.newElement(many ? LiteralUnlimitedNatural.class : LiteralInteger.class);
            upper.values.put("value", many ? -1 : Integer.parseInt(m.group(2)));
            setPart(e, "lowerValue", lower.self);
            setPart(e, "upperValue", upper.self);
        }
    }
}
