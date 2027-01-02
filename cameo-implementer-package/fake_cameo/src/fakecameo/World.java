package fakecameo;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.core.project.ProjectDescriptor;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.uml.BaseElement;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdmodels.Model;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.OpaqueExpression;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PrimitiveType;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKind;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ExtensionEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import java.awt.Point;
import java.awt.Rectangle;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import javax.swing.SwingUtilities;

/**
 * All state of the fake Cameo: the project, its model, the session, the undo history, and the switches that tests use.
 * Each behaviour names the probe or contract clause it comes from; anything else throws NotModeled.
 */
public final class World {
    static final Object LOCK = new Object();
    private static final long HOLD_LIMIT_S = 120;

    private static Project project;
    private static Project otherProject;
    private static FakeElement root;
    static final String[] DIRECTED = {"Generalization", "Abstraction", "Dependency", "PackageImport", "ProfileApplication", "Include", "Extend", "InformationFlow"};
    static final String[] EDGES = {"ControlFlow", "ObjectFlow", "Transition"};
    private static final List<String> PACKAGES = List.of("Package", "Profile", "Model");
    private static final Map<String, FakeElement> BY_ID = new LinkedHashMap<>();
    private static final Map<String, Boolean> PARENT_RULES = loadRules();
    private static int nextId = 1;

    private static Session session;
    private static final List<Session> SESSIONS = new ArrayList<>();
    private static final Deque<List<Runnable>> HISTORY = new ArrayDeque<>();
    private static final List<String> NOT_MODELED = new ArrayList<>();

    private static final Map<FakeElement, View> DRAWINGS = new LinkedHashMap<>();
    private static View active;                  // the diagram in front
    private static boolean cancelling;
    private static int requirements;             // the counter behind their Ids
    private static boolean unsaved;
    private static boolean remote;
    private static String failSave;              // the next save: "false" or "throws"
    private static final List<Object> SAVES = new ArrayList<>();
    private static String failDraw;              // the next shape or path: "null" or "vanishes"

    private static int failAt;                   // the n-th edit from now throws; 0 is off
    private static String failClose;
    private static int failCloseAt;
    private static boolean holdNextEdit;
    private static String held;                  // "edt" or "edit" while something is held, else null
    private static CountDownLatch release = new CountDownLatch(0);

    private World() {
    }

    /** One session, as the tests see it afterwards. */
    private static final class Session {
        final String name;
        final boolean openedOnEdt = SwingUtilities.isEventDispatchThread();
        final List<Runnable> undo = new ArrayList<>();
        final Set<FakeElement> removed = new HashSet<>();
        final Set<View> vanishing = new HashSet<>();
        final Set<View> drawn = new HashSet<>();
        final Map<View, Point> placed = new LinkedHashMap<>();
        final Map<FakeElement, FakeElement> newRequirements = new LinkedHashMap<>();
        int edits;
        int editsOffEdt;
        String outcome = "open";
        boolean endedOnEdt;

        Session(String name) {
            this.name = name;
        }
    }

    // ------------------------------------------------------------------------------------------------ the project

    static void openProject(boolean sysml, String fileName) {
        synchronized (LOCK) {
            root = new FakeElement(Model.class, "eee_1045467100313_135436_1");                    // G-003
            root.name = "Model";
            BY_ID.put(root.id, root);
            FakeElement standard = attach(Package.class, "UML Standard Profile", root);           // P-ENV-002
            FakeElement validation = attach(Profile.class, "Validation Profile", standard);        // P-VAL-003
            for (String name : new String[] {"validationSuite", "activeValidationSuite", "systemValidationSuite", "validationRule",
                                             "ValidationBasedMetricDefinition"}) {
                attach(Stereotype.class, name, validation);
            }
            Validation.plantOwn(validation);
            FakeElement magic = attach(Profile.class, "MagicDraw Profile", standard);              // P-VAL-005
            FakeElement customization = attach(Package.class, "DSL Customization", magic);
            FakeElement rule = attach(Stereotype.class, "rule", magic);
            for (String name : new String[] {"searchRule", "adornmentRule"}) {
                Relations.generalize(attach(Stereotype.class, name, magic), rule);
            }
            FakeElement metamodel = attach(Package.class, "UML2 Metamodel", standard);             // P-STR-004
            FakeElement primitives = attach(Package.class, "PrimitiveTypes", metamodel);
            for (String name : new String[] {"Boolean", "Integer", "Real", "String"}) {
                attach(PrimitiveType.class, name, primitives);
            }
            Set<String> metaclasses = new TreeSet<>(List.of("Element", "InformationFlow", "InstanceSpecification", "NamedElement"));
            PARENT_RULES.keySet().forEach(pair -> metaclasses.addAll(List.of(pair.split(" "))));
            for (String name : metaclasses) {                                                     // P-STR-002
                attach(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, name, metamodel);
            }
            Tables.plantStereotypes(magic, customization);
            Matrices.plantStereotypes(standard, customization);
            if (sysml) {                                                                          // P-ELM-004
                for (String name : new String[] {"Requirements", "SysML", "ViewsViewpoints"}) {
                    attach(Package.class, "MD Customization for " + name, root);                  // P-ENV-002
                }
                // P-REL-005 saw the stereotype; where it is, was not looked at.
                attach(Stereotype.class, "PartProperty", childOf(root, "MD Customization for SysML"));
                FakeElement profile = attach(Profile.class, "SysML", root);
                String[][] owned = {{"Blocks", "Block", "ValueType"}, {"ConstraintBlocks", "ConstraintBlock"},
                                    {"Ports&Flows", "InterfaceBlock", "FlowProperty", "ItemFlow"}, {"Requirements", "Requirement", "AbstractRequirement", "Satisfy", "Verify", "DeriveReqt", "Refine", "Trace"},
                                    {"Allocations", "Allocate"}};         // P-REL-009
                for (String[] names : owned) {
                    FakeElement pkg = attach(Package.class, names[0], profile);
                    for (int i = 1; i < names.length; i++) {
                        attach(Stereotype.class, names[i], pkg);
                    }
                }
            }
            if (sysml) {
                plantTags();
            }
            project = new Project(sysml ? "sysml-project" : "uml-project", fileName);
        }
    }

    /** The tags of SysML's stereotypes, and what each stereotype extends and specializes (P-STR-001, P-STR-004). */
    private static void plantTags() {
        FakeElement direction = plant(Enumeration.class, "FlowDirectionKind", find("FlowProperty", "SysML").owner);
        for (String literal : new String[] {"in", "inout", "out"}) {
            plant(EnumerationLiteral.class, literal, direction);
        }
        String[][] bases = {{"Block", "Class"}, {"FlowProperty", "Property"}, {"AbstractRequirement", "NamedElement"}, {"Requirement", "Class"},
                            {"ValueType", "DataType"}};
        for (String[] base : bases) {
            FakeElement s = find(base[0], "SysML");
            FakeElement extension = plant(Extension.class, "", s.owner);
            Tags.extend(s, metaclass(base[1]), plant(Property.class, "", s), extension, plant(ExtensionEnd.class, "", extension));
        }
        tag("Block", "isEncapsulated", primitive("Boolean"));
        tag("FlowProperty", "direction", direction);
        tag("AbstractRequirement", "Id", primitive("String"));
        tag("AbstractRequirement", "Text", primitive("String"));
        for (String computed : new String[] {"Derived", "DerivedFrom", "Master", "RefinedBy", "SatisfiedBy", "TracedTo", "VerifiedBy"}) {
            FakeElement tag = tag("AbstractRequirement", computed, metaclass("NamedElement"));
            tag.values.put("derived", true);
            tag.stereotypes.add(find("derivedPropertySpecification", "MagicDraw Profile"));       // 47 of them in Cameo's own profiles
        }
        tag("ValueType", "quantityKind", metaclass("InstanceSpecification"));
        tag("ValueType", "unit", metaclass("InstanceSpecification"));
        Relations.generalize(find("ConstraintBlock", "SysML"), find("Block", "SysML"));
        Relations.generalize(find("InterfaceBlock", "SysML"), find("Block", "SysML"));
        Relations.generalize(find("Requirement", "SysML"), find("AbstractRequirement", "SysML"));
        attachAll(childOf(root, "SysML"));
    }

    private static void attachAll(FakeElement e) {
        e.attached = true;
        e.children.forEach(World::attachAll);
    }

    private static FakeElement tag(String stereotype, String name, FakeElement type) {
        FakeElement tag = plant(Property.class, name, find(stereotype, "SysML"));
        tag.link("type", type);
        return tag;
    }

    private static FakeElement metamodel() {
        return childOf(childOf(root, "UML Standard Profile"), "UML2 Metamodel");
    }

    static FakeElement primitive(String name) {
        return childOf(childOf(metamodel(), "PrimitiveTypes"), name);
    }

    /** The metaclass of this name, or null. */
    static FakeElement metaclass(String name) {
        return metamodel().children.stream().filter(c -> c.kind.equals("Class") && c.name.equals(name)).findFirst().orElse(null);
    }

    /** Every element in the model. */
    static List<FakeElement> everything() {
        return BY_ID.values().stream().filter(World::inModel).toList();
    }

    /**
     * What a user does who opens another project, or goes back to the first one: getProject() gives another object.
     * Both have the same elements with the same IDs, as a project and a copy of its file would have.
     */
    static void switchProject() {
        synchronized (LOCK) {
            Project next = otherProject != null ? otherProject : new Project(project.getName() + " copy", project.getFileName());
            otherProject = project;
            project = next;
        }
    }

    /** What a user does who renames an element. It is in no session here, and in no undo step. */
    static void rename(String id, String name) {
        synchronized (LOCK) {
            BY_ID.get(id).name = name;
        }
    }

    /** What a user does who drags an element to another owner. It is in no session here, and in no undo step. */
    static void move(String id, String ownerId) {
        synchronized (LOCK) {
            FakeElement e = BY_ID.get(id);
            e.owner.children.remove(e);
            e.owner = BY_ID.get(ownerId);
            e.owner.children.add(e);
        }
    }

    /** What Cameo does in a shared project: this element belongs to the user's own model, and yet cannot be edited. */
    static void lock(String id) {
        synchronized (LOCK) {
            BY_ID.get(id).locked = true;
        }
    }

    static FakeElement attach(Class<? extends Element> type, String name, FakeElement owner) {
        FakeElement e = plant(type, name, owner);
        e.attached = true;
        return e;
    }

    static FakeElement plant(Class<? extends Element> type, String name, FakeElement owner) {
        FakeElement e = newElement(type);
        e.name = name;
        e.owner = owner;
        owner.children.add(e);
        return e;
    }

    /** A validation suite as somebody could make it by hand in Cameo (G-019). Returns its ID. */
    static String plantSuite() {
        synchronized (LOCK) {
            FakeElement suite = plant(Package.class, "House rules", root);
            suite.stereotypes.add(find("validationSuite", "Validation Profile"));
            FakeElement rule = plant(Constraint.class, "Has an owner", suite);
            rule.stereotypes.add(find("validationRule", "Validation Profile"));
            return suite.id;
        }
    }

    /** One of every relationship a Phase 1 plugin can meet, as somebody could have drawn them in Cameo. */
    static void plantRelations() {
        synchronized (LOCK) {
            Relations.plant(plant(Package.class, "Wired", root));
        }
    }

    /** A used library: classes that can be related to, but not changed. */
    static void plantLibrary() {
        synchronized (LOCK) {
            FakeElement library = attach(Package.class, "Library", root);
            attach(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, "Library base", library);
            attach(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, "Library part", library);
            FakeElement diagram = attach(Diagram.class, "Library diagram", library);
            DRAWINGS.put(diagram, View.diagram(newId(), diagram, BDD));
        }
    }

    /** Associations as somebody could have drawn them, two texts under one name, and more, in a package "Drawn by hand". See the README. */
    static void plantLanguages() {
        synchronized (LOCK) {
            Relations.plantLanguages(plant(Package.class, "Translated", root));
        }
    }

    static void plantUses() {
        synchronized (LOCK) {
            Relations.plantUses(plant(Package.class, "Drawn by hand", root));
        }
    }

    /** So many Classes, ten to a package, in a package "Vast". */
    static void plantMany(int count) {
        synchronized (LOCK) {
            FakeElement vast = plant(Package.class, "Vast", root);
            FakeElement home = vast;
            for (int i = 0; i < count; i++) {
                home = i % 10 == 0 ? plant(Package.class, "Box " + i / 10, vast) : home;
                plant(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, "Thing " + i, home);
            }
        }
    }

    /** A state machine as somebody could have made it by hand, in a package "Handmade". See the README. */
    static void plantMachine() {
        synchronized (LOCK) {
            Relations.plantMachine(plant(Package.class, "Handmade", root));
        }
    }

    /** A profile "Labels" of the user's own, whose stereotypes have a tag of every kind. See the README. */
    static void plantLabels() {
        synchronized (LOCK) {
            Relations.plantLabels(plant(Package.class, "Labelled", root));
        }
    }

    private static FakeElement childOf(FakeElement in, String childName) {
        return in.children.stream().filter(c -> c.name.equals(childName)).findFirst().orElseThrow();
    }

    /** A Constraint with a stereotype of the user's own that specializes validationRule through another one (G-019). */
    static void plantOwnRule() {
        synchronized (LOCK) {
            FakeElement profile = plant(Profile.class, "House profile", root);
            FakeElement middle = plant(Stereotype.class, "houseBase", profile);
            FakeElement own = plant(Stereotype.class, "houseRule", profile);
            Relations.generalize(middle, find("validationRule", "Validation Profile"));
            Relations.generalize(own, middle);
            plant(Constraint.class, "Own rule", root).stereotypes.add(own);
        }
    }

    static void plantOwnRequirement() {
        synchronized (LOCK) {
            FakeElement own = plant(Stereotype.class, "houseRequirement", plant(Profile.class, "House requirements", root));
            Relations.generalize(own, find("Requirement", "SysML"));
        }
    }

    /** A stereotype of the user's own, in a profile of their own inside the model. */
    static void plantStereotype(String name) {
        synchronized (LOCK) {
            plant(Stereotype.class, name, plant(Profile.class, "House profile", root));
        }
    }

    static String anAttachedElement() {
        synchronized (LOCK) {
            return find("validationRule", "Validation Profile").id;
        }
    }

    public static Project project() {
        synchronized (LOCK) {
            return project;
        }
    }

    private record Descriptor(Project of) implements ProjectDescriptor {
    }

    public static ProjectDescriptor descriptor(Project of) {
        return new Descriptor(of);
    }

    public static boolean isDirty(Project of) {
        synchronized (LOCK) {
            mustBeOpen(of);
            return unsaved;
        }
    }

    public static boolean isRemote(Project of) {
        synchronized (LOCK) {
            mustBeOpen(of);
            return remote;
        }
    }

    /** Assumed from the vendor's Javadoc; P-PRJ-002 is to show it. It writes no file. */
    public static boolean save(ProjectDescriptor descriptor, boolean silent) {
        synchronized (LOCK) {
            if (!(descriptor instanceof Descriptor) || ((Descriptor) descriptor).of() != project) {
                throw notModeled("saving anything but the open project");
            }
            if (!silent || remote || project.getFileName() == null || project.getFileName().equals(project.getName())) {
                throw notModeled("a save that could show a dialog, or of a project without a file of its own");
            }
            if (session != null || !SwingUtilities.isEventDispatchThread()) {
                throw notModeled("a save while a session is open, or on another thread than the user interface's");
            }
            String how = failSave;
            failSave = null;
            SAVES.add(how == null ? "saved" : how);
            if ("throws".equals(how)) {
                throw new IllegalStateException("fake Cameo: this save was told to fail");
            }
            unsaved = unsaved && how != null;
            return how == null;
        }
    }

    static void failSave(String how) {
        synchronized (LOCK) {
            failSave = how;
        }
    }

    /** As the vendor documents it: without a file, getFileName() gives the project's name. */
    static void loseFile() {
        synchronized (LOCK) {
            project = new Project(project.getName(), project.getName());
        }
    }

    static void makeRemote() {
        synchronized (LOCK) {
            remote = true;
        }
    }

    public static Package root() {
        return (Package) root.self;
    }

    public static BaseElement byId(String id) {
        synchronized (LOCK) {
            FakeElement e = BY_ID.get(id);
            if (e != null && inModel(e)) {
                return e.self;
            }
            for (View drawing : drawings()) {
                for (View shown : drawing.children) {
                    if (shown.id.equals(id)) {
                        return shown.self;
                    }
                }
            }
            return null;
        }
    }

    public static boolean isAttached(Element element) {
        return FakeElement.of(element).attached;
    }

    static boolean inModel(FakeElement e) {
        while (e.owner != null) {
            e = e.owner;
        }
        return e == root;
    }

    // ------------------------------------------------------------------------------------------------ sessions

    /** P-SES-003: a second session throws. */
    public static void createSession(Project of, String name) {
        synchronized (LOCK) {
            mustBeOpen(of);
            if (session != null) {
                throw new IllegalStateException("Session is already created. Close it in order to create another one!");
            }
            session = new Session(name);
            SESSIONS.add(session);
        }
    }

    /** P-SES-002, P-ELM-019: every closed session is one undo step, also one that changed nothing. */
    public static void closeSession(Project of) {
        synchronized (LOCK) {
            mustBeOpen(of);
            String failure = failClose != null && --failCloseAt == 0 ? failClose : null;
            failClose = failure == null ? failClose : null;
            if ("open".equals(failure)) {
                throw new IllegalStateException("fake Cameo: this close was told to fail");
            }
            if (session != null) {
                atClose();
            }
            if ("rolled-back".equals(failure)) {
                revert(end(of, "cancelled").undo);
            } else {
                HISTORY.push(end(of, "closed").undo);
                unsaved = true;
            }
            if (failure != null) {
                throw new IllegalStateException("fake Cameo: this close was told to fail");
            }
        }
    }

    /** P-SES-001: takes back what the session did and adds no undo step. */
    public static void cancelSession(Project of) {
        synchronized (LOCK) {
            Session ended = end(of, "cancelled");
            cancelling = true;
            try {
                revert(ended.undo);
            } finally {
                cancelling = false;
            }
            for (View drawing : drawings()) {                             // P-ELM-018: the elements are back, their shapes are not
                orphans(drawing, ended.removed).forEach(lost -> lost.parent.children.remove(lost));
            }
        }
    }

    /** What Cameo does itself when a session closes. */
    private static void atClose() {
        Tables.atClose();
        for (FakeElement e : List.copyOf(BY_ID.values())) {
            if (!inModel(e) || e.byHand) {
                continue;
            }
            List<FakeElement> ends = e.linked("memberEnd");
            if (e.kind.equals("Generalization") && (e.linked("source").isEmpty() || e.linked("target").isEmpty())
                    || List.of("Transition", "ProfileApplication", "Abstraction", "Dependency", "Include", "Extend", "InformationFlow",
                            "ControlFlow", "ObjectFlow").contains(e.kind) && (e.linked("source").isEmpty() || e.linked("target").isEmpty())
                    || e.kind.equals("Connector") && e.children.stream().anyMatch(end -> end.linked("role").isEmpty())
                    || e.kind.equals("Association") && (ends.size() != 2 || ends.stream().anyMatch(end -> end.linked("type").isEmpty()))) {
                throw notModeled("closing a session that leaves a " + e.kind + " with an open end");
            }
            FakeElement part = anywhere("PartProperty");
            if (e.kind.equals("Property") && e.aggregation == AggregationKindEnum.COMPOSITE && part != null && !e.stereotypes.contains(part)
                    && isBlock(e.owner) && e.linked("type").stream().anyMatch(World::isBlock)) {     // P-REL-005
                e.stereotypes.add(part);
                did(() -> e.stereotypes.remove(part));
            }
        }
        session.newRequirements.forEach((e, requirement) -> {
            if (inModel(e)) {
                Tags.number(e, requirement, ++requirements);              // P-STR-003
            }
        });
        session.placed.forEach((shape, place) -> {                        // once more, whatever moved it since
            shape.moveTo(place);
            shape.settle();
        });
        for (View drawing : drawings()) {
            for (View lost : orphans(drawing, session.removed)) {         // P-DGM-004, P-REL-009: not before the session closes
                eraseNow(lost);
            }
            for (View lost : drawing.all()) {
                if (session.vanishing.contains(lost)) {                   // P-DGM-022: no exception, and yet not there
                    eraseNow(lost);
                }
            }
            Lanes.tidy(drawing);
            Lanes.drawPins(drawing);
            List<View> shapes = drawing.all().stream().filter(v -> v.isShape() || v.isSwimlane() || v.lane != null).toList();
            if (!drawing.settled && !shapes.isEmpty()) {                  // P-DGM-015, P-DGM-023, P-DGM-028: the frame pushes them
                drawing.settled = true;
                shapes.forEach(s -> s.bounds.translate(5, 5));
                did(() -> {
                    drawing.settled = false;
                    shapes.forEach(s -> s.bounds.translate(-5, -5));
                });
            }
            Map<View, Rectangle> before = drawing.places();
            if (drawing.all().stream().anyMatch(View::isLifeline)) {
                drawing.all().stream().filter(View::isLifeline).forEach(Lanes::line);
                did(() -> View.putBack(before));
            }
        }
    }

    private static boolean isBlock(FakeElement e) {
        return e.stereotypes.contains(find("Block", "SysML"));
    }

    private static Session end(Project of, String outcome) {
        mustBeOpen(of);
        if (session == null) {
            throw new IllegalStateException("Session is not created!");                           // P-SES-003
        }
        Session ended = session;
        ended.outcome = outcome;
        ended.endedOnEdt = SwingUtilities.isEventDispatchThread();
        session = null;
        return ended;
    }

    public static boolean isSessionCreated(Project of) {
        synchronized (LOCK) {
            mustBeOpen(of);
            return session != null;
        }
    }

    /** P-SES-002: takes back the whole last session. */
    public static void undo() {
        synchronized (LOCK) {
            if (session != null) {
                throw notModeled("undo while a session is open");
            }
            if (HISTORY.isEmpty()) {
                throw notModeled("undo with nothing to undo");
            }
            revert(HISTORY.pop());
            unsaved = true;
        }
    }

    private static void revert(List<Runnable> undo) {
        for (int i = undo.size() - 1; i >= 0; i--) {
            undo.get(i).run();
        }
    }

    private static void mustBeOpen(Project of) {
        if (of == null || of != project) {
            throw notModeled("a session call for a project that is not the open one");
        }
    }

    // ------------------------------------------------------------------------------------------------ edits

    /** Every change of the model comes through here first: it is counted, and it is where a test can hold or break it. */
    static void beforeEdit(String what) {
        CountDownLatch wait = null;
        synchronized (LOCK) {
            if (session == null) {
                throw notModeled(what + " outside a session");
            }
            session.edits++;
            if (!SwingUtilities.isEventDispatchThread()) {
                session.editsOffEdt++;
            }
            if (failAt > 0 && --failAt == 0) {
                throw new IllegalStateException("forced failure at " + what + " (a test asked for it)");
            }
            if (holdNextEdit) {
                holdNextEdit = false;
                wait = hold("edit");
            }
        }
        if (wait != null) {
            await(wait);                          // outside the lock: reads go on (P-THR-001)
        }
    }

    /** Where a validation can be held up, with the same command as an edit. */
    static void pauseHere() {
        CountDownLatch wait = null;
        synchronized (LOCK) {
            if (holdNextEdit) {
                holdNextEdit = false;
                wait = hold("edit");
            }
        }
        if (wait != null) {
            await(wait);
        }
    }

    static void did(Runnable undo) {
        session.undo.add(undo);
    }

    @SuppressWarnings("unchecked")
    public static <T extends Element> T create(Class<T> type) {
        synchronized (LOCK) {
            FakeElement e = newElement(type);
            switch (e.kind) {                                             // P-ELM-014, P-ELM-015: what comes with it
                case "StateMachine":
                    plant(Region.class, "", e);
                    break;
                case "Profile":
                    plant(PackageImport.class, "", e);
                    break;
                case "Constraint":
                    e.link("specification", plant(OpaqueExpression.class, "", e));
                    break;
                case "Association":                                       // P-REL-001: two ends, both its own
                    e.link("memberEnd", plant(Property.class, "", e), plant(Property.class, "", e));
                    e.linked("memberEnd").forEach(end -> e.link("navigable", end));      // P-REL-012: both, while it owns them
                    break;
                case "Connector":                                         // P-REL-007, P-REL-013
                    plant(ConnectorEnd.class, "", e);
                    plant(ConnectorEnd.class, "", e);
                    break;
                default:
            }
            return (T) e.self;
        }
    }

    static String newId() {
        String id = String.format("_2024x_2_fa4e001_%d_%06d_%04d", System.currentTimeMillis(), nextId * 7 % 1000000, nextId);
        nextId++;
        return id;
    }

    static FakeElement newElement(Class<? extends Element> type) {
        String id = newId();
        FakeElement e = new FakeElement(type, id);
        BY_ID.put(id, e);
        return e;
    }

    static void setName(FakeElement e, String name) {
        beforeEdit("setName");
        synchronized (LOCK) {
            mustBeOurs(e, "setName");
            String before = e.name;
            e.name = name == null ? "" : name;                            // P-ELM-011
            did(() -> e.name = before);
        }
    }

    static void setBody(FakeElement e, String body) {
        beforeEdit("setBody");
        synchronized (LOCK) {
            mustBeOurs(e, "setBody");
            String before = e.body;
            e.body = body;
            did(() -> e.body = before);
        }
    }

    /** A reference to one other element, or to none. */
    static void setLink(FakeElement e, String role, Element to) {
        beforeEdit("a change of the " + role);
        synchronized (LOCK) {
            mustBeOurs(e, "a change of the " + role);
            List<FakeElement> before = e.links.get(role);
            e.links.put(role, new ArrayList<>(to == null ? List.of() : List.of(FakeElement.of(to))));
            did(() -> e.links.put(role, before == null ? new ArrayList<>() : before));
        }
    }

    static void setAggregation(FakeElement e, AggregationKind aggregation) {
        beforeEdit("setAggregation");
        synchronized (LOCK) {
            mustBeOurs(e, "setAggregation");
            AggregationKind before = e.aggregation;
            e.aggregation = aggregation;
            did(() -> e.aggregation = before);
        }
    }

    static void setKind(FakeElement e, PseudostateKind kind) {
        beforeEdit("setKind");
        synchronized (LOCK) {
            mustBeOurs(e, "setKind");
            PseudostateKind before = e.pseudostateKind;
            e.pseudostateKind = kind;
            did(() -> e.pseudostateKind = before);
        }
    }

    public static void addElement(Element element, Element parent) {
        beforeEdit("addElement");
        synchronized (LOCK) {
            FakeElement e = FakeElement.of(element);
            FakeElement p = FakeElement.of(parent);
            if (e == null || p == null || !inModel(p)) {
                throw notModeled("addElement with a null, or under a parent outside the model");
            }
            if (e.owner != null) {
                movePart(e, p);
                return;
            }
            mustBeOurs(p, "addElement under a parent");
            Boolean accepted = relationshipFits(e, p) ? Boolean.TRUE : PARENT_RULES.get(e.kind + " " + p.kind);
            if (accepted == null) {
                throw notModeled("a " + e.kind + " under a " + p.kind + " (this pair was not probed)");
            }
            if (!accepted) {
                throw new IllegalArgumentException();                     // CL-ELM-001 B6
            }
            e.owner = p;
            p.children.add(e);
            did(() -> {
                p.children.remove(e);
                e.owner = null;                                           // P-SES-001: no owner after a cancel
            });
        }
    }

    /** P-REL-001, P-STR-002, P-STM-001: where the probes put relationships, triggers and events. */
    private static boolean relationshipFits(FakeElement e, FakeElement p) {
        return e.kind.equals("Generalization") && e.linked("source").contains(p)
                || List.of("Association", "SignalEvent", "ChangeEvent", "TimeEvent").contains(e.kind) && PACKAGES.contains(p.kind)
                || e.kind.equals("ProfileApplication") && PACKAGES.contains(p.kind) && e.linked("source").contains(p)
                || List.of("Include", "Extend").contains(e.kind) && e.linked("source").contains(p)            // assumed; P-REL-012
                || List.of("Abstraction", "Dependency").contains(e.kind) && PACKAGES.contains(p.kind)                                  // P-REL-003
                || e.kind.equals("InformationFlow") && PACKAGES.contains(p.kind)                              // P-REL-014
                || e.kind.equals("Connector") && List.of("Class", "Component").contains(p.kind)               // P-REL-013
                || e.kind.endsWith("Flow") && p.kind.equals("Activity")                                       // P-REL-004
                || e.kind.equals("Transition") && p.kind.equals("Region") || e.kind.equals("Trigger") && p.kind.equals("Transition");
    }

    /** Puts a new element into the model without the checks of addElement: for what Cameo does itself. */
    static void attachTo(FakeElement e, FakeElement p, int index) {
        e.owner = p;
        p.children.add(index, e);
        did(() -> {
            p.children.remove(e);
            e.owner = null;
        });
    }

    /** Takes a part out of the model that something else replaces. */
    static void discard(FakeElement e) {
        session.removed.add(e);
        detach(e);
    }

    /** As documented, moveElement refuses a second child of the same type and name. For addElement nothing says so. */
    public static void moveElement(Element element, Element parent) {
        beforeEdit("moveElement");
        synchronized (LOCK) {
            FakeElement e = FakeElement.of(element);
            FakeElement p = FakeElement.of(parent);
            if (e == null || p == null || e.owner == null || !inModel(p)) {
                throw notModeled("moveElement with a null, of an element without an owner, or to a parent outside the model");
            }
            if (p.children.stream().anyMatch(c -> c.kind.equals(e.kind) && c.name.equals(e.name))) {
                throw new IllegalArgumentException();
            }
            movePart(e, p);
        }
    }

    /** P-REL-001: an end of an Association moves to the element at the other side. */
    private static void movePart(FakeElement e, FakeElement p) {
        mustBeOurs(p, "moving an element to a parent");
        if (!(e.kind.equals("Diagram") && PACKAGES.contains(p.kind)) && (!e.owner.kind.equals("Association") || !e.owner.linked("memberEnd").contains(e) || !List.of("Class", "Interface", "DataType", "Signal", "Component").contains(p.kind))) {
            throw notModeled("moving anything but a diagram to a package, or an end of an Association to a classifier that can hold it");
        }
        FakeElement from = e.owner;
        int at = from.children.indexOf(e);
        from.children.remove(at);
        p.children.add(e);
        e.owner = p;
        did(() -> {
            p.children.remove(e);
            from.children.add(at, e);
            e.owner = from;
        });
    }

    private static boolean deleteMore;

    static void deleteMore() {
        synchronized (LOCK) {
            deleteMore = true;
        }
    }

    public static void removeElement(Element element) throws ReadOnlyElementException {
        beforeEdit("removeElement");
        synchronized (LOCK) {
            FakeElement e = FakeElement.of(element);
            if (e == null || e.owner == null || !inModel(e)) {
                throw notModeled("removeElement of a null, of the root, or of an element outside the model");
            }
            if (e.attached) {
                throw new ReadOnlyElementException();                     // P-ELM-021
            }
            Set<FakeElement> gone = Deletion.of(e);
            if (deleteMore) {                                             // made up: something that nobody has seen Cameo take
                deleteMore = false;
                gone.addAll(Deletion.of(e.owner.children.stream().filter(one -> one.name.equals("Bystander")).findFirst().orElseThrow()));
            }
            session.removed.addAll(gone);
            for (FakeElement other : everything()) {
                if (!gone.contains(other)) {
                    unlink(other, gone);
                }
            }
            for (FakeElement one : gone) {
                if (!gone.contains(one.owner)) {
                    detach(one);
                }
            }
        }
    }

    /** P-ELM-018: what was typed by a deleted element stays, without a type. P-STM-002: so does the event of a deleted Signal. */
    private static void unlink(FakeElement e, Set<FakeElement> gone) {
        for (String role : List.copyOf(e.links.keySet())) {
            List<FakeElement> before = e.links.get(role);
            if (before.stream().anyMatch(gone::contains)) {
                if (List.of("behavior", "represents", "subject", "value", "tag").contains(role)) {
                    throw notModeled("deleting an element that a " + e.kind + " refers to as its " + role + " (not probed)");
                }
                e.links.put(role, new ArrayList<>(before.stream().filter(to -> !gone.contains(to)).toList()));
                did(() -> e.links.put(role, before));
            }
        }
    }

    private static void detach(FakeElement e) {
        FakeElement p = e.owner;
        int at = p.children.indexOf(e);
        p.children.remove(at);
        e.owner = null;
        did(() -> {
            p.children.add(at, e);
            e.owner = p;
        });
    }

    /** The elements in the model that point at e in this role, of any of these kinds, or of every kind. */
    static List<FakeElement> pointingAt(FakeElement e, String role, String... kinds) {
        List<FakeElement> found = new ArrayList<>();
        for (FakeElement other : BY_ID.values()) {
            if (other.linked(role).contains(e) && (kinds.length == 0 || List.of(kinds).contains(other.kind)) && inModel(other)) {
                found.add(other);
            }
        }
        return found;
    }

    static void mustBeOurs(FakeElement e, String what) {
        if (e.attached || e.locked) {
            throw notModeled(what + (e.locked ? " that cannot be edited" : " of a used profile"));
        }
    }

    // ------------------------------------------------------------------------------------------------ drawings

    static final String BDD = "SysML Block Definition Diagram";
    /** Accepted by the live Cameo (P-DGM-017), but what else they create is not modeled here. */
    private static final List<String> OTHER_TYPES = List.of("Package Diagram", "Use Case Diagram", "Activity Diagram", "State Machine Diagram", "Sequence Diagram",
            "Content Diagram", "Relation Map Diagram", "Generic Table", "Requirement Table");
    private static final Set<String> SYSML_TYPES = Set.of(BDD, "SysML Internal Block Diagram", "SysML Parametric Diagram", "Requirement Diagram",
            "SysML Package Diagram", "SysML Activity Diagram", "SysML State Machine Diagram", "SysML Use Case Diagram", "SysML Sequence Diagram");
    static final Set<String> SUBJECTS = Set.of("Class", "Component");
    /** They show the inside of the element that owns them; under a package Cameo makes a Class for that (P-DGM-017). */
    private static final Set<String> INSIDES = Set.of("SysML Internal Block Diagram", "SysML Parametric Diagram", "Composite Structure Diagram");
    /**
     * What the probes tried (P-DGM-026, P-DGM-033), written by build.py from contract_constants.py: "TYPE NAME|OWNER" for a new diagram,
     * and "TYPE NAME|OUTER|ELEMENT" for a shape, where OUTER is "-" directly on the diagram.
     */
    private static final Set<String> TRIED = new HashSet<>(lines("diagram_pairs.txt"));
    private static final Set<String> DRAWN = Set.of("Activity", "Actor", "Class", "Comment", "Component", "DataType", "Enumeration", "Interface",
            "Package", "Property", "Signal", "StateMachine", "UseCase");                          // P-DGM-019
    private static final Set<String> NOT_DRAWN = Set.of("Constraint", "Operation");
    private static final Set<String> LINES = Set.of("Generalization", "Association", "Abstraction", "Connector", "InformationFlow",
            "ControlFlow", "ObjectFlow", "Transition", "Include", "Extend");                          // P-DGM-045

    /** The diagrams that are in the model. */
    private static List<View> drawings() {
        return DRAWINGS.values().stream().filter(d -> inModel(d.element)).toList();
    }

    public static Collection<DiagramPresentationElement> diagrams() {
        synchronized (LOCK) {
            return drawings().stream().map(d -> (DiagramPresentationElement) d.self).toList();
        }
    }

    public static DiagramPresentationElement diagramOf(Diagram diagram) {
        synchronized (LOCK) {
            View found = DRAWINGS.get(FakeElement.of(diagram));
            return found == null || !inModel(found.element) ? null : (DiagramPresentationElement) found.self;
        }
    }

    public static DiagramPresentationElement activeDiagram() {
        synchronized (LOCK) {
            return active == null ? null : (DiagramPresentationElement) active.self;
        }
    }

    public static Diagram createDiagram(String type, Element parent, boolean open) throws ReadOnlyElementException {
        beforeEdit("createDiagram");
        synchronized (LOCK) {
            FakeElement p = FakeElement.of(parent);
            if (p == null || !inModel(p)) {
                throw notModeled("createDiagram with a null, or under a parent outside the model");
            }
            if (OTHER_TYPES.contains(type)) {
                throw notModeled("a " + type);
            }
            boolean matrix = type.equals(Matrices.TYPE);
            if (matrix && (!PACKAGES.contains(p.kind) || find("Block", "SysML") == null)) {
                throw notModeled("a matrix anywhere but in a package, or without SysML (not probed)");
            }
            if (!matrix && !type.equals(BDD) && TRIED.stream().noneMatch(pair -> pair.startsWith(type + "|"))) {
                throw new IllegalArgumentException();                     // P-DGM-001
            }
            if (p.attached) {
                throw new ReadOnlyElementException();
            }
            if (SYSML_TYPES.contains(type) && find("Block", "SysML") == null) {
                throw notModeled("a SysML diagram in a project without SysML, which loads SysML into it for good (P-DGM-001, P-DGM-026)");
            }
            if (INSIDES.contains(type) && PACKAGES.contains(p.kind)) {
                FakeElement holder = newElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class);
                holder.name = p.name;
                attachTo(holder, p, p.children.size());
                p = holder;
            } else if (!matrix && (type.equals(BDD) ? !List.of("Model", "Package", "Class", "Interface", "Activity", "StateMachine").contains(p.kind)
                    : !TRIED.contains(type + "|" + typeOf(p)))) {
                throw notModeled("a " + type + " under a " + typeOf(p) + " (not probed)");
            }
            FakeElement home = p;
            FakeElement e = plant(Diagram.class, p.name, p);              // P-DGM-017: it takes the parent's name
            for (int i = 0; i < 4; i++) {
                plant(StringTaggedValue.class, "", e);                    // P-DGM-001
            }
            if (matrix) {
                Matrices.setUp(e);
            }
            did(() -> {
                home.children.remove(e);
                e.owner = null;
            });
            View made = View.diagram(newId(), e, type);
            DRAWINGS.put(e, made);
            if (open) {
                active = made;
            }
            Canvas.startle(made);
            return (Diagram) e.self;
        }
    }

    /** P-TAB-001: in the root model, whatever lies there already, and with the texts that every new diagram has. */
    static FakeElement newTable(String name) {
        FakeElement home = root;
        FakeElement e = plantTable(name, home);
        did(() -> {
            home.children.remove(e);
            e.owner = null;
        });
        Canvas.startle(DRAWINGS.get(e));
        return e;
    }

    /** A diagram that a person made, not on any undo step. */
    static FakeElement plantDrawing(String name, FakeElement owner, String type) {
        FakeElement e = plant(Diagram.class, name, owner);
        DRAWINGS.put(e, View.diagram(newId(), e, type));
        return e;
    }

    static FakeElement plantTable(String name, FakeElement owner) {
        FakeElement e = plant(Diagram.class, name, owner);
        for (int i = 0; i < 4; i++) {
            plant(StringTaggedValue.class, "", e);
        }
        e.stereotypes.add(find("DiagramTable", "MagicDraw Profile"));
        DRAWINGS.put(e, View.diagram(newId(), e, Tables.TYPE));
        return e;
    }

    static View viewOf(PresentationElement of) {
        for (View drawing : DRAWINGS.values()) {
            if (drawing.self == of) {
                return drawing;
            }
            for (View shown : drawing.all()) {
                if (shown.self == of) {
                    return shown;
                }
            }
        }
        throw notModeled("a presentation element that is null, or not on a diagram any more");
    }

    /** SysML's name for it, or the metaclass. */
    static String typeOf(FakeElement e) {
        for (String type : new String[] {"ConstraintBlock", "InterfaceBlock", "Requirement", "Block", "ValueType"}) {
            FakeElement stereotype = find(type, "SysML");
            if (stereotype != null && e.stereotypes.contains(stereotype)) {
                return type;
            }
        }
        return e.kind;
    }

    static View editable(PresentationElement of) throws ReadOnlyElementException {
        View view = viewOf(of);
        if (!inModel(view.root().element)) {
            throw notModeled("drawing on a diagram that is not in the model");
        }
        if (view.root().element.attached) {
            throw new ReadOnlyElementException();
        }
        if (!view.root().loaded) {
            throw notModeled("drawing on a diagram without ensureLoaded()");
        }
        return view;
    }

    public static ShapeElement createShape(Element element, PresentationElement parent, boolean lines, Point at) throws ReadOnlyElementException {
        beforeEdit("createShapeElement");
        synchronized (LOCK) {
            View outer = editable(parent);
            View drawing = outer.root();
            FakeElement e = FakeElement.of(element);
            if (outer != drawing && !outer.isShape() || e == null || !inModel(e)) {
                throw notModeled("a shape inside something that is no shape, or for an element outside the model");
            }
            String mode = failDraw;
            failDraw = null;
            if (NOT_DRAWN.contains(e.kind) || "null".equals(mode)) {
                return null;                                              // P-DGM-019
            }
            Rectangle place = new Rectangle(at == null ? new Point(0, 0) : at);
            place.setSize(smallest(e));
            if (Lanes.PINS.contains(e.kind) && outer.shapes().stream().anyMatch(v -> v.element == e)) {
                throw notModeled("a shape for a pin that is shown, which draws the whole action again (P-DGM-041)");
            }
            boolean feature = List.of("Property", "Port").contains(e.kind);
            if (outer != drawing || INSIDES.contains(drawing.type)) {
                requireTried(drawing, outer, e);
                boolean twice = outer.shapes().stream().anyMatch(v -> v.element == e);
                if (outer == drawing && twice) {
                    throw notModeled("a second shape of one part on the same diagram (only tried inside a shape)");
                }
                if (feature && twice || outer != drawing && !e.kind.equals("Port") && !outer.place().contains(place.getLocation())) {
                    return null;                                          // P-DGM-027
                }
            } else if (drawing.type.equals(BDD) ? !DRAWN.contains(e.kind) : !TRIED.contains(drawing.type + "|-|" + typeOf(e))) {
                throw notModeled("a shape for a " + typeOf(e) + " on a " + drawing.type + " (not probed)");
            }
            Map<View, Rectangle> before = drawing.places();
            View made = outer.holder(e).child(newId(), e, "shape", place);
            session.drawn.add(made);
            made.furnish();
            made.settle();
            if (made.isLifeline()) {
                Lanes.line(made);
            }
            did(() -> {
                made.parent.children.remove(made);
                View.putBack(before);
            });
            Lanes.drawnIn(made.parent, e);
            if ("vanishes".equals(mode)) {
                session.vanishing.add(made);
            }
            if (lines) {                                                  // P-DGM-013: also a second time
                for (FakeElement line : List.copyOf(BY_ID.values())) {
                    if (LINES.contains(line.kind) && inModel(line) && (endOf(line, true) == e || endOf(line, false) == e)) {
                        View client = shapeOf(drawing, endOf(line, true));
                        View supplier = shapeOf(drawing, endOf(line, false));
                        if (client != null && supplier != null) {
                            draw(drawing, line, client, supplier);
                        }
                    }
                }
            }
            Canvas.startle(made);
            return (ShapeElement) made.self;
        }
    }

    /** Cameo also draws what the model does not have there (P-DGM-027). Nobody looked closer at what comes of that. */
    private static void requireTried(View drawing, View outer, FakeElement e) {
        String where = outer == drawing ? "-" : typeOf(outer.element);
        if (!TRIED.contains(drawing.type + "|" + where + "|" + typeOf(e))) {
            throw notModeled("a shape for a " + typeOf(e) + " in " + (outer == drawing ? "" : "a " + where + " on ") + "a " + drawing.type + " (not probed)");
        }
        if (List.of("Property", "Port").contains(e.kind) && !hasFeature(outer, e)) {
            throw notModeled("a shape for a feature that the outer element does not have");
        }
    }

    /** Does the diagram's owner, the part's type or the classifier itself own the feature, or inherit it? */
    private static boolean hasFeature(View outer, FakeElement feature) {
        FakeElement start = outer.parent == null ? outer.element.owner : outer.element;
        if (outer.parent != null && List.of("Property", "Port").contains(start.kind)) {
            start = start.linked("type").isEmpty() ? null : start.linked("type").get(0);
        }
        Set<FakeElement> seen = new HashSet<>();
        Deque<FakeElement> open = new ArrayDeque<>(start == null ? List.of() : List.of(start));
        while (!open.isEmpty()) {
            FakeElement one = open.pop();
            if (feature.owner == one) {
                return true;
            }
            if (seen.add(one)) {
                pointingAt(one, "source", "Generalization").forEach(g -> open.addAll(g.linked("target")));
            }
        }
        return false;
    }

    /**
     * P-DGM-028: gives a shape another outer shape, with all that is in it. The element goes along to another owner, unless that is
     * forbidden. A cancel puts the shape back, but not what lies in it.
     */
    public static void moveShape(PresentationElement child, PresentationElement newParent, Point at, boolean ownerToo) throws ReadOnlyElementException {
        beforeEdit("movePresentationElement");
        synchronized (LOCK) {
            View shape = editable(child);
            View drawing = shape.root();
            View target = drawing.isContainer(newParent) ? drawing : editable(newParent);
            View outer = target == drawing || target.isShape() ? target : target.lane != null ? target.lane : target.outer();
            boolean through = target.lane != null || target.self.getClass().getSimpleName().equals("RegionView");
            if (!shape.isShape() || outer == null || outer.root() != drawing || target != drawing && !target.isShape() && !through || shape.cell != null) {
                throw notModeled("giving anything but a shape another outer shape, or one on another diagram");
            }
            Map<View, Rectangle> before = drawing.places();
            View from = shape.parent;
            boolean around = outer.isIn(shape);                           // into itself: Cameo says nothing, and only moves it
            // A part that the diagram's owner does not have stays where it is, and its outer shape grows around it.
            boolean stays = around || Canvas.take("stays") != null || outer == drawing && (List.of("Property", "Port").contains(shape.element.kind) && !hasFeature(drawing, shape.element)
                    || shape.outer() != null && newParent == drawing.self)   // P-DGM-034, P-DGM-040: only the container lets it out
                    || target.isShape() && (target.cell != null || target.element != null && target.element.kind.equals("State"));   // P-DGM-036, P-DGM-043: only a lane's cell and a Region let it in
            if (!stays) {
                requireTried(drawing, outer, shape.element);
                from.children.remove(shape);
                shape.parent = through ? target : outer.holder(shape.element);
                shape.parent.children.add(shape);
                Lanes.moved(shape.element, from, shape.parent);
            }
            // It is the shape with its ports that goes there, so a port on the left or upper border pushes the shape itself away.
            Rectangle whole = new Rectangle(shape.bounds);
            shape.shapes().stream().filter(View::isPort).forEach(port -> whole.add(port.bounds));
            Point place = new Point(at.x + shape.bounds.x - whole.x, at.y + shape.bounds.y - whole.y);
            if (!stays) {
                session.placed.put(shape, place);
            }
            shape.moveTo(stays ? at : place);
            shape.settle();
            Rectangle own = before.get(shape);
            did(() -> {
                if (shape.parent != from) {
                    shape.parent.children.remove(shape);
                    shape.parent = from;
                    from.children.add(shape);
                }
                if (cancelling) {
                    shape.bounds = own;
                } else {
                    View.putBack(before);
                }
            });
            if (ownerToo && !stays && PACKAGES.contains((outer == drawing ? drawing.element.owner : outer.element).kind)) {
                FakeElement e = shape.element;
                detach(e);
                attachTo(e, outer == drawing ? drawing.element.owner : outer.element, 0);
            }
            Canvas.startle(shape);
        }
    }

    /** Invented, but for a short name: 44 by 33 (P-DGM-002); a port is always 15 by 15 (P-DGM-027). */
    static java.awt.Dimension smallest(FakeElement e) {
        if (e != null && e.kind.equals("Port")) {
            return new java.awt.Dimension(15, 15);
        }
        int[] seen = e == null ? null : switch (e.kind) {                 // P-DGM-035, with short names
            case "OpaqueAction", "CallBehaviorAction", "State" -> new int[] {100, 21};
            case "InitialNode", "FlowFinalNode", "ActivityFinalNode" -> new int[] {18, 18};
            case "DecisionNode", "MergeNode" -> new int[] {24, 12};
            case "ForkNode", "JoinNode" -> new int[] {36, 6};
            case "InputPin", "OutputPin" -> new int[] {12, 12};
            case "Pseudostate" -> new int[] {13, 13};
            case "Lifeline" -> new int[] {36, 21};
            default -> null;
        };
        if (seen != null) {
            return new java.awt.Dimension(seen[0], seen[1]);
        }
        return e == null ? new java.awt.Dimension(20, 20) : new java.awt.Dimension(Math.max(44, 6 * e.name.length()), 33);
    }

    private static View shapeOf(View drawing, FakeElement e) {
        return drawing.all().stream().filter(v -> v.isShape() && v.element == e).findFirst().orElse(null);
    }

    private static View draw(View drawing, FakeElement line, View client, View supplier) {
        View holder = client.parent.lane != null || client.parent.isShape() && client.parent.cell != null ? client.outer().parent : client.parent;
        if (!session.drawn.contains(client)) {                            // P-DGM-046: drawn later than its end, it lies on the diagram
            holder = drawing;
        }
        View made = holder.child(newId(), line, "path", client.bounds.union(supplier.bounds));
        made.client = client;
        made.supplier = supplier;
        did(() -> made.parent.children.remove(made));
        return made;
    }

    public static PathElement createPath(Element relationship, PresentationElement client, PresentationElement supplier) throws ReadOnlyElementException {
        beforeEdit("createPathElement");
        synchronized (LOCK) {
            View from = editable(client);
            View to = editable(supplier);
            FakeElement e = FakeElement.of(relationship);
            if (e == null || !inModel(e) || !LINES.contains(e.kind) || !from.isShape() || !to.isShape() || from.root() != to.root()) {
                throw notModeled("a path for this element, or between these two (not probed)");
            }
            if (from.element != endOf(e, true) || to.element != endOf(e, false)) {
                throw new IllegalArgumentException();                     // P-DGM-003, P-DGM-023
            }
            String mode = failDraw;
            failDraw = null;
            if ("null".equals(mode)) {
                return null;
            }
            View made = draw(from.root(), e, from, to);
            if ("vanishes".equals(mode)) {
                session.vanishing.add(made);
            }
            Canvas.startle(made);
            return (PathElement) made.self;
        }
    }

    public static Element end(Element relationship, boolean client) {
        synchronized (LOCK) {
            FakeElement found = endOf(FakeElement.of(relationship), client);
            return found == null ? null : found.self;
        }
    }

    /** P-DGM-023: an Association starts at the type of its second end, everything else at its source; a Connector at its first end (P-REL-013). */
    private static FakeElement endOf(FakeElement line, boolean client) {
        List<FakeElement> found;
        if (line.kind.equals("Association")) {
            found = line.linked("memberEnd").get(client ? 1 : 0).linked("type");
        } else if (line.kind.equals("Connector")) {
            found = line.children.get(client ? 0 : 1).linked("role");
        } else if (LINES.contains(line.kind)) {
            found = line.linked(client ? "source" : "target");
        } else {
            throw notModeled("the client or supplier of a " + line.kind + " (not probed)");
        }
        return found.isEmpty() ? null : found.get(0);
    }

    public static void reshape(PresentationElement shape, Rectangle bounds) throws ReadOnlyElementException {
        beforeEdit("reshapeShapeElement");
        synchronized (LOCK) {
            View view = editable(shape);
            if (!view.isShape() && !view.isSwimlane() || view.cell != null) {
                throw notModeled("reshaping anything but a shape, or one lane");
            }
            Map<View, Rectangle> before = view.root().places();
            if (view.isSwimlane()) {
                view.moveTo(bounds.getLocation());
                Lanes.resize(view, bounds.getSize());
                did(() -> {
                    if (!cancelling) {
                        View.putBack(before);
                    }
                });
                Canvas.startle(view);
                return;
            }
            java.awt.Dimension least = smallest(view.element);
            view.moveTo(bounds.getLocation());                            // P-DGM-028: with all that is in it
            view.bounds.setSize(Canvas.fitsItself(view) || view.isPort() ? least                       // P-DGM-020
                    : new java.awt.Dimension(Math.max(bounds.width, least.width), Math.max(bounds.height, least.height)));
            if (view.isLifeline()) {
                view.bounds.height = least.height;
                Lanes.line(view);
            }
            view.settle();
            did(() -> {
                if (!cancelling) {                                        // P-DGM-009: a cancel does not move it back
                    View.putBack(before);
                }
            });
            Canvas.startle(view);
        }
    }

    public static void erase(PresentationElement of) throws ReadOnlyElementException {
        beforeEdit("deletePresentationElement");
        synchronized (LOCK) {
            View view = editable(of);
            if (!view.isShape() && !view.isPath() && !view.isSwimlane()) {
                throw notModeled("removing anything but a shape or a path from a diagram");
            }
            if (view.isShape() && view.element != null && Lanes.PINS.contains(view.element.kind)) {
                return;                                                   // P-DGM-041: it says nothing, and keeps the pin
            }
            for (View path : attached(view)) {
                eraseNow(path);                                           // P-DGM-007
            }
            eraseNow(view);
            Lanes.tidy(view.root());
            Canvas.startle(view);
        }
    }

    private static List<View> attached(View shape) {
        return shape.root().all().stream().filter(v -> v.isPath() && (v.client.isOn(shape) || v.supplier.isOn(shape))).toList();
    }

    static boolean cancelling() {
        return cancelling;
    }

    static FakeElement rootElement() {
        return root;
    }

    static View drawing(String diagramId) {
        return drawings().stream().filter(d -> d.element.id.equals(diagramId)).findFirst().orElseThrow();
    }

    static void toFront(View drawing) {
        active = drawing;
    }

    static View plantDiagram(String name) {
        return plantDiagram(name, root, BDD);
    }

    static View plantDiagram(String name, FakeElement owner, String type) {
        FakeElement diagram = plant(Diagram.class, name, owner);
        View made = View.diagram(newId(), diagram, type);
        made.settled = true;
        DRAWINGS.put(diagram, made);
        return made;
    }

    static void eraseNow(View view) {
        List<View> siblings = view.parent.children;
        int at = siblings.indexOf(view);
        if (at >= 0) {
            siblings.remove(at);
            did(() -> siblings.add(at, view));
        }
    }

    /** What shows one of these elements, with the paths attached to that. What lies in a lost shape goes with it. */
    private static List<View> orphans(View drawing, Set<FakeElement> gone) {
        Set<View> lost = new HashSet<>();
        drawing.all().stream().filter(v -> v.parent != drawing || v.isShape() || v.isPath()).filter(v -> gone.contains(v.element)).forEach(lost::add);
        lost.removeIf(v -> lost.stream().anyMatch(other -> other != v && v.isIn(other)));
        drawing.all().stream().filter(View::isPath).filter(v -> lost.stream().anyMatch(l -> v.client.isOn(l) || v.supplier.isOn(l))).toList()
                .forEach(lost::add);
        return drawing.all().stream().filter(lost::contains).toList();
    }

    /** How the shape that is being drawn is to fail, once. */
    static String failDraw() {
        String mode = failDraw;
        failDraw = null;
        return mode;
    }

    static void vanishes(View made) {
        session.vanishing.add(made);
    }

    static void failDraw(String how) {
        synchronized (LOCK) {
            failDraw = how;
        }
    }

    static void unload() {
        synchronized (LOCK) {
            drawings().forEach(d -> d.loaded = false);
        }
    }

    /** Diagrams as a person may have left them, not loaded yet, in a package "Drawn". See the README. */
    static void plantDrawings() {
        synchronized (LOCK) {
            FakeElement pkg = plant(Package.class, "Drawn", root);
            FakeElement block = find("Block", "SysML");
            Map<String, FakeElement> made = new HashMap<>();
            for (String name : new String[] {"Machine", "Lathe", "Motor", "Bolt"}) {
                FakeElement e = plant(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, name, pkg);
                e.stereotypes.add(block);
                made.put(name, e);
            }
            FakeElement machine = made.get("Machine");
            FakeElement lathe = made.get("Lathe");
            FakeElement motor = made.get("Motor");
            Relations.generalize(lathe, machine);
            FakeElement special = lathe.children.get(0);
            FakeElement uses = Relations.compose(machine, motor, "motor", pkg);         // its first end is the part's
            FakeElement loose = plant(com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction.class, "loose", pkg);
            loose.link("source", lathe);
            loose.link("target", motor);

            FakeElement diagram = plant(Diagram.class, "By hand", pkg);
            View drawing = View.diagram(newId(), diagram, BDD);
            DRAWINGS.put(diagram, drawing);
            drawing.settled = true;
            View first = drawing.child(newId(), machine, "shape", new Rectangle(100, 50, 120, 60));
            View second = drawing.child(newId(), machine, "shape", new Rectangle(400, 50, 120, 60));
            View below = drawing.child(newId(), lathe, "shape", new Rectangle(400, 300, 120, 60));
            View side = drawing.child(newId(), motor, "shape", new Rectangle(700, 50, 120, 60));
            View text = drawing.child(newId(), null, "shape", new Rectangle(700, 300, 90, 20));
            View nested = below.child(newId(), motor, "shape", new Rectangle(410, 310, 20, 20));
            drawing.child(newId(), null, "tree", new Rectangle(0, 0, 10, 10));
            join(drawing, special, below, second);
            join(drawing, uses, first, side);
            join(drawing, null, text, below);
            join(drawing, loose, nested, side);
            drawing.loaded = false;

            FakeElement overview = plant(Diagram.class, "Overview", pkg);
            View other = View.diagram(newId(), overview, "SysML Package Diagram");
            DRAWINGS.put(overview, other);
            other.settled = true;
            other.child(newId(), machine, "shape", new Rectangle(100, 50, 120, 60));
            other.loaded = false;
        }
    }

    static void join(View drawing, FakeElement line, View client, View supplier) {
        View made = drawing.child(newId(), line, "path", client.bounds.union(supplier.bounds));
        made.client = client;
        made.supplier = supplier;
    }

    // ------------------------------------------------------------------------------------------------ stereotypes

    public static Stereotype stereotype(Project of, String name, String profileName) {
        synchronized (LOCK) {
            mustBeOpen(of);
            FakeElement found = find(name, profileName);
            if (found == null) {                                          // P-REL-009, P-ENV-002: then anywhere
                found = find(root, name, null, true);
            }
            return found == null ? null : (Stereotype) found.self;
        }
    }

    public static Package profileOf(Stereotype stereotype) {
        synchronized (LOCK) {
            FakeElement e = FakeElement.of(stereotype);
            while (e != null && !e.kind.equals("Profile")) {
                e = e.owner;
            }
            return e == null ? null : (Package) e.self;
        }
    }

    /** The stereotype of this name in any profile or package, or null. */
    static FakeElement anywhere(String name) {
        return find(root, name, null, true);
    }

    static FakeElement find(String name, String profileName) {
        return find(root, name, profileName, false);
    }

    private static FakeElement find(FakeElement in, String name, String profileName, boolean inside) {
        for (FakeElement c : in.children) {
            if (inside && c.kind.equals("Stereotype") && c.name.equals(name)) {
                return c;
            }
            FakeElement found = find(c, name, profileName, inside || c.kind.equals("Profile") && c.name.equals(profileName));
            if (found != null) {
                return found;
            }
        }
        return null;
    }

    public static void addStereotype(Element element, Stereotype stereotype) {
        if (stereotype == null) {
            throw new IllegalArgumentException();                         // P-ELM-002
        }
        beforeEdit("addStereotype");
        synchronized (LOCK) {
            FakeElement e = FakeElement.of(element);
            FakeElement s = FakeElement.of(stereotype);
            mustBeOurs(e, "addStereotype to an element");
            if (e.stereotypes.contains(s)) {
                throw notModeled("applying a stereotype twice");
            }
            e.stereotypes.add(s);
            if (s == find("Requirement", "SysML")) {
                session.newRequirements.put(e, s);                        // P-ELM-015: it gets a tagged value, its Id
            }
            did(() -> e.stereotypes.remove(s));
        }
    }

    public static List<Stereotype> stereotypesOf(Element element) {
        synchronized (LOCK) {
            List<Stereotype> applied = new ArrayList<>();
            FakeElement.of(element).stereotypes.forEach(s -> applied.add((Stereotype) s.self));
            return applied;
        }
    }

    // ------------------------------------------------------------------------------------------------ for the tests

    static NotModeled notModeled(String what) {
        synchronized (LOCK) {
            NOT_MODELED.add(what);
        }
        return new NotModeled(what);
    }

    /** The n-th close from now throws, and leaves the session open, closed or rolled back. */
    static void failClose(String how, int n) {
        synchronized (LOCK) {
            failClose = how;
            failCloseAt = n;
        }
    }

    static void failEdit(int n) {
        synchronized (LOCK) {
            failAt = n;
        }
    }

    static void holdEdit() {
        synchronized (LOCK) {
            holdNextEdit = true;
        }
    }

    /** Keeps the user interface thread busy, as a slow dialog or refresh does, until release(). */
    static void holdEdt() {
        SwingUtilities.invokeLater(() -> {
            CountDownLatch wait;
            synchronized (LOCK) {
                wait = hold("edt");
            }
            await(wait);
        });
    }

    private static CountDownLatch hold(String what) {
        held = what;
        release = new CountDownLatch(1);
        return release;
    }

    private static void await(CountDownLatch latch) {
        try {
            latch.await(HOLD_LIMIT_S, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    static void release() {
        synchronized (LOCK) {
            holdNextEdit = false;
            held = null;
            release.countDown();
        }
    }

    static Map<String, Object> state() {
        synchronized (LOCK) {
            Map<String, Object> state = new LinkedHashMap<>();
            state.put("session_open", session != null);
            state.put("undo_steps", HISTORY.size());
            state.put("held", held);
            state.put("fail_pending", failAt > 0);
            state.put("scripts", Validation.scripts());
            state.put("table_calls", Tables.calls());
            state.put("matrix_calls", Matrices.calls());
            state.put("not_modeled", new ArrayList<>(NOT_MODELED));
            List<Object> sessions = new ArrayList<>();
            for (Session s : SESSIONS) {
                Map<String, Object> one = new LinkedHashMap<>();
                one.put("name", s.name);
                one.put("outcome", s.outcome);
                one.put("edits", s.edits);
                one.put("all_on_edt", s.openedOnEdt && s.editsOffEdt == 0 && (s.outcome.equals("open") || s.endedOnEdt));
                sessions.add(one);
            }
            state.put("sessions", sessions);
            List<Object> elements = new ArrayList<>();
            if (root != null) {
                list(root, elements);
            }
            state.put("elements", elements);
            state.put("unsaved", unsaved);
            state.put("saves", new ArrayList<>(SAVES));
            state.put("active_diagram", active == null ? null : active.element.id);
            state.put("selected", active == null ? List.of() : Canvas.selection(active));
            List<Object> diagrams = new ArrayList<>();
            for (View drawing : drawings()) {
                if (!drawing.element.attached) {
                    Map<String, Object> one = new LinkedHashMap<>();
                    one.put("id", drawing.element.id);
                    one.put("type", drawing.type);
                    one.put("shown", drawing.children.stream().flatMap(v -> v.isSwimlane() ? v.children.stream().filter(in -> in.lane == null) : java.util.stream.Stream.of(v))
                            .map(v -> (Object) v.describe()).toList());
                    diagrams.add(one);
                }
            }
            state.put("diagrams", diagrams);
            return state;
        }
    }

    private static void list(FakeElement e, List<Object> into) {
        if (e.attached) {
            return;
        }
        Map<String, Object> one = new LinkedHashMap<>();
        one.put("id", e.id);
        one.put("kind", e.kind);
        one.put("name", e.name);
        one.put("owner", e.owner == null ? null : e.owner.id);
        List<Object> stereotypes = new ArrayList<>();
        e.stereotypes.forEach(s -> stereotypes.add(s.name));
        one.put("stereotypes", stereotypes);
        if (e.kind.equals("Comment")) {
            one.put("body", e.body);
        }
        if (!e.linked("type").isEmpty()) {
            one.put("typed_by", e.linked("type").get(0).id);
        }
        if (e.kind.equals("Property")) {
            one.put("aggregation", e.aggregation.toString());
        }
        for (String role : new String[] {"source", "target", "memberEnd"}) {
            if (!e.linked(role).isEmpty()) {
                one.put(role, e.linked(role).stream().map(to -> (Object) to.id).toList());
            }
        }
        if (e.kind.equals("TimeEvent")) {
            one.put("relative", e.values.getOrDefault("relative", false));
        }
        if (e.kind.equals("Pseudostate")) {
            one.put("pseudostate_kind", e.pseudostateKind.toString());
        }
        if (!e.values.isEmpty()) {
            Map<String, Object> values = new TreeMap<>(e.values);
            values.replaceAll((n, v) -> v instanceof VisibilityKind ? v.toString() : v);
            one.put("values", values);
        }
        Map<String, Object> refers = new TreeMap<>();
        e.links.forEach((role, to) -> {
            if (!to.isEmpty()) {
                refers.put(role, to.stream().map(t -> (Object) t.id).toList());
            }
        });
        if (!refers.isEmpty()) {
            one.put("refers", refers);
        }
        into.add(one);
        e.children.forEach(c -> list(c, into));
    }

    /** "child parent yes|no" for every probed pair, written by build.py from contract_constants.py. */
    private static Map<String, Boolean> loadRules() {
        Map<String, Boolean> rules = new HashMap<>();
        for (String line : lines("parent_rules.txt")) {
            int cut = line.lastIndexOf(' ');
            rules.put(line.substring(0, cut), line.endsWith("yes"));
        }
        return rules;
    }

    private static List<String> lines(String file) {
        try (BufferedReader in = new BufferedReader(new InputStreamReader(
                World.class.getResourceAsStream("/fakecameo/" + file), StandardCharsets.UTF_8))) {
            return in.lines().toList();
        } catch (java.io.IOException e) {
            throw new IllegalStateException(e);
        }
    }
}
