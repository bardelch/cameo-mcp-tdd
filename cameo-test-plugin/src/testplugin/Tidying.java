package testplugin;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.export.image.ImageExporter;
import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.magicdraw.properties.AbstractChoiceProperty;
import com.nomagic.magicdraw.properties.BooleanProperty;
import com.nomagic.magicdraw.properties.ColorProperty;
import com.nomagic.magicdraw.properties.NumberProperty;
import com.nomagic.magicdraw.properties.Property;
import com.nomagic.magicdraw.properties.PropertyManager;
import com.nomagic.magicdraw.properties.StringProperty;
import com.nomagic.magicdraw.ui.browser.Node;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;
import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import java.awt.Color;
import java.awt.Point;
import java.awt.Rectangle;
import java.awt.geom.Line2D;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.Callable;
import java.util.function.BooleanSupplier;
import javax.imageio.ImageIO;

/** CL-DGM-005 to CL-DGM-009, CL-DSP-001, CL-DSP-002 and CL-GUI-001. */
final class Tidying {
    private static final int MOST = 500;
    private final Diagrams diagrams;

    Tidying(Diagrams diagrams) {
        this.diagrams = diagrams;
    }

    // ---- requests
    static Map<String, Object> object(Object value, String where, String... allowed) {
        if (!(value instanceof Map)) {
            throw ApiError.invalid("wrong_type", where);
        }
        Map<String, Object> map = new TreeMap<>();
        ((Map<?, ?>) value).forEach((k, v) -> map.put((String) k, v));
        for (String key : map.keySet()) {
            if (!List.of(allowed).contains(key)) {
                throw ApiError.invalid("unknown", where + "." + key);
            }
        }
        return map;
    }

    static Object need(Map<String, Object> map, String field, String where) {
        if (!map.containsKey(field)) {
            throw ApiError.invalid("missing", where + field);
        }
        return map.get(field);
    }

    static String text(Object value, String where) {
        if (!(value instanceof String)) {
            throw ApiError.invalid("wrong_type", where);
        }
        if (((String) value).isBlank()) {
            throw ApiError.invalid("blank", where);
        }
        return (String) value;
    }

    private static int number(Map<String, Object> map, String field, String where, int low, int high) {
        Object value = need(map, field, where);
        if (!(value instanceof BigInteger)) {
            throw ApiError.invalid("wrong_type", where + field);
        }
        BigInteger number = (BigInteger) value;
        if (number.compareTo(BigInteger.valueOf(low)) < 0 || number.compareTo(BigInteger.valueOf(high)) > 0) {
            throw ApiError.invalid("out_of_range", where + field);
        }
        return number.intValue();
    }

    static List<?> list(Map<String, Object> map, String field, String where, int most) {
        Object value = need(map, field, where);
        if (!(value instanceof List)) {
            throw ApiError.invalid("wrong_type", where + field);
        }
        if (((List<?>) value).size() > most) {
            throw ApiError.invalid("out_of_range", where + field);
        }
        return (List<?>) value;
    }

    /** One thing to do; what it needs is in the array: x, y, width and height, or the bends one after the other. */
    private static final class Item {
        String id;
        Integer[] numbers = {};
    }

    private interface Reader {
        Item read(Object value, String where);
    }

    private static List<Item> items(Elements.Request request, String field, String suffix, Reader reader) {
        List<?> given = list(request.body, field, "", MOST);
        if (given.isEmpty()) {
            throw ApiError.invalid("nothing_to_set");
        }
        List<Item> items = new ArrayList<>();
        for (Object one : given) {
            items.add(reader.read(one, field + "[" + items.size() + "]"));
        }
        Set<String> seen = new HashSet<>();
        for (int i = 0; i < items.size(); i++) {
            if (!seen.add(items.get(i).id)) {
                throw ApiError.invalid("duplicate", field + "[" + i + "]" + suffix);
            }
        }
        return items;
    }

    // ---- one edit
    /** The project's own elements with their owners (D-089). */
    static Set<String> model(Project project) {
        Set<String> all = new TreeSet<>();
        collect(project.getPrimaryModel(), all);
        return all;
    }

    /** For a delete, after which a node may rightly be in fewer lanes. */
    static Set<String> owners(Project project) {
        Set<String> all = new TreeSet<>();
        model(project).forEach(one -> all.add(one.replaceFirst("\\[.*", "")));
        return all;
    }

    private static void collect(Element owner, Set<String> into) {
        for (Element child : Faults.on("drw_counts_bookkeeping") ? new ArrayList<>(owner.getOwnedElement()) : Elements.children(owner)) {
            if (child.isEditable()) {
                into.add(child.getID() + " in " + owner.getID() + Acting.more(child));
                collect(child, into);
            }
        }
    }

    static Object edit(Project project, DiagramPresentationElement drawing, Callable<Object> work, BooleanSupplier good,
            Callable<Object> reply) throws Exception {
        return Writes.turn(project, () -> {
            Set<String> before = model(project);
            Writes.drawing(project, work, () -> look(drawing));
            if (!good.getAsBoolean() || !model(project).equals(before) && !Faults.on("drw_trusts_the_model")) {
                project.getCommandHistory().undo();
                throw new IllegalStateException("not as asked, or the model changed");
            }
            return reply.call();
        });
    }

    /** All of a drawing that an edit can change. */
    static String look(DiagramPresentationElement drawing) {
        StringBuilder all = new StringBuilder(settings(drawing).toString());
        Set<PresentationElement> parts = new java.util.LinkedHashSet<>(drawing.getPresentationElements());
        parts.addAll(Diagrams.shapes(drawing));
        for (PresentationElement one : parts) {
            all.append(one.getID()).append(settings(one));
            all.append(one instanceof PathElement ? ((PathElement) one).getAllBreakPoints() : Diagrams.bounds(one));
            if (TestPlugin.API >= 9 && one instanceof PathElement && !Faults.on("rst_failed_close_is_kept")) {
                all.append(Mending.labels((PathElement) one));
            }
        }
        return all.toString();
    }

    private DiagramPresentationElement find(Project project, String id) {
        DiagramPresentationElement drawing = Diagrams.find(project, id);
        if (Faults.on("drw_only_bdd")) {
            Diagrams.requireKnown(drawing);
        }
        return drawing;
    }

    static PresentationElement on(DiagramPresentationElement drawing, String id) {
        List<PresentationElement> all = new ArrayList<>(Diagrams.shapes(drawing));
        if (Faults.on("drw_finds_nested")) {
            Diagrams.shapes(drawing).forEach(s -> all.addAll(s.getPresentationElements()));
        }
        all.addAll(Diagrams.paths(drawing));
        for (PresentationElement one : all) {
            if (one.getID().equals(id)) {
                return one;
            }
        }
        throw new ApiError(404, "PRESENTATION_NOT_FOUND", "presentation_id", id);
    }

    private static List<PresentationElement> on(DiagramPresentationElement drawing, List<Item> items, Class<?> kind, String name) {
        List<PresentationElement> found = new ArrayList<>();
        for (Item item : items) {
            found.add(on(drawing, item.id));
        }
        for (PresentationElement one : found) {
            if (!kind.isInstance(one)) {
                throw new ApiError(422, "NOT_APPLICABLE", "type", one instanceof PathElement ? "path" : "shape", "name", name);
            }
        }
        return found;
    }

    // ---- CL-DGM-006
    Object move(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "shapes");
        List<Item> items = items(request, "shapes", ".id", (value, where) -> {
            Map<String, Object> map = object(value, where, "id", "x", "y", "width", "height");
            Item item = new Item();
            item.id = text(need(map, "id", where + "."), where + ".id");
            int x = number(map, "x", where + ".", 0, 100000);
            int y = number(map, "y", where + ".", 0, 100000);
            item.numbers = !map.containsKey("width") && !map.containsKey("height") ? new Integer[] {x, y}
                    : new Integer[] {x, y, number(map, "width", where + ".", 1, 10000), number(map, "height", where + ".", 1, 10000)};
            return item;
        });
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        List<PresentationElement> shapes = on(drawing, items, ShapeElement.class, "bounds");
        Map<ShapeElement, ShapeElement> places = Diagrams.places(drawing);
        Map<PresentationElement, Integer[]> goals = new java.util.HashMap<>();
        for (int i = 0; i < items.size(); i++) {
            goals.put(shapes.get(i), items.get(i).numbers);
        }
        shapes.forEach(one -> Acting.refuseLane(one, "bounds"));
        for (PresentationElement one : shapes) {
            ShapeElement outer = places.get(one);
            Integer[] at = goals.get(one);
            if (outer == null) {
                Acting.requireBeside(drawing, one.getElement(), new Point(at[0], at[1]));
            }
            if (outer != null && !Structure.isPort(one.getElement()) && !goal(outer, goals, places).contains(at[0], at[1])) {
                throw Structure.badPlace(outer, "outside");
            }
        }
        Diagrams.requireEditable(drawing);
        if (Structure.ON && !Faults.on("nst_moves_in_the_given_order")) {              // the outer ones first, for what is in them goes along
            List<PresentationElement> given = new ArrayList<>(shapes);
            shapes.sort(java.util.Comparator.comparingInt(one -> depth(one, places)));
            items.sort(java.util.Comparator.comparingInt(item -> depth(given.stream().filter(s -> s.getID().equals(item.id)).findFirst().get(), places)));
        }
        return edit(project, drawing, () -> {
            for (int i = 0; i < items.size(); i++) {
                if (i > 0 && Faults.on("drw_two_sessions")) {
                    SessionManager.getInstance().closeSession(project);
                    SessionManager.getInstance().createSession(project, "more");
                }
                Integer[] at = items.get(i).numbers;
                Rectangle now = Diagrams.bounds(shapes.get(i));
                PresentationElementsManager.getInstance().reshapeShapeElement((ShapeElement) shapes.get(i),
                        new Rectangle(at[0], at[1], at.length > 2 ? at[2] : now.width, at.length > 2 ? at[3] : now.height));
            }
            for (int i = items.size() - 1; i >= 0 && Structure.ON && !Faults.on("nst_shrinks_once"); i--) {     // now that nothing is in the way
                Integer[] at = items.get(i).numbers;
                Rectangle now = Diagrams.bounds(shapes.get(i));
                if (at.length > 2 && (now.width != at[2] || now.height != at[3])) {
                    PresentationElementsManager.getInstance().reshapeShapeElement((ShapeElement) shapes.get(i), new Rectangle(at[0], at[1], at[2], at[3]));
                }
            }
            return null;
        }, () -> Diagrams.places(drawing).equals(places) && (!Faults.on("act_insists_on_places")
                || shapes.stream().allMatch(one -> Diagrams.bounds(one).getLocation().equals(new Point(goals.get(one)[0], goals.get(one)[1])))), () -> diagrams.get(id));
    }

    private static int depth(PresentationElement shape, Map<ShapeElement, ShapeElement> places) {
        return places.get(shape) == null ? 0 : 1 + depth(places.get(shape), places);
    }

    private static Rectangle goal(ShapeElement shape, Map<PresentationElement, Integer[]> goals, Map<ShapeElement, ShapeElement> places) {
        Rectangle at = new Rectangle(Diagrams.bounds(shape));
        Integer[] asked = goals.get(shape);
        if (asked != null) {
            return new Rectangle(asked[0], asked[1], asked.length > 2 ? asked[2] : at.width, asked.length > 2 ? asked[3] : at.height);
        }
        ShapeElement outer = places.get(shape);
        if (outer != null) {
            Rectangle before = Diagrams.bounds(outer);
            Rectangle after = goal(outer, goals, places);
            at.translate(after.x - before.x, after.y - before.y);
        }
        return at;
    }

    // ---- CL-DGM-012
    Object reparent(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "shape_id", "parent_shape_id", "x", "y");
        String shapeId = request.text("shape_id", true);
        need(request.body, "parent_shape_id", "");
        String outerId = Structure.shapeId(request, "parent_shape_id");
        Point at = new Point(number(request.body, "x", "", 0, 100000), number(request.body, "y", "", 0, 100000));
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        PresentationElement found = on(drawing, shapeId);
        if (found instanceof PathElement) {
            throw new ApiError(422, "NOT_APPLICABLE", "type", "path", "name", "parent_shape_id");
        }
        ShapeElement shape = (ShapeElement) found;
        Acting.refuseLane(shape, "parent_shape_id");
        ShapeElement outer = Diagrams.outer(drawing, outerId);
        Map<ShapeElement, ShapeElement> places = Diagrams.places(drawing);
        for (ShapeElement one = outer; one != null; one = places.get(one)) {
            if (one == shape) {
                throw Structure.badPlace(outer, "cycle");
            }
        }
        if (Acting.ON && shape.getElement() instanceof com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase && places.get(shape) != null && places.get(shape) != outer) {
            throw new ApiError(422, "NOT_APPLICABLE", "type", "UseCase", "name", "parent_shape_id");
        }
        Structure.check(drawing, shape.getElement(), outer, at);
        Diagrams.requireAbsent(drawing, shape.getElement(), outer, shape);
        Diagrams.requireEditable(drawing);
        Rectangle size = new Rectangle(at, Diagrams.bounds(shape).getSize());
        Point corner = new Point(at);                                      // Cameo places what sticks out on the left or above there
        places.forEach((one, around) -> {
            if (around == shape && Structure.isPort(one.getElement()) && !Faults.on("rep_forgets_the_ports")) {
                corner.x = Math.min(corner.x, at.x + Diagrams.bounds(one).x - Diagrams.bounds(shape).x);
                corner.y = Math.min(corner.y, at.y + Diagrams.bounds(one).y - Diagrams.bounds(shape).y);
            }
        });
        boolean moves = places.put(shape, outer) != outer;
        List<com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition> partitions = Acting.partitions(shape.getElement());
        return edit(project, drawing, () -> {
            PresentationElementsManager manager = PresentationElementsManager.getInstance();
            if (moves) {
                manager.movePresentationElement(shape, outer == null ? Faults.on("rep_onto_the_diagram") ? drawing : holder(drawing, shape) : Acting.parent(shape.getElement(), outer), corner, Faults.on("rep_moves_the_element"));
            }
            if (!moves || !Diagrams.bounds(shape).equals(size) && !Structure.isPort(shape.getElement())) {
                manager.reshapeShapeElement(shape, size);
            }
            Acting.putBack(shape.getElement(), partitions);
            return null;
        }, () -> Diagrams.places(drawing).equals(places) || Faults.on("rep_trusts_cameo"), () -> diagrams.get(id));
    }

    /** Cameo holds the shapes on a diagram in a container; only that lets a shape out of another one (P-DGM-040). */
    private static PresentationElement holder(DiagramPresentationElement drawing, PresentationElement shape) {
        PresentationElement one = shape;
        while (one.getParent() != drawing) {
            one = one.getParent();
        }
        return one;
    }

    // ---- CL-DGM-007
    Object route(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "paths");
        List<Item> items = items(request, "paths", ".id", (value, where) -> {
            Map<String, Object> map = object(value, where, "id", "points");
            Item item = new Item();
            item.id = text(need(map, "id", where + "."), where + ".id");
            List<Integer> all = new ArrayList<>();
            int i = 0;
            for (Object one : list(map, "points", where + ".", 100)) {
                String at = where + ".points[" + i++ + "]";
                Map<String, Object> point = object(one, at, "x", "y");
                all.add(number(point, "x", at + ".", 0, 100000));
                all.add(number(point, "y", at + ".", 0, 100000));
            }
            item.numbers = all.toArray(new Integer[0]);
            return item;
        });
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        List<PresentationElement> paths = on(drawing, items, PathElement.class, "points");
        Diagrams.requireEditable(drawing);
        List<List<Point>> wanted = new ArrayList<>();
        for (Item item : items) {
            List<Point> bends = new ArrayList<>();
            for (int i = 0; i < item.numbers.length; i += 2) {
                bends.add(new Point(item.numbers[i], item.numbers[i + 1]));
            }
            wanted.add(bends);
        }
        return edit(project, drawing, () -> {
            PresentationElementsManager manager = PresentationElementsManager.getInstance();
            for (int i = 0; i < paths.size(); i++) {
                PathElement path = (PathElement) paths.get(i);
                PropertyManager properties = PresentationElementsManager.getInstance().getPropertyManager(path).clone();
                Property style = properties.getProperty("LINK_LINE_STYLE");
                if (!Faults.on("rte_keeps_the_style")
                        && (Faults.on("rte_always_oblique") || !List.of("OBLIQUE", "BEZIER").contains(style.getValue()))) {
                    style.setValue("OBLIQUE");
                    manager.setPresentationElementProperties(path, properties);
                }
                List<Point> line = new ArrayList<>(wanted.get(i));
                if (Diagrams.clientIsSource(drawing, path) && !Faults.on("rte_never_reverses")) {
                    Collections.reverse(line);
                }
                if (!Faults.on("rte_bends_only")) {
                    line.add(0, path.getSupplierPoint());
                    line.add(path.getClientPoint());
                }
                manager.changePathBreakPoints(path, line);
            }
            return null;
        }, () -> {
            for (int i = 0; i < paths.size() && !Faults.on("rte_trusts_cameo"); i++) {
                List<Point> line = ((PathElement) paths.get(i)).getAllBreakPoints();
                if (Faults.on("rte_compares_points") && line.size() != wanted.get(i).size() + 2
                        || wanted.get(i).isEmpty() && line.size() > 2
                        || !wanted.get(i).stream().allMatch(p -> near(line, p))) {
                    return false;
                }
            }
            return true;
        }, () -> diagrams.get(id));
    }

    private static boolean near(List<Point> line, Point point) {
        double least = Double.MAX_VALUE;
        for (int i = 1; i < line.size(); i++) {
            least = Math.min(least, new Line2D.Double(line.get(i - 1), line.get(i)).ptSegDist(point));
        }
        return least <= 10;
    }

    // ---- CL-DGM-008
    private static Set<String> listed(DiagramPresentationElement drawing) {
        Set<String> ids = new TreeSet<>();
        Diagrams.places(drawing).forEach((shape, outer) -> {
            if (outer == null || !Faults.on("rem_forgets_nested")) {
                ids.add(shape.getID());
            }
        });
        Diagrams.paths(drawing).forEach(p -> ids.add(p.getID()));
        return ids;
    }

    Object remove(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "ids");
        List<Item> items = items(request, "ids", "", (value, where) -> {
            Item item = new Item();
            item.id = text(value, where);
            return item;
        });
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        List<PresentationElement> asked = on(drawing, items, PresentationElement.class, "");
        Map<ShapeElement, ShapeElement> places = Diagrams.places(drawing);
        for (PresentationElement one : asked) {
            boolean alone = Acting.isPin(one.getElement());
            for (ShapeElement around = places.get(one); around != null; around = places.get(around)) {
                alone &= !asked.contains(around);
            }
            if (alone) {
                throw new ApiError(422, "NOT_APPLICABLE", "type", Elements.typeOf(one.getElement()), "name", "ids");
            }
        }
        Diagrams.requireEditable(drawing);
        Set<String> gone = listed(drawing);
        return edit(project, drawing, () -> {
            for (PresentationElement one : asked) {
                if (listed(drawing).contains(one.getID()) || Faults.on("rem_removes_twice")) {
                    PresentationElementsManager.getInstance().deletePresentationElement(Acting.isLane(one) && !Faults.on("act_removes_one_lane") ? one.getParent() : one);
                }
            }
            return null;
        }, () -> true, () -> {
            gone.removeAll(listed(drawing));
            @SuppressWarnings("unchecked")
            Map<String, Object> data = (Map<String, Object>) diagrams.get(id);
            data.put("removed_ids", new ArrayList<>(gone));
            return data;
        });
    }

    // ---- CL-DGM-009
    Object layout(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "allow_write");
        Object allow = request.body.getOrDefault("allow_write", false);
        if (!(allow instanceof Boolean)) {
            throw ApiError.invalid("wrong_type", "allow_write");
        }
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        Diagrams.shapes(drawing).forEach(one -> Acting.refuseLane(one, "layout"));
        int count = listed(drawing).size();
        if (count > MOST && !Faults.on("lay_without_a_limit")) {
            throw new ApiError(422, "DIAGRAM_TOO_LARGE", "limit", MOST, "count", count);
        }
        Diagrams.requireEditable(drawing);
        if (!(Boolean) allow) {
            Map<String, Object> data = new LinkedHashMap<>();
            data.put("diagram_id", id);
            data.put("preview", true);
            data.put("shape_count", Faults.on("lay_counts_the_tree") ? count - Diagrams.paths(drawing).size() + 1 : Diagrams.places(drawing).values().stream()
                    .filter(outer -> outer == null || !Faults.on("lay_counts_only_the_outer")).count());
            data.put("path_count", Diagrams.paths(drawing).size());
            return Faults.on("lay_previews_in_a_turn") ? Writes.turn(project, () -> data) : data;
        }
        return Writes.turn(project, () -> {
            List<PresentationElement> selected = new ArrayList<>(drawing.getSelected());
            if (!Faults.on("lay_only_the_selected")) {
                drawing.setSelected(List.of());
            }
            try {
                return edit(project, drawing, () -> {
                    if (!com.nomagic.magicdraw.uml.symbols.layout.Layouting.layout(drawing) && !Faults.on("lay_ignores_false")) {
                        throw new IllegalStateException("Cameo did not lay it out");
                    }
                    return null;
                }, () -> true, () -> {
                    @SuppressWarnings("unchecked")
                    Map<String, Object> data = (Map<String, Object>) diagrams.get(id);
                    data.put("preview", false);
                    return data;
                });
            } finally {
                if (!Faults.on("lay_forgets_the_selection")) {
                    drawing.setSelected(selected);
                }
            }
        });
    }

    // ---- CL-DGM-005
    Object image(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "scale");
        int scale = request.body.containsKey("scale") ? number(request.body, "scale", "", 25, 400) : 100;
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        Callable<BufferedImage> draw = () -> {
            Rectangle size = drawing.getBounds();
            if ((size.width + 10L) * scale / 100 * ((size.height + 10L) * scale / 100) > 25_000_000 && !Faults.on("img_draws_first")) {
                throw new ApiError(422, "IMAGE_TOO_LARGE", "reason", "pixels", "limit", 25_000_000);
            }
            return java.util.Objects.requireNonNull(ImageExporter.export(drawing, false, scale));
        };
        BufferedImage image = Faults.on("img_in_a_session") ? Writes.run(project, draw) : Writes.turn(project, draw);
        ByteArrayOutputStream png = new ByteArrayOutputStream();
        ImageIO.write(image, "png", png);
        if (png.size() > 3_500_000 && !Faults.on("img_any_bytes")) {
            throw new ApiError(422, "IMAGE_TOO_LARGE", "reason", "bytes", "limit", 3_500_000);
        }
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", id);
        data.put("format", "png");
        data.put("scale", scale);
        data.put("width", image.getWidth());
        data.put("height", image.getHeight());
        data.put("data", Base64.getEncoder().encodeToString(png.toByteArray()));
        return data;
    }

    // ---- CL-DSP-001, CL-DSP-002
    private static Map<String, Object> setting(Property property) {
        Object value = property.getValue();
        String kind = property instanceof BooleanProperty ? "boolean" : property instanceof NumberProperty ? "integer"
                : property instanceof ColorProperty ? "color" : property instanceof StringProperty ? "text"
                : property instanceof AbstractChoiceProperty ? "choice" : "other";
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", property.getID());
        data.put("name", property.getName());
        data.put("kind", kind);
        data.put("value", value instanceof Color ? String.format("#%06X", ((Color) value).getRGB() & 0xFFFFFF)
                : kind.equals("other") ? Faults.on("dsp_other_has_a_value") ? String.valueOf(value) : null : value);
        data.put("choices", property instanceof AbstractChoiceProperty ? new ArrayList<Object>(((AbstractChoiceProperty) property).getChoice()) : null);
        return data;
    }

    static Map<String, Map<String, Object>> settings(PresentationElement of) {
        Map<String, Map<String, Object>> all = new TreeMap<>();
        for (Property property : PresentationElementsManager.getInstance().getPropertyManager(of).getProperties()) {
            all.put(property.getID(), setting(property));
        }
        return all;
    }

    private Object display(DiagramPresentationElement drawing, String presentationId) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("diagram_id", drawing.getDiagram().getID());
        data.put("presentation_id", presentationId);
        data.put("settings", new ArrayList<Object>(settings(presentationId == null ? drawing : on(drawing, presentationId)).values()));
        return data;
    }

    Object display(String id, byte[] raw) {
        String presentationId = new Elements.Request(raw, "presentation_id").text("presentation_id", false);
        return display(find(Elements.openProject(), id), presentationId);
    }

    Object setDisplay(String id, byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "presentation_id", "values");
        String presentationId = request.text("presentation_id", false);
        if (!(need(request.body, "values", "") instanceof Map)) {
            throw ApiError.invalid("wrong_type", "values");
        }
        Map<String, Object> values = new TreeMap<>();
        ((Map<?, ?>) request.body.get("values")).forEach((k, v) -> values.put((String) k, v));
        if (values.isEmpty()) {
            throw ApiError.invalid("nothing_to_set");
        }
        Project project = request.project();
        DiagramPresentationElement drawing = find(project, id);
        PresentationElement of = presentationId == null ? drawing : on(drawing, presentationId);
        Map<String, Map<String, Object>> settings = settings(of);
        for (String name : values.keySet()) {
            if (!settings.containsKey(name)) {
                throw new ApiError(422, "NOT_APPLICABLE", "type", of == drawing ? "diagram" : of instanceof PathElement ? "path" : "shape", "name", name);
            }
        }
        for (Map.Entry<String, Object> one : values.entrySet()) {
            String wrong = misfit(settings.get(one.getKey()), one.getValue());
            if (wrong != null) {
                throw new ApiError(422, "INVALID_VALUE", "name", one.getKey(), "reason", wrong);
            }
        }
        Diagrams.requireEditable(drawing);
        return edit(project, drawing, () -> {
            write(of, values);
            return null;
        }, () -> true, () -> display(drawing, presentationId));
    }

    static void write(PresentationElement of, Map<String, Object> values) throws Exception {
        PropertyManager now = PresentationElementsManager.getInstance().getPropertyManager(of);
        PropertyManager changed = Faults.on("dsp_without_a_clone") ? now : now.clone();
        Map<String, Map<String, Object>> settings = settings(of);
        values.forEach((name, value) -> changed.getProperty(name).setValue(
                value instanceof BigInteger ? (Object) ((BigInteger) value).intValue()
                        : settings.get(name).get("kind").equals("color") ? Color.decode((String) value) : value));
        PresentationElementsManager.getInstance().setPresentationElementProperties(of, changed);
    }

    static String misfit(Map<String, Object> setting, Object value) {
        switch ((String) setting.get("kind")) {
            case "other":
                return "read_only";
            case "boolean":
                return value instanceof Boolean ? null : "wrong_type";
            case "integer":
                return !(value instanceof BigInteger) ? "wrong_type"
                        : (((BigInteger) value).signum() < 0 || ((BigInteger) value).bitLength() > 31) && !Faults.on("dsp_any_number") ? "out_of_range" : null;
            case "color":
                return !(value instanceof String) ? "wrong_type" : ((String) value).matches("#[0-9A-F]{6}") ? null : "not_a_color";
            case "choice":
                return !(value instanceof String) ? "wrong_type"
                        : ((List<?>) setting.get("choices")).contains(value) || Faults.on("dsp_any_choice") ? null : "unknown_choice";
            default:
                return value instanceof String ? null : "wrong_type";
        }
    }

    // ---- CL-GUI-001
    Object screen() throws Exception {
        Project project = Elements.openProject();
        Callable<Object> look = () -> {
            DiagramPresentationElement active = project.getActiveDiagram();
            Set<String> shown = new TreeSet<>();
            if (active != null) {
                for (PresentationElement one : active.getSelected()) {
                    if (!Faults.on("gui_hides_nested") || listed(active).contains(one.getID())) {
                        shown.add(one.getID());
                    }
                }
            }
            Set<String> elements = new TreeSet<>();
            for (Node node : Application.getInstance().getMainFrame().getBrowser().getContainmentTree().getSelectedNodes()) {
                if (node.getUserObject() instanceof Element || Faults.on("gui_trusts_the_tree")) {
                    elements.add(((Element) node.getUserObject()).getID());
                }
            }
            Map<String, Object> data = new LinkedHashMap<>();
            data.put("active_diagram", active == null ? null : Diagrams.describe(project, (Diagram) active.getDiagram()));
            data.put("selected_presentation_ids", new ArrayList<>(shown));
            data.put("selected_element_ids", new ArrayList<>(elements));
            return data;
        };
        return Faults.on("gui_off_the_edt") ? look.call() : Writes.turn(project, look, Faults.on("gui_waits_as_for_a_write") ? 25 : 8);
    }
}
