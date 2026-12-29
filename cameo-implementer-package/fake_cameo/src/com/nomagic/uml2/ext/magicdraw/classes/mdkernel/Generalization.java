package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface Generalization extends DirectedRelationship {
    Classifier getSpecific();

    void setSpecific(Classifier value);

    Classifier getGeneral();

    void setGeneral(Classifier value);
}
