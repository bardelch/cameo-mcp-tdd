package com.nomagic.magicdraw.validation
class ValidationRunData {
  Collection scope
  Object severity
  ValidationRunData(Object suite, boolean whole, Collection scope, Object severity, boolean excludeReadOnly) { this.scope = scope; this.severity = severity }
  void setEnableSettingsDialog(boolean b) { }
  void setAddElementsRecursively(boolean b) { }
}
