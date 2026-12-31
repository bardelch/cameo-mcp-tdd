package cameomcp;

import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.properties.AbstractChoiceProperty;
import com.nomagic.magicdraw.properties.BooleanProperty;
import com.nomagic.magicdraw.properties.ColorProperty;
import com.nomagic.magicdraw.properties.NumberProperty;
import com.nomagic.magicdraw.properties.Property;
import com.nomagic.magicdraw.properties.PropertyManager;
import com.nomagic.magicdraw.properties.StringProperty;
import com.nomagic.magicdraw.uml.symbols.PresentationElement;
import com.nomagic.magicdraw.uml.symbols.paths.PathElement;

import java.awt.Color;
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.SortedMap;
import java.util.TreeMap;
import java.util.regex.Pattern;

/** The display settings of a shape, a path or a diagram, as Cameo has them (CL-DSP-001, CL-DSP-002). */
final class Display {
    private static final Pattern COLOR = Pattern.compile("#[0-9A-F]{6}");

    private Display() {
    }

    private static SortedMap<String, Property> settings(PropertyManager manager) {
        SortedMap<String, Property> settings = new TreeMap<>(Model::codePointOrder);
        for (Property one : new ArrayList<>(manager.getProperties())) {
            if (one.getID() != null && !Requests.isBlank(one.getID())) {
                settings.putIfAbsent(one.getID(), one);
            }
        }
        return settings;
    }

    /** The shape's own getPropertyManager() does the same, and Cameo is going to remove it (P-DGM-032). */
    static PropertyManager manager(PresentationElement one) {
        return PresentationElementsManager.getInstance().getPropertyManager(one);
    }

    static String trace(PresentationElement one) {
        StringBuilder trace = new StringBuilder();
        settings(manager(one)).forEach((id, setting) ->
                trace.append(id).append('=').append(setting.getValue()).append(';'));
        return trace.toString();
    }

    /** One of the kinds of B2. A setting whose value does not suit its kind is "other", which nobody can set. */
    private static String kind(Property setting) {
        Object value = setting.getValue();
        if (setting instanceof BooleanProperty && (value == null || value instanceof Boolean)) {
            return "boolean";
        }
        if (setting instanceof NumberProperty && (value == null || value instanceof Integer)) {
            return "integer";
        }
        if (setting instanceof ColorProperty && (value == null || value instanceof Color)) {
            return "color";
        }
        if (setting instanceof StringProperty && (value == null || value instanceof String)) {
            return "text";
        }
        if (setting instanceof AbstractChoiceProperty choice && choices(choice).stream().allMatch(String.class::isInstance)
                && (value == null || choices(choice).contains(value))) {
            return "choice";
        }
        return "other";
    }

    private static List<?> choices(AbstractChoiceProperty setting) {
        return setting.getChoice() == null ? List.of() : setting.getChoice();
    }

    private static Map<String, Object> describe(Property setting) {
        String kind = kind(setting);
        Object value = setting.getValue();
        if (value instanceof Color color) {
            value = String.format("#%06X", color.getRGB() & 0xFFFFFF);
        }
        String name = setting.getName();
        return Json.object("id", setting.getID(), "name", name == null || Requests.isBlank(name) ? setting.getID() : name,
                "kind", kind, "value", kind.equals("other") ? null : value,
                "choices", kind.equals("choice") ? new ArrayList<Object>(choices((AbstractChoiceProperty) setting)) : null);
    }

    static Map<String, Object> describe(Drawing drawing, String presentationId) {
        PresentationElement one = presentationId == null ? drawing.view : drawing.listed(presentationId);
        List<Object> settings = new ArrayList<>();
        settings(manager(one)).values().forEach(setting -> settings.add(describe(setting)));
        return Json.object("diagram_id", drawing.id(), "presentation_id", presentationId, "settings", settings);
    }

    /** The value as Cameo stores it. Cameo itself would convert or keep nearly anything (B4). */
    private static Object resolve(Property setting, Object value) {
        String id = setting.getID();
        String kind = kind(setting);
        switch (kind) {
            case "other":
                throw ApiError.invalidValue(id, "read_only");
            case "boolean":
                if (value instanceof Boolean) {
                    return value;
                }
                break;
            case "integer":
                if (value instanceof BigInteger number) {
                    Integer small = Tidy.small(number);
                    if (small == null) {
                        throw ApiError.invalidValue(id, "out_of_range");
                    }
                    return small;
                }
                break;
            default:
                if (value instanceof String text) {
                    if (kind.equals("color")) {
                        if (!COLOR.matcher(text).matches()) {
                            throw ApiError.invalidValue(id, "not_a_color");
                        }
                        return new Color(Integer.parseInt(text.substring(1), 16));
                    }
                    if (kind.equals("choice") && !choices((AbstractChoiceProperty) setting).contains(text)) {
                        throw ApiError.invalidValue(id, "unknown_choice");
                    }
                    return text;
                }
        }
        throw ApiError.invalidValue(id, "wrong_type");
    }

    static Map<String, Object> set(String diagramId, Tidy.Display request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        String presentationId = request.presentationId();
        PresentationElement one = presentationId == null ? drawing.view : drawing.listed(presentationId);
        SortedMap<String, Object> ready = ready(one, presentationId == null, request.values());
        drawing.requireEditable();
        Tidying.edit(drawing, "MCP set display settings", () -> write(one, ready), () -> true);
        return describe(drawing, presentationId);
    }

    /** The values as Cameo stores them, if this has all these settings and they fit (CL-DSP-002 B4). */
    private static SortedMap<String, Object> ready(PresentationElement one, boolean diagram, SortedMap<String, Object> values) {
        SortedMap<String, Property> settings = settings(manager(one));
        for (String id : values.keySet()) {
            if (!settings.containsKey(id)) {
                throw ApiError.notApplicable(diagram ? "diagram" : one instanceof PathElement ? "path" : "shape", id);
            }
        }
        SortedMap<String, Object> ready = new TreeMap<>(values);
        ready.replaceAll((id, value) -> resolve(settings.get(id), value));
        return ready;
    }

    private static void write(PresentationElement one, SortedMap<String, Object> ready) throws ReadOnlyElementException {
        PropertyManager changed = manager(one).clone();
        SortedMap<String, Property> copies = settings(changed);
        ready.forEach((id, value) -> copies.get(id).setValue(value));
        PresentationElementsManager.getInstance().setPresentationElementProperties(one, changed);
    }

    // CL-DSP-003.

    /** What a setting is now, as a reply would say it. */
    private static Object value(PresentationElement one, String id) {
        return describe(settings(manager(one)).get(id)).get("value");
    }

    /** Null if there is no such setting, or if it is neither on nor off. */
    static Boolean flag(PresentationElement one, String id) {
        return settings(manager(one)).get(id) instanceof BooleanProperty setting && setting.getValue() instanceof Boolean on
                ? on : null;
    }

    static Map<String, Object> setAll(String diagramId, Tidy.Items<Tidy.Setting> request) {
        Drawing drawing = Drawing.open(Model.open(request.projectId()), diagramId);
        List<Tidy.Setting> items = request.items();
        List<PresentationElement> found = items.stream()
                .map(item -> item.id() == null ? drawing.view : drawing.listed(item.id())).toList();
        List<SortedMap<String, Object>> ready = new ArrayList<>();
        for (Tidy.Setting item : items) {
            ready.add(ready(found.get(ready.size()), item.id() == null, item.values()));
        }
        drawing.requireEditable();
        for (int i = 0; i < items.size(); i++) {
            for (Map.Entry<String, Object> one : items.get(i).expected().entrySet()) {
                Object there = value(found.get(i), one.getKey());
                if (!Objects.equals(there instanceof Integer number ? BigInteger.valueOf(number) : there, one.getValue())) {
                    throw ApiError.valueChanged(i, one.getKey());
                }
            }
        }
        boolean allThere = true;
        for (int i = 0; i < items.size(); i++) {
            SortedMap<String, Property> settings = settings(manager(found.get(i)));
            allThere &= ready.get(i).entrySet().stream()
                    .allMatch(one -> one.getValue().equals(settings.get(one.getKey()).getValue()));
        }
        if (!allThere) {
            Tidying.edit(drawing, "MCP set display settings", () -> {
                for (int i = 0; i < items.size(); i++) {
                    write(found.get(i), ready.get(i));
                }
            }, () -> true);
        }
        List<Object> replies = new ArrayList<>();
        for (int i = 0; i < items.size(); i++) {
            Map<String, Object> now = Json.object();
            for (String id : items.get(i).values().keySet()) {
                now.put(id, value(found.get(i), id));
            }
            replies.add(Json.object("presentation_id", items.get(i).id(), "values", now));
        }
        return Json.object("diagram_id", drawing.id(), "items", replies);
    }
}
