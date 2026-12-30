package com.nomagic.uml2.ext.magicdraw.mdusecases;

/** One use case extends another (vendor's Javadoc; P-REL-012 is to show it). */
public interface Extend extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement, com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship {
    /** The one that extends the other. */
    UseCase getExtension();

    void setExtension(UseCase value);

    /** The one that is extended. */
    UseCase getExtendedCase();

    void setExtendedCase(UseCase value);
}
