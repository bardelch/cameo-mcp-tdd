package com.nomagic.magicdraw.annotation;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral;
import fakecameo.Validation;

public class Annotation {
    public static final String DEBUG = "debug";
    public static final String INFO = "info";
    public static final String WARNING = "warning";
    public static final String ERROR = "error";
    public static final String FATAL = "fatal";

    private final EnumerationLiteral severity;
    private final String text;

    public Annotation(EnumerationLiteral severity, String text) {
        this.severity = severity;
        this.text = text;
    }

    /** The literal with this name (P-VAL-002). */
    public static EnumerationLiteral getSeverityLevel(Project project, String name) {
        return Validation.severity(name);
    }

    public EnumerationLiteral getSeverity() {
        return severity;
    }

    public String getText() {
        return text;
    }
}
