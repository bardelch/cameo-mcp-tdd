package fakecameo;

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
        World.pointingAt(e, "memberEnd").forEach(this::take);             // P-REL-008
        World.pointingAt(e, "type").forEach(typed -> World.pointingAt(typed, "memberEnd").forEach(this::take));
        List<FakeElement> ends = e.linked("memberEnd");
        if (e.kind.equals("Extension")) {
            ends.forEach(this::take);
        } else if (!ends.isEmpty()) {
            long blocks = ends.stream().filter(Deletion::isTypedByABlock).count();
            if (blocks != 0 && blocks != ends.size()) {
                throw World.notModeled("deleting a piece of an Association between a Block and something else (not probed)");
            }
            if (blocks == 0) {
                ends.forEach(this::take);
            }
        }
        events.addAll(e.linked("event"));                                 // P-STM-001, P-REL-009
    }

    private static boolean isTypedByABlock(FakeElement end) {
        return end.linked("type").stream().anyMatch(t -> t.stereotypes.stream().anyMatch(s -> s.name.equals("Block")));
    }
}
