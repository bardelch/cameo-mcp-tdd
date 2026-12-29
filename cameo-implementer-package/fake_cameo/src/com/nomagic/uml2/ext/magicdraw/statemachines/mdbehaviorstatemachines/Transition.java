package com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines;

public interface Transition extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace {
    java.util.Collection<com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger> getTrigger();

    Vertex getSource();

    void setSource(Vertex value);

    Vertex getTarget();

    void setTarget(Vertex value);

    com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint getGuard();

    void setGuard(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint value);

    com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getEffect();

    void setEffect(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior value);
}
