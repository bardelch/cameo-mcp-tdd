package com.nomagic.magicdraw.validation
import com.nomagic.magicdraw.annotation.Annotation
class StubRule { String name }
class StubResult { Object element, annotation, rule; String errorMessage; boolean ignored }
class ValidationHelper {
  // Invented: every owned element without a name is an error.
  static Collection validate(ValidationRunData d, String title, Object monitor) {
    d.scope.collectMany { it.getOwnedElement() }.findAll { !it.getName() }.collect {
      new StubResult(element: it, errorMessage: "no name", rule: new StubRule(name: "named"),
                     annotation: new Annotation(severity: Annotation.getSeverityLevel(null, "error"), text: "no name")) }
  }
}
