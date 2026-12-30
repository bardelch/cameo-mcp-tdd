package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** CL-REL-003 and CL-REL-004. */
final class Tracing {
    static final List<String> TRACES = List.of("Satisfy", "Verify", "DeriveReqt", "Refine", "Trace", "Allocate");
    static final List<String> FLOWS = List.of("ControlFlow", "ObjectFlow");
    private static final List<String> CONTROL = List.of("DecisionNode", "MergeNode", "ForkNode", "JoinNode");
    private static final List<String> ACTIONS = List.of("CallBehaviorAction", "OpaqueAction");
    private static final List<String> FINALS = List.of("ActivityFinalNode", "FlowFinalNode");

    private Tracing() {
    }

    static Element create(Project project, String type, Element source, Element target, String name, String guard) throws Exception {
        boolean flow = FLOWS.contains(type);
        Stereotype stereotype = flow ? null : Elements.sysml(project, type);
        if (!flow && stereotype == null) {
            throw new ApiError(422, "REQUIRED_PROFILE_MISSING", "stereotype", type);
        }
        String from = Elements.typeOf(source);
        String to = Elements.typeOf(target);
        String wrong = !fits(type, from, to) ? "type" : flow ? activityOf(source) != activityOf(target) ? "activity" : null
                : source == target || type.equals("DeriveReqt") && comesFrom(target, source, new HashSet<>()) ? "cycle" : null;
        if (wrong != null) {
            throw Relationships.badEnds(type, from, to, wrong);
        }
        if (!source.isEditable() && !Faults.on("trc_ignores_read_only")) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", source.getID());
        }
        return Writes.run(project, () -> flow ? flow(project, type, (ActivityNode) source, (ActivityNode) target, name, guard)
                : trace(project, stereotype, (NamedElement) source, (NamedElement) target, name));
    }

    private static boolean fits(String type, String from, String to) {
        boolean any = known(from) && known(to);
        boolean need = to.equals("Requirement");
        switch (type) {
            case "Satisfy":
            case "Verify":
                return any && need && !from.equals("Requirement");
            case "DeriveReqt":
                return need && from.equals("Requirement");
            case "Refine":
                return any && need;
            case "Trace":
                return any;
            case "Allocate":
                return any && !need && !from.equals("Requirement");
            case "ControlFlow":
                return (ACTIONS.contains(from) || CONTROL.contains(from) || from.equals("InitialNode"))
                        && (ACTIONS.contains(to) || CONTROL.contains(to) || FINALS.contains(to));
            default:
                return (CONTROL.contains(from) || from.equals("OutputPin")) && (CONTROL.contains(to) || FINALS.contains(to) || to.equals("InputPin"));
        }
    }

    static boolean known(String type) {
        return Arrays.asList(Elements.TYPES).contains(type) && !type.equals("Comment");
    }

    private static Element activityOf(Element e) {
        return e == null || e instanceof Activity ? e : activityOf(e.getOwner());
    }

    private static boolean comesFrom(Element start, Element wanted, Set<Element> seen) {
        if (start == wanted) {
            return true;
        }
        if (!seen.add(start) || Faults.on("trc_finds_only_near_circles") && seen.size() > 1) {
            return false;
        }
        for (DirectedRelationship line : start.get_directedRelationshipOfSource()) {
            if (line instanceof Abstraction && "DeriveReqt".equals(typeOf(line))
                    && ((Abstraction) line).getSupplier().stream().anyMatch(next -> comesFrom(next, wanted, seen))) {
                return true;
            }
        }
        return false;
    }

    private static Element trace(Project project, Stereotype stereotype, NamedElement source, NamedElement target, String name) throws Exception {
        Abstraction made = project.getElementsFactory().createAbstractionInstance();
        made.setName(name != null ? name : source.getName() + " to " + target.getName());
        (Faults.on("trc_backwards") ? made.getSupplier() : made.getClient()).add(source);
        (Faults.on("trc_backwards") ? made.getClient() : made.getSupplier()).add(target);
        Element owner = Faults.on("trc_owner_is_the_root") ? project.getPrimaryModel() : source;
        while (!(owner instanceof Package)) {
            owner = owner.getOwner();
        }
        ModelElementsManager.getInstance().addElement(made, owner);
        if (Faults.on("trc_two_sessions")) {
            com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance().closeSession(project);
            com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance().createSession(project, "Cameo MCP Bridge");
        }
        StereotypesHelper.addStereotype(made, stereotype);
        return made;
    }

    private static Element flow(Project project, String type, ActivityNode source, ActivityNode target, String name, String guard) throws Exception {
        ActivityEdge made = type.equals("ControlFlow") ? project.getElementsFactory().createControlFlowInstance()
                : project.getElementsFactory().createObjectFlowInstance();
        made.setName(name != null ? name : source.getName() + " to " + target.getName());
        ModelElementsManager.getInstance().addElement(made, Faults.on("flw_owned_beside_the_source") ? source.getOwner() : activityOf(source));
        made.setSource(Faults.on("flw_backwards") ? target : source);
        made.setTarget(Faults.on("flw_backwards") ? source : target);
        if (guard != null) {
            if (Faults.on("grd_in_its_own_session")) {
                Linking.anotherSession(project);
            }
            Linking.guard(project, made, guard);
        }
        return made;
    }

    // ---- reading

    /** One of the eight, or null. */
    static String typeOf(Element e) {
        if (e instanceof ActivityEdge) {
            return e.eClass().getName();
        }
        if (Faults.on("trc_any_abstraction")) {
            return "Trace";
        }
        List<String> held = new ArrayList<>();
        for (Stereotype s : StereotypesHelper.getStereotypes(e)) {
            if ("SysML".equals(StereotypesHelper.getProfileForStereotype(s).getName())) {
                held.add(s.getName());
            }
        }
        return TRACES.stream().filter(held::contains).findFirst().orElse(null);
    }

    static Element end(Element e, boolean source) {
        if (e instanceof ActivityEdge) {
            return source ? ((ActivityEdge) e).getSource() : ((ActivityEdge) e).getTarget();
        }
        Collection<NamedElement> ends = source ? ((Abstraction) e).getClient() : ((Abstraction) e).getSupplier();
        return ends.size() == 1 || !ends.isEmpty() && Faults.on("trc_takes_the_first_client") ? ends.iterator().next() : null;
    }
}
