package com.nomagic.magicdraw.openapi.uml;

import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.World;
import java.awt.Point;
import java.awt.Rectangle;

/** Changes of drawings. Like changes of the model, they need a session. */
public class PresentationElementsManager {
    private static final PresentationElementsManager INSTANCE = new PresentationElementsManager();

    public static PresentationElementsManager getInstance() {
        return INSTANCE;
    }

    /** At (0,0), and without lines (vendor's Javadoc). */
    public ShapeElement createShapeElement(Element element, PresentationElement parent) throws ReadOnlyElementException {
        return World.createShape(element, parent, false, null);
    }

    public ShapeElement createShapeElement(Element element, PresentationElement parent, boolean createRelationships) throws ReadOnlyElementException {
        return World.createShape(element, parent, createRelationships, null);
    }

    /** Null, and no exception, for an element that Cameo does not draw (P-DGM-019). True also draws lines (P-DGM-013). */
    public ShapeElement createShapeElement(Element element, PresentationElement parent, boolean createRelationships, Point location) throws ReadOnlyElementException {
        return World.createShape(element, parent, createRelationships, location);
    }

    /** Throws IllegalArgumentException when the two ends are given the other way round (P-DGM-003, P-DGM-023). */
    public PathElement createPathElement(Element relationship, PresentationElement client, PresentationElement supplier) throws ReadOnlyElementException {
        return World.createPath(relationship, client, supplier);
    }

    /** The place is exact, the size a minimum (P-DGM-002, P-DGM-015). */
    public void reshapeShapeElement(ShapeElement element, Rectangle newBounds) throws ReadOnlyElementException {
        World.reshape(element, newBounds);
    }

    public void deletePresentationElement(PresentationElement element) throws ReadOnlyElementException {
        World.erase(element);
    }
}
