package com.nomagic.magicdraw.dependencymatrix.persistence;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.Matrices;
import java.util.Collection;
import java.util.List;

/** What is in the rows, or in the columns. */
public abstract class FilterSettings {
    private final Diagram diagram;

    public FilterSettings(Diagram diagram) {
        this.diagram = diagram;
    }

    protected abstract String side();

    public List<Element> getElementTypes() {
        return Matrices.elements(diagram, side() + "ElementType");
    }

    public void setElementTypes(List<Element> types) {
        Matrices.setElements(diagram, side() + "ElementType", types);
    }

    public Collection<Element> getScopeRoots() {
        return Matrices.elements(diagram, side() + "Scope");
    }

    public void setScope(Collection<Element> scope) {
        Matrices.setElements(diagram, side() + "Scope", scope);
    }

    /** Null if there is none. */
    public String getQueryExpression() {
        return Matrices.query(diagram, side());
    }

    public List<String> getPropertyFilter() {
        return Matrices.filter(diagram, side());
    }
}
