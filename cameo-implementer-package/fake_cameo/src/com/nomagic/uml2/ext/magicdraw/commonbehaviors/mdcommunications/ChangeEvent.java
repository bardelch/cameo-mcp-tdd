package com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications;

public interface ChangeEvent extends Event {
    com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification getChangeExpression();

    void setChangeExpression(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification value);
}
