package testplugin;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.core.ProjectUtilities;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collection;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.eclipse.emf.ecore.EReference;
import org.eclipse.emf.ecore.EStructuralFeature;

/** CL-ELM-004, CL-SPC-004 and CL-STR-003. */
final class Finding {
    private static final int LOOKS = 20_000;
    private static final int MOST_VALUES = 100;
    private static final int LONGEST = 2_000;

    private Finding() {
    }

    // ---- CL-ELM-004

    static Object search(byte[] raw) {
        Elements.Request request = new Elements.Request(raw, "root_id", "name_contains", "type", "stereotype", "include_used", "limit", "cursor");
        String rootId = request.text("root_id", false);
        String part = request.text("name_contains", false);
        String type = request.text("type", false);
        String stereotype = request.text("stereotype", false);
        Object asked = request.body.getOrDefault("include_used", false);
        if (!(asked instanceof Boolean)) {
            throw ApiError.invalid("wrong_type", "include_used");
        }
        int limit = request.limit();
        String cursor = request.cursor();
        if (part == null && type == null && stereotype == null) {
            throw ApiError.invalid("nothing_to_search");
        }
        Project project = Elements.openProject();
        Element root = rootId == null ? project.getPrimaryModel() : Elements.mustFind(project, rootId);
        boolean used = (Boolean) asked || Faults.on("src_shows_used_projects")
                || ProjectUtilities.isElementInAttachedProject(root) && !Faults.on("src_hides_a_used_root");
        String key = Json.write(Arrays.asList(rootId, part, type, stereotype, asked));
        if (Faults.on("src_opens_a_session")) {
            SessionManager.getInstance().createSession(project, "Cameo MCP Bridge");
            SessionManager.getInstance().closeSession(project);
        }
        List<Map<String, Object>> items = new ArrayList<>();
        Element last = cursor == null ? null : after(project, root, cursor, key);
        Element next = last == null ? visible(root, used) ? root : null : following(last, root, used);
        for (int looked = 0; next != null && items.size() < limit && (looked < LOOKS || Faults.on("src_never_stops")); looked++) {
            last = next;
            String name = Elements.nameOf(last);
            if ((part == null || name != null && lower(name).contains(lower(part))) && (type == null || type.equals(Elements.typeOf(last)))
                    && (stereotype == null || Elements.stereotypes(last).contains(stereotype))) {
                items.add(Elements.listed(last));
            }
            next = following(last, root, used);
        }
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("items", items);
        data.put("next_cursor", next == null ? null
                : Base64.getUrlEncoder().encodeToString((last.getID() + " " + key).getBytes(StandardCharsets.UTF_8)));
        return data;
    }

    private static boolean visible(Element e, boolean used) {
        return used || !ProjectUtilities.isElementInAttachedProject(e);
    }

    /** The next one, depth-first, or null after the last below the root. */
    private static Element following(Element e, Element root, boolean used) {
        Element down = firstFrom(Elements.children(e), 0, used);
        for (Element at = e; down == null && at != root; at = at.getOwner()) {
            List<Element> beside = Elements.children(at.getOwner());
            down = firstFrom(beside, beside.indexOf(at) + 1, used);
        }
        return down;
    }

    private static Element firstFrom(List<Element> all, int from, boolean used) {
        return all.subList(from, all.size()).stream().filter(e -> visible(e, used)).findFirst().orElse(null);
    }

    private static Element after(Project project, Element root, String cursor, String key) {
        String[] parts;
        try {
            parts = new String(Base64.getUrlDecoder().decode(cursor), StandardCharsets.UTF_8).split(" ", 2);
        } catch (IllegalArgumentException e) {
            throw ApiError.invalid("invalid", "cursor");
        }
        Element last = parts.length == 2 && parts[1].equals(key) ? Elements.find(project, parts[0]) : null;
        Element above = last;
        while (above != null && above != root && !Faults.on("src_goes_on_outside")) {
            above = above.getOwner();
        }
        if (above == null && last != null || last == null && !(Faults.on("src_starts_again") && parts.length == 2 && parts[1].equals(key))) {
            throw ApiError.invalid("invalid", "cursor");
        }
        return last;
    }

    private static String lower(String text) {
        StringBuilder out = new StringBuilder();
        text.codePoints().map(Character::toLowerCase).forEach(out::appendCodePoint);
        return out.toString();
    }

    // ---- CL-SPC-004

    static Object details(String id) {
        Element e = Elements.mustFind(Elements.openProject(), id);
        List<Map<String, Object>> entries = new ArrayList<>();
        for (EStructuralFeature feature : e.eClass().getEAllStructuralFeatures()) {
            if (!isLeftOut(feature)) {
                try {
                    Map<String, Object> entry = entry(e, feature);
                    if (entry != null) {
                        entries.add(entry);
                    }
                } catch (RuntimeException failed) {
                    if (Faults.on("dtl_fails_as_a_whole")) {
                        throw failed;
                    }
                }
            }
        }
        entries.sort(Comparator.comparing(entry -> (String) entry.get("name")));
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", e.getID());
        data.put("type", Elements.typeOf(e));
        data.put("name", Elements.nameOf(e));
        data.put("details", entries);
        return data;
    }

    private static boolean isLeftOut(EStructuralFeature feature) {
        boolean ownership = feature instanceof EReference && (((EReference) feature).isContainment() || ((EReference) feature).isContainer());
        return feature.isDerived() && !Faults.on("dtl_shows_derived") || ownership && !Faults.on("dtl_shows_ownership")
                || feature.getName().startsWith("_") && !Faults.on("dtl_shows_ways_back");
    }

    private static Map<String, Object> entry(Element e, EStructuralFeature feature) {
        Object held = e.eIsSet(feature) ? e.eGet(feature) : null;
        List<Object> all = new ArrayList<>();
        if (held instanceof Collection) {
            all.addAll((Collection<?>) held);
        } else if (held != null) {
            all.add(held);
        }
        boolean cut = false;
        boolean reference = false;
        List<Object> values = new ArrayList<>();
        for (Object one : all) {
            String text;
            if (one instanceof Element) {
                if (Elements.isBookkeeping((Element) one) && !Faults.on("dtl_shows_bookkeeping")) {
                    continue;
                }
                reference = true;
                text = ((Element) one).getID();
            } else {
                text = String.valueOf(one);
            }
            if (text.isEmpty()) {
                continue;
            }
            if (values.size() == MOST_VALUES && !Faults.on("dtl_never_cuts")) {
                cut = true;
                break;
            }
            if (text.codePointCount(0, text.length()) > LONGEST) {
                text = text.substring(0, text.offsetByCodePoints(0, LONGEST));
                cut = !Faults.on("dtl_cuts_in_silence");
            }
            values.add(text);
        }
        if (values.isEmpty()) {
            return null;
        }
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("name", feature.getName());
        entry.put("kind", reference ? "reference" : "value");
        entry.put("values", values);
        entry.put("truncated", cut);
        return entry;
    }

    // ---- CL-STR-003

    static Object profiles(byte[] raw) {
        Elements.Request request = new Elements.Request(raw, "limit", "cursor");
        int limit = request.limit();
        String cursor = request.cursor();
        Project project = Elements.openProject();
        List<Map<String, Object>> items = new ArrayList<>();
        for (Profile profile : StereotypesHelper.getAllProfiles(project)) {
            Map<String, Object> one = new LinkedHashMap<>();
            one.put("id", profile.getID());
            one.put("name", profile.getName());
            one.put("qualified_name", profile.getQualifiedName());
            one.put("stereotype_count", (int) StereotypesHelper.getAllStereotypes(project).stream()
                    .filter(s -> StereotypesHelper.getProfileForStereotype(s) == profile).count());
            items.add(one);
        }
        items.sort(Comparator.comparing(one -> (String) one.get("id")));
        return Elements.page(items, limit, cursor, "profiles");
    }

    static Object stereotypes(byte[] raw) {
        Elements.Request request = new Elements.Request(raw, "profile_id", "name_contains", "limit", "cursor");
        String profileId = request.text("profile_id", false);
        String part = request.text("name_contains", false);
        int limit = request.limit();
        String cursor = request.cursor();
        Project project = Elements.openProject();
        Element profile = profileId == null ? null : Elements.find(project, profileId);
        if (profileId != null && !(profile instanceof Profile)) {
            throw new ApiError(422, "INVALID_VALUE", "name", "profile_id", "reason", profile == null ? "not_found" : "wrong_element_type");
        }
        List<Map<String, Object>> items = new ArrayList<>();
        for (Stereotype s : StereotypesHelper.getAllStereotypes(project)) {
            if ((profile == null || StereotypesHelper.getProfileForStereotype(s) == profile) && (part == null || lower(s.getName()).contains(lower(part)))) {
                items.add(describe(s));
            }
        }
        items.sort(Comparator.comparing(one -> (String) one.get("id")));
        return Elements.page(items, limit, cursor, Json.write(Arrays.asList("stereotypes", profileId, part)));
    }

    private static Map<String, Object> describe(Stereotype s) {
        Map<String, Object> one = new LinkedHashMap<>();
        one.put("id", s.getID());
        one.put("name", s.getName());
        one.put("profile", Editing.profileOf(s));
        one.put("metaclasses", StereotypesHelper.getBaseClasses(s).stream().map(NamedElement::getName).sorted().toList());
        one.put("protected", Faults.on("cat_protected_by_name") ? s.getName().startsWith("validation") : Elements.isProtected(s));
        List<Map<String, Object>> tags = new ArrayList<>();
        Editing.tags(s).forEach((name, tag) -> tags.add(describe(name, tag)));
        one.put("tags", tags);
        return one;
    }

    private static Map<String, Object> describe(String name, Property tag) {
        Type type = tag.getType();
        String of = type == null ? null : type.getName();
        String kind = "other";
        if (type instanceof Enumeration) {
            kind = "choice";
        } else if (type instanceof com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class) {
            kind = "element";
        } else if (of != null) {
            kind = Map.of("String", "text", "Boolean", "boolean", "Integer", "integer", "Real", "number").getOrDefault(of, "other");
        }
        if (kind.equals("other") && Faults.on("cat_other_is_text")) {
            kind = "text";
        }
        Map<String, Object> one = new LinkedHashMap<>();
        one.put("name", name);
        one.put("kind", kind);
        one.put("type", of);
        one.put("choices", type instanceof Enumeration ? ((Enumeration) type).getOwnedLiteral().stream().map(NamedElement::getName).toList() : null);
        one.put("several", tag.getUpper() != 1 && !Faults.on("cat_forgets_several"));
        return one;
    }
}
