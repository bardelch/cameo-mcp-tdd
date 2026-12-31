package com.nomagic.magicdraw.openapi.uml;

import com.nomagic.magicdraw.properties.PropertyManager;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.Canvas;
import fakecameo.Lanes;
import fakecameo.World;
import java.awt.Point;
import java.awt.Rectangle;
import java.util.List;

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

    /** All lanes at once: those of the first list one below the other, those of the second side by side (P-DGM-036). */
    public SwimlaneView createSwimlane(List<? extends ActivityPartition> horizontalPartitions, List<? extends ActivityPartition> verticalPartitions,
            DiagramPresentationElement diagram) throws ReadOnlyElementException {
        return Lanes.create(horizontalPartitions, verticalPartitions, diagram);
    }

    /** Throws IllegalArgumentException when the two ends are given the other way round (P-DGM-003, P-DGM-023). */
    public PathElement createPathElement(Element relationship, PresentationElement client, PresentationElement supplier) throws ReadOnlyElementException {
        return World.createPath(relationship, client, supplier);
    }

    /** The place is exact, the size a minimum (P-DGM-002, P-DGM-015). */
    public void reshapeShapeElement(ShapeElement element, Rectangle newBounds) throws ReadOnlyElementException {
        World.reshape(element, newBounds);
    }

    /** Also changes the owner of the element in the model (P-DGM-028). */
    public void movePresentationElement(PresentationElement child, PresentationElement newParent, Point location) throws ReadOnlyElementException {
        World.moveShape(child, newParent, location, true);
    }

    /** Gives a shape another outer shape. Only with false the element keeps its owner in the model (P-DGM-028). */
    public void movePresentationElement(PresentationElement child, PresentationElement newParent, Point location, boolean canChangeElementOwner)
            throws ReadOnlyElementException {
        World.moveShape(child, newParent, location, canChangeElementOwner);
    }

    /**
     * Takes the whole line, from the supplier to the client, and drops its first and last point (P-DGM-007, P-DGM-012).
     * Bends that make no difference are merged (P-DGM-023).
     */
    public void changePathBreakPoints(PathElement element, List<Point> newBreakPoints) throws ReadOnlyElementException {
        Canvas.route(element, newBreakPoints);
    }

    /** Puts all labels of a line back to where Cameo would put them (P-DGM-047). */
    public void resetLabelPositions(PathElement path) throws ReadOnlyElementException {
        Canvas.resetLabels(path);
    }

    /** The display settings of a shape, a path or a diagram (P-DGM-032). */
    public PropertyManager getPropertyManager(PresentationElement view) {
        return Canvas.settings(view);
    }

    /** Takes a changed clone of the element's property manager (P-DSP-001). */
    public void setPresentationElementProperties(PresentationElement view, PropertyManager propertyManager) throws ReadOnlyElementException {
        Canvas.set(view, propertyManager);
    }

    public void deletePresentationElement(PresentationElement element) throws ReadOnlyElementException {
        World.erase(element);
    }
}
