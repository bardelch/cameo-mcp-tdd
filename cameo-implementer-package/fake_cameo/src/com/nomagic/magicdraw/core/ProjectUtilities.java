package com.nomagic.magicdraw.core;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.World;

public final class ProjectUtilities {
    private ProjectUtilities() {
    }

    /** True for an element of a used profile (P-ELM-021). */
    public static boolean isElementInAttachedProject(Element element) {
        return World.isAttached(element);
    }
}
