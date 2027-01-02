package com.nomagic.magicdraw.dependencymatrix.persistence;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import fakecameo.Matrices;

/** How a matrix is set up (P-MTX-002). Reads and writes the tags of DependencyMatrix and MatrixFilter. */
public class PersistenceManager {
    private final Diagram diagram;

    public PersistenceManager(Diagram diagram) {
        this.diagram = Matrices.known(diagram);
    }

    public MatrixSettings getMatrixSettings() {
        return new MatrixSettings(diagram);
    }

    public FilterSettings getRowSettings() {
        return new FilterSettings(diagram) {
            @Override
            protected String side() {
                return "row";
            }
        };
    }

    public FilterSettings getColumnSettings() {
        return new FilterSettings(diagram) {
            @Override
            protected String side() {
                return "column";
            }
        };
    }
}
