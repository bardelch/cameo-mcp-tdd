package com.nomagic.magicdraw.uml.symbols;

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
}
