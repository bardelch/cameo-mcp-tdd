package com.nomagic.magicdraw.core.project;

import fakecameo.World;

public class ProjectsManager {
    /** Not silent, it may show a dialog. What it returns and does is not seen live yet (P-PRJ-002). */
    public boolean saveProject(ProjectDescriptor descriptor, boolean silent) {
        return World.save(descriptor, silent);
    }
}
