package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralString;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension;
import com.nomagic.uml2.ext.magicdraw.mdusecases.Extend;
import com.nomagic.uml2.ext.magicdraw.mdusecases.Include;
import com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase;
import com.nomagic.uml2.impl.ElementsFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** CL-REL-005 and CL-REL-006, and what a flow's guard needs (CL-REL-007). */
final class Linking {
    static final List<String> TYPES = List.of("Association", "DirectedAssociation", "Dependency", "Include", "Extend");

    /** What a query says about one of the five. */
    record Line(String type, Element source, Element target, Property end) {
    }

    private Linking() {
    }

    /** CL-REL-005 B5: which types take the field. */
    static boolean takes(String type, String field) {
        switch (field) {
            case "end_name":
                return type.equals("Association") || type.equals("DirectedAssociation");
            case "guard":
                return Tracing.FLOWS.contains(type);
            default:
                return !type.equals("Generalization");
        }
    }

    static void guard(Project project, ActivityEdge flow, String guard) {
        LiteralString held = null;
        if (guard != null) {
            held = project.getElementsFactory().createLiteralStringInstance();
            held.setValue(guard);
        }
        flow.setGuard(held);
    }

    /** For the mistakes that need more than one session. */
    static void anotherSession(Project project) {
        SessionManager.getInstance().closeSession(project);
        SessionManager.getInstance().createSession(project, "Cameo MCP Bridge");
    }

    // ---- making

    static Element create(Project project, String type, Element source, Element target, String endName, String name) throws Exception {
        String from = Elements.typeOf(source);
        String to = Elements.typeOf(target);
        if (!fits(type, from, to)) {
            throw Relationships.badEnds(type, from, to, "type");
        }
        boolean circle = type.equals("Include") ? reaches((UseCase) target, (UseCase) source, new HashSet<>())
                : (type.equals("Extend") || type.equals("Dependency")) && source == target;
        if (circle) {
            throw Relationships.badEnds(type, from, to, "cycle");
        }
        boolean inSource = type.equals("Include") || type.equals("Extend");
        Element owner = source;
        while (!(owner instanceof Package) && (!inSource || Faults.on("inc_owned_by_the_package"))) {
            owner = owner.getOwner();
        }
        List<Element> needed = new ArrayList<>(List.of(source));
        if (!Faults.on("asc_forgets_the_package")) {
            needed.add(owner);
        }
        if (Faults.on("asc_needs_an_editable_target")) {
            needed.add(target);
        }
        for (Element e : needed) {
            if (!e.isEditable() && !Faults.on("asc_ignores_read_only")) {
                throw new ApiError(422, "ELEMENT_READ_ONLY", "id", e.getID());
            }
        }
        Element home = owner;
        return Writes.run(project, () -> type.endsWith("Association") ? association(project, type, source, target, home, endName, name)
                : line(project, type, source, target, home, name));
    }

    private static boolean fits(String type, String from, String to) {
        switch (type) {
            case "Association":
                return Relationships.isClassifier(from) && Relationships.isClassifier(to);
            case "DirectedAssociation":
                return Relationships.isClassifier(from) && Relationships.isClassifier(to) && !from.equals("UseCase") && !from.equals("Actor");
            case "Dependency":
                return Tracing.known(from) && Tracing.known(to);
            default:
                return from.equals("UseCase") && to.equals("UseCase");
        }
    }

    private static boolean reaches(UseCase from, UseCase wanted, Set<UseCase> seen) {
        if (from == wanted) {
            return true;
        }
        if (!seen.add(from) || Faults.on("inc_finds_only_near_circles") && seen.size() > 1) {
            return false;
        }
        return from.getInclude().stream().map(Include::getAddition).anyMatch(next -> next != null && reaches(next, wanted, seen));
    }

    private static String endFor(Element classifier) {
        String name = ((NamedElement) classifier).getName();
        if (name == null || name.isBlank()) {
            name = Elements.typeOf(classifier);
        }
        int first = name.offsetByCodePoints(0, 1);
        return name.substring(0, first).toLowerCase(Locale.ROOT) + name.substring(first);
    }

    private static Element association(Project project, String type, Element source, Element target, Element owner,
            String endName, String name) throws Exception {
        ModelElementsManager manager = ModelElementsManager.getInstance();
        Association made = project.getElementsFactory().createAssociationInstance();
        List<Property> ends = new ArrayList<>(made.getMemberEnd());
        ends.get(0).setName(endFor(source));
        ends.get(0).setType((Type) source);
        ends.get(1).setName(endName != null ? endName : endFor(target));
        ends.get(1).setType((Type) target);
        made.setName(name != null ? name : "A_" + ends.get(0).getName() + "_" + ends.get(1).getName());
        manager.addElement(made, owner);
        if (Faults.on("asc_two_sessions")) {
            anotherSession(project);
        }
        boolean mine = type.equals("DirectedAssociation") && !Faults.on("asc_keeps_the_far_end");
        if (mine || Faults.on("asc_moves_the_far_end")) {
            manager.addElement(ends.get(1), source);
            if (!Faults.on("asc_leaves_the_near_end")) {
                made.getNavigableOwnedEnd().remove(ends.get(0));
            }
        }
        return made;
    }

    private static Element line(Project project, String type, Element source, Element target, Element owner, String name) throws Exception {
        ElementsFactory factory = project.getElementsFactory();
        NamedElement made;
        if (type.equals("Include")) {
            Include include = factory.createIncludeInstance();
            include.setIncludingCase((UseCase) source);
            include.setAddition((UseCase) target);
            made = include;
        } else if (type.equals("Extend")) {
            Extend extend = factory.createExtendInstance();
            extend.setExtension((UseCase) source);
            extend.setExtendedCase((UseCase) target);
            made = extend;
        } else {
            Dependency dependency = factory.createDependencyInstance();
            dependency.getClient().add((NamedElement) source);
            dependency.getSupplier().add((NamedElement) target);
            made = dependency;
        }
        made.setName(name != null ? name : Elements.nameOf(source) + " to " + Elements.nameOf(target));
        ModelElementsManager.getInstance().addElement(made, owner);
        return made;
    }

    // ---- reading

    /** CL-REL-005 B7: null for anything that is none of the five. */
    static Line read(Element e) {
        if (e instanceof Association) {
            return drawn((Association) e);
        }
        String kind = e.eClass().getName();
        if (kind.equals("Include")) {
            return new Line(kind, ((Include) e).getIncludingCase(), ((Include) e).getAddition(), null);
        }
        if (kind.equals("Extend")) {
            return new Line(kind, ((Extend) e).getExtension(), ((Extend) e).getExtendedCase(), null);
        }
        if (kind.equals("Dependency")) {
            List<Element> clients = new ArrayList<>(((Dependency) e).getClient());
            List<Element> suppliers = new ArrayList<>(((Dependency) e).getSupplier());
            boolean one = clients.size() == 1 && suppliers.size() == 1 || Faults.on("dep_takes_the_first_client") && !clients.isEmpty();
            return one ? new Line(kind, clients.get(0), suppliers.get(0), null) : null;
        }
        return null;
    }

    private static Line drawn(Association line) {
        List<Property> ends = line.getMemberEnd();
        if (line instanceof Extension && !Faults.on("asc_lists_extensions") || ends.size() != 2
                || ends.stream().anyMatch(end -> end.getType() == null || end.isComposite())) {
            return null;
        }
        List<Property> navigable = new ArrayList<>(ends);
        navigable.removeIf(end -> end.getOwner() == line
                && (Faults.on("asc_only_owned_ends_are_navigable") || !line.getNavigableOwnedEnd().contains(end)));
        boolean directed = navigable.size() == 1;
        Property far = directed && !Faults.on("asc_goes_by_the_order") ? navigable.get(0) : ends.get(1);
        Property near = ends.get(far == ends.get(0) ? 1 : 0);
        return new Line(directed ? "DirectedAssociation" : "Association", near.getType(), far.getType(), far);
    }

    static List<String> allTypes() {
        List<String> all = new ArrayList<>(Arrays.asList("Generalization", "Composition"));
        if (TestPlugin.API >= 3) {
            all.add("Transition");
        }
        if (TestPlugin.API >= 5) {
            all.addAll(Tracing.TRACES);
            all.addAll(Tracing.FLOWS);
        }
        if (TestPlugin.API >= 6) {
            all.addAll(TYPES);
        }
        if (Structure.ON) {
            all.addAll(Structure.LINES);
        }
        return all;
    }
}
