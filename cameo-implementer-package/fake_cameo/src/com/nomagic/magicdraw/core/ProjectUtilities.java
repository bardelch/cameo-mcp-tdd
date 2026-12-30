package com.nomagic.magicdraw.core;

import com.nomagic.ci.persistence.IProject;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.Validation;
import fakecameo.World;
import org.eclipse.emf.ecore.EObject;

public final class ProjectUtilities {
    private ProjectUtilities() {
    }

    /** True for an element of a used profile (P-ELM-021). */
    public static boolean isElementInAttachedProject(Element element) {
        return World.isAttached(element);
    }

    /** The project that an element lies in: the user's own, or one that it uses. */
    public static IProject getProject(EObject object) {
        return Validation.projectOf(object);
    }

    /** True for a profile that Cameo brings along (vendor's Javadoc). Assumed: also for SysML's; P-VAL-006 is to show it. */
    public static boolean isStandardSystemProfile(IProject project) {
        return Validation.isStandard(project);
    }
}
