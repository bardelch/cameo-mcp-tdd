package com.nomagic.magicdraw.properties
class PropertyManager implements Cloneable {
  // Invented settings.
  List properties = [new Property(id: "STUB_FLAG", name: "Stub Flag", value: false),
                     new Property(id: "STUB_COLOR", name: "Stub Color", value: new java.awt.Color(0xFFFFCC))]
  Object clone() { new PropertyManager(properties: properties.collect { new Property(id: it.id, name: it.name, value: it.value) }) }
}
