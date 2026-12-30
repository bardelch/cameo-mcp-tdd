package com.nomagic.magicdraw.properties;

import java.awt.Color;

/** A color, or null. Text throws (P-DSP-002). */
public class ColorProperty extends Property {
    public ColorProperty(String id, String label, Object value) {
        super(id, label, value);
    }

    @Override
    protected Object accepted(Object newValue) {
        if (newValue != null && !(newValue instanceof Color)) {
            throw new IllegalArgumentException();
        }
        return newValue;
    }
}
