package org.eclipse.emf.ecore;

public interface EObject {
    EClass eClass();

    /** One value, or a list for a feature that takes several. */
    Object eGet(EStructuralFeature feature);

    /** False for a feature that holds what it holds without anybody setting it. */
    boolean eIsSet(EStructuralFeature feature);
}
