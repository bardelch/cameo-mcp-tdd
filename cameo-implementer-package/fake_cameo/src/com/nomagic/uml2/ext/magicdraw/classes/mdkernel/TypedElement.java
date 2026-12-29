package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface TypedElement extends NamedElement {
    Type getType();

    void setType(Type value);
}
