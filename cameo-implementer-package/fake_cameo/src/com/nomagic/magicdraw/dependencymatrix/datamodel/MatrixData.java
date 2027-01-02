package com.nomagic.magicdraw.dependencymatrix.datamodel;

import com.nomagic.magicdraw.dependencymatrix.datamodel.cell.AbstractMatrixCell;
import java.util.Collection;

public interface MatrixData {
    Collection<ElementNode> getRowNodes();

    Collection<ElementNode> getColumnNodes();

    AbstractMatrixCell getValue(ElementNode row, ElementNode column);
}
