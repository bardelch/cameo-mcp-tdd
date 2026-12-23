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
    owner.rawOwned() << e
    e.owner = owner
    sm.record { owner.rawOwned().remove(e); e.owner = null }
  }
  void removeElement(Element e) {
    def sm = SessionManager.getInstance()
    if (!e.isEditable()) throw new ReadOnlyElementException("Element is read-only: " + e.getID())
    def owner = e.owner
    int idx = owner.rawOwned().indexOf(e)
    owner.rawOwned().remove(e)
    e.owner = null
    sm.record { owner.rawOwned().add(idx, e); e.owner = owner }
    // remove generalizations elsewhere that point at e (mimics Cameo's referential cleanup)
    def root = owner; while (root.owner != null) root = root.owner
    def all = []; def walk; walk = { x -> x.rawOwned().each { all << it; walk(it) } }; walk(root)
    all.findAll { it instanceof Generalization && it.general == e }.each { g -> removeElement(g) }
  }
}
