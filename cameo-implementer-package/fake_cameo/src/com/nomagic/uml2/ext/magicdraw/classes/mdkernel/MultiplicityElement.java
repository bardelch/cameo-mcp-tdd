package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface MultiplicityElement extends Element {
    int getLower();

    int getUpper();

    boolean isOrdered();

    void setOrdered(boolean value);

    boolean isUnique();

    void setUnique(boolean value);
}
