package com.nomagic.magicdraw.dependencymatrix.datamodel.cell;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import java.util.List;

/** One reason why a cell is not empty (vendor's Javadoc; the fake's own constructor is not Cameo's). */
public class DependencyEntry {
    private final List<Element> cause;

    protected DependencyEntry(List<Element> cause) {
        this.cause = cause;
    }

    /** The element, or the chain of elements, that it comes from. */
    public List<Element> getCause() {
        return cause;
    }
}
