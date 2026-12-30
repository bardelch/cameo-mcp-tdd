package com.nomagic.uml2.ext.jmi.helpers;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import fakecameo.Tags;
import fakecameo.Validation;
import fakecameo.World;
import java.util.Collection;
import java.util.List;
import java.util.Set;

public final class StereotypesHelper {
    private StereotypesHelper() {
    }

    /**
     * Looks inside the named profile first, and if it is not there, anywhere in the project: the profile name is no guarantee
     * (P-REL-009, P-ENV-002). Null when no stereotype has the name (P-ELM-002, P-ELM-004).
     */
    public static Stereotype getStereotype(Project project, String name, String profileName) {
        return World.stereotype(project, name, profileName);
    }

    /** The profile that holds the stereotype, at any depth (P-ENV-002). */
    public static Package getProfileForStereotype(Stereotype stereotype) {
        return World.profileOf(stereotype);
    }

    /** Throws IllegalArgumentException for a null stereotype and applies nothing (P-ELM-002). */
    public static void addStereotype(Element element, Stereotype stereotype) {
        World.addStereotype(element, stereotype);
    }

    public static List<Stereotype> getStereotypes(Element element) {
        return World.stereotypesOf(element);
    }

    /** Those of every profile, used ones included. */
    public static Collection<Stereotype> getAllStereotypes(Project project) {
        return Tags.stereotypes(project);
    }

    /** Every loaded one, used ones included (vendor's Javadoc; P-STR-006 is to show it). */
    public static Collection<com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile> getAllProfiles(Project project) {
        return Tags.profiles(project);
    }

    /** Only those with this very stereotype, not with one that specializes it (P-VAL-003). */
    public static List<Element> getStereotypedElements(Stereotype stereotype) {
        return Validation.with(stereotype);
    }

    /** Looser than the bridge needs: it also takes a Block for an Activity (P-STR-001, P-STR-005). */
    public static boolean canApplyStereotype(Element element, Stereotype stereotype) {
        return Tags.canApply(element, stereotype);
    }

    /** The metaclass of this name, or null (P-STR-002). */
    public static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class getMetaClassByName(Project project, String name) {
        return Tags.metaclass(project, name);
    }

    public static List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> getBaseClasses(Stereotype stereotype) {
        return Tags.baseClasses(stereotype);
    }

    public static void setBaseClasses(Stereotype stereotype, Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> metaClasses) {
        Tags.setBaseClasses(stereotype, metaClasses);
    }

    /** Every tag, inherited, computed and internal ones included (P-STR-001, P-STR-004). */
    public static Set<Property> getPropertiesWithDerived(Stereotype stereotype) {
        return Tags.tags(stereotype);
    }

    /** Empty when unset. An enumeration tag gives its literal, an element tag the element (P-STR-001, P-STR-004). */
    public static List<Object> getStereotypePropertyValue(Element element, Stereotype stereotype, String tagName) {
        return Tags.tagValue(element, stereotype, tagName);
    }

    /** Ignores an unknown tag, and makes text of a number for a text tag, both without a word (P-STR-001). */
    public static void setStereotypePropertyValue(Element element, Stereotype stereotype, String tagName, Object value) {
        Tags.setTagValue(element, stereotype, tagName, value);
    }

    public static void clearStereotypeProperty(Element element, Stereotype stereotype, String tagName) {
        Tags.clearTagValue(element, stereotype, tagName);
    }
}
