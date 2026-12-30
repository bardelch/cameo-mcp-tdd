package com.nomagic.magicdraw.export.image;

import com.nomagic.magicdraw.uml.symbols.AbstractDiagramPresentationElement;
import fakecameo.Canvas;
import java.awt.image.BufferedImage;
import java.io.IOException;

/** Pictures of a diagram. They need no session and do not open the diagram (P-DGM-005). */
public class ImageExporter {
    private ImageExporter() {
    }

    /** Null is possible (vendor's Javadoc). */
    public static BufferedImage export(AbstractDiagramPresentationElement diagram, boolean justSelected, int scalePercent) throws IOException {
        return Canvas.picture(diagram, justSelected, scalePercent);
    }
}
