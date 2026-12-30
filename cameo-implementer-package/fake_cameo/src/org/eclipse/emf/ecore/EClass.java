package org.eclipse.emf.ecore;

import org.eclipse.emf.common.util.EList;

public interface EClass {
    String getName();

    /** Not the class itself. */
    EList<EClass> getEAllSuperTypes();

    /** Also the inherited ones. */
    EList<EStructuralFeature> getEAllStructuralFeatures();
}
