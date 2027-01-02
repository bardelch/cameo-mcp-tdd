package com.nomagic.magicdraw.dependencymatrix.datamodel.cell;

import java.util.Collection;

public abstract class AbstractMatrixCell {
    /** Empty if there is nothing between the two. */
    public abstract Collection<DependencyEntry> getDependencies();
}
