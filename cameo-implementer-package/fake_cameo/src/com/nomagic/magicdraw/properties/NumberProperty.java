package com.nomagic.magicdraw.properties;

/** A whole number. Text becomes 0, and -1 is stored, without an exception (P-DSP-002). */
public class NumberProperty extends Property {
    public NumberProperty(String id, String label, Object value) {
        super(id, label, value);
    }

    @Override
    protected Object accepted(Object newValue) {
        return newValue instanceof Integer ? newValue : Integer.valueOf(0);
    }
}
