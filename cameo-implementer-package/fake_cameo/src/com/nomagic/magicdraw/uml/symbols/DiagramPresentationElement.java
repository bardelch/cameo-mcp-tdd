package com.nomagic.magicdraw.uml.symbols;

import com.nomagic.magicdraw.uml.DiagramType;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import fakecameo.View;

public class DiagramPresentationElement extends AbstractDiagramPresentationElement {
    private final DiagramType type;

    public DiagramPresentationElement(View view, DiagramType type) {
        super(view);
        this.type = type;
    }

    /** The model element of this diagram. */
    public Diagram getDiagram() {
        return (Diagram) getElement();
    }

    public DiagramType getDiagramType() {
        return type;
    }
}
