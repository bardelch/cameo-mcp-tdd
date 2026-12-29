package com.nomagic.magicdraw.uml.symbols.paths;

import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import fakecameo.View;

/** A line between two shapes. */
public abstract class PathElement extends PathConnector {
    private final View view;

    public PathElement(View view) {
        super(view);
        this.view = view;
    }

    public PresentationElement getClient() {
        return view.client();
    }

    public PresentationElement getSupplier() {
        return view.supplier();
    }
}
