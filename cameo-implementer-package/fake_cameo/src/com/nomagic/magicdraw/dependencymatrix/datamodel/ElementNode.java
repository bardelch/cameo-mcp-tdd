package com.nomagic.magicdraw.dependencymatrix.datamodel;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;

/** A row or a column (vendor's Javadoc). One that is not real only groups others, such as a package; its element may be null. */
public class ElementNode {
    private final Element element;
    private final boolean real;

    protected ElementNode(Element element, boolean real) {
        this.element = element;
        this.real = real;
    }

    public Element getElement() {
        return element;
    }

    public boolean isReal() {
        return real;
    }
}
