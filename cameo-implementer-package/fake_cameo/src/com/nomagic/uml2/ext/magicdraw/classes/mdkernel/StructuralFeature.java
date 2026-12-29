package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface StructuralFeature extends TypedElement, MultiplicityElement {
    boolean isReadOnly();

    void setReadOnly(boolean value);
}
