package com.nomagic.magicdraw.core
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.*
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile
class Project {
  Model primaryModel = new Model(name: "Data")
  ElementsFactory elementsFactory = new ElementsFactory()
  Profile standard = new Profile(name: "UML Standard Profile")
  String getName() { "StubProject" }
  Model getPrimaryModel() { primaryModel }
  ElementsFactory getElementsFactory() { elementsFactory }
  String fileName = System.getProperty("stub.fileName")
  String getFileName() { fileName }   // null, like an unsaved project, unless set
  boolean isRemote() { false }
  List stubDiagrams = []
  Collection getDiagrams() { new ArrayList(stubDiagrams) }
  Object getDiagram(Object d) { stubDiagrams.find { it.diagram.is(d) } }
  Object getActiveDiagram() { null }
  StubCommandHistory commandHistory = new StubCommandHistory()
  StubCommandHistory getCommandHistory() { commandHistory }
  Element getElementByID(String id) {
    def found = null
    def walk
    walk = { Element e -> if (found == null) { if (e.getID() == id) { found = e } else { new ArrayList(e.rawOwned()).each { walk(it) } } } }
    walk(primaryModel)
    return found
  }
}
