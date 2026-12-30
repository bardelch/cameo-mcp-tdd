package com.nomagic.magicdraw.properties;

import java.util.List;

/** One of several texts; one that is not among them is stored all the same (P-DSP-002). */
public class ChoiceProperty extends AbstractChoiceProperty {
    public ChoiceProperty(String id, String label, Object value, List<String> choices) {
        super(id, label, value, choices);
    }
}
