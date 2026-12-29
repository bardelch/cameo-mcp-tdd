package com.nomagic.magicdraw.uml;

public class DiagramType {
    private final String type;

    public DiagramType(String type) {
        this.type = type;
    }

    /** For example "SysML Block Definition Diagram" (P-DGM-001). */
    public String getType() {
        return type;
    }
}
