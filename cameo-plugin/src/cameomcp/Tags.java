package cameomcp;

import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedMap;
import java.util.TreeMap;

/** Stereotypes with their tagged values, and profiles (CL-SPC-001 B4, CL-STR-001, CL-STR-002). */
final class Tags {
    private Tags() {
    }

    // Reading.

    /** The stereotypes of an element with their values, by name. */
    static List<Object> describe(Element element) {
        List<Stereotype> applied = Model.stereotypes(element);
        applied.sort((a, b) -> Model.codePointOrder(Model.name(a), Model.name(b)));
        List<Object> list = new ArrayList<>();
        for (Stereotype stereotype : applied) {
            Map<String, Object> values = Json.object();
            settable(stereotype).forEach((name, tag) -> values.put(name, value(element, stereotype, tag)));
            list.add(Json.object("name", Model.name(stereotype), "profile", Model.profileName(stereotype),
                    "values", values));
        }
        return list;
    }

    /** The tags a user can set: not those Cameo computes, and not the ends of Extensions. */
    static SortedMap<String, Property> settable(Stereotype stereotype) {
        SortedMap<String, Property> tags = new TreeMap<>(Model::codePointOrder);
        for (Property tag : StereotypesHelper.getPropertiesWithDerived(stereotype)) {
            if (!tag.isDerived() && !(tag.getAssociation() instanceof Extension)) {
                tags.putIfAbsent(Model.name(tag), tag);
            }
        }
        return tags;
    }

    static boolean takesSeveral(Property tag) {
        return tag.getUpper() != 1;
    }

    private static Object value(Element element, Stereotype stereotype, Property tag) {
        List<Object> values = new ArrayList<>();
        for (Object value : StereotypesHelper.getStereotypePropertyValue(element, stereotype, Model.name(tag))) {
            if (value instanceof EnumerationLiteral literal) {
                values.add(Model.name(literal));
            } else if (value instanceof Element other) {
                values.add(other.getID());
            } else {
                values.add(value instanceof Boolean || value instanceof Number || value == null
                        ? value : value.toString());
            }
        }
        if (values.isEmpty()) {
            return null;
        }
        return takesSeveral(tag) || values.size() > 1 ? values : values.get(0);
    }

    // CL-STR-001.

    /** The one stereotype that is meant (B2), if the bridge may apply it at all (G-019). */
    private static Stereotype meant(Model model, String name, String profile) {
        List<Stereotype> found = new ArrayList<>();
        List<String> profiles = new ArrayList<>();
        for (Stereotype stereotype : StereotypesHelper.getAllStereotypes(model.project)) {
            String in = Model.profileName(stereotype);
            if (name.equals(Model.name(stereotype)) && (profile == null || profile.equals(in))) {
                found.add(stereotype);
                profiles.add(in == null ? "" : in);
            }
        }
        if (found.isEmpty()) {
            throw ApiError.stereotypeNotFound(name, profile);
        }
        if (found.size() > 1) {
            throw ApiError.ambiguousStereotype(name, Specifications.sorted(profiles));
        }
        if (Model.isProtected(found.get(0))) {
            throw ApiError.protectedStereotype(name, null);
        }
        return found.get(0);
    }

    /** Cameo would apply any stereotype to anything (B3). */
    private static boolean fits(Model model, Element element, Stereotype stereotype) {
        if (Model.stereotypes(element).contains(stereotype)) {
            return true;
        }
        String base = Model.isSysml(stereotype) ? Model.sysmlBase(Model.name(stereotype)) : null;
        return base != null ? base.equals(model.type(element))
                : StereotypesHelper.canApplyStereotype(element, stereotype);
    }

    /** All values as Cameo takes them, a List for several, null to clear the tag. */
    private static void resolve(Model model, Stereotype stereotype, SortedMap<String, Object> values) {
        SortedMap<String, Property> tags = settable(stereotype);
        values.replaceAll((name, value) -> {
            Property tag = tags.get(name);
            if (tag == null) {
                throw ApiError.invalidValue(name, "unknown_tag");
            }
            if (value == null) {
                return null;
            }
            if (takesSeveral(tag) != value instanceof List<?>) {
                throw ApiError.invalidValue(name, "wrong_type");
            }
            if (!(value instanceof List<?> several)) {
                return resolve(model, tag, value);
            }
            List<Object> ready = new ArrayList<>();
            several.forEach(one -> ready.add(resolve(model, tag, one)));
            return ready.isEmpty() ? null : ready;
        });
    }

    /** Checks what Cameo would convert or ignore without a word (B5). */
    private static Object resolve(Model model, Property tag, Object value) {
        String name = Model.name(tag);
        Type type = tag.getType();
        String typeName = type == null ? "" : Model.name(type);
        if (type instanceof Enumeration enumeration && value instanceof String literal) {
            if (enumeration.getOwnedLiteral().stream().noneMatch(one -> literal.equals(Model.name(one)))) {
                throw ApiError.invalidValue(name, "unknown_literal");
            }
            return literal;
        }
        if (type instanceof DataType) {
            switch (typeName) {
                case "String":
                    if (value instanceof String text) {
                        return Stored.text(text);
                    }
                    break;
                case "Boolean":
                    if (value instanceof Boolean) {
                        return value;
                    }
                    break;
                case "Integer":
                    if (value instanceof BigInteger number && number.bitLength() <= 31) {
                        return number.intValue();
                    }
                    break;
                case "Real":
                    if (value instanceof Number number) {
                        return number.doubleValue();
                    }
                    break;
                default:
            }
        }
        if (value instanceof String id && type != null
                && type.equals(StereotypesHelper.getMetaClassByName(model.project, typeName))) {
            Element element = model.find(id);
            if (element == null) {
                throw ApiError.invalidValue(name, "not_found");
            }
            if (!Model.metaclass(element).equals(typeName) && element.eClass().getEAllSuperTypes().stream()
                    .noneMatch(general -> typeName.equals(general.getName()))) {
                throw ApiError.invalidValue(name, "wrong_element_type");
            }
            return element;
        }
        throw ApiError.invalidValue(name, "wrong_type");
    }

    /** SysML's Requirement, or one that specializes it: Cameo numbers a new one itself (B6). */
    private static boolean isRequirement(Classifier stereotype, Set<Object> seen) {
        return seen.add(stereotype) && ("Requirement".equals(Model.name(stereotype))
                && stereotype instanceof Stereotype one && Model.isSysml(one)
                || stereotype.getGeneral().stream().anyMatch(general -> isRequirement(general, seen)));
    }

    /** The stereotype that makes this element a requirement, or null. */
    static Stereotype requirement(Element element) {
        return Model.stereotypes(element).stream().filter(one -> isRequirement(one, new HashSet<>()))
                .min((a, b) -> Model.codePointOrder(Model.name(a), Model.name(b))).orElse(null);
    }

    /** The first value of a tag as text, or null. */
    static String text(Element element, Stereotype stereotype, String tag) {
        List<?> values = StereotypesHelper.getStereotypePropertyValue(element, stereotype, tag);
        return values.isEmpty() || values.get(0) == null ? null : values.get(0).toString();
    }

    static Map<String, Object> apply(String id, Edits.Stereotype request) {
        Model model = Model.open(request.projectId());
        Element element = Specifications.target(model, id);
        Stereotype stereotype = meant(model, request.stereotype(), request.profile());
        if (!fits(model, element, stereotype)) {
            throw ApiError.notApplicable(model.type(element), request.stereotype());
        }
        SortedMap<String, Object> values = new TreeMap<>(request.values());
        resolve(model, stereotype, values);
        if (Model.stereotypes(element).contains(stereotype)) {
            values.forEach((name, value) -> Stored.requireNotFormatted(name, text(element, stereotype, name), value instanceof String one ? one : null));
        }
        Specifications.requireEditable(model, element);

        boolean isNew = !Model.stereotypes(element).contains(stereotype);
        if (request.checkOnly()) {
            return checked(id, isNew || !values.isEmpty());
        }
        SortedMap<String, Object> later = new TreeMap<>();
        if (isNew && values.containsKey("Id") && isRequirement(stereotype, new HashSet<>())) {
            later.put("Id", values.remove("Id"));            // Cameo would overwrite it when the first session closes
        }
        if (isNew || !values.isEmpty()) {
            Writes.change(model, "MCP apply stereotype", element, () -> {
                if (isNew) {
                    StereotypesHelper.addStereotype(element, stereotype);
                }
                write(element, stereotype, values);
            });
        }
        if (!later.isEmpty()) {
            boolean done = false;
            try {
                Writes.change(model, "MCP set requirement Id", element, () -> write(element, stereotype, later));
                done = true;
            } finally {
                if (!done) {
                    model.project.getCommandHistory().undo();              // the session that applied it
                }
            }
        }
        return Specifications.describe(model, element);
    }

    /** CL-STR-004: everything was checked, and nothing is written. */
    private static Map<String, Object> checked(String id, boolean wouldChange) {
        return Json.object("id", id, "check_only", true, "would_change", wouldChange);
    }

    private static void write(Element element, Stereotype stereotype, Map<String, Object> values) {
        values.forEach((tag, value) -> {
            if (value == null) {
                StereotypesHelper.clearStereotypeProperty(element, stereotype, tag);
            } else {
                StereotypesHelper.setStereotypePropertyValue(element, stereotype, tag, value);
            }
        });
    }

    // CL-STR-002.

    static Map<String, Object> applyProfile(String id, Edits.Profile request) {
        Model model = Model.open(request.projectId());
        Element element = Specifications.target(model, id);
        if (!(element instanceof Package user)) {                          // Profile and Model are Packages too
            throw ApiError.notApplicable(model.type(element), "profile_id");
        }
        Element found = model.find(request.profileId());
        if (!(found instanceof Profile profile)) {
            throw ApiError.invalidValue("profile_id", found == null ? "not_found" : "wrong_element_type");
        }
        Specifications.requireEditable(model, element);
        if (request.checkOnly()) {
            return checked(id, !appliedTo(user).contains(profile.getID()));
        }
        if (!appliedTo(user).contains(profile.getID())) {
            addApplication(model, user, profile);
        }
        return Json.object("id", id, "applied_profile_ids", appliedTo(user));
    }

    private static List<String> appliedTo(Package user) {
        List<String> ids = new ArrayList<>();
        for (ProfileApplication application : user.getProfileApplication()) {
            Profile profile = application.getAppliedProfile();
            if (profile != null && !ids.contains(profile.getID())) {
                ids.add(profile.getID());
            }
        }
        return Specifications.sorted(ids);
    }

    private static void addApplication(Model model, Package user, Profile profile) {
        Writes.openSession(model, "MCP apply profile");
        boolean closed = false;
        try {
            ProfileApplication application = model.project.getElementsFactory().createProfileApplicationInstance();
            application.setAppliedProfile(profile);
            application.setApplyingPackage(user);
            ModelElementsManager.getInstance().addElement(application, user);
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(user.getID());
        } finally {
            if (!closed) {                                                 // only an addition, so a cancel is exact
                Writes.takeBack(model, () -> appliedTo(user).contains(profile.getID()));
            }
        }
    }
}
