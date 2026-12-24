package com.nomagic.magicdraw.uml.symbols
class DiagramPresentationElement extends PresentationElement {
  Object diagram
  String type
  Object getElement() { diagram }
  void ensureLoaded() { }
  // An invented layout: one row.
  boolean layout(boolean any) {
    int x = 20
    def pem = com.nomagic.magicdraw.openapi.uml.PresentationElementsManager.getInstance()
    presentationElements.findAll { it instanceof ShapeElement }.each { ShapeElement s ->
      pem.reshapeShapeElement(s, new java.awt.Rectangle(x, 20, (int) s.bounds.width, (int) s.bounds.height)); x += (int) s.bounds.width + 60 }
    return true
  }
  Object getDiagramType() { [getType: { -> type }] as DiagramTypeStub }
}
interface DiagramTypeStub { String getType() }
