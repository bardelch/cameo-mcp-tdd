package com.nomagic.uml2.ext.jmi.helpers;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import fakecameo.World;
import java.util.List;

public final class StereotypesHelper {
    private StereotypesHelper() {
    }

    /**
     * Looks inside the named profile first, and if it is not there, anywhere in the project: the profile name is no guarantee
     * (P-REL-009, P-ENV-002). Null when no stereotype has the name (P-ELM-002, P-ELM-004).
     */
    public static Stereotype getStereotype(Project project, String name, String profileName) {
        return World.stereotype(project, name, profileName);
    }

    /** The profile that holds the stereotype, at any depth (P-ENV-002). */
    public static Package getProfileForStereotype(Stereotype stereotype) {
        return World.profileOf(stereotype);
    }

    /** Throws IllegalArgumentException for a null stereotype and applies nothing (P-ELM-002). */
    public static void addStereotype(Element element, Stereotype stereotype) {
        World.addStereotype(element, stereotype);
    }

    public static List<Stereotype> getStereotypes(Element element) {
        return World.stereotypesOf(element);
    }
}
