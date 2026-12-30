package com.nomagic.magicdraw.uml.symbols.layout;

import com.nomagic.magicdraw.uml.symbols.AbstractDiagramPresentationElement;
import fakecameo.Canvas;

/** Automatic layout. */
public class Layouting {
    /**
     * Arranges what is selected on the diagram, or all of it when nothing is, and says whether it did. The same as the old layout(true) of
     * the diagram itself, also for undo (P-DGM-032).
     */
    public static boolean layout(AbstractDiagramPresentationElement diagram) {
        return Canvas.layout(diagram, true);
    }
}
