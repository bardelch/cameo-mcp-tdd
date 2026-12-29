package cameomcp;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * What deleting one element removes (CL-ELM-003 B3), worked out without changing anything.
 * The rules for what goes beyond the owned elements are unverified on a live Cameo (DEFECTS A1, A2).
 */
final class DeletePlan {
    private final Model model;
    private final Set<Element> removed = new LinkedHashSet<>();
    private final Deque<Element> unvisited = new ArrayDeque<>();

    private DeletePlan(Model model) {
        this.model = model;
    }

    /** The target, what it owns depth-first, then what goes elsewhere sorted by ID (B9). */
    static List<Element> of(Model model, Element target) {
        DeletePlan plan = new DeletePlan(model);
        plan.addTree(target);
        int owned = plan.removed.size();
        plan.follow();
        List<Element> list = new ArrayList<>(plan.removed);
        list.subList(owned, list.size()).sort((a, b) -> Model.codePointOrder(a.getID(), b.getID()));
        return list;
    }

    private void addTree(Element top) {
        Deque<Element> stack = new ArrayDeque<>();
        stack.push(top);
        while (!stack.isEmpty()) {
            Element element = stack.pop();
            if (removed.add(element)) {
                unvisited.add(element);
                List<Element> children = model.children(element);
                for (int i = children.size() - 1; i >= 0; i--) {
                    stack.push(children.get(i));
                }
            }
        }
    }

    private void add(Object candidate) {
        if (candidate instanceof Element element && !element.equals(model.root) && !removed.contains(element)
                && !model.isBookkeeping(element)) {
            addTree(element);
        }
    }

    private void follow() {
        // Events depend on every trigger that uses them, so they are settled after everything else.
        List<Element> events = new ArrayList<>();
        while (!unvisited.isEmpty()) {
            while (!unvisited.isEmpty()) {
                visit(unvisited.remove(), events);
            }
            for (Element event : events) {
                if (removed.containsAll(Reflect.all(event, "get_triggerOfEvent"))) {
                    add(event);
                }
            }
        }
    }

    private void visit(Element element, List<Element> events) {
        // Generalizations, traces and other directed relationships, from either end.
        Reflect.all(element, "get_directedRelationshipOfSource").forEach(this::add);
        Reflect.all(element, "get_directedRelationshipOfTarget").forEach(this::add);
        // Flows of an action or pin, transitions of a state.
        Reflect.all(element, "getIncoming").forEach(this::add);
        Reflect.all(element, "getOutgoing").forEach(this::add);
        // Connectors that join a part or port.
        for (Object end : Reflect.all(element, "getEnd")) {
            if (end instanceof Element connectorEnd) {
                add(connectorEnd.getOwner());
            }
        }
        // Associations of an end property, and of the class at one of its ends.
        if (element instanceof Property) {
            add(Reflect.get(element, "getAssociation"));
        }
        for (Object typed : Reflect.all(element, "get_typedElementOfType")) {
            if (typed instanceof Property property) {
                add(Reflect.get(property, "getAssociation"));
            }
        }
        if ("Association".equals(Model.metaclass(element))) {
            List<Object> ends = Reflect.all(element, "getMemberEnd");
            if (!ends.stream().allMatch(DeletePlan::isTypedByBlock)) {
                ends.forEach(this::add);
            }
        }
        if ("Trigger".equals(Model.metaclass(element))
                && Reflect.get(element, "getEvent") instanceof Element event) {
            events.add(event);
        }
    }

    private static boolean isTypedByBlock(Object end) {
        if (!(Reflect.get(end, "getType") instanceof Element type)) {
            return false;
        }
        for (Stereotype stereotype : Model.stereotypes(type)) {
            String name = Model.name(stereotype);
            if ((name.equals("Block") || name.equals("ConstraintBlock") || name.equals("InterfaceBlock"))
                    && Model.isSysml(stereotype)) {
                return true;
            }
        }
        return false;
    }
}
