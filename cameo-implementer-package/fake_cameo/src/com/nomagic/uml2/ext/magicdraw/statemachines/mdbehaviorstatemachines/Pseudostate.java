package com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines;

public interface Pseudostate extends Vertex {
    PseudostateKind getKind();

    void setKind(PseudostateKind kind);
}
