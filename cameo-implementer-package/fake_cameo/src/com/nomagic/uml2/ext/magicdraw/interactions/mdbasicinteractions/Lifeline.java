package com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions;

public interface Lifeline extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement {
    com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement getRepresents();

    void setRepresents(com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement value);
}
