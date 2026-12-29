package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

/** Not a Java enum: a class with constants (vendor's Javadoc; COMPOSITE and NONE seen in P-REL-001). */
public final class AggregationKindEnum implements AggregationKind {
    public static final AggregationKind NONE = new AggregationKindEnum("none");
    public static final AggregationKind SHARED = new AggregationKindEnum("shared");
    public static final AggregationKind COMPOSITE = new AggregationKindEnum("composite");

    private final String text;

    private AggregationKindEnum(String text) {
        this.text = text;
    }

    @Override
    public String toString() {
        return text;
    }
}
