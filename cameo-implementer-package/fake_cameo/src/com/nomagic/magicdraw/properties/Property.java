package com.nomagic.magicdraw.properties;

/** One display setting (P-DSP-001). Its value is a Boolean, an Integer, a Color, a String or a Font. */
public class Property implements Cloneable {
    private final String id;
    private final String name;
    private Object value;

    public Property(String id, String name, Object value) {
        this.id = id;
        this.name = name;
        this.value = value;
    }

    public String getID() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Object getValue() {
        return value;
    }

    /** Stores nearly anything without a word (P-DSP-002). */
    public void setValue(Object newValue) {
        this.value = accepted(newValue);
    }

    protected Object accepted(Object newValue) {
        return newValue;
    }

    @Override
    public Property clone() {
        try {
            return (Property) super.clone();
        } catch (CloneNotSupportedException e) {
            throw new AssertionError(e);
        }
    }
}
