package com.nomagic.magicdraw.ui.browser;

import javax.swing.tree.DefaultMutableTreeNode;

/** A line in a tree. Its user object is an element, but not on every line. */
public class Node extends DefaultMutableTreeNode {
    private static final long serialVersionUID = 1L;

    public Node(Object shown) {
        super(shown);
    }

    @Override
    public Object getUserObject() {
        return super.getUserObject();
    }
}
