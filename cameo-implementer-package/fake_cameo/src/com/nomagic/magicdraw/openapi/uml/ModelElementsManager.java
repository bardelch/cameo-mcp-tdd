package com.nomagic.magicdraw.openapi.uml;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace;
import fakecameo.World;

public final class ModelElementsManager {
    private static final ModelElementsManager INSTANCE = new ModelElementsManager();

    private ModelElementsManager() {
    }

    public static ModelElementsManager getInstance() {
        return INSTANCE;
    }

    /** Throws IllegalArgumentException when the parent cannot own the element (CL-ELM-001 B6). */
    public void addElement(Element element, Element parent) throws ReadOnlyElementException {
        World.addElement(element, parent);
    }

    /** Throws IllegalArgumentException when the new parent has a child of the same type and name (vendor's Javadoc). */
    public void moveElement(Element element, Element parent) throws ReadOnlyElementException {
        World.moveElement(element, parent);
    }

    /** Does not open it. Throws IllegalArgumentException for an unknown type. A SysML diagram loads SysML (P-DGM-001). */
    public Diagram createDiagram(String type, Namespace parent) throws ReadOnlyElementException {
        return World.createDiagram(type, parent, false);
    }

    public Diagram createDiagram(String type, Namespace parent, boolean openDiagram, boolean openInActiveTab) throws ReadOnlyElementException {
        return World.createDiagram(type, parent, openDiagram);
    }

    /** Throws ReadOnlyElementException for an element of a used profile (P-ELM-021). */
    public void removeElement(Element element) throws ReadOnlyElementException {
        World.removeElement(element);
    }
}
