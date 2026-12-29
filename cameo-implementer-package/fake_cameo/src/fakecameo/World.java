package fakecameo;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdmodels.Model;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.OpaqueExpression;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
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
    static final String[] DIRECTED = {"Generalization", "Abstraction", "Dependency", "PackageImport", "ProfileApplication"};
    static final String[] EDGES = {"ControlFlow", "ObjectFlow", "Transition"};
    private static final Map<String, FakeElement> BY_ID = new LinkedHashMap<>();
    private static final Map<String, Boolean> PARENT_RULES = loadRules();
    private static int nextId = 1;

    private static Session session;
    private static final List<Session> SESSIONS = new ArrayList<>();
    private static final Deque<List<Runnable>> HISTORY = new ArrayDeque<>();
    private static final List<String> NOT_MODELED = new ArrayList<>();

    private static int failAt;                   // the n-th edit from now throws; 0 is off
    private static String failClose;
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
            for (String name : new String[] {"validationSuite", "activeValidationSuite", "systemValidationSuite", "validationRule"}) {
                attach(Stereotype.class, name, validation);
            }
            if (sysml) {                                                                          // P-ELM-004
                for (String name : new String[] {"Requirements", "SysML", "ViewsViewpoints"}) {
                    attach(Package.class, "MD Customization for " + name, root);                  // P-ENV-002
                }
                // P-REL-005 saw the stereotype; where it is, was not looked at.
                attach(Stereotype.class, "PartProperty", childOf(root, "MD Customization for SysML"));
                FakeElement profile = attach(Profile.class, "SysML", root);
                String[][] owned = {{"Blocks", "Block", "ValueType"}, {"ConstraintBlocks", "ConstraintBlock"},
                                    {"Ports&Flows", "InterfaceBlock", "FlowProperty"}, {"Requirements", "Requirement"}};
                for (String[] names : owned) {
                    FakeElement pkg = attach(Package.class, names[0], profile);
                    for (int i = 1; i < names.length; i++) {
                        attach(Stereotype.class, names[i], pkg);
                    }
                }
            }
            project = new Project(sysml ? "sysml-project" : "uml-project", fileName);
        }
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

    private static FakeElement attach(Class<? extends Element> type, String name, FakeElement owner) {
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

    public static Package root() {
        return (Package) root.self;
    }

    public static Element byId(String id) {
        synchronized (LOCK) {
            FakeElement e = BY_ID.get(id);
            return e != null && inModel(e) ? e.self : null;
        }
    }

    public static boolean isAttached(Element element) {
        return FakeElement.of(element).attached;
    }

    private static boolean inModel(FakeElement e) {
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
            String failure = failClose;
            failClose = null;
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
            }
            if (failure != null) {
                throw new IllegalStateException("fake Cameo: this close was told to fail");
            }
        }
    }

    /** P-SES-001: takes back what the session did and adds no undo step. */
    public static void cancelSession(Project of) {
        synchronized (LOCK) {
            revert(end(of, "cancelled").undo);
        }
    }

    /** What Cameo does itself when a session closes. */
    private static void atClose() {
        for (FakeElement e : List.copyOf(BY_ID.values())) {
            if (!inModel(e)) {
                continue;
            }
            List<FakeElement> ends = e.linked("memberEnd");
            if (e.kind.equals("Generalization") && (e.linked("source").isEmpty() || e.linked("target").isEmpty())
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
    private static void beforeEdit(String what) {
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

    private static void did(Runnable undo) {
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
                    plant(OpaqueExpression.class, "", e);
                    break;
                case "Association":                                       // P-REL-001: two ends, both its own
                    e.link("memberEnd", plant(Property.class, "", e), plant(Property.class, "", e));
                    break;
                default:
            }
            return (T) e.self;
        }
    }

    private static FakeElement newElement(Class<? extends Element> type) {
        String id = String.format("_2024x_2_fa4e001_%d_%06d_%04d", System.currentTimeMillis(), nextId * 7 % 1000000, nextId);
        nextId++;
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

    /** P-REL-001: a Generalization in its specific element, an Association in a package. Nothing else was tried. */
    private static boolean relationshipFits(FakeElement e, FakeElement p) {
        return e.kind.equals("Generalization") && e.linked("source").contains(p)
                || e.kind.equals("Association") && List.of("Package", "Profile", "Model").contains(p.kind);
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
        if (!e.owner.kind.equals("Association") || !e.owner.linked("memberEnd").contains(e) || !p.kind.equals("Class")) {
            throw notModeled("moving anything but an end of an Association to a Class");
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
            for (FakeElement typed : List.copyOf(BY_ID.values())) {       // P-ELM-018: it stays and has no type
                List<FakeElement> type = typed.linked("type");
                if (!gone.contains(typed) && !type.isEmpty() && gone.contains(type.get(0))) {
                    typed.links.remove("type");
                    did(() -> typed.links.put("type", type));
                }
            }
            for (FakeElement one : gone) {
                if (!gone.contains(one.owner)) {
                    detach(one);
                }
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

    private static void mustBeOurs(FakeElement e, String what) {
        if (e.attached) {
            throw notModeled(what + " of a used profile");
        }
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
            FakeElement tag = s.name.equals("Requirement") ? plant(StringTaggedValue.class, "", e) : null;   // P-ELM-015
            did(() -> {
                e.stereotypes.remove(s);
                e.children.remove(tag);
            });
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

    /** The next close throws, and leaves the session open, closed or rolled back. */
    static void failClose(String how) {
        synchronized (LOCK) {
            failClose = how;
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
        if (e.kind.equals("Pseudostate")) {
            one.put("pseudostate_kind", e.pseudostateKind.toString());
        }
        into.add(one);
        e.children.forEach(c -> list(c, into));
    }

    /** "child parent yes|no" for every probed pair, written by build.py from contract_constants.py. */
    private static Map<String, Boolean> loadRules() {
        Map<String, Boolean> rules = new HashMap<>();
        try (BufferedReader in = new BufferedReader(new InputStreamReader(
                World.class.getResourceAsStream("/fakecameo/parent_rules.txt"), StandardCharsets.UTF_8))) {
            for (String line = in.readLine(); line != null; line = in.readLine()) {
                int cut = line.lastIndexOf(' ');
                rules.put(line.substring(0, cut), line.endsWith("yes"));
            }
        } catch (java.io.IOException e) {
            throw new IllegalStateException(e);
        }
        return rules;
    }
}
