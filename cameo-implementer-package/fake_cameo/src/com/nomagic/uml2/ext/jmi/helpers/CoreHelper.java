package com.nomagic.uml2.ext.jmi.helpers;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.MultiplicityElement;
import fakecameo.Details;
import fakecameo.World;

public class CoreHelper {
    /** Where Cameo starts the line of a relationship (P-DGM-023). */
    public static Element getClientElement(Element relationship) {
        return World.end(relationship, true);
    }

    public static Element getSupplierElement(Element relationship) {
        return World.end(relationship, false);
    }

    /** The documentation, or "" when there is none (P-SPC-001). */
    public static String getComment(Element element) {
        return Details.documentation(element);
    }

    /** Null or "" removes the documentation (P-SPC-001, P-ELM-022). */
    public static void setComment(Element element, String documentation) {
        Details.setDocumentation(element, documentation);
    }

    /** Such as "0..*" or "2..5" (P-SPC-001, P-ELM-016). */
    public static void setMultiplicity(String expression, MultiplicityElement element) {
        Details.setMultiplicity(element, expression);
    }
}
