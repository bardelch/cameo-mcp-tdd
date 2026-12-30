package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface Association extends Classifier, Relationship {
    java.util.List<Property> getMemberEnd();

    /** The ends that the Association owns; the other ones are owned by the element at the far side. */
    java.util.List<Property> getOwnedEnd();

    /** Those of its own ends that one can navigate to all the same. */
    java.util.Collection<Property> getNavigableOwnedEnd();
}
