package com.nomagic.uml2.ext.jmi.helpers
import com.nomagic.uml2.ext.magicdraw.mdprofiles.*
class StereotypesHelper {
  // SysML is present only when the JVM runs with -Dstub.sysml=yes.
  static final Profile SYSML = new Profile(name: "SysML")
  static final Map<String, Stereotype> SYSML_STEREOTYPES = ["Block", "Requirement", "InterfaceBlock", "ConstraintBlock",
      "ValueType", "FlowProperty"].collectEntries { n -> def st = new Stereotype(name: n); st.owner = SYSML; [(n): st] }
  static final Map<Object, List> APPLIED = Collections.synchronizedMap(new WeakHashMap())
  static Stereotype getStereotype(Object project, String name, String profile) {
    System.getProperty("stub.sysml") == "yes" && profile == "SysML" ? SYSML_STEREOTYPES[name] : null
  }
  static Stereotype getStereotype(Object project, String name) {
    System.getProperty("stub.sysml") == "yes" ? SYSML_STEREOTYPES[name] : null
  }
  static void addStereotype(Object e, Stereotype st) {
    if (st == null) throw new IllegalArgumentException("stereotype is null")
    APPLIED.computeIfAbsent(e, { k -> [] }) << st
  }
  static List getStereotypes(Object e) { APPLIED.get(e) ?: [] }
  static Profile getProfile(Object project, String name) { project.standard.name == name ? project.standard : null }
}
