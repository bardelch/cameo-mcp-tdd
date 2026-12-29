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
| Parents | `addElement` throws `IllegalArgumentException` for the refused pairs of CL-ELM-001 B6 | P-ELM-010, P-ELM-014, P-ELM-017, P-ENV-002 |
| Names | Never null; blank and duplicate names are accepted; a Comment has none | P-ELM-003, P-ELM-011 |
| What comes along | A StateMachine's unnamed Region, a Profile's PackageImport, a Constraint's OpaqueExpression, a Requirement's tagged value; a Pseudostate starts as an exit point | P-ELM-014, P-ELM-015 |
| SysML | Six stereotypes; null in `uml-project`; applying null throws. `getStereotype` prefers the profile named, and otherwise gives a stereotype of that name from any profile | P-ELM-002, P-ELM-004, P-ENV-002 |
| Used profiles | Children of the root; not editable; `removeElement` throws `ReadOnlyElementException` | P-ELM-021, P-ENV-002 |
| New relationships | Generalizations and Associations can be made. The factory gives an Association its two ends; `addElement` moves one to the element at the other side. Between Blocks, closing the session gives the part `PartProperty`. Cameo checks neither ends nor cycles | P-REL-001, P-REL-005 |
| `moveElement` | Refuses a second child of the same type and name; `addElement` does not. Assumed; P-REL-011 is to show it | Vendor's Javadoc |
| Relationships | The command `relations` puts one of each kind in the model, also kinds that a plugin cannot make yet. The calls of CL-ELM-003 B12 find them | P-REL-006; the calls it did not try: vendor's Javadoc |
| Deletes | `removeElement` takes what CL-ELM-003 B2 and B3 say; an element typed by a deleted one loses its type. A case nobody tried throws `NotModeled` | P-ELM-018, P-ELM-020, P-REL-008, P-REL-009, P-STM-001 |
| Version | Only in the name of the jar that holds `Application` | P-ENV-001 |

Anything else throws `fakecameo.NotModeled` or does not compile. That is not Cameo's answer. It means that the
contract does not say what Cameo does, so the test fails and names the call. If you need such a call, write it down as
a contract defect (contract section 11).

## How sure the names and signatures are

The fake's first 60 types and their methods, super types and checked exceptions were compared with a live Cameo (P-ENV-002,
2026-12-28, Cameo 2024x Refresh 3 HF3) and agree. The classes for relationships came later: they follow the vendor's Javadoc
of 2024x and are still to be compared. Mind three that surprise: `addElement` returns nothing, `getElementByID` returns
`BaseElement`, so cast it, and a pseudostate's kind is a `PseudostateKind`, whose values are constants in
`PseudostateKindEnum`, which is not a Java enum. A real class has far more methods than the fake's.

## Assumed, not seen on a live Cameo

- The used profiles hold only a few stereotypes here; the real ones hold hundreds.
- Deleting a stereotype also takes its Extension, and deleting a profile the ProfileApplications that point at it.
- `init()` is called once, before a project is open (contract A-006).

## Commands for tests

`FakeCameo` in `cameo.py` starts it. It takes one command per line on stdin and answers with its state as JSON on
stdout; it opens no port of its own. Commands: `state`, `hold-edt`, `hold-edit` (the next change of the model),
`release`, `fail-edit N` (the N-th change from now throws), `fail-close HOW` (the next close throws and leaves the session
`open`, `closed` or `rolled-back`; made up, nobody has seen Cameo do it), `sync`, `open-session` and `close-session` (somebody
else's), `switch-project` (to another project with the same elements and IDs, and back again), `rename ID NAME` and `move ID OWNER-ID` (what a user does, outside any session), `own-stereotype NAME` (one the user made, in a profile of their own), `own-rule` (a Constraint
whose stereotype specializes `validationRule`), `relations` (a package "Wired" with relationships of every kind), `library`
(a used package "Library" with two classes that can be related to but not changed), `close-plugin` (calls the plugin's `close()`), `undo`.
