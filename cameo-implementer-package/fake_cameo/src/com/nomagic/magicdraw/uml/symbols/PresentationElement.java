package com.nomagic.magicdraw.uml.symbols;

import com.nomagic.magicdraw.uml.BaseElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.View;
import java.awt.Rectangle;
import java.util.List;

/** Something drawn: a shape, a path, a frame, or a whole diagram. */
public abstract class PresentationElement implements BaseElement {
    private final View view;

    public PresentationElement(View view) {
        this.view = view;
    }

    /** Its own ID, not the element's (P-DGM-002). */
    public String getID() {
        return view.id();
    }

    /** Null for a text box and the like. */
    public Element getElement() {
        return view.element();
    }

    /** What is drawn directly on or in it. */
    public List<PresentationElement> getPresentationElements() {
        return view.shown();
    }

    public Rectangle getBounds() throws NoRectangleDefinedException {
        return view.bounds();
    }

    public final DiagramPresentationElement getDiagramPresentationElement() {
        return view.diagram();
    }

    /** False on a diagram of a used project. */
    public boolean isEditable() {
        return view.isEditable();
    }
}
