package com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications;

public interface TimeEvent extends Event {
    boolean isRelative();

    void setRelative(boolean value);

    com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression getWhen();

    void setWhen(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression value);
}
