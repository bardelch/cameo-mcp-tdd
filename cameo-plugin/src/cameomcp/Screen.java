package cameomcp;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.export.image.ImageExporter;
import com.nomagic.magicdraw.ui.browser.Browser;
import com.nomagic.magicdraw.ui.browser.Node;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;

import java.awt.Rectangle;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import javax.imageio.ImageIO;
import javax.imageio.stream.MemoryCacheImageOutputStream;

/** What a user sees: a picture of a diagram, and what is open and selected (CL-DGM-005, CL-GUI-001). */
final class Screen {
    private static final long PIXELS_MAX = 25_000_000;
    private static final int BYTES_MAX = 3_500_000;
    private static final int MARGIN = 10;                                  // what Cameo adds to a diagram's bounds

    private Screen() {
    }

    /** On the EDT. Opens no session. The size is checked first, so that a huge diagram cannot use up Cameo's memory. */
    static BufferedImage draw(String diagramId, Tidy.Image request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        Rectangle bounds = Drawing.bounds(drawing.view);
        long width = (bounds.width + (long) MARGIN) * request.scale() / 100;
        long height = (bounds.height + (long) MARGIN) * request.scale() / 100;
        if (width * height > PIXELS_MAX) {
            throw ApiError.imageTooLarge("pixels", PIXELS_MAX);
        }
        BufferedImage image;
        try {
            image = ImageExporter.export(drawing.view, false, request.scale());
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        if (image == null) {
            throw new IllegalStateException("Cameo made no picture");
        }
        return image;
    }

    /** Not on the EDT: compressing needs nothing of Cameo's. In memory, because ImageIO would otherwise write a file. */
    static Map<String, Object> reply(String diagramId, Tidy.Image request, BufferedImage image) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (MemoryCacheImageOutputStream out = new MemoryCacheImageOutputStream(bytes)) {
            if (!ImageIO.write(image, "png", out)) {
                throw new IllegalStateException("no PNG writer for this picture");
            }
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        if (bytes.size() > BYTES_MAX) {
            throw ApiError.imageTooLarge("bytes", BYTES_MAX);
        }
        return Json.object("id", diagramId, "format", "png", "scale", request.scale(), "width", image.getWidth(),
                "height", image.getHeight(), "data", Base64.getEncoder().encodeToString(bytes.toByteArray()));
    }

    /** On the EDT, where the user's clicks arrive too. */
    static Map<String, Object> state() {
        Model model = Model.open();
        DiagramPresentationElement active = model.project.getActiveDiagram();
        Drawing drawing = active == null || active.getDiagram() == null ? null
                : Drawing.ifFound(model, active.getDiagram().getID());
        List<String> shown = new ArrayList<>();
        if (drawing != null) {
            for (PresentationElement one : active.getSelected()) {
                shown.add(one.getID());
            }
        }
        List<String> elements = new ArrayList<>();
        Browser browser = Application.getInstance().getMainFrame().getBrowser();
        Node[] nodes = browser == null ? null : browser.getContainmentTree().getSelectedNodes();
        for (Node node : nodes == null ? new Node[0] : nodes) {
            if (node.getUserObject() instanceof Element element && model.find(element.getID()) != null) {
                elements.add(element.getID());
            }
        }
        return Json.object("active_diagram", drawing == null ? null : drawing.describe(),
                "selected_presentation_ids", Specifications.sorted(shown.stream().distinct().toList()),
                "selected_element_ids", Specifications.sorted(elements.stream().distinct().toList()));
    }
}
