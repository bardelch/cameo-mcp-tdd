package com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines;

public interface State extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace, Vertex {
    com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getEntry();

    void setEntry(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior value);

    com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getDoActivity();

    void setDoActivity(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior value);

    com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getExit();

    void setExit(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior value);
}
