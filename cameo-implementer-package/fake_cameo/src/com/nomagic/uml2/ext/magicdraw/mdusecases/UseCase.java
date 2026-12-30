package com.nomagic.uml2.ext.magicdraw.mdusecases;

public interface UseCase extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier {
    java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier> getSubject();

    /** Those that this use case makes and owns. */
    java.util.Collection<Include> getInclude();
}
