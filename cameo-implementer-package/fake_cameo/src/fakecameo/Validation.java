package fakecameo;

import com.nomagic.ci.persistence.IProject;
import com.nomagic.magicdraw.annotation.Annotation;
import com.nomagic.magicdraw.validation.RuleViolationResult;
import com.nomagic.magicdraw.validation.ValidationRunData;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.eclipse.emf.ecore.EObject;

/** Cameo's native validation: three suites of its own, and those that a person made. */
public final class Validation {
    private static final List<String> SEVERITIES = List.of(Annotation.DEBUG, Annotation.INFO, Annotation.WARNING, Annotation.ERROR, Annotation.FATAL);
    private static final Map<String, FakeElement> LEVELS = new HashMap<>();
    private static final Map<String, Part> PARTS = new HashMap<>();
    private static final Set<String> IGNORED = new HashSet<>();
    private static final List<Object> SCRIPTS = new ArrayList<>();
    private static boolean loose;

    private Validation() {
    }

    private record Part(String name) implements IProject {
    }

    /** One suite for each of the three stereotypes (P-VAL-003). The first two are named after real ones. */
    static void plantOwn(FakeElement profile) {
        FakeElement kinds = World.attach(Enumeration.class, "SeverityKind", profile);
        SEVERITIES.forEach(name -> LEVELS.put(name, World.attach(EnumerationLiteral.class, name, kinds)));
        FakeElement plain = child(profile, "validationSuite");
        FakeElement active = child(profile, "activeValidationSuite");
        FakeElement system = child(profile, "systemValidationSuite");
        Relations.generalize(active, plain);
        Relations.generalize(system, active);                             // made up: through another one
        profile.children.forEach(s -> s.children.forEach(g -> g.attached = true));
        FakeElement group = World.attach(Package.class, "Active Validation", profile);
        suite("UML Correctness", group, active, "correct");
        suite("UML completeness constraints", profile, plain, "Name is missing", "Text is missing");
        suite("System", profile, system, "system");
    }

    private static FakeElement child(FakeElement of, String name) {
        return of.children.stream().filter(c -> c.name.equals(name)).findFirst().orElseThrow();
    }

    private static void suite(String name, FakeElement owner, FakeElement stereotype, String... rules) {
        FakeElement suite = World.attach(Package.class, name, owner);
        suite.stereotypes.add(stereotype);
        for (String rule : rules) {
            World.attach(Constraint.class, rule, suite).stereotypes.add(World.find("validationRule", "Validation Profile"));
        }
    }

    static EnumerationLiteral literal(String name) {
        return (EnumerationLiteral) LEVELS.get(name).self;
    }

    public static EnumerationLiteral severity(String name) {
        if (!LEVELS.containsKey(name)) {
            throw World.notModeled("the severity \"" + name + "\"");
        }
        return literal(name);
    }

    public static List<Element> with(Stereotype stereotype) {
        synchronized (World.LOCK) {
            FakeElement wanted = FakeElement.of(stereotype);
            List<Element> found = new ArrayList<>();
            World.everything().stream().filter(e -> e.stereotypes.contains(wanted)).forEach(e -> found.add(e.self));
            return found;
        }
    }

    public static IProject projectOf(EObject object) {
        synchronized (World.LOCK) {
            FakeElement e = FakeElement.of((Element) object);
            FakeElement top = e;
            while (top.owner != null && top.owner.owner != null) {
                top = top.owner;
            }
            return PARTS.computeIfAbsent(top.attached ? top.name : "", Part::new);
        }
    }

    public static boolean isStandard(IProject project) {
        String name = ((Part) project).name();
        return name.equals("UML Standard Profile") || name.equals("SysML") || name.startsWith("MD Customization for ");
    }

    static List<Object> scripts() {
        return List.copyOf(SCRIPTS);
    }

    public static List<RuleViolationResult> run(ValidationRunData data) {
        Canvas.onScreen("validation");
        World.pauseHere();
        synchronized (World.LOCK) {
            if (data.isEnableSettingsDialog() || !data.isAddElementsRecursively() || !data.isExcludeReadOnly()) {
                throw World.notModeled("validation with the settings button, only of the elements named, or of read-only elements");
            }
            int least = data.getSeverity() == null ? 0 : SEVERITIES.indexOf(data.getSeverity().getName());
            FakeElement suite = FakeElement.of(data.getSuites().iterator().next());
            List<RuleViolationResult> found = new ArrayList<>();
            boolean own = !isStandard(projectOf(suite.self));
            for (FakeElement rule : suite.children) {
                if (own) {
                    SCRIPTS.add(rule.name);                               // P-VAL-005
                }
                for (Element scope : data.getElements()) {
                    judge(FakeElement.of(scope), rule, own, least, found);
                }
            }
            if (loose) {
                found.add(new RuleViolationResult(new Annotation(literal("fatal"), ""), null, null, false));
                loose = false;
            }
            return found;
        }
    }

    /** What "UML completeness constraints" said about a class and an attribute without a name and an empty requirement (P-VAL-004). */
    private static void judge(FakeElement e, FakeElement rule, boolean own, int least, List<RuleViolationResult> into) {
        String level = null;
        if (own) {
            level = e.kind.equals("Class") ? "warning" : null;            // made up
        } else if (rule.name.equals("Name is missing") && e.name.isBlank()) {
            level = e.kind.equals("Class") ? "error" : e.kind.equals("Property") ? "info" : null;
        } else if (rule.name.equals("Text is missing") && e.stereotypes.stream().anyMatch(s -> s.name.equals("Requirement"))) {
            level = "warning";
        }
        if (e.attached) {
            return;                                                       // read-only ones are left out, as asked
        }
        if (level != null && SEVERITIES.indexOf(level) >= least) {
            into.add(new RuleViolationResult(new Annotation(literal(level), rule.name), e.self, (Constraint) rule.self, IGNORED.contains(e.id)));
        }
        e.children.forEach(child -> judge(child, rule, own, least, into));
    }

    // ---- what a test can arrange

    /** The user tells Cameo to ignore what it finds at this element. */
    static void ignore(String id) {
        synchronized (World.LOCK) {
            IGNORED.add(id);
        }
    }

    /** One mistake of each kind that the completeness suite finds here. */
    static void plantNameless(String packageId) {
        synchronized (World.LOCK) {
            FakeElement pkg = FakeElement.of((Element) World.byId(packageId));
            FakeElement holder = World.plant(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, "Holder", pkg);
            World.plant(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property.class, "", holder);
            World.plant(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, "", pkg);
            World.plant(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, "Empty requirement", pkg)
                    .stereotypes.add(World.find("Requirement", "SysML"));
        }
    }

    /** The next run also gives a finding without a rule and an element. */
    static void looseFinding() {
        synchronized (World.LOCK) {
            loose = true;
        }
    }

    /** Suites that did not come with Cameo: one in a used library, and one in the model with a stereotype of the user's own. */
    static void plantSuites() {
        synchronized (World.LOCK) {
            FakeElement library = World.attach(Package.class, "House library", World.rootElement());
            suite("Library rules", library, World.find("validationSuite", "Validation Profile"), "library script");
            FakeElement profile = World.plant(Profile.class, "House profile", World.rootElement());
            FakeElement kind = World.plant(Stereotype.class, "companySuite", profile);
            Relations.generalize(kind, World.find("activeValidationSuite", "Validation Profile"));
            FakeElement rules = World.plant(Package.class, "Company rules", World.rootElement());
            rules.stereotypes.add(kind);
            World.plant(Constraint.class, "company script", rules).stereotypes.add(World.find("validationRule", "Validation Profile"));
        }
    }

    /** Relationships as a person can draw them: a Satisfy with two clients, an Abstraction without a stereotype, a flow with an open end. */
    static void plantTraces() {
        synchronized (World.LOCK) {
            FakeElement pkg = World.plant(Package.class, "Traced", World.rootElement());
            List<FakeElement> made = new ArrayList<>();
            for (String name : new String[] {"Pump", "Valve", "Flow rate"}) {
                made.add(World.plant(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, name, pkg));
            }
            for (String name : new String[] {"both satisfy", "no stereotype", "drawn by hand"}) {
                FakeElement line = World.plant(com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction.class, name, pkg);
                line.link("source", made.get(0));
                line.link("target", made.get(2));
                if (name.equals("both satisfy")) {
                    line.link("source", made.get(1));
                }
                if (!name.equals("no stereotype")) {
                    line.stereotypes.add(World.find("Satisfy", "SysML"));
                }
            }
        }
    }
}
