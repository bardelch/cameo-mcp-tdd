package com.nomagic.magicdraw.uml.symbols
class PresentationElement {
  static int counter = 0
  String id = "_19_0_3_" + Integer.toHexString(++counter + 0x9000) + "_1700000000" + (100 + counter) + "_" + counter + "_" + counter
  Object element
  java.awt.Rectangle bounds
  PresentationElement client, supplier
  List presentationElements = []
  PresentationElement parent
  List breakPoints = []
  com.nomagic.magicdraw.properties.PropertyManager propertyManager = new com.nomagic.magicdraw.properties.PropertyManager()
  String getID() { id }
}
