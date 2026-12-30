package com.nomagic.magicdraw.ui.browser;

import fakecameo.Canvas;

public class Tree {
    /** What the user has selected (P-GUI-001). */
    public Node[] getSelectedNodes() {
        return Canvas.selectedNodes();
    }
}
