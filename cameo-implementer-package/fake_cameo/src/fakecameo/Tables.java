package fakecameo;

import com.nomagic.magicdraw.properties.Property;
import com.nomagic.magicdraw.properties.StringProperty;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ElementTaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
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

/** Generic tables: diagrams whose set-up lies in the tags of the stereotype DiagramTable (P-TAB-001, P-TAB-002). */
public final class Tables {
    static final String TYPE = "Generic Table";
    private static final List<String> AT_FIRST = List.of("_NUMBER_", "QPROP:Element:name");
    private static final List<Object> CALLS = new ArrayList<>();
    private static final java.util.Set<FakeElement> TOUCHED = new java.util.LinkedHashSet<>();
    private static String fail;

    private Tables() {
    }

    /** What lies in Cameo's own profiles. The tags are those of P-TAB-002 that matter for the contract. */
    static void plantStereotypes(FakeElement magic, FakeElement customization) {
        FakeElement expression = World.attach(Class.class, "StructuredExpression", customization);       // where it is, was not looked at
        FakeElement table = World.attach(Stereotype.class, "DiagramTable", magic);
        for (String name : new String[] {"additionalElements", "rowElementType", "scope"}) {
            several(World.attach(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property.class, name, table)).link("type", World.metaclass("Element"));
        }
        for (String name : new String[] {"columnIds", "customColumns", "hideColumns", "rowElements", "rowFilters"}) {
            several(World.attach(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property.class, name, table)).link("type", World.primitive("String"));
        }
        World.attach(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property.class, "query", table).link("type", expression);
        World.attach(Stereotype.class, "RelationMap", magic);
        World.attach(Stereotype.class, "SmartPackage", magic);
        World.attach(Stereotype.class, "derivedPropertySpecification", customization);
    }

    static FakeElement several(FakeElement tag) {
        Relations.part(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralUnlimitedNatural.class, "", tag, "upperValue").values.put("value", -1);
        tag.children.forEach(c -> c.attached = true);
        return tag;
    }

    private static FakeElement kind() {
        return World.find("DiagramTable", "MagicDraw Profile");
    }

    private static boolean isTable(FakeElement e) {
        return e.stereotypes.stream().anyMatch(s -> Tags.line(s).contains(kind()));
    }

    private static FakeElement tag(String name) {
        return kind().children.stream().filter(c -> c.name.equals(name)).findFirst().orElseThrow();
    }

    private static List<Object> plain(FakeElement table, String tag) {
        List<Object> found = new ArrayList<>();
        held(table, tag).forEach(v -> found.addAll((List<?>) v.values.getOrDefault("value", List.of())));
        return found;
    }

    private static List<FakeElement> elements(FakeElement table, String tag) {
        return held(table, tag).stream().flatMap(v -> v.linked("value").stream()).toList();
    }

    private static List<FakeElement> held(FakeElement table, String tag) {
        return table.children.stream().filter(c -> c.linked("tag").contains(tag(tag))).toList();
    }

    static List<Object> calls() {
        return List.copyOf(CALLS);
    }

    /** The next call that sets "types", "scope" or "columns" loses its last item (P-TAB-001 saw a wrong column accepted). */
    static void failNext(String what) {
        fail = what;
    }

    private static <T> List<T> kept(String what, Collection<? extends T> given) {
        List<T> all = new ArrayList<>(given);
        if (what.equals(fail)) {
            fail = null;
            all.remove(all.size() - 1);
        }
        return all;
    }

    private static FakeElement changing(String call, Diagram table) {
        World.beforeEdit(call);
        CALLS.add(call);
        FakeElement e = FakeElement.of(table);
        if (e == null || !World.inModel(e) || !isTable(e)) {
            throw World.notModeled(call + " of something that is no table");
        }
        World.mustBeOurs(e, call);
        TOUCHED.add(e);
        return e;
    }

    public static Diagram create(String name) {
        World.beforeEdit("createGenericTable");
        synchronized (World.LOCK) {
            CALLS.add("createGenericTable");
            return (Diagram) World.newTable(name).self;
        }
    }

    public static void setTypes(Diagram table, List<Object> types) {
        synchronized (World.LOCK) {
            FakeElement e = changing("setTableElementTypes", table);
            write(e, "rowElementType", kept("types", types.stream().map(Element.class::cast).toList()));
        }
    }

    public static void setScope(Diagram table, Collection<? extends Element> scope) {
        synchronized (World.LOCK) {
            FakeElement e = changing("setScope", table);
            write(e, "scope", kept("scope", scope));
        }
    }

    private static void write(FakeElement table, String tag, List<Element> elements) {
        if (elements.contains(null)) {
            throw World.notModeled("a null among what is set of a table");
        }
        Tags.write(table, tag(tag), ElementTaggedValue.class, List.of(), elements.stream().map(FakeElement::of).toList());
    }

    /** P-TAB-007: when a session closes, Cameo lists every column that fits the types after those shown, and names them as hidden. */
    static void atClose() {
        for (FakeElement e : TOUCHED) {
            if (!World.inModel(e)) {
                continue;
            }
            List<Object> all = new ArrayList<>(columns(e));
            List<Object> hidden = new ArrayList<>();
            for (FakeElement type : elements(e, "rowElementType")) {
                for (String one : type.name.equals("Block") ? List.of("owner", "isEncapsulated", "documentation") : List.of("Id", "Text", "owner", "RefinedBy", "documentation")) {
                    String id = "QPROP:Element:" + one;
                    if (!all.contains(id)) {
                        all.add(id);
                        hidden.add(id);
                    }
                }
            }
            Tags.write(e, tag("columnIds"), StringTaggedValue.class, all, List.of());
            Tags.write(e, tag("hideColumns"), StringTaggedValue.class, hidden, List.of());
        }
        TOUCHED.clear();
    }

    /** P-TAB-001, P-TAB-007: a new table holds no column IDs and shows the first two. The first ones added take the place of its name, but not of its number. */
    public static void addColumns(Diagram table, List<String> columnIds) {
        synchronized (World.LOCK) {
            FakeElement e = changing("addColumnsById", table);
            List<Object> all = new ArrayList<>(plain(e, "columnIds").isEmpty() ? AT_FIRST.subList(0, 1) : columns(e));
            kept("columns", columnIds).stream().filter(id -> !all.contains(id)).forEach(all::add);
            Tags.write(e, tag("columnIds"), StringTaggedValue.class, all, List.of());
        }
    }

    private static List<String> columns(FakeElement table) {
        List<Object> stored = plain(table, "columnIds");
        List<Object> hidden = plain(table, "hideColumns");
        return stored.isEmpty() ? AT_FIRST : stored.stream().filter(id -> !hidden.contains(id)).map(String.class::cast).toList();
    }

    public static Property oneCell() {
        CALLS.add("getCellValue");
        throw World.notModeled("getCellValue, which builds the whole table for one cell (P-TAB-003)");
    }

    public static Map<Element, Map<String, Property>> cells(Diagram table) {
        synchronized (World.LOCK) {
            CALLS.add("getCellValues");
            FakeElement e = FakeElement.of(table);
            if (!SwingUtilities.isEventDispatchThread() || World.isSessionCreated(World.project())) {
                throw World.notModeled("getCellValues on another thread than the EDT, or with a session open (not probed)");
            }
            if (!isTable(e) || elements(e, "scope").isEmpty()) {
                throw World.notModeled("the cells of something that is no table, or has no scope");
            }
            List<FakeElement> types = elements(e, "rowElementType");
            Map<Element, Map<String, Property>> rows = new LinkedHashMap<>();
            for (FakeElement scope : elements(e, "scope")) {
                if (fits(scope, types)) {
                    throw World.notModeled("a scope that would itself be a row (not probed)");
                }
                walk(scope, types, columns(e), rows);
            }
            return rows;
        }
    }

    private static boolean fits(FakeElement e, List<FakeElement> types) {
        return types.stream().anyMatch(type -> e.stereotypes.contains(type) || type.kind.equals("Class") && type.name.equals(e.kind));
    }

    private static void walk(FakeElement under, List<FakeElement> types, List<String> columns, Map<Element, Map<String, Property>> rows) {
        for (FakeElement e : under.children) {
            if (fits(e, types) && !rows.containsKey(e.self)) {
                Map<String, Property> row = new LinkedHashMap<>();
                rows.put(e.self, row);
                for (String column : columns) {
                    row.put(column, cell(e, column, rows.size()));
                }
            }
            walk(e, types, columns, rows);
        }
    }

    /** Which class Cameo uses for an owner, and what an empty cell is, was not looked at: both kinds of nothing occur here. */
    private static Property cell(FakeElement e, String column, int number) {
        String name = column.substring(column.lastIndexOf(':') + 1);
        return switch (column) {
            case "_NUMBER_" -> new StringProperty(column, "#", String.valueOf(number));
            case "QPROP:Element:name" -> new StringProperty(column, "Name", e.name);
            case "QPROP:Element:owner" -> new Property(column, "Owner", e.owner.self);
            case "QPROP:Element:Id", "QPROP:Element:Text" -> text(e, column, name);
            case "QPROP:Element:SatisfiedBy" -> new Property(column, name, new Element[] {e.self, e.owner.self});
            case "made:none" -> new Property(column, name, new Element[0]);
            case "made:number" -> new Property(column, name, 3);
            case "made:part" -> new Property(column, name, 2.5);
            case "made:yes" -> new Property(column, name, true);
            case "made:texts" -> new Property(column, name, new String[] {"a", "b"});
            case "made:list" -> new Property(column, name, List.of(e.self));
            case "made:mixed" -> new Property(column, name, Arrays.asList(e.self, "b"));
            case "made:font" -> new Property(column, name, new java.awt.Font("Arial", 0, 12));
            default -> null;
        };
    }

    private static Property text(FakeElement e, String column, String name) {
        FakeElement requirement = World.find("Requirement", "SysML");
        if (requirement == null || !e.stereotypes.contains(requirement)) {
            return null;
        }
        List<Object> value = Tags.tagValue(e.self, (Stereotype) requirement.self, name);
        return new StringProperty(column, name, value.isEmpty() ? "" : value.get(0));
    }

    /**
     * A package "Tabled" with a requirement "One" and a table "By hand" as a person may have set it up, for whatever is among the words:
     * query, filter, custom, script (a column of a derived property in the model), library-script (in a used library), unused-script, smart
     * (the scope is a smart package), smart-inside (one lies under it), smart-own (a stereotype of the user's that specializes SmartPackage), whole (no scope), rows (so many rows chosen by hand), kinds (every kind of cell), hidden (its last column is there and not shown), own (a stereotype of the user's that
     * specializes DiagramTable).
     */
    static void plant(List<String> words) {
        synchronized (World.LOCK) {
            FakeElement root = World.rootElement();
            FakeElement pkg = World.plant(Package.class, "Tabled", root);
            FakeElement one = World.plant(Class.class, "One", pkg);
            one.stereotypes.add(World.find("Requirement", "SysML"));
            FakeElement table = World.plantTable("By hand", pkg);
            List<Object> columns = new ArrayList<>(AT_FIRST);
            columns.add("QPROP:Element:SatisfiedBy");
            stored(table, "rowElementType", List.of(), List.of(World.find("Requirement", "SysML")));
            if (!words.contains("whole")) {
                stored(table, "scope", List.of(), List.of(pkg));
            }
            if (words.contains("query")) {
                stored(table, "query", List.of(), List.of(one));
            }
            if (words.contains("filter")) {
                stored(table, "rowFilters", List.of("name=x"), List.of());
            }
            if (words.contains("custom")) {
                stored(table, "customColumns", List.of("<xml/>"), List.of());
            }
            if (words.contains("rows")) {
                List<Object> many = new ArrayList<>();
                for (int i = 0; i < 2001; i++) {
                    many.add("row" + i);
                }
                stored(table, "rowElements", many, List.of());
            }
            if (words.contains("smart")) {
                pkg.stereotypes.add(World.find("SmartPackage", "MagicDraw Profile"));
            }
            if (words.contains("smart-inside")) {
                World.plant(Package.class, "Inside", World.plant(Package.class, "Between", pkg)).stereotypes.add(World.find("SmartPackage", "MagicDraw Profile"));
            }
            if (words.contains("smart-own")) {
                FakeElement own = World.plant(Stereotype.class, "houseChoice", World.plant(Profile.class, "House choices", root));
                Relations.generalize(own, World.find("SmartPackage", "MagicDraw Profile"));
                pkg.stereotypes.add(own);
            }
            for (String word : List.of("script", "library-script", "unused-script")) {
                if (words.contains(word)) {
                    FakeElement profile = World.plant(Profile.class, "Counting " + word, root);
                    profile.attached = word.startsWith("library");
                    FakeElement property = World.plant(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property.class, "count " + word, World.plant(Stereotype.class, "counted", profile));
                    property.stereotypes.add(World.find("derivedPropertySpecification", "MagicDraw Profile"));
                    property.attached = property.owner.attached = profile.attached;
                    if (!word.startsWith("unused")) {
                        columns.add("QPROP:Element:count " + word);
                    }
                }
            }
            if (words.contains("kinds")) {
                for (String made : new String[] {"none", "number", "part", "yes", "texts", "list", "mixed", "font", "unknown"}) {
                    columns.add("made:" + made);
                }
            }
            if (words.contains("own")) {
                FakeElement own = World.plant(Stereotype.class, "houseTable", World.plant(Profile.class, "House tables", root));
                Relations.generalize(own, kind());
                table.stereotypes.clear();
                table.stereotypes.add(own);
            }
            stored(table, "columnIds", columns, List.of());
            if (words.contains("hidden")) {
                stored(table, "hideColumns", columns.subList(columns.size() - 1, columns.size()), List.of());
            }
        }
    }

    private static void stored(FakeElement table, String tag, List<Object> plain, List<FakeElement> elements) {
        FakeElement made = World.plant(elements.isEmpty() ? StringTaggedValue.class : ElementTaggedValue.class, "", table);
        made.link("tag", tag(tag));
        if (!plain.isEmpty()) {
            made.values.put("value", new ArrayList<>(plain));
        }
        if (!elements.isEmpty()) {
            made.links.put("value", new ArrayList<>(elements));
        }
    }
}
