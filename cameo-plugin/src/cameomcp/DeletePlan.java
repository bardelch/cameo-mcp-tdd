package cameomcp;

import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TypedElement;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * What deleting one element removes (CL-ELM-003 B3), worked out without changing anything.
 * It has run only in the fake Cameo, which removes what the live probes saw.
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

    private void add(Element candidate) {
        if (candidate != null && !candidate.equals(model.root) && !removed.contains(candidate)
                && !model.isBookkeeping(candidate)) {
            addTree(candidate);
        }
    }

    private void follow() {
        // Events depend on every trigger that uses them, so they are settled after everything else.
        List<Event> events = new ArrayList<>();
        while (!unvisited.isEmpty()) {
            while (!unvisited.isEmpty()) {
                visit(unvisited.remove(), events);
            }
            for (Event event : events) {
                if (removed.containsAll(event.get_triggerOfEvent())) {
                    add(event);
                }
            }
        }
    }

    /** The calls are those of CL-ELM-003 B12. */
    private void visit(Element element, List<Event> events) {
        // Generalizations, traces and other directed relationships, from either end.
        element.get_directedRelationshipOfSource().forEach(this::add);
        element.get_directedRelationshipOfTarget().forEach(this::add);
        if (element instanceof ActivityNode node) {
            node.getIncoming().forEach(this::add);
            node.getOutgoing().forEach(this::add);
        }
        if (element instanceof Vertex vertex) {
            vertex.getIncoming().forEach(this::add);
            vertex.getOutgoing().forEach(this::add);
        }
        if (element instanceof ConnectableElement joined) {
            joined.getEnd().forEach(end -> add(end.getOwner()));
        }
        // Associations of an end property, and of the class at one of its ends.
        if (element instanceof Property property) {
            add(property.getAssociation());
        }
        if (element instanceof Type type) {
            for (TypedElement typed : type.get_typedElementOfType()) {
                if (typed instanceof Property property) {
                    add(property.getAssociation());
                }
            }
        }
        if (element instanceof Association association
                && !association.getMemberEnd().stream().allMatch(DeletePlan::isTypedByBlock)) {
            association.getMemberEnd().forEach(this::add);
        }
        if (element instanceof Trigger trigger && trigger.getEvent() != null) {
            events.add(trigger.getEvent());
        }
    }

    /** Exactly Block: other SysML types were not tried, and a preview rather lists too much than too little. */
    private static boolean isTypedByBlock(Property end) {
        return end.getType() != null && Model.stereotypes(end.getType()).stream()
                .anyMatch(s -> "Block".equals(Model.name(s)) && Model.isSysml(s));
    }
}
