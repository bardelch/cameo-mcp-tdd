package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface Classifier extends Namespace, Type {
    java.util.Collection<Classifier> getGeneral();

    java.util.Collection<Generalization> getGeneralization();

    java.util.Collection<Generalization> get_generalizationOfGeneral();

    boolean isAbstract();

    void setAbstract(boolean value);
}
