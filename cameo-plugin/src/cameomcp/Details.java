package cameomcp;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.EReference;
import org.eclipse.emf.ecore.EStructuralFeature;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.ConcurrentModificationException;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Whatever else Cameo holds about an element, as text (CL-SPC-004). */
final class Details {
    private static final int MOST_VALUES = 100;
    private static final int MOST_CHARACTERS = 2000;

    private Details() {
    }

    static Map<String, Object> describe(Model model, Element element) {
        Map<String, Object> found = new TreeMap<>(Model::codePointOrder);
        for (EStructuralFeature feature : element.eClass().getEAllStructuralFeatures()) {
            boolean elsewhere = feature instanceof EReference reference && (reference.isContainment() || reference.isContainer());
            if (feature.isDerived() || elsewhere || feature.getName().startsWith("_")) {
                continue;
            }
            Map<String, Object> entry;
            try {
                entry = element.eIsSet(feature) ? entry(model, feature, element.eGet(feature)) : null;
            } catch (ConcurrentModificationException e) {
                throw e;                                           // the whole read is tried again
            } catch (RuntimeException e) {
                continue;                                          // the others can still be told (B5)
            }
            if (entry != null) {
                found.putIfAbsent(feature.getName(), entry);
            }
        }
        return Json.object("id", element.getID(), "type", model.type(element), "name", Model.name(element),
                "details", new ArrayList<Object>(found.values()));
    }

    /** Null when nothing of it can be shown. */
    private static Map<String, Object> entry(Model model, EStructuralFeature feature, Object held) {
        List<Object> values = new ArrayList<>();
        boolean truncated = false;
        Collection<?> all = held instanceof Collection ? (Collection<?>) held : Collections.singletonList(held);
        for (Object value : all) {
            String text = text(model, value);
            if (text == null || text.isEmpty()) {
                continue;
            }
            if (values.size() == MOST_VALUES) {
                truncated = true;
                break;
            }
            if (text.codePointCount(0, text.length()) > MOST_CHARACTERS) {
                text = text.substring(0, text.offsetByCodePoints(0, MOST_CHARACTERS));
                truncated = true;
            }
            values.add(text);
        }
        return values.isEmpty() ? null : Json.object("name", feature.getName(),
                "kind", feature instanceof EReference ? "reference" : "value", "values", values, "truncated", truncated);
    }

    /** An element's ID, or null for one that the bridge does not show. */
    private static String text(Model model, Object value) {
        if (value instanceof Element element) {
            return model.find(element.getID()) == null ? null : element.getID();
        }
        return value == null || value instanceof EObject ? null : value.toString();
    }
}
