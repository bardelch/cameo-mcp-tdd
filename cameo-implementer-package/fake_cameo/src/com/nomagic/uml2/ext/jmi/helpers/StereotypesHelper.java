package com.nomagic.uml2.ext.jmi.helpers;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import fakecameo.World;
import java.util.List;

public final class StereotypesHelper {
    private StereotypesHelper() {
    }

    /** Finds a stereotype anywhere inside the named profile; null when it or the profile is absent (P-ELM-002, P-ELM-004). */
    public static Stereotype getStereotype(Project project, String name, String profileName) {
        return World.stereotype(project, name, profileName);
    }

    /** Throws IllegalArgumentException for a null stereotype and applies nothing (P-ELM-002). */
    public static void addStereotype(Element element, Stereotype stereotype) {
        World.addStereotype(element, stereotype);
    }

    public static List<Stereotype> getStereotypes(Element element) {
        return World.stereotypesOf(element);
    }
}
