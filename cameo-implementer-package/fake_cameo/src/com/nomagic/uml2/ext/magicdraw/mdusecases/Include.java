package com.nomagic.uml2.ext.magicdraw.mdusecases;

/** One use case includes another (vendor's Javadoc; P-REL-012 is to show it). */
public interface Include extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement, com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship {
    /** The one that includes the other. */
    UseCase getIncludingCase();

    void setIncludingCase(UseCase value);

    /** The one that is included. */
    UseCase getAddition();

    void setAddition(UseCase value);
}
