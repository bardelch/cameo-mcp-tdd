package com.nomagic.magicdraw.validation;

import com.nomagic.magicdraw.annotation.Annotation;
import com.nomagic.magicdraw.uml.BaseElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint;

public class RuleViolationResult {
    private final Annotation annotation;
    private final BaseElement element;
    private final Constraint rule;
    private final boolean ignored;

    public RuleViolationResult(Annotation annotation, BaseElement element, Constraint rule, boolean ignored) {
        this.annotation = annotation;
        this.element = element;
        this.rule = rule;
        this.ignored = ignored;
    }

    public Annotation getAnnotation() {
        return annotation;
    }

    /** Can be null (vendor's Javadoc). */
    public BaseElement getElement() {
        return element;
    }

    /** Can be null (vendor's Javadoc). */
    public Constraint getRule() {
        return rule;
    }

    /** Empty when there is none (vendor's Javadoc). */
    public String getErrorMessage() {
        return annotation.getText();
    }

    /** Whether the user has told Cameo to ignore it (vendor's Javadoc). */
    public boolean isIgnored() {
        return ignored;
    }
}
