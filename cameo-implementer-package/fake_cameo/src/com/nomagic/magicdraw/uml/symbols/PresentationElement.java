package com.nomagic.magicdraw.uml.symbols;

import com.nomagic.magicdraw.properties.PropertyManager;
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

    /** The text of a line's label (P-DGM-047). Anything else is not modeled. */
    public String getName() {
        return view.name();
    }

    /** What it is drawn on or in. For a shape directly on the diagram that is a container without an element (P-DGM-027). */
    public PresentationElement getParent() {
        return view.parent();
    }

    /** What is drawn directly on or in it. */
    public List<PresentationElement> getPresentationElements() {
        return view.shown();
    }

    public Rectangle getBounds() {
        return view.bounds();
    }

    public final DiagramPresentationElement getDiagramPresentationElement() {
        return view.diagram();
    }

    /** Its display settings. Use PresentationElementsManager.getPropertyManager, which gives the same (P-DGM-032). */
    @Deprecated(since = "2024x Refresh3", forRemoval = true)
    public final PropertyManager getPropertyManager() {
        return view.settings();
    }

    /** What the user has selected on this diagram, parts of shapes too. */
    public List<PresentationElement> getSelected() {
        return view.selected();
    }

    /** Selects these on this diagram, and nothing else. */
    public void setSelected(List<PresentationElement> elements) {
        view.select(elements);
    }

    /** False on a diagram of a used project. */
    public boolean isEditable() {
        return view.isEditable();
    }
}
