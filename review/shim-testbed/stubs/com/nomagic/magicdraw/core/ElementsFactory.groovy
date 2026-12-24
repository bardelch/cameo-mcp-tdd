package com.nomagic.magicdraw.core
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.*
class ElementsFactory {
  def createClassInstance() { new com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class() }
  def createPackageInstance() { new com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package() }
  def createProfileInstance() { new com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile(editable: true) }
  def createGeneralizationInstance() { new Generalization() }
  def createAssociationInstance() { new Association() }
  // Every other create<Type>Instance gives a generic element reporting <Type> as its metaclass.
  def methodMissing(String name, args) {
    def m = name =~ /^create(\w+)Instance$/
    if (!m.matches() || (args as List)) { throw new MissingMethodException(name, getClass(), args as Object[]) }
    String type = m.group(1)
    return type == "Comment" ? new GenericElement(meta: type) : new GenericNamed(meta: type)
  }
}
