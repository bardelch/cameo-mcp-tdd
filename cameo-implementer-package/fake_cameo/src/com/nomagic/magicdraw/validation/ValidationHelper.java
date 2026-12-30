package com.nomagic.magicdraw.validation;

import com.nomagic.task.ProgressStatus;
import fakecameo.Validation;
import java.util.Collection;

public class ValidationHelper {
    private ValidationHelper() {
    }

    /** Opens no session and leaves the model alone, but it runs the scripts in the rules of the suite (P-VAL-002, P-VAL-005). */
    public static Collection<RuleViolationResult> validate(ValidationRunData validationRunData, String validationTaskName, ProgressStatus progressStatus) {
        return Validation.run(validationRunData);
    }
}
