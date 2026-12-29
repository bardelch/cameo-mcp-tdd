package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface Property extends com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement, StructuralFeature {
    Association getAssociation();

    AggregationKind getAggregation();

    void setAggregation(AggregationKind value);

    boolean isComposite();

    boolean isDerived();

    void setDerived(boolean value);
}
