package cameomcp;

import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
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
 * Writes.delete checks afterwards that nothing else went.
 */
final class DeletePlan {
    private final Model model;
    private final Set<Element> removed = new LinkedHashSet<>();
    private final Deque<Element> unvisited = new ArrayDeque<>();
    private final Set<ActivityNode> inPartitions = new LinkedHashSet<>();
    private final Set<ActivityEdge> edgesInPartitions = new LinkedHashSet<>();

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
        // Events depend on every trigger that uses them, and nodes on every partition they are in: settled after everything else.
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
            for (ActivityNode node : inPartitions) {                       // P-DGM-041
                if (removed.containsAll(node.getInPartition())) {
                    add(node);
                }
            }
            for (ActivityEdge edge : edgesInPartitions) {                  // P-DGM-042
                if (removed.containsAll(edge.getInPartition())) {
                    add(edge);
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
        if (element instanceof ActivityPartition partition) {
            inPartitions.addAll(partition.getNode());
            edgesInPartitions.addAll(partition.getEdge());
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
            property.get_connectorEndOfPartWithPort().forEach(end -> add(end.getOwner()));     // P-REL-013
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
                && !keepsPart(association)) {
            association.getMemberEnd().forEach(this::add);
        }
        if (element instanceof Trigger trigger && trigger.getEvent() != null) {
            events.add(trigger.getEvent());
        }
    }

    /**
     * The one case in which Cameo leaves a property behind: the part of a Composition from a Block to a Block or an InterfaceBlock
     * (P-REL-008, P-REL-010, P-REL-012). A preview rather lists too much than too little, so all else counts as going.
     */
    private static boolean keepsPart(Association association) {
        List<Property> ends = new ArrayList<>(association.getMemberEnd());
        if (ends.size() != 2 || ends.get(0).isComposite() == ends.get(1).isComposite()) {
            return false;
        }
        Property part = ends.get(ends.get(0).isComposite() ? 0 : 1);
        Property whole = ends.get(ends.get(0).isComposite() ? 1 : 0);
        return isTypedBy(whole, Set.of("Block")) && isTypedBy(part, Set.of("Block", "InterfaceBlock"));
    }

    private static boolean isTypedBy(Property end, Set<String> stereotypes) {
        return end.getType() != null && Model.stereotypes(end.getType()).stream()
                .anyMatch(s -> stereotypes.contains(Model.name(s)) && Model.isSysml(s));
    }
}
