package com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines;

public interface Pseudostate extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement {
    PseudostateKind getKind();

    void setKind(PseudostateKind kind);
}
