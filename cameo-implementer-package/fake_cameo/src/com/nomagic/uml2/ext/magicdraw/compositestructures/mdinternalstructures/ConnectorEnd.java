package com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures;

public interface ConnectorEnd extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element {
    ConnectableElement getRole();

    void setRole(ConnectableElement role);

    com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property getPartWithPort();

    void setPartWithPort(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property part);
}
