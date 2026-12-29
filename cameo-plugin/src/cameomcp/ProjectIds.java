package cameomcp;

import com.nomagic.magicdraw.core.Project;

import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * The bridge's own ID for each open project (G-023). Element IDs do not tell projects apart: even the root model has the
 * same one everywhere. An ID is random and lasts as long as the project stays open, also while another one is in front.
 */
final class ProjectIds {
    private record Known(WeakReference<Project> project, String id) {
    }

    private static final List<Known> KNOWN = new ArrayList<>();

    private ProjectIds() {
    }

    static synchronized String of(Project project) {
        KNOWN.removeIf(known -> known.project().get() == null);
        for (Known known : KNOWN) {
            if (known.project().get() == project) {
                return known.id();
            }
        }
        Known added = new Known(new WeakReference<>(project), UUID.randomUUID().toString());
        KNOWN.add(added);
        return added.id();
    }
}
