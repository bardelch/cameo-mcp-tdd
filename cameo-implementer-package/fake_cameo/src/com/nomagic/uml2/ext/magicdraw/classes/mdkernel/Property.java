package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface Property extends com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement, StructuralFeature {
    Association getAssociation();

    AggregationKind getAggregation();

    void setAggregation(AggregationKind value);

    boolean isComposite();

    boolean isDerived();

    void setDerived(boolean value);

    /** The Connector ends that lie on a port of this part (P-REL-013). */
    java.util.Collection<com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd> get_connectorEndOfPartWithPort();
}
