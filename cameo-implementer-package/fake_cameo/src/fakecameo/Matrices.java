package fakecameo;

import com.nomagic.magicdraw.dependencymatrix.datamodel.ElementNode;
import com.nomagic.magicdraw.dependencymatrix.datamodel.MatrixData;
import com.nomagic.magicdraw.dependencymatrix.datamodel.cell.AbstractMatrixCell;
import com.nomagic.magicdraw.dependencymatrix.datamodel.cell.DependencyEntry;
import com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdmodels.Model;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ElementTaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import javax.swing.SwingUtilities;

/** Dependency matrices: diagrams whose set-up lies in the tags of two stereotypes (P-MTX-001, P-MTX-002). Of Cameo's kinds only one is here. */
public final class Matrices {
    static final String TYPE = "Satisfy Requirement Matrix";
    private static final String XML = "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n";
    private static final String SPACES = " xmlns=\"http://www.nomagic.com/schemas/MagicDraw/StructuredExpression/2013\""
            + " xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\"";
    private static final String RELATION = "<expression xsi:type=\"dslRelationExpressionSpecification\" stereotype=\"%s\" includeSubtypes=\"true\" direction=\"DIRECT\"/>";
    private static final List<Object> CALLS = new ArrayList<>();
    private static String fail;

    private Matrices() {
    }

    /** What lies in Cameo's own profiles. That MatrixFilter lies beside DependencyMatrix, and the implied rule where it does here, was not looked at. */
    static void plantStereotypes(FakeElement standard, FakeElement customization) {
        FakeElement expression = customization.children.stream().filter(c -> c.name.equals("StructuredExpression")).findFirst().orElseThrow();
        FakeElement profile = World.attach(Profile.class, "Dependency Matrix Profile", standard);
        FakeElement matrix = World.attach(Stereotype.class, "DependencyMatrix", profile);
        Tables.several(World.attach(Property.class, "dependencyCriteria", matrix)).link("type", expression);
        World.attach(Property.class, "takeWholeModelAsScope", matrix).link("type", World.primitive("Boolean"));
        FakeElement filter = World.attach(Stereotype.class, "MatrixFilter", profile);
        for (String side : new String[] {"row", "column"}) {
            Tables.several(World.attach(Property.class, side + "ElementType", filter)).link("type", World.metaclass("Element"));
            Tables.several(World.attach(Property.class, side + "Scope", filter)).link("type", World.metaclass("Element"));
            Tables.several(World.attach(Property.class, side + "PropertyFilter", filter)).link("type", World.primitive("String"));
            World.attach(Property.class, side + "Query", filter).link("type", expression);
        }
        World.attach(Class.class, "impliedRelation", customization);
    }

    // ---- as Cameo writes them (P-MTX-002), shortened

    private static String call(String name, String inside) {
        return XML + "<callExpressionSpecification" + SPACES + ">\n  <taggedValues><entry key=\"name\"><value>" + name + "</value></entry></taggedValues>\n"
                + "  <argument xsi:type=\"lookupExpressionSpecification\" symbol=\"THIS\"/>\n  " + inside + "\n</callExpressionSpecification>\n";
    }

    private static String direct() {
        return call("Satisfy", String.format(RELATION, World.find("Satisfy", "SysML").id));
    }

    private static String icon(String bytes) {
        return "<taggedValues><entry key=\"pathIcon\"><value>" + bytes + " </value></entry></taggedValues>";
    }

    private static String implied(String rule) {
        return call("Satisfy (Implied)", icon("ac ed 0 5 77 4 0 0 0 3") + "<argument xsi:type=\"lambdaExpressionSpecification\"><parameter name=\"THIS\" type=\"java.lang.Object\" ordered=\"false\" unique=\"false\" multiple=\"false\"/>"
                + "<body xsi:type=\"unionExpressionSpecification\"><taggedValues><entry key=\"SIMPLE_UNION\"><value>true</value></entry></taggedValues>"
                + "<value xsi:type=\"callExpressionSpecification\"><argument xsi:type=\"lookupExpressionSpecification\" symbol=\"THIS\"/>"
                + "<expression xsi:type=\"propertyExpressionSpecification\" direction=\"DIRECT\"><property xsi:type=\"umlProperty\" metaclass=\"StructuredClassifier\""
                + " property=\"part\"/></expression></value></body></argument>\n  <argument xsi:type=\"booleanExpressionSpecification\" value=\"false\"/>\n"
                + "  <expression xsi:type=\"interpretElementExpressionSpecification\"><element xsi:type=\"elementExpressionSpecification\" element=\"" + rule + "\"/></expression>");
    }

    private static FakeElement library(String name) {
        FakeElement customization = World.find("derivedPropertySpecification", "MagicDraw Profile").owner;
        return customization.children.stream().filter(c -> c.name.equals(name)).findFirst().orElseThrow();
    }

    // ---- settings

    private static FakeElement stereotype(String name) {
        return World.find(name, "Dependency Matrix Profile");
    }

    private static boolean isMatrix(FakeElement e) {
        return e.stereotypes.stream().anyMatch(s -> Tags.line(s).contains(stereotype("DependencyMatrix")));
    }

    private static FakeElement tag(String name) {
        return List.of("DependencyMatrix", "MatrixFilter").stream().flatMap(s -> stereotype(s).children.stream()).filter(c -> c.name.equals(name)).findFirst().orElseThrow();
    }

    private static List<FakeElement> held(Element matrix, String tag) {
        return FakeElement.of(matrix).children.stream().filter(c -> c.linked("tag").contains(tag(tag))).toList();
    }

    private static List<String> texts(Element matrix, String tag) {
        synchronized (World.LOCK) {
            List<String> found = new ArrayList<>();
            held(matrix, tag).forEach(v -> ((List<?>) v.values.getOrDefault("value", List.of())).forEach(one -> found.add((String) one)));
            return found;
        }
    }

    /** The probes did all of this on the EDT. */
    public static Diagram known(Diagram diagram) {
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of(diagram);
            if (!SwingUtilities.isEventDispatchThread() || e == null || !World.inModel(e) || !isMatrix(e)) {
                throw World.notModeled("the settings of something that is no matrix, or on another thread than the EDT");
            }
            return diagram;
        }
    }

    public static List<Element> elements(Element matrix, String tag) {
        synchronized (World.LOCK) {
            return held(matrix, tag).stream().flatMap(v -> v.linked("value").stream()).map(e -> (Element) e.self).toList();
        }
    }

    public static List<String> criteria(Element matrix) {
        return texts(matrix, "dependencyCriteria");
    }

    public static List<String> filter(Element matrix, String side) {
        return texts(matrix, side + "PropertyFilter");
    }

    public static String query(Element matrix, String side) {
        return texts(matrix, side + "Query").stream().findFirst().orElse(null);
    }

    public static boolean isWhole(Element matrix) {
        return !texts(matrix, "takeWholeModelAsScope").isEmpty();
    }

    private static void write(Element matrix, String call, String tag, java.lang.Class<? extends Element> holder, Collection<?> plain, Collection<? extends Element> linked) {
        World.beforeEdit(call);
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of(matrix);
            World.mustBeOurs(e, call);
            List<Object> texts = new ArrayList<>(plain);
            List<Element> elements = new ArrayList<>(linked);
            if (texts.contains(null) || elements.contains(null)) {
                throw World.notModeled("a null among what is set of a matrix");
            }
            if (tag.equals(fail)) {
                fail = null;
                (texts.isEmpty() ? elements : texts).remove(0);
            }
            Tags.write(e, tag(tag), holder, texts, elements.stream().map(FakeElement::of).toList());
        }
    }

    public static void setElements(Element matrix, String tag, Collection<? extends Element> elements) {
        write(matrix, "a matrix's " + tag, tag, ElementTaggedValue.class, List.of(), elements);
    }

    public static void setCriteria(Element matrix, List<String> criteria) {
        write(matrix, "setDependencyCriteria", "dependencyCriteria", StringTaggedValue.class, criteria, List.of());
    }

    /** The next time this tag is set, its first item is lost; "direct": the next new matrix comes without the direct criterion. */
    static void failNext(String what) {
        fail = what;
    }

    static List<Object> calls() {
        return List.copyOf(CALLS);
    }

    /** P-MTX-002: what a new one has before anybody sets anything. */
    static void setUp(FakeElement e) {
        e.stereotypes.add(stereotype("DependencyMatrix"));
        e.stereotypes.add(stereotype("MatrixFilter"));
        List<Object> criteria = new ArrayList<>(List.of(direct(), implied(library("impliedRelation").id)));
        if ("direct".equals(fail)) {
            fail = null;
            criteria.remove(0);
        }
        stored(e, "dependencyCriteria", criteria, List.of());
        stored(e, "columnElementType", List.of(), List.of(World.find("AbstractRequirement", "SysML")));
    }

    private static void stored(FakeElement e, String tag, List<Object> plain, List<FakeElement> elements) {
        e.children.removeIf(c -> c.linked("tag").contains(tag(tag)));
        FakeElement made = World.plant(elements.isEmpty() ? StringTaggedValue.class : ElementTaggedValue.class, "", e);
        made.link("tag", tag(tag));
        if (!plain.isEmpty()) {
            made.values.put("value", new ArrayList<>(plain));
        }
        if (!elements.isEmpty()) {
            made.links.put("value", new ArrayList<>(elements));
        }
    }

    // ---- content

    private static final class Node extends ElementNode {
        Node(FakeElement e, boolean real) {
            super(e == null ? null : (Element) e.self, real);
        }
    }

    private static final class Entry extends DependencyEntry {
        Entry(List<Element> cause) {
            super(cause);
        }
    }

    /** With a node that only groups the others, and one without an element, as the vendor's Javadoc allows. */
    private static List<ElementNode> nodes(Element matrix, String side) {
        List<FakeElement> types = elements(matrix, side + "ElementType").stream().map(FakeElement::of).toList();
        Map<FakeElement, ElementNode> found = new LinkedHashMap<>();
        for (Element scope : elements(matrix, side + "Scope")) {
            walk(FakeElement.of(scope), types, found);
        }
        List<ElementNode> nodes = new ArrayList<>(List.of(new Node(World.rootElement(), false), new Node(null, true)));
        nodes.addAll(found.values());
        return nodes;
    }

    private static void walk(FakeElement under, List<FakeElement> types, Map<FakeElement, ElementNode> found) {
        for (FakeElement e : under.children) {
            if (e.stereotypes.stream().anyMatch(types::contains)) {
                found.putIfAbsent(e, new Node(e, true));
            }
            walk(e, types, found);
        }
    }

    public static MatrixData build(Diagram matrix) {
        synchronized (World.LOCK) {
            CALLS.add("buildMatrix");
            known(matrix);
            if (World.isSessionCreated(World.project())) {
                throw World.notModeled("buildMatrix with a session open (not probed)");
            }
            if (elements(matrix, "rowScope").isEmpty() || elements(matrix, "columnScope").isEmpty()) {
                throw World.notModeled("a matrix without a scope");
            }
            List<ElementNode> rows = nodes(matrix, "row");
            List<ElementNode> columns = nodes(matrix, "column");
            List<String> criteria = criteria(matrix);
            boolean direct = criteria.stream().anyMatch(c -> c.contains("<value>Satisfy</value>"));
            boolean implied = criteria.stream().anyMatch(c -> c.contains("(Implied)"));
            boolean odd = criteria.stream().anyMatch(c -> c.contains("<value>Odd</value>"));
            return new MatrixData() {
                @Override
                public Collection<ElementNode> getRowNodes() {
                    return rows;
                }

                @Override
                public Collection<ElementNode> getColumnNodes() {
                    return columns;
                }

                @Override
                public AbstractMatrixCell getValue(ElementNode row, ElementNode column) {
                    List<DependencyEntry> entries = row.getElement() == null || column.getElement() == null ? List.of()
                            : entries(FakeElement.of(row.getElement()), FakeElement.of(column.getElement()), direct, implied, odd);
                    return new AbstractMatrixCell() {
                        @Override
                        public Collection<DependencyEntry> getDependencies() {
                            return entries;
                        }
                    };
                }
            };
        }
    }

    private static List<DependencyEntry> entries(FakeElement row, FakeElement column, boolean direct, boolean implied, boolean odd) {
        synchronized (World.LOCK) {
            List<DependencyEntry> found = new ArrayList<>();
            if (direct) {
                links(World.rootElement(), row, column).forEach(link -> found.add(new Entry(List.of((Element) link.self))));
            }
            if (implied) {                                                 // what is inside the row: a chain of two
                row.children.forEach(part -> links(World.rootElement(), part, column)
                        .forEach(link -> found.add(new Entry(Arrays.asList((Element) part.self, (Element) link.self)))));
            }
            if (odd) {
                found.add(new Entry(List.of()));
            }
            return found;
        }
    }

    private static List<FakeElement> links(FakeElement under, FakeElement client, FakeElement supplier) {
        List<FakeElement> found = new ArrayList<>();
        for (FakeElement e : under.children) {
            if (e.stereotypes.contains(World.find("Satisfy", "SysML")) && e.linked("source").contains(client) && e.linked("target").contains(supplier)) {
                found.add(e);
            }
            found.addAll(links(e, client, supplier));
        }
        return found;
    }

    /**
     * A package "Crossed" with a Block "Part", one "Piece" inside it, a Requirement "Need", a Satisfy from Piece to Need, and a matrix "By hand"
     * as a person may have set it up, for whatever is among the words: row-query, column-query, row-filter, column-filter, row-smart, column-smart
     * (the scope is a smart package), row-smart-inside, column-smart-inside (one lies under it), row-whole, column-whole (no scope), model (the whole model is the scope), own (a stereotype of the user's that
     * specializes DependencyMatrix), and one for its criteria: direct, script, deep-script, house-rule (an element of the model is run), no-rule (one
     * that is not there), word (an element nobody knows), doctype, no-xml, attribute (one
     * nobody knows), text (where none belongs), key (an entry nobody knows), object, late-object (a stored Java object, alone or after plain data), odd (an entry without a cause), none.
     */
    static void plant(List<String> words) {
        synchronized (World.LOCK) {
            FakeElement root = World.rootElement();
            FakeElement pkg = World.plant(Package.class, "Crossed", root);
            Map<String, FakeElement> sides = Map.of("row", World.plant(Package.class, "Parts", pkg), "column", World.plant(Package.class, "Needs", pkg));
            FakeElement part = World.plant(Class.class, "Part", sides.get("row"));
            FakeElement piece = World.plant(Class.class, "Piece", part);
            FakeElement need = World.plant(Class.class, "Need", sides.get("column"));
            part.stereotypes.add(World.find("Block", "SysML"));
            piece.stereotypes.add(World.find("Block", "SysML"));
            need.stereotypes.add(World.find("Requirement", "SysML"));
            FakeElement link = World.plant(Abstraction.class, "link", pkg);
            link.stereotypes.add(World.find("Satisfy", "SysML"));
            link.link("source", piece);
            link.link("target", need);
            FakeElement matrix = World.plantDrawing("By hand", pkg, TYPE);
            setUp(matrix);
            stored(matrix, "rowElementType", List.of(), List.of(World.find("Block", "SysML")));
            stored(matrix, "columnElementType", List.of(), List.of(World.find("Requirement", "SysML")));
            for (String side : sides.keySet()) {
                if (!words.contains(side + "-whole")) {
                    stored(matrix, side + "Scope", List.of(), List.of(sides.get(side)));
                }
                if (words.contains(side + "-query")) {
                    stored(matrix, side + "Query", List.of("<makeInlineExpressionSpecification/>"), List.of());
                }
                if (words.contains(side + "-filter")) {
                    stored(matrix, side + "PropertyFilter", List.of("name=x"), List.of());
                }
                if (words.contains(side + "-smart-inside")) {
                    World.plant(Package.class, "Inside", World.plant(Package.class, "Between", sides.get(side))).stereotypes.add(World.find("SmartPackage", "MagicDraw Profile"));
                }
                if (words.contains(side + "-smart")) {
                    sides.get(side).stereotypes.add(World.find("SmartPackage", "MagicDraw Profile"));
                }
            }
            if (words.contains("model")) {
                stored(matrix, "takeWholeModelAsScope", List.of("true"), List.of());
            }
            if (words.contains("own")) {
                FakeElement own = World.plant(Stereotype.class, "houseMatrix", World.plant(Profile.class, "House matrices", root));
                Relations.generalize(own, stereotype("DependencyMatrix"));
                matrix.stereotypes.remove(stereotype("DependencyMatrix"));
                matrix.stereotypes.add(own);
            }
            String script = "<expression xsi:type=\"makeInlineExpressionSpecification\" language=\"Groovy\"><body>x</body></expression>";
            Map<String, List<Object>> criteria = new LinkedHashMap<>();
            criteria.put("direct", List.of(direct()));
            criteria.put("script", List.of(direct(), call("House", script)));
            criteria.put("deep-script", List.of(implied(library("impliedRelation").id).replace("<body xsi:type=\"unionExpressionSpecification\">",
                    "<body xsi:type=\"unionExpressionSpecification\"><value xsi:type=\"callExpressionSpecification\">" + script + "</value>")));
            criteria.put("house-rule", List.of(implied(part.id)));
            criteria.put("no-rule", List.of(implied("nothing")));
            criteria.put("word", List.of(call("House", "<shell/>")));
            criteria.put("doctype", List.of(direct().replace("yes\"?>", "yes\"?><!DOCTYPE x [<!ENTITY y \"z\">]>")));
            criteria.put("attribute", List.of(direct().replace("includeSubtypes", "language")));
            criteria.put("text", List.of(direct().replace("direction=\"DIRECT\"/>", "direction=\"DIRECT\">x</expression>")));
            criteria.put("key", List.of(direct().replace("key=\"name\"", "key=\"house\"")));
            criteria.put("object", List.of(call("House", icon("ac ed 0 5 73 72 0 1 78"))));
            criteria.put("late-object", List.of(call("House", icon("ac ed 0 5 77 1 0 73 72 0 1 78"))));
            criteria.put("no-xml", List.of("Satisfy"));
            criteria.put("odd", List.of(call("Odd", String.format(RELATION, "x"))));
            criteria.put("none", List.of());
            criteria.put("other", List.of(direct(), call("Block", String.format(RELATION, World.find("Block", "SysML").id))));
            criteria.put("gone", List.of(call("Satisfy", String.format(RELATION, "nothing"))));
            criteria.put("namesake", List.of(call("Satisfy", String.format(RELATION, World.plant(Stereotype.class, "Satisfy", pkg).id))));
            criteria.put("generalization", List.of(call("Satisfy", "<expression xsi:type=\"relationExpressionSpecification\" metaclass=\"Generalization\" direction=\"DIRECT\"/>")));
            criteria.put("two", List.of(direct().replace("</callExpressionSpecification>", String.format(RELATION, World.find("Satisfy", "SysML").id) + "</callExpressionSpecification>")));
            criteria.forEach((word, all) -> {
                if (words.contains(word)) {
                    stored(matrix, "dependencyCriteria", all, List.of());
                }
            });
        }
    }
}
