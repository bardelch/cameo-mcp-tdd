# The fake Cameo (test layer J)

A stand-in for the parts of Cameo that a Phase 1 plugin uses, for running your plugin without Cameo. All of it was
written for this package from the contract and its evidence. None of it is Cameo's code.

`python -m fake_cameo build --out DIR` makes one jar with these classes under Cameo's names. Compile your plugin
against it for the tests, and against the real Cameo for use.

## What it does

| Area | Behaviour | Evidence |
| --- | --- | --- |
| Sessions | One at a time; creating a second, or closing or cancelling none, throws `IllegalStateException`; a cancel takes everything back | P-SES-001, P-SES-003 |
| Undo | Every closed session is one step, also an empty one; `undo()` takes the last one back whole | P-SES-002, P-ELM-019 |
| Threads | The Swing thread is a real one; reads from other threads see changes that are not committed yet | P-THR-001, P-THR-002 |
| Parents | `addElement` throws `IllegalArgumentException` for the refused pairs of CL-ELM-001 B6 | P-ELM-010, P-ELM-014, P-ELM-017 |
| Names | Never null; blank and duplicate names are accepted; a Comment has none | P-ELM-003, P-ELM-011 |
| What comes along | A StateMachine's unnamed Region, a Profile's PackageImport, a Constraint's OpaqueExpression, a Requirement's tagged value; a Pseudostate starts as an exit point | P-ELM-014, P-ELM-015 |
| SysML | Six stereotypes, found under profile name "SysML"; null in `uml-project`; applying null throws | P-ELM-002, P-ELM-004 |
| Used profiles | Not editable; `removeElement` throws `ReadOnlyElementException` | P-ELM-021 |
| Version | Only in the name of the jar that holds `Application` | P-ENV-001 |

Anything else throws `fakecameo.NotModeled` or does not compile. That is not Cameo's answer. It means that the
contract does not say what Cameo does, so the test fails and names the call. If you need such a call, write it down as
a contract defect (contract section 11).

## Assumed, not seen on a live Cameo

- The packages of the UML interfaces, except those of `Element`, `NamedElement`, `Class`, `Model`, `Stereotype`,
  `TaggedValue`, `ValueSpecification` and `PseudostateKindEnum`; which interface extends which; the exact Java
  signatures, also of `Plugin`, `ElementsFactory` and `EClass`; and that `ReadOnlyElementException` is checked. If the
  real Cameo differs, your plugin will not compile against it: change the import, and report it.
- Used profiles are children of the root model, and there is only "UML Standard Profile" (a few stereotypes) and "SysML".
- The root refuses a Region, as a Package does.
- `init()` is called before a project is open.

## Commands for tests

`FakeCameo` in `cameo.py` starts it. It takes one command per line on stdin and answers with its state as JSON on
stdout; it opens no port of its own. Commands: `state`, `hold-edt`, `hold-edit` (the next change of the model),
`release`, `fail-edit N` (the N-th change from now throws), `sync`, `open-session` and `close-session` (somebody
else's), `undo`.
