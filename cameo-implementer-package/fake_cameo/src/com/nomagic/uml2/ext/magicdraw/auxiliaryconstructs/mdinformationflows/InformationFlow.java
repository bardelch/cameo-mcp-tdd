package com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector;

/** P-REL-014. The lists are changed in place. */
public interface InformationFlow extends DirectedRelationship, NamedElement {
    java.util.Collection<NamedElement> getInformationSource();

    java.util.Collection<NamedElement> getInformationTarget();

    java.util.Collection<Classifier> getConveyed();

    java.util.Collection<Connector> getRealizingConnector();
}
