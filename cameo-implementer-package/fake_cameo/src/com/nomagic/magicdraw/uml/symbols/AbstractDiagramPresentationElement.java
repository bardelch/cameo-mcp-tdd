package com.nomagic.magicdraw.uml.symbols;

import fakecameo.Canvas;
import fakecameo.View;

public abstract class AbstractDiagramPresentationElement extends PresentationElement {
    private final View view;

    public AbstractDiagramPresentationElement(View view) {
        super(view);
        this.view = view;
    }

    /** Before this, a diagram that was only opened with the project shows nothing (vendor's Javadoc). */
    public void ensureLoaded() {
        view.load();
    }

    /**
     * Arranges what is selected on the diagram, or all of it when nothing is (vendor's Javadoc), and says whether it did.
     * It works in a session and on a diagram that is not open (P-DGM-008), although the Javadoc asks for neither.
     */
    public boolean layout(boolean useCommands) {
        return Canvas.layout(this, useCommands);
    }
}
