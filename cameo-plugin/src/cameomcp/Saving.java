package cameomcp;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.core.project.ProjectDescriptorsFactory;

import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.util.Map;

/** Writes the open project to its own file, and only when that is switched on and asked for (CL-PRJ-002). */
final class Saving {
    private Saving() {
    }

    private static Project savable(Edits.Save request, Switches switches) {
        Project project = Model.open(request.projectId()).project;
        switches.require(Switches.SAVE_PROJECT);
        if (project.isRemote()) {
            throw ApiError.notSavable("remote");
        }
        if (!hasFile(project)) {
            throw ApiError.notSavable("no_file");
        }
        return project;
    }

    /** Without a file, getFileName() is documented to give the project's name, so only an absolute path counts (B2). */
    private static boolean hasFile(Project project) {
        String file = project.getFileName();
        try {
            return file != null && Path.of(file).isAbsolute();
        } catch (InvalidPathException e) {
            return false;
        }
    }

    private static Map<String, Object> reply(Project project, boolean saved) {
        return Json.object("preview", !saved, "saved", saved, "file_path", project.getFileName(),
                "unsaved_changes", project.isDirty());
    }

    static Map<String, Object> preview(Edits.Save request, Switches switches) {
        return reply(savable(request, switches), false);
    }

    /** On the EDT, and in no session: a save in the middle of somebody's change would store half of it (B3). */
    static Map<String, Object> save(Edits.Save request, Switches switches) {
        Project project = savable(request, switches);
        Writes.requireNoSession(project);
        boolean silent = true;                                             // never a dialog
        if (!Application.getInstance().getProjectsManager()
                .saveProject(ProjectDescriptorsFactory.getDescriptorForProject(project), silent)) {
            throw new IllegalStateException("Cameo did not save the project");
        }
        return reply(project, true);
    }
}
