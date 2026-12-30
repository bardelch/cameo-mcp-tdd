package com.nomagic.magicdraw.properties;

import java.util.ArrayList;
import java.util.List;

/** The settings of one shape, path or diagram. To change them, change a clone and give that back (vendor's Javadoc). */
public class PropertyManager implements Cloneable {
    private final List<Property> properties;

    public PropertyManager(List<Property> properties) {
        this.properties = properties;
    }

    public List<Property> getProperties() {
        return properties;
    }

    /** Null when there is none with this ID. */
    public Property getProperty(String id) {
        return properties.stream().filter(p -> p.getID().equals(id)).findFirst().orElse(null);
    }

    /** Deep: the properties are cloned too. */
    @Override
    public PropertyManager clone() {
        List<Property> copies = new ArrayList<>();
        properties.forEach(p -> copies.add(p.clone()));
        return new PropertyManager(copies);
    }
}
