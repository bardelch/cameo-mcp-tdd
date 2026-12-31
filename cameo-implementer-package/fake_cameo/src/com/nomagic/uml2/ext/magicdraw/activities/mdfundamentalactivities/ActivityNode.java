package com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities;

public interface ActivityNode extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement {
    java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge> getIncoming();

    java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge> getOutgoing();

    java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition> getInPartition();
}
