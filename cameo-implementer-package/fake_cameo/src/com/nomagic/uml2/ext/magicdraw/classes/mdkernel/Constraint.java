package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface Constraint extends NamedElement {
    ValueSpecification getSpecification();

    void setSpecification(ValueSpecification value);
}
