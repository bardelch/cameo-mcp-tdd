package org.eclipse.emf.ecore;

/** Something an element can hold, as EMF describes it. */
public interface EStructuralFeature {
    String getName();

    boolean isDerived();
}
