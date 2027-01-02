package com.nomagic.magicdraw.dependencymatrix.configuration;

import com.nomagic.magicdraw.dependencymatrix.datamodel.MatrixData;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import fakecameo.Matrices;

/** The content of a dependency matrix (P-MTX-001, P-MTX-002). The state's {@code matrix_calls} says how often one was built. */
public class MatrixDataHelper {
    /** Works for a matrix that is closed. Evaluates the criteria for every row and column. */
    public static MatrixData buildMatrix(Diagram matrix) {
        return Matrices.build(matrix);
    }
}
