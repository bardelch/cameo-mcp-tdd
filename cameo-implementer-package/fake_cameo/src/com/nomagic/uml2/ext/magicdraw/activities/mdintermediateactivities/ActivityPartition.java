package com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities;

public interface ActivityPartition extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement {
    /** Those directly in it, not in a partition inside it. */
    java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode> getNode();

    java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge> getEdge();

    com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element getRepresents();

    void setRepresents(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element value);
}
