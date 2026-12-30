package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

/** Not a Java enum: a class with constants (vendor's Javadoc). */
public final class VisibilityKindEnum implements VisibilityKind {
    public static final VisibilityKind PUBLIC = new VisibilityKindEnum("public");
    public static final VisibilityKind PRIVATE = new VisibilityKindEnum("private");
    public static final VisibilityKind PROTECTED = new VisibilityKindEnum("protected");
    public static final VisibilityKind PACKAGE = new VisibilityKindEnum("package");

    private final String text;

    private VisibilityKindEnum(String text) {
        this.text = text;
    }

    @Override
    public String toString() {
        return text;
    }
}
