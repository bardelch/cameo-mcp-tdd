package com.nomagic.uml2.ext.magicdraw.classes.mddependencies;

public interface Dependency extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement, com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship {
    /** Where it comes from. A new one is filled in through this (P-REL-003). */
    java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement> getClient();

    java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement> getSupplier();
}
