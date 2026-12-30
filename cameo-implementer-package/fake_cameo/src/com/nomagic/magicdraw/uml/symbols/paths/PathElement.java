package com.nomagic.magicdraw.uml.symbols.paths;

import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import fakecameo.View;
import java.awt.Point;
import java.util.List;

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

    /** The bends, from the supplier to the client, without the two ends (P-DGM-007). */
    public final List<Point> getBreakPoints() {
        return view.bends();
    }

    public final List<Point> getAllBreakPoints() {
        return view.line();
    }

    public final Point getSupplierPoint() {
        return view.line().get(0);
    }

    public final Point getClientPoint() {
        List<Point> line = view.line();
        return line.get(line.size() - 1);
    }
}
