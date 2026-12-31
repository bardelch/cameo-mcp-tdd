package fakecameo;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/** What Cameo removes together with one element (contract CL-ELM-003 B2 and B3). */
final class Deletion {
    private final Set<FakeElement> gone = new LinkedHashSet<>();
    private final Deque<FakeElement> next = new ArrayDeque<>();
    private final Set<FakeElement> events = new LinkedHashSet<>();
    private final Set<FakeElement> inPartitions = new LinkedHashSet<>();

    private Deletion() {
    }

    static Set<FakeElement> of(FakeElement target) {
        Deletion deletion = new Deletion();
        deletion.take(target);
        while (!deletion.next.isEmpty()) {
            deletion.follow(deletion.next.remove());
            if (deletion.next.isEmpty()) {                                // P-STM-002: an event goes with its last trigger
                deletion.events.stream().filter(event -> deletion.gone.containsAll(World.pointingAt(event, "event"))).toList()
                        .forEach(deletion::take);
                // P-DGM-036, P-DGM-041, P-DGM-042: a node or flow goes with the last partition it is in.
                deletion.inPartitions.stream().filter(one -> deletion.gone.containsAll(one.linked("inPartition"))).toList().forEach(deletion::take);
            }
        }
        return deletion.gone;
    }

    private void take(FakeElement e) {
        if (gone.add(e)) {
            next.add(e);
            e.children.forEach(this::take);                               // P-REL-008
        }
    }

    private void follow(FakeElement e) {
        World.pointingAt(e, "source").forEach(this::take);                // P-ELM-020, P-REL-009: whichever end goes
        World.pointingAt(e, "target").forEach(this::take);
        World.pointingAt(e, "role").forEach(end -> take(end.owner));      // P-REL-009: the Connector of a part
        World.pointingAt(e, "partWithPort").forEach(end -> take(end.owner));      // P-REL-013: and of a port on a part
        World.pointingAt(e, "memberEnd").forEach(this::take);             // P-REL-008
        World.pointingAt(e, "type").forEach(typed -> World.pointingAt(typed, "memberEnd").forEach(this::take));
        List<FakeElement> ends = e.linked("memberEnd");
        if (e.kind.equals("Extension")) {
            ends.forEach(this::take);
        } else if (!ends.isEmpty()) {
            FakeElement part = ends.stream().filter(end -> end.aggregation == AggregationKindEnum.COMPOSITE).findFirst().orElse(null);
            FakeElement whole = ends.stream().filter(end -> end != part).findFirst().orElse(null);
            if (part != null && isTypedBy(whole, "InterfaceBlock")) {
                throw World.notModeled("deleting a piece of a Composition whose whole is an InterfaceBlock (not probed)");
            }
            // P-REL-008, P-REL-010, P-REL-012: all of it goes, but the part of a Block when that is a Block or an InterfaceBlock.
            if (part == null || !isTypedBy(whole, "Block") || !(isTypedBy(part, "Block") || isTypedBy(part, "InterfaceBlock"))) {
                ends.forEach(this::take);
            }
        }
        for (FakeElement inside : World.pointingAt(e, "inPartition")) {
            inPartitions.add(inside);
        }
        events.addAll(e.linked("event"));                                 // P-STM-001, P-REL-009
    }

    private static boolean isTypedBy(FakeElement end, String stereotype) {
        return end.linked("type").stream().anyMatch(t -> t.stereotypes.stream().anyMatch(s -> s.name.equals(stereotype)));
    }
}
