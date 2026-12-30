package com.nomagic.magicdraw.uml.symbols;

import fakecameo.Canvas;
import fakecameo.View;

public abstract class AbstractDiagramPresentationElement extends PresentationElement {
    private final View view;

    public AbstractDiagramPresentationElement(View view) {
        super(view);
        this.view = view;
    }

    public boolean isLoaded() {
        return view.isLoaded();
    }

    /**
     * Before this, a diagram that was only opened with the project shows nothing (vendor's Javadoc). On another thread than the EDT a load
     * gets stuck while the EDT is busy, and until it is done Cameo refuses every session (P-DGM-024), so the fake allows it only there.
     */
    public void ensureLoaded() {
        view.load();
    }

    /**
     * Arranges what is selected on the diagram, or all of it when nothing is (vendor's Javadoc), and says whether it did.
     * It works in a session and on a diagram that is not open (P-DGM-008), although the Javadoc asks for neither.
     * Use Layouting.layout, which does the same (P-DGM-032).
     */
    @Deprecated(since = "2024x Refresh3", forRemoval = true)
    public boolean layout(boolean useCommands) {
        return Canvas.layout(this, useCommands);
    }
}
