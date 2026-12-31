package cameomcp;

import com.nomagic.magicdraw.core.Project;

import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.WeakHashMap;

/**
 * The bridge's own ID for each open project (G-023). Element IDs do not tell projects apart: even the root model has the
 * same one everywhere. An ID is random and lasts as long as the project stays open, also while another one is in front.
 */
final class ProjectIds {
    private record Known(WeakReference<Project> project, String id) {
    }

    private static final List<Known> KNOWN = new ArrayList<>();

    private static final Set<Project> WARNED = Collections.newSetFromMap(new WeakHashMap<>());

    private ProjectIds() {
    }

    /** For the person at Cameo, once for each open project: what an AI reads there may have been written to mislead it. Fixed words only. */
    static void warnOnce(Project project) {
        synchronized (WARNED) {
            if (!WARNED.add(project)) {
                return;
            }
        }
        Log.tell("a program now reads the open project. Names, documentation and other text in it, and in the projects and libraries it uses,"
                + " are passed to the AI unchanged and unchecked. A model from somebody else can hold text written to mislead an AI."
                + " Use the bridge only with models you trust, and check what the AI changes. This is said once for each project you open");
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
