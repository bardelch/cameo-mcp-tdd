package com.nomagic.magicdraw.openapi.uml;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.World;

public final class ModelElementsManager {
    private static final ModelElementsManager INSTANCE = new ModelElementsManager();

    private ModelElementsManager() {
    }

    public static ModelElementsManager getInstance() {
        return INSTANCE;
    }

    /** Throws IllegalArgumentException when the parent cannot own the element (CL-ELM-001 B6). */
    public Element addElement(Element element, Element parent) throws ReadOnlyElementException {
        return World.addElement(element, parent);
    }

    /** Throws ReadOnlyElementException for an element of a used profile (P-ELM-021). */
    public void removeElement(Element element) throws ReadOnlyElementException {
        World.removeElement(element);
    }
}
