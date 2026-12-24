package com.nomagic.magicdraw.openapi.uml
import com.nomagic.magicdraw.uml.symbols.*
class PresentationElementsManager {
  static final PresentationElementsManager INSTANCE = new PresentationElementsManager()
  static PresentationElementsManager getInstance() { INSTANCE }
  private Object add(PresentationElement pe, PresentationElement parent) {
    SessionManager.getInstance().record { parent.presentationElements.remove(pe) }
    parent.presentationElements << pe
    pe.parent = parent
    return pe
  }
  // Sizes are invented.
  ShapeElement createShapeElement(Object e, PresentationElement parent, boolean adopt, java.awt.Point at) {
    add(new ShapeElement(element: e, bounds: new java.awt.Rectangle((int) at.x, (int) at.y, 120, 60)), parent)
  }
  void reshapeShapeElement(ShapeElement s, java.awt.Rectangle r) {
    def old = s.bounds
    SessionManager.getInstance().record { s.bounds = old }
    s.bounds = r
  }
  void changePathBreakPoints(PathElement p, List points) {
    def old = p.breakPoints
    SessionManager.getInstance().record { p.breakPoints = old }
    p.breakPoints = new ArrayList(points)
  }
  void deletePresentationElement(PresentationElement pe) {
    def all = pe.parent.presentationElements
    def gone = all.findAll { it.is(pe) || it.client?.is(pe) || it.supplier?.is(pe) }
    def old = new ArrayList(all)
    SessionManager.getInstance().record { all.clear(); all.addAll(old) }
    all.removeAll(gone)
  }
  void setPresentationElementProperties(PresentationElement pe, com.nomagic.magicdraw.properties.PropertyManager m) {
    def old = pe.propertyManager
    SessionManager.getInstance().record { pe.propertyManager = old }
    pe.propertyManager = m
  }
  PathElement createPathElement(Object e, PresentationElement client, PresentationElement supplier) {
    def dpe = com.nomagic.magicdraw.core.Application.getInstance().getProject().getDiagrams().find { client in it.presentationElements }
    add(new PathElement(element: e, client: client, supplier: supplier), dpe)
  }
}
