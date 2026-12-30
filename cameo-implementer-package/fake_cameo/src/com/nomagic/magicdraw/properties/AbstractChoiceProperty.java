package com.nomagic.magicdraw.properties;

import java.util.List;

/** One of several texts. */
public class AbstractChoiceProperty extends Property {
    private final List<String> choices;

    public AbstractChoiceProperty(String id, String label, Object value, List<String> choices) {
        super(id, label, value);
        this.choices = choices;
    }

    @SuppressWarnings("rawtypes")
    public List getChoice() {
        return choices;
    }
}
