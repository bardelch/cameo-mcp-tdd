package com.nomagic.magicdraw.core.project;

import com.nomagic.magicdraw.core.Project;
import fakecameo.World;

public class ProjectDescriptorsFactory {
    /** Where the open project is stored. */
    public static ProjectDescriptor getDescriptorForProject(Project project) {
        return World.descriptor(project);
    }
}
