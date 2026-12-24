package com.nomagic.magicdraw.annotation
class Annotation {
  static final String DEBUG = "debug", INFO = "info", WARNING = "warning", ERROR = "error", FATAL = "fatal"
  Object severity
  String text
  static Object getSeverityLevel(Object project, String n) { new StubLevel(name: n) }
}
class StubLevel { String name }
