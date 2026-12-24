package com.nomagic.magicdraw.openapi.uml
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.*
class ModelElementsManager {
  static final ModelElementsManager INSTANCE = new ModelElementsManager()
  static ModelElementsManager getInstance() { INSTANCE }
  void addElement(Element e, Element owner) {
    def sm = SessionManager.getInstance()
    if (!owner.isEditable()) throw new ReadOnlyElementException("owner is read-only")
    // A few containment rules, so P-ELM-010 sees both outcomes: states live in regions, regions in
    // state machines, stereotypes in profiles.
    def required = [State: ["Region"], Pseudostate: ["Region", "StateMachine"], Region: ["StateMachine", "State"],
                    Stereotype: ["Profile"]][e.metaName()]
    if (required != null && !(owner.metaName() in required)) throw new IllegalArgumentException(e.metaName() + " cannot be owned by " + owner.metaName())
    def previous = e.owner                       // an element that already has an owner is moved
    previous?.rawOwned()?.remove(e)
    owner.rawOwned() << e
    e.owner = owner
    sm.record { owner.rawOwned().remove(e); e.owner = previous; previous?.rawOwned()?.add(e) }
  }
  Diagram createDiagram(String type, Element parent) {
    def types = ["SysML Block Definition Diagram": "SysML"]
    if (!(type in types.keySet())) throw new IllegalArgumentException("unknown diagram type " + type)
    def d = new Diagram(name: type)
    addElement(d, parent)
    def project = com.nomagic.magicdraw.core.Application.getInstance().getProject()
    def dpe = new com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement(diagram: d, type: type)
    project.stubDiagrams << dpe
    SessionManager.getInstance().record { project.stubDiagrams.remove(dpe) }
    return d
  }
  void removeElement(Element e) {
    def sm = SessionManager.getInstance()
    if (!e.isEditable()) throw new ReadOnlyElementException("Element is read-only: " + e.getID())
    def owner = e.owner
    int idx = owner.rawOwned().indexOf(e)
    owner.rawOwned().remove(e)
    e.owner = null
    sm.record { owner.rawOwned().add(idx, e); e.owner = owner }
    // remove its presentation elsewhere, and a removed diagram from the project's list
    def project = com.nomagic.magicdraw.core.Application.getInstance().getProject()
    new ArrayList(project.stubDiagrams).each { dpe ->
      if (dpe.diagram == e) { project.stubDiagrams.remove(dpe); sm.record { project.stubDiagrams << dpe } }
      def gone = dpe.presentationElements.findAll { it.element == e }
      gone += dpe.presentationElements.findAll { it.client in gone || it.supplier in gone }
      if (gone) { dpe.presentationElements.removeAll(gone); sm.record { dpe.presentationElements.addAll(gone) } }
    }
    // remove generalizations elsewhere that point at e (mimics Cameo's referential cleanup)
    def root = owner; while (root.owner != null) root = root.owner
    def all = []; def walk; walk = { x -> x.rawOwned().each { all << it; walk(it) } }; walk(root)
    all.findAll { it instanceof Generalization && it.general == e }.each { g -> removeElement(g) }
  }
}
