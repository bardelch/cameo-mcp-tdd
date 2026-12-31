package cameomcp;

import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.uml2.ext.jmi.helpers.CoreHelper;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.awt.Rectangle;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Release 0.5 (contract 5.11): the labels of lines (CL-LBL-001, CL-LBL-002), and replacing texts (CL-TXT-001). */
final class Repairs {
    /** The parts of a line that are labels (CL-LBL-001 B1). A Connector also has parts that stand for its ends. */
    private static final Set<String> LABELS = Set.of("TextBoxView", "TextBoxWithIconView");
    private static final Set<String> FIELDS = Set.of("name", "documentation", "requirement_text");

    private Repairs() {
    }

    // Labels.

    /** {@code ids} is null for every line. */
    static Map<String, Object> labels(Drawing drawing, List<String> ids) {
        List<Object> described = new ArrayList<>();
        for (PathElement path : ids == null ? drawing.paths() : lines(drawing, ids)) {
            Element element = path.getElement();
            String name = element == null ? null : Model.name(element);
            described.add(Json.object("id", path.getID(), "name", name == null || name.isEmpty() ? null : name,
                    "name_shown", Display.flag(path, "SHOW_NAME"), "labels", labels(path)));
        }
        return Json.object("diagram_id", drawing.id(), "paths", described);
    }

    /** By ID. An ID that is not on the diagram comes before one that is no line's. */
    private static List<PathElement> lines(Drawing drawing, List<String> ids) {
        List<PresentationElement> found = ids.stream().map(drawing::listed).toList();
        if (!found.stream().allMatch(PathElement.class::isInstance)) {
            throw ApiError.notApplicable("shape", "labels");
        }
        return found.stream().map(PathElement.class::cast)
                .sorted((a, b) -> Model.codePointOrder(a.getID(), b.getID())).toList();
    }

    private static List<Object> labels(PathElement path) {
        List<PresentationElement> parts = new ArrayList<>(path.getPresentationElements());
        parts.sort((a, b) -> Model.codePointOrder(a.getID(), b.getID()));
        List<Object> labels = new ArrayList<>();
        for (PresentationElement part : parts) {
            if (!LABELS.contains(part.getClass().getSimpleName())) {
                continue;
            }
            Rectangle at = Drawing.ownBounds(part);
            if (at.width > 0 && at.height > 0) {
                String text = part.getName();
                labels.add(Json.object("id", part.getID(), "text", text == null ? "" : text, "x", at.x, "y", at.y,
                        "width", at.width, "height", at.height));
            }
        }
        return labels;
    }

    /** Where the labels of these lines are, for telling whether an edit moved them. */
    static String places(List<PathElement> paths) {
        StringBuilder places = new StringBuilder();
        paths.forEach(path -> places.append(path.getID()).append(labels(path)).append('\n'));
        return places.toString();
    }

    static Map<String, Object> reset(String diagramId, Tidy.Items<String> request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        List<PathElement> lines = lines(drawing, request.items());
        drawing.requireEditable();
        String drawn = Tidying.trace(drawing);
        Set<String> named = new HashSet<>(request.items());
        List<PathElement> others = drawing.paths().stream().filter(path -> !named.contains(path.getID())).toList();
        String elsewhere = places(others);
        Tidying.edit(drawing, "MCP reset labels", () -> {
            for (PathElement line : lines) {
                PresentationElementsManager.getInstance().resetLabelPositions(line);
            }
        }, () -> Tidying.trace(drawing).equals(drawn) && places(others).equals(elsewhere));         // B2
        return labels(drawing, request.items());
    }

    // Texts.

    /** {@code expected} is what must be there now. */
    record Text(String elementId, String field, String expected, String value) {
    }

    record Texts(String projectId, boolean allowWrite, List<Text> items) {
    }

    static Texts texts(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "items", "allow_write"));
        boolean allowWrite = Requests.allowWrite(map);
        List<Text> items = Tidy.items(map, "items", (value, where) -> {
            Map<?, ?> one = Tidy.object(value, where, Set.of("element_id", "field", "expected", "value"));
            String elementId = Tidy.text(need(one, "element_id", where), where + ".element_id");
            if (!(need(one, "field", where) instanceof String field)) {
                throw ApiError.invalid(where + ".field", "wrong_type");
            }
            if (!FIELDS.contains(field)) {
                throw ApiError.invalid(where + ".field", "not_allowed");
            }
            if (!(need(one, "expected", where) instanceof String expected)) {
                throw ApiError.invalid(where + ".expected", "wrong_type");
            }
            return new Text(elementId, field, expected, Tidy.text(need(one, "value", where), where + ".value"));
        }, one -> List.of(one.elementId(), one.field()), ".field");
        return new Texts((String) map.get("project_id"), allowWrite, items);
    }

    static Object need(Map<?, ?> map, String field, String where) {
        if (!map.containsKey(field)) {
            throw ApiError.invalid(where + "." + field, "missing");
        }
        return map.get(field);
    }

    /** One text of one element. */
    private record Place(Element element, String field, Stereotype requirement) {
        /** Null when there is none, and so never what a client expects (B2). */
        String read() {
            String text = switch (field) {
                case "name" -> Model.name(element);
                case "documentation" -> CoreHelper.getComment(element);
                default -> {
                    List<?> values = StereotypesHelper.getStereotypePropertyValue(element, requirement, "Text");
                    yield values.isEmpty() || values.get(0) == null ? null : values.get(0).toString();
                }
            };
            return text == null || text.isEmpty() ? null : text;
        }

        void write(String text) {
            switch (field) {
                case "name" -> ((NamedElement) element).setName(text);
                case "documentation" -> CoreHelper.setComment(element, text);
                default -> StereotypesHelper.setStereotypePropertyValue(element, requirement, "Text", text);
            }
        }
    }

    /** All checks of B6, in its order. */
    private static List<Place> places(Model model, Texts request) {
        List<Element> elements = request.items().stream().map(one -> Writes.found(model, one.elementId())).toList();
        List<Place> places = new ArrayList<>();
        for (Text one : request.items()) {
            Element element = elements.get(places.size());
            model.requireUnprotected(element);
            Specifications.requireEditable(model, element);
            Stereotype requirement = one.field().equals("requirement_text") ? Tags.requirement(element) : null;
            if (one.field().equals("name") && !(element instanceof NamedElement)
                    || one.field().equals("requirement_text") && requirement == null) {
                throw ApiError.notApplicable(model.type(element), one.field());
            }
            places.add(new Place(element, one.field(), requirement));
        }
        for (int i = 0; i < places.size(); i++) {
            Text one = request.items().get(i);
            if (!one.expected().equals(places.get(i).read())) {
                throw ApiError.valueChanged(i, one.field());
            }
        }
        return places;
    }

    static Map<String, Object> preview(Texts request) {
        places(Model.open(request.projectId()), request);
        return Json.object("preview", true, "count", request.items().size());
    }

    static Map<String, Object> replace(Texts request) {
        Model model = Model.open(request.projectId());
        List<Place> places = places(model, request);
        if (!request.items().stream().allMatch(one -> one.value().equals(one.expected()))) {
            Writes.change(model, "MCP replace texts", request.items().get(0).elementId(),
                    () -> Json.write(places.stream().map(Place::read).toList()), () -> {
                        for (int i = 0; i < places.size(); i++) {
                            places.get(i).write(request.items().get(i).value());
                        }
                    });
        }
        return Json.object("preview", false, "count", places.size());
    }
}
