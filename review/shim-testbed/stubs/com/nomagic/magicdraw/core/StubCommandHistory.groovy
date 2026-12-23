package com.nomagic.magicdraw.core
// Stand-in for Cameo's undo history: one entry per closed session.
class StubCommandHistory {
  List<List<Closure>> steps = []
  void record(List<Closure> journal) { steps << journal }
  boolean canUndo() { !steps.isEmpty() }
  void undo() {
    if (steps.isEmpty()) { throw new IllegalStateException("nothing to undo") }
    steps.remove(steps.size() - 1).reverse().each { it.call() }
  }
}
