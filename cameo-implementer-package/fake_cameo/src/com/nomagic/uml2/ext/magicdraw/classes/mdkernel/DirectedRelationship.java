package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface DirectedRelationship extends Relationship {
    java.util.Collection<Element> getSource();

    java.util.Collection<Element> getTarget();
}
