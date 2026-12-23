package com.nomagic.uml2.ext.magicdraw.classes.mdkernel
class GenericNamed extends NamedElement {
  String meta
  Object kind
  String metaName() { meta }
  // State machine structure, enough for P-ELM-014.
  Collection getRegion() { rawOwned().findAll { it.metaName() == "Region" } }
  Collection getConnectionPoint() { meta == "StateMachine" ? rawOwned().findAll { it.metaName() == "Pseudostate" } : [] }
  Object getKind() { kind }
  void setKind(Object k) { kind = k }
}
