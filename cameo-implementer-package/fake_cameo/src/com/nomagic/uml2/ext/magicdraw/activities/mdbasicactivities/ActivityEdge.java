package com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities;

public interface ActivityEdge extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement {
    com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode getSource();

    void setSource(com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode value);

    com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode getTarget();

    void setTarget(com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode value);

    java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition> getInPartition();

    /** A value, where a Transition has a Constraint. */
    com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification getGuard();

    void setGuard(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification value);
}
