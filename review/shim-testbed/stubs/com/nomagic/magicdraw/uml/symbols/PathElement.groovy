package com.nomagic.magicdraw.uml.symbols
// The ends are invented; the whole line, ends included, runs from supplier to client (seen live 2026-12-27).
class PathElement extends PresentationElement {
  private static java.awt.Point middle(PresentationElement pe) { pe?.bounds == null ? new java.awt.Point(0, 0) : new java.awt.Point((int) pe.bounds.centerX, (int) pe.bounds.centerY) }
  java.awt.Point getSupplierPoint() { middle(supplier) }
  java.awt.Point getClientPoint() { middle(client) }
  List getAllBreakPoints() { [getSupplierPoint()] + breakPoints + [getClientPoint()] }
}
