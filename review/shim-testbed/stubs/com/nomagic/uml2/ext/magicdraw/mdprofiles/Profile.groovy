package com.nomagic.uml2.ext.magicdraw.mdprofiles
class Profile extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package {
  boolean editable = false   // the attached standard profile is read-only; created profiles are not
  boolean isEditable() { editable }
}
