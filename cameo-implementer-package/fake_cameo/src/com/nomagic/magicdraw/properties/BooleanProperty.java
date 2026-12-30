package com.nomagic.magicdraw.properties;

/** On or off. Another value turns it off, without an exception (P-DSP-002). */
public class BooleanProperty extends Property {
    public BooleanProperty(String id, String label, Object value) {
        super(id, label, value);
    }

    @Override
    protected Object accepted(Object newValue) {
        return Boolean.TRUE.equals(newValue);
    }
}
