package com.nomagic.uml2.ext.magicdraw.compositestructures.mdports;

public interface Port extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property {
    boolean isConjugated();

    void setConjugated(boolean value);

    boolean isService();

    void setService(boolean value);

    boolean isBehavior();

    void setBehavior(boolean value);
}
