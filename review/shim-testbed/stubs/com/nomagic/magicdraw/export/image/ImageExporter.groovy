package com.nomagic.magicdraw.export.image
class ImageExporter {
  static java.awt.image.BufferedImage export(Object dpe, boolean any, int scale) {
    def r = new java.awt.Rectangle(0, 0, 10, 10)
    dpe.presentationElements.findAll { it.bounds != null }.each { r = r.union(it.bounds) }
    new java.awt.image.BufferedImage((int) (r.width * scale / 100), (int) (r.height * scale / 100), java.awt.image.BufferedImage.TYPE_INT_RGB)
  }
}
