package com.nomagic.magicdraw.dependencymatrix.persistence;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.Matrices;
import java.util.List;

public class MatrixSettings {
    private final Element matrix;

    public MatrixSettings(Element matrix) {
        this.matrix = matrix;
    }

    /** Each is an expression, written as XML (P-MTX-002). */
    public List<String> getDependencyCriteria() {
        return Matrices.criteria(matrix);
    }

    public void setDependencyCriteria(List<String> criteria) {
        Matrices.setCriteria(matrix, criteria);
    }

    public boolean isWholeModelTakenAsScope() {
        return Matrices.isWhole(matrix);
    }
}
