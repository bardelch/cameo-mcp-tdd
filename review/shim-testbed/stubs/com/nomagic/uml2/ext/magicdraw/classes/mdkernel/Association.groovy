package com.nomagic.uml2.ext.magicdraw.classes.mdkernel
// The factory gives two owned ends, as the reference bridge's code relies on. Unverified in Cameo.
class Association extends NamedElement {
  List ends
  Association() {
    ends = (1..2).collect { def p = new GenericNamed(meta: "Property"); p.owner = this; rawOwned() << p; p }
  }
  List getMemberEnd() { ends }
  List getOwnedEnd() { ends.findAll { it.owner.is(this) } }
}
