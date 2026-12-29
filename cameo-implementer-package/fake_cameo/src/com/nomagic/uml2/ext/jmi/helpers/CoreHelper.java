package com.nomagic.uml2.ext.jmi.helpers;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.World;

public class CoreHelper {
    /** Where Cameo starts the line of a relationship (P-DGM-023). */
    public static Element getClientElement(Element relationship) {
        return World.end(relationship, true);
    }

    public static Element getSupplierElement(Element relationship) {
        return World.end(relationship, false);
    }
}
