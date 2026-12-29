package com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines;

public interface Vertex extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement {
    java.util.Collection<Transition> getIncoming();

    java.util.Collection<Transition> getOutgoing();
}
