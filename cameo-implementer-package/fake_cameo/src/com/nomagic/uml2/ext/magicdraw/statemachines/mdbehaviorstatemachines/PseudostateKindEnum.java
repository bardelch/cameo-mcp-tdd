package com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines;

/** Not a Java enum: a class with constants (P-ENV-002). The fake has only the two that Phase 1 meets. */
public final class PseudostateKindEnum implements PseudostateKind {
    public static final PseudostateKind INITIAL = new PseudostateKindEnum("initial");
    public static final PseudostateKind EXITPOINT = new PseudostateKindEnum("exitPoint");

    private final String text;

    private PseudostateKindEnum(String text) {
        this.text = text;
    }

    @Override
    public String toString() {
        return text;
    }
}
