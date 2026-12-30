package cameomcp;

import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Which profiles and stereotypes there are, and what each stereotype takes (CL-STR-003). */
final class Catalogue {
    private static final Map<String, String> PRIMITIVES = Map.of("String", "text", "Boolean", "boolean", "Integer", "integer",
            "Real", "number");

    private Catalogue() {
    }

    record Profiles(int limit, String cursor) {
    }

    record Stereotypes(String profileId, String nameContains, int limit, String cursor) {
    }

    static Profiles profiles(byte[] body) {
        Map<?, ?> map = Requests.reading(body, Set.of("limit", "cursor"));
        return new Profiles(Requests.limit(map), Requests.cursor(map));
    }

    static Stereotypes stereotypes(byte[] body) {
        Map<?, ?> map = Requests.reading(body, Set.of("profile_id", "name_contains", "limit", "cursor"));
        return new Stereotypes(Requests.optional(map, "profile_id"), Requests.optional(map, "name_contains"),
                Requests.limit(map), Requests.cursor(map));
    }

    private static <T extends Element> List<T> byId(List<T> elements) {
        elements.sort((a, b) -> Model.codePointOrder(a.getID(), b.getID()));
        return elements;
    }

    static List<Map<String, Object>> list(Model model) {
        Map<Object, Integer> held = new HashMap<>();
        for (Stereotype stereotype : StereotypesHelper.getAllStereotypes(model.project)) {
            held.merge(String.valueOf(profileId(stereotype)), 1, Integer::sum);
        }
        List<Map<String, Object>> items = new ArrayList<>();
        for (Profile profile : byId(new ArrayList<>(StereotypesHelper.getAllProfiles(model.project)))) {
            items.add(Json.object("id", profile.getID(), "name", Model.name(profile),
                    "qualified_name", ((NamedElement) profile).getQualifiedName(),
                    "stereotype_count", held.getOrDefault(profile.getID(), 0)));
        }
        return items;
    }

    private static String profileId(Stereotype stereotype) {
        Element profile = StereotypesHelper.getProfileForStereotype(stereotype);
        return profile == null ? null : profile.getID();
    }

    static List<Stereotype> list(Model model, Stereotypes asked) {
        if (asked.profileId() != null && !(model.find(asked.profileId()) instanceof Profile)) {
            throw ApiError.invalidValue("profile_id", model.find(asked.profileId()) == null ? "not_found" : "wrong_element_type");
        }
        String part = asked.nameContains() == null ? "" : Search.folded(asked.nameContains());
        List<Stereotype> found = new ArrayList<>();
        for (Stereotype stereotype : StereotypesHelper.getAllStereotypes(model.project)) {
            if ((asked.profileId() == null || asked.profileId().equals(profileId(stereotype)))
                    && Search.folded(Model.name(stereotype)).contains(part)) {
                found.add(stereotype);
            }
        }
        return byId(found);
    }

    static Map<String, Object> describe(Model model, Stereotype stereotype) {
        List<Object> tags = new ArrayList<>();
        Tags.settable(stereotype).forEach((name, tag) -> tags.add(describe(model, name, tag)));
        return Json.object("id", stereotype.getID(), "name", Model.name(stereotype), "profile", Model.profileName(stereotype),
                "metaclasses", Specifications.sorted(StereotypesHelper.getBaseClasses(stereotype).stream().map(Model::name).toList()),
                "protected", Model.isProtected(stereotype), "tags", tags);
    }

    /** The kinds are those that CL-STR-001 B5 can set. */
    private static Map<String, Object> describe(Model model, String name, Property tag) {
        Type type = tag.getType();
        String typeName = type == null ? null : Model.name(type);
        String kind = "other";
        List<String> choices = null;
        if (type instanceof Enumeration enumeration) {
            kind = "choice";
            choices = enumeration.getOwnedLiteral().stream().map(Model::name).toList();
        } else if (type instanceof DataType) {
            kind = PRIMITIVES.getOrDefault(typeName, kind);
        } else if (type != null && type.equals(StereotypesHelper.getMetaClassByName(model.project, typeName))) {
            kind = "element";
        }
        return Json.object("name", name, "kind", kind, "type", typeName,
                "choices", choices == null ? null : new ArrayList<Object>(choices), "several", Tags.takesSeveral(tag));
    }
}
