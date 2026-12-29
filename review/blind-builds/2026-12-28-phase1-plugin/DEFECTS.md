# Defects and open questions, Phase 1 plugin

## Part A: found before any test was opened

Severity: **blocker** (cannot build from the contract), **guess** (built, but a reader could have done otherwise),
**nit**.

| # | Clause | Sev. | Quoted words | What is unclear | Chosen | Also reasonable |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | CL-ELM-003 B3 | blocker (for a real Cameo) | "Whatever Cameo removes, the preview must list" | The clause says what Cameo removes, but names no API call that finds it, and a preview may not delete. The fake has none of these calls, so no test without Cameo can check them. | Predicted with vendor javadoc methods called by reflection (`get_directedRelationshipOfSource/Target`, `get_typedElementOfType`, `getAssociation`, `getEnd`, `getIncoming/getOutgoing`, `getTrigger`, `getEvent`). Unverified on a live Cameo. | Name the calls in the contract and model them in the fake. |
| A2 | CL-ELM-003 B3 | guess | "Between two plain Classes the part property always goes too. Between two Blocks it stays" | (a) One Block, one Class: "not tried". (b) Associations that are not compositions. (c) Ends that are InterfaceBlocks or ConstraintBlocks. (d) A Transition deleted directly, not with its State. (e) An event shared with a trigger that stays. (f) A Dependency with several clients. | (a), (b): the class-owned end goes unless both ends are Blocks. (c): count as Blocks. (d): its events go too. (e): the event stays. (f): it goes. | Each the other way. |
| A3 | CL-ELM-003 B7 | guess | "A preview's `count` equals the next commit's `deleted_count`" | Where `deleted_count` comes from. Cameo's `removeElement` returns nothing. | The size of the list computed just before the removal. It is wrong exactly when the prediction (A1) is. | Count which listed IDs are gone afterwards. |
| A4 | CL-ELM-003 B8 | guess | "Elements Cameo will not let you delete" | Whether only the target must be editable, or also what it owns and what goes with it. | All of them; `details.id` is the requested ID. | Only the target. |
| A5 | CL-ELM-001 7.2 | guess | "`ReadOnlyElementException` for a read-only element (CL-ELM-003 B8)" | The code list for create has no ELEMENT_READ_ONLY, though a parent in a used profile is possible. | 422 ELEMENT_READ_ONLY `{"id": parent_id}`, after REQUIRED_PROFILE_MISSING and before the refused pairs. | 500 INTERNAL_ERROR; or earlier in the order. |
| A6 | CL-ELM-001 B11, G-004 | guess | "Before opening its session a write checks" | SESSION_CONFLICT has no place in B11 or CL-ELM-003 B11. | After all other checks that need no session. So it comes before INVALID_PARENT_FOR_TYPE from Cameo, but after the refused pairs of B12. | First, right after NO_ACTIVE_PROJECT. |
| A7 | CL-ELM-001, G-019 | guess | "This is checked right after the element, the parent or both ends are found." | CL-ELM-001's code list and B11 do not mention PROTECTED_STEREOTYPE, although Phase 1 needs it. | After PARENT_NOT_FOUND, before REQUIRED_PROFILE_MISSING. | Add it to CL-ELM-001. |
| A8 | G-019 | guess | "the protected stereotype, alphabetically first if there are several, and the nearest element that has it" | Alphabetically first over the whole owner chain, or on the nearest element? | Nearest element with any protected stereotype, then the first of its names. `id` is null when that element is the parent itself (wrong, see B1). | First name over the chain, then its nearest holder. |
| A9 | G-019 | guess | "if it specializes, directly or not, a protected one" | No call is given and the fake has none. The rule cannot be tested without Cameo. | `Classifier.getGeneral()` by reflection. | `getGeneralization()`. |
| A10 | G-019 | nit | "lies in one of these two packages" | Whether the qualified name starts at the root, or may be nested (a used module). | The names may appear anywhere in the owner chain (refuses more). | Only from the top. |
| A11 | CL-ELM-001 B8, B10 | guess | "`name` is required and non-blank"; "Comment is not a named element"; "Stored exactly as given" | What becomes of a Comment's required name, and what create and get report. | Dropped. Create and get report `""` (B2 wants them equal). The text is lost. | Store it as the comment's body; or echo it in create only (breaks B2). |
| A12 | CL-ELM-002 B5 | guess | "a SysML element reports its SysML token" | Several SysML stereotypes on one element; a user's stereotype that specializes a SysML one; a SysML stereotype on another metaclass (an AssociationClass with «block»). | Exact SysML stereotype on its base metaclass only; if several: ConstraintBlock, InterfaceBlock, Requirement, Block, ValueType, FlowProperty. | Follow specialization; ignore the metaclass. |
| A13 | CL-ELM-002 B13 | guess | "the Comment that holds an element's documentation"; "the stereotype's Property whose association is that Extension" | Needs `getAnnotatedElement()` and `getAssociation()`; the fake has neither, so these two groups cannot be tested without Cameo. | Called by reflection. | Model them in the fake. |
| A14 | G-008, G-010 | guess | "The plugin waits at most 25 s for a write" | Whether a write's read-only checks (project, parent) run before or inside the EDT task. With a busy EDT, an unknown parent is answered TIMEOUT or PARENT_NOT_FOUND accordingly. | Only request validation runs off the EDT; everything else in the one EDT task, so checks and write see the same model. | Check first off the EDT, then again on it. |
| A15 | A-003, G-013 | guess (security) | "so a web page in a local browser cannot drive it" | JSON-only and no CORS do not stop DNS rebinding: a page whose host name resolves to 127.0.0.1 is same-origin and may send `application/json`. | Built as written; no `Host` check, since no reply is specified for one. | Refuse any `Host` other than 127.0.0.1 or localhost. |
| A16 | A-006 | guess | "a jar and a `plugin.xml`, as the vendor's developer guide describes" | The guide's descriptor page lists attributes without saying which are required and has no example. `id`, `ownClassloader` and the required API version are open. | See `build.py`: own class loader, `api version="1.0"`. Unverified on a live Cameo. | Shared class loader. |
| A17 | CL-ELM-001 B10 | nit | "blank after trimming" | Which characters are white space (non-breaking space?). | Any Unicode white space or space character. | Java `isBlank`. |
| A18 | CL-ELM-002 B10 | nit | "`wrong_type` unless a JSON integer" | Are `1.0` and `1e2` integers? Duplicate keys? A limit on body size or nesting? | A number written with `.` or an exponent is not an integer. Last duplicate wins. No size limit; nesting over 200 is `not_a_json_object`. | Accept integral values; refuse duplicates; cap the body. |
| A19 | G-011 | nit | "Paths match exactly" | Query strings; whether literal segments are compared before or after decoding; an empty `{id}`. | Query ignored; compared decoded; empty ID is ROUTE_NOT_FOUND. | Each the other way. |
| A20 | A-006 | nit | "not a whole number from 1 to 65535" | `+80`, ` 80 `. | Digits only. | Trim. |
| A21 | CL-ELM-002 B8 | nit | "Opaque strings" | Whether a cursor survives a plugin restart, or the deletion of earlier items. | A signed offset; invalid after a restart; past the end gives an empty last page (children changed). | Remember the last ID. |
| A22 | G-006 | nit | "Close the session instead, and at once ... `undo()`" | What to do if `closeSession` itself throws after a removal. | Cancel as the last resort, so no session stays stuck. | Leave the session open. |
| A23 | BRIEF step 2 | nit (process) | "but not `fake_cameo/src/fakecameo/`" | Whether `fake_cameo/build.py`, `cameo.py` and `__main__.py` may be read. **I read all three before writing the plugin.** They show how the fake is compiled and started, and nothing from the tests. | Declared here. | Say so in the brief. |

## Part B: found after the tests were opened

| # | Clause | Sev. | Quoted words | What is unclear | Chosen | Also reasonable |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | G-019 | guess (I guessed wrong) | "and the nearest element that has it, or null when it is the one the request asked for" | "It" reads as the element or as the stereotype. I took the element, so a create directly in a suite replied `id: null`. T-GLB-002-02 expects the suite's ID: `id` is null only when the request asks to *apply* that stereotype (T-GLB-002-01, CL-STR-001, Phase 3). | `id` is always the nearest element that has a protected stereotype. In Phase 1 it is never null. | Reword: "`id` is the nearest element that has it; it is null when the request asked to apply that stereotype." |

This also changes A8: the last sentence of its "Chosen" column no longer holds.

No test or fixture was found wrong. No test, the fake Cameo or the contract was changed.

## Results

| Run | File | Result |
| --- | --- | --- |
| First (source in `first_version/`) | `first_run.txt` | 20 tests, 18 passed, 2 failed |
| Last | `final_run.txt` | 20 tests, 20 passed |

**Causes of the first run's failures.** `test_sysml_project` and `test_uml_project` failed, each only in
T-GLB-002-02 with its three subtests (Constraint, Package, Class). All had the one cause in B1: my reading of an
ambiguous sentence.

**What the black-box part ran** (counted separately, with the validation suite of the fake):

| Scenario | Passed | Skipped | Failed |
| --- | --- | --- | --- |
| no-project | 21 | 160 | 0 |
| uml-project | 50 | 131 | 0 |
| sysml-project | 48 | 133 | 0 |

Skips are tests of later api_versions or of another scenario.

**Passing does not cover** the guesses A1 to A4, A9 and A13: the fake has none of the calls they depend on, so that
code has never run.

