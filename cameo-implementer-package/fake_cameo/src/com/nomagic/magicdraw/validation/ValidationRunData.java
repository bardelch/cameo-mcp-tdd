package com.nomagic.magicdraw.validation;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import java.util.Collection;
import java.util.List;

/** What to validate, and with which suite. */
public class ValidationRunData {
    private final Package suite;
    private final Collection<? extends Element> elements;
    private final EnumerationLiteral severity;
    private final boolean excludeReadOnly;
    private boolean recursive = true;
    private boolean dialog = true;

    /** Null for the severity means all of them (P-VAL-002). */
    public ValidationRunData(Package suite, Collection<? extends Element> elements, EnumerationLiteral severity, boolean excludeReadOnly) {
        this.suite = suite;
        this.elements = List.copyOf(elements);
        this.severity = severity;
        this.excludeReadOnly = excludeReadOnly;
    }

    public Collection<Package> getSuites() {
        return List.of(suite);
    }

    public Collection<? extends Element> getElements() {
        return elements;
    }

    public EnumerationLiteral getSeverity() {
        return severity;
    }

    public boolean isExcludeReadOnly() {
        return excludeReadOnly;
    }

    public void setAddElementsRecursively(boolean addElementsRecursively) {
        this.recursive = addElementsRecursively;
    }

    public boolean isAddElementsRecursively() {
        return recursive;
    }

    public void setEnableSettingsDialog(boolean enableSettingsDialog) {
        this.dialog = enableSettingsDialog;
    }

    public boolean isEnableSettingsDialog() {
        return dialog;
    }
}
