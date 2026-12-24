package com.nomagic.uml2.ext.magicdraw.classes.mdkernel
class GenericElement extends Element {
  String meta
  String metaName() { meta }
  // Any other setX stores a value and getX returns it, or an empty list that keeps what is added to it.
  // This lets a probe's snippet run to its end; it says nothing about Cameo.
  Map stored = [:]
  def methodMissing(String name, args) {
    def m = name =~ /^(set|get)([A-Z]\w*)$/
    def list = args as List
    if (m.matches() && m.group(1) == "set" && list.size() == 1) { stored[m.group(2)] = list[0]; return null }
    if (m.matches() && m.group(1) == "get" && !list) {
      if (!stored.containsKey(m.group(2))) { stored[m.group(2)] = [] }
      return stored[m.group(2)]
    }
    throw new MissingMethodException(name, getClass(), args as Object[])
  }
}
