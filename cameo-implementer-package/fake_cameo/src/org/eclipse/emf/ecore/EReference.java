package org.eclipse.emf.ecore;

/** A feature whose values are objects of the model. */
public interface EReference extends EStructuralFeature {
    /** Holds what the element owns. */
    boolean isContainment();

    /** Holds what owns the element. */
    boolean isContainer();
}
