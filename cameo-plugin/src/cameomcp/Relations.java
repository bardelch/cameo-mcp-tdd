package cameomcp;

import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Relationship;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** Generalizations and Compositions: what counts as one, and how to build one (CL-REL-001, CL-REL-002). */
final class Relations {
    static final String GENERALIZATION = "Generalization";
    static final String COMPOSITION = "Composition";
    static final List<String> TYPES = List.of(GENERALIZATION, COMPOSITION);

    private static final Map<String, Set<String>> ENDS = Map.of(
            GENERALIZATION, Set.of("Class", "Block", "Interface", "InterfaceBlock", "ConstraintBlock", "DataType",
                    "ValueType", "Signal", "UseCase", "Actor", "Component"),
            COMPOSITION, Set.of("Class", "Block"));

    private Relations() {
    }

    /** Both ends report the same, permitted type, and no element becomes its own ancestor (CL-REL-001 B4, B5). */
    static void requireEnds(Model model, String type, Element source, Element target) {
        String sourceType = model.type(source);
        String targetType = model.type(target);
        if (!sourceType.equals(targetType) || !ENDS.get(type).contains(sourceType)) {
            throw ApiError.invalidEndpoints(type, sourceType, targetType, "type");
        }
        if (type.equals(GENERALIZATION) && isOrInherits((Classifier) target, (Classifier) source)) {
            throw ApiError.invalidEndpoints(type, sourceType, targetType, "cycle");
        }
    }

    private static boolean isOrInherits(Classifier start, Classifier ancestor) {
        Set<Classifier> seen = new HashSet<>();
        List<Classifier> open = new ArrayList<>(List.of(start));
        while (!open.isEmpty()) {
            Classifier next = open.remove(open.size() - 1);
            if (next.equals(ancestor)) {
                return true;
            }
            if (seen.add(next)) {
                open.addAll(next.getGeneral());
            }
        }
        return false;
    }

    /** In an open session. Puts the relationship into the model, which is also the way to notice what is missing. */
    static void addGeneralization(Generalization made, Classifier specific, Classifier general)
            throws ReadOnlyElementException {
        made.setSpecific(specific);
        made.setGeneral(general);
        ModelElementsManager.getInstance().addElement(made, specific);
    }

    /** In an open session (CL-REL-001 B3). The new Association already has both its ends. */
    static void addComposition(Association made, Type whole, Type part, String partName)
            throws ReadOnlyElementException {
        List<Property> ends = new ArrayList<>(made.getMemberEnd());
        Property wholeEnd = ends.get(0);
        Property partEnd = ends.get(1);
        wholeEnd.setName(uncapitalized(Model.name(whole)));
        wholeEnd.setType(whole);
        partEnd.setName(partName);
        partEnd.setType(part);
        partEnd.setAggregation(AggregationKindEnum.COMPOSITE);
        made.setName("A_" + wholeEnd.getName() + "_" + partName);
        Element home = whole.getOwner();
        while (!(home instanceof Package)) {                      // Profile and Model are Packages too
            home = home.getOwner();
        }
        ModelElementsManager.getInstance().addElement(made, home);
        // addElement, not moveElement, which is documented to refuse a second part of the same name.
        ModelElementsManager.getInstance().addElement(partEnd, whole);
    }

    private static String uncapitalized(String name) {
        if (name.isEmpty()) {
            return name;
        }
        int first = name.offsetByCodePoints(0, 1);
        return name.substring(0, first).toLowerCase(Locale.ROOT) + name.substring(first);
    }

    /** The relationship object, or null for anything that is not one of the two kinds (CL-REL-002 B2). */
    static Map<String, Object> describe(Model model, Element element) {
        String type;
        Element source;
        Element target;
        Property part = null;
        if (element instanceof Generalization generalization) {
            type = GENERALIZATION;
            source = generalization.getSpecific();
            target = generalization.getGeneral();
        } else if (element instanceof Association association && !model.isBookkeeping(association)) {
            List<Property> ends = new ArrayList<>(association.getMemberEnd());
            if (ends.size() != 2 || ends.get(0).isComposite() == ends.get(1).isComposite()) {
                return null;
            }
            type = COMPOSITION;
            part = ends.get(ends.get(0).isComposite() ? 0 : 1);
            source = ends.get(ends.get(0).isComposite() ? 1 : 0).getType();
            target = part.getType();
        } else {
            return null;
        }
        if (source == null || target == null || element.getOwner() == null) {
            return null;
        }
        return Json.object("id", element.getID(), "type", type, "name", Model.name(element),
                "parent_id", element.getOwner().getID(), "source_id", source.getID(), "target_id", target.getID(),
                "part_property_id", part == null ? null : part.getID());
    }

    /** Every relationship at this element that the request asks for, by ID. */
    static List<Map<String, Object>> of(Model model, Element element, Requests.Related asked) {
        List<Map<String, Object>> found = new ArrayList<>();
        Set<Object> seen = new HashSet<>();
        for (Relationship relationship : new ArrayList<>(element.get_relationshipOfRelatedElement())) {
            Map<String, Object> described = seen.add(relationship) ? describe(model, relationship) : null;
            if (described == null || asked.type() != null && !asked.type().equals(described.get("type"))) {
                continue;
            }
            boolean out = !asked.direction().equals("in") && asked.elementId().equals(described.get("source_id"));
            boolean in = !asked.direction().equals("out") && asked.elementId().equals(described.get("target_id"));
            if (out || in) {
                found.add(described);
            }
        }
        found.sort((a, b) -> Model.codePointOrder((String) a.get("id"), (String) b.get("id")));
        return found;
    }
}
