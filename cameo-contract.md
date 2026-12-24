# Cameo MCP Bridge: TDD Contract

*v0.5 draft · Phase 1 (basic functions) written at full depth, both sides of the HTTP boundary · prepared with Claude*

## 1. Purpose and status

This contract is the only specification an implementer receives. Together with its fixtures, the fake Cameo executor and the conformance tests, it must be enough to build a working Cameo MCP bridge without seeing the reference implementation (github.com/ajhcs/cameo-mcp-bridge). The reference informed the authoring; it is not an input to the build.

The exercise tests one thesis: a TDD contract can carry enough scope and detail for an AI implementer to build correct software from it alone, and the contract's defect log measures how much detail that takes.

**Where things stand (v0.5).** Phase 1, the basic functions, is written at full depth: seven plugin clauses in Sections 5.2, 6 and 7, with a conformance test behind every DECISION statement and a contract-derived fake plugin that passes them all, and three Python MCP server clauses in Section 5.3 (new in v0.5), with a layer-C suite that an author-side reference server passes. What keeps Phase 1 from READY is evidence: its remaining REF and ASSUMED statements wait on probes. The authors' probe shim now runs inside a live Cameo and passes its acceptance checks, and 17 of the 18 Phase 1 probes are reviewed, all on Cameo 2024x Refresh 3 HF3; P-ELM-014 (state machine structure, for B12) awaits its live run. Their observations are tagged LIVE: G-006's cancel mechanism, CL-HSK-001 B5, CL-ELM-001 B5, CL-ELM-002 B3 and B5, and CL-ELM-003 B3 for Generalizations. P-ELM-001, P-ELM-002, P-PRJ-001 and P-ELM-021 followed: the ID formats (G-003), CL-ELM-001 B1 without the profile, CL-PRJ-001 B3 and CL-ELM-003 B8. The backlog probes then settled G-004, G-005 and G-008 (D-026 to D-028), CL-ELM-001 B1, B3, B6 and B8 (D-029) and CL-ELM-003 B5. The first look at the target workstation added A-005: the Python server uses only the standard library and runs under `python -S`. Phase 2 (diagrams from scratch) is scoped in 5.1 but not yet written.

## 2. How to read this contract

### 2.1 Evidence tags

Every normative statement carries one tag.

| Tag | Meaning | May a clause be READY with it? |
| --- | --- | --- |
| LIVE | Observed on a live Cameo through a reviewed, stable probe; Cameo version recorded | Yes |
| DECISION | Chosen by the contract authors; needs review, not observation | Yes |
| REF | Stated by the reference project's documentation, not yet observed | No: upgrade to LIVE or restate as DECISION |
| ASSUMED | Believed but not observed anywhere | No |

### 2.2 Clause status

DRAFT (written, open items remain) → PROBED (probes run, no ASSUMED left) → READY (all statements LIVE or DECISION, every statement has a test) → FROZEN (survived a blind build with zero new defects).

### 2.3 Detail tiers

Every clause has five tiers. A clause is not done until each tier exists and each normative statement maps to at least one test ID.

- **T1 Intent**: why the capability exists, in two or three sentences.
- **T2 Interface**: names, routes, request and response schemas, error codes.
- **T3 Behavior**: numbered rules covering preconditions, postconditions, invariants and failure effects.
- **T4 Examples**: fixtures covering success, edge and failure cases, normalized (IDs become `<ID:n>`, timestamps `<TS>`).
- **T5 Non-functional**: timeouts, threading, size limits, security.

### 2.4 Roles and information barrier

- **Authors** read the reference, run the probes against a live Cameo and write the contract.
- **Implementers** (the AI) receive only this contract, the fixtures, the fake Cameo executor and the conformance tests.
- **Never given to implementers:** the reference source, the probe harness and its shim, and the author-side reference MCP server (it is the implementer's own deliverable).
- Cameo's own vendor API documentation is permitted to both roles.

## 3. Architecture contract

Three layers, as in the reference: an MCP server speaking stdio to the client (Python), an HTTP/JSON boundary on loopback, and a plugin running inside the Cameo JVM.

`MCP client <-stdio/MCP-> Python MCP server <-HTTP/JSON-> Java plugin (Cameo JVM)`

- **A-001 (DECISION).** The HTTP boundary is the contract surface between the two implementations. It is specified in full (Section 4 and each clause); neither side may rely on behavior not written here.
- **A-002 (REF).** Default port 18740, set in the plugin by system property `cameo.mcp.port` and in the Python server by environment variable `CAMEO_BRIDGE_PORT`; both sides must agree.
- **A-003 (REF).** The plugin binds to 127.0.0.1 only and has no authentication; it is for local development.
- **A-004 (DECISION).** Binding to any non-loopback address is a contract violation, enforced by a test (T-HSK-001-05).
- **A-005 (DECISION).** The Python MCP server uses only the Python standard library (Python 3.10 or newer) and works when the interpreter is started with `-S`, which skips the `site` module. The documented launch command uses `-S`, for example `py -S -m cameo_mcp_server` on Windows. Reason, from the target workstation (observed 2026-12-23; Windows, PowerShell, Python 3.15 in `C:\Program Files\Python315`): package installation with pip is disabled, and a site-wide `sitecustomize.py` prints a notice to stdout at every interpreter start, before any server code runs. That line would break the stdio transport (CL-MCP-001); `-S` suppresses it, and with `-S` third-party packages are unavailable anyway. Enforced by T-MCP-001-09.

## 4. Global conventions

- **G-001 (DECISION) Envelope.** Success: `{"ok": true, "data": {...}}`. Failure: `{"ok": false, "error": {"code": "...", "message": "...", "details": {...}}}`. Tests assert `code` and `details`, never `message` text.
- **G-002 (DECISION) Status mapping.** 200 success; 400 INVALID\_REQUEST and UNSUPPORTED\_TYPE; 404 ROUTE\_NOT\_FOUND and PARENT\_NOT\_FOUND; 405 METHOD\_NOT\_ALLOWED; 409 NO\_ACTIVE\_PROJECT and SESSION\_CONFLICT; 422 REQUIRED\_PROFILE\_MISSING and INVALID\_PARENT\_FOR\_TYPE; 500 INTERNAL\_ERROR; 504 TIMEOUT.
- **G-003 (DECISION) Identity.** Element IDs are opaque strings. Clients must not parse or construct them. Their observed format is recorded by probe P-ENV-001 for fixture normalization only. Observed formats (LIVE, 2026-12-23, Cameo 2024x Refresh 3 HF3; P-ENV-001, P-ELM-001): the root model is `eee_1045467100313_135436_1`, and new elements have the shape `_####x_#_xxxxxxx_#############_######_####` (for example `_2024x_` then digits and hex). The fixtures' normalizer recognises both.
- **G-004 (REF) Write sessions.** Every mutating request runs in exactly one Cameo session on the Swing EDT, and write sessions are serialized. (LIVE, P-SES-003, 2026-12-23, Cameo 2024x Refresh 3 HF3) Cameo allows one session at a time: `createSession` while one is open throws `IllegalStateException` ("Session is already created..."), and `closeSession` or `cancelSession` with none open throws `IllegalStateException` ("Session is not created!"); `cancelSession` does recover a stuck session. (DECISION, D-028) Before opening its session a write checks `SessionManager.isSessionCreated(project)`. If a session is already open, whoever opened it, the write changes nothing and returns 409 SESSION\_CONFLICT with empty `details`; the plugin never closes or cancels a session it did not open. An `IllegalStateException` from `createSession` gives the same reply.
- **G-005 (REF) Reads.** Read requests run on the HTTP thread pool, not the EDT. (LIVE, P-THR-001, 2026-12-23, Cameo 2024x Refresh 3 HF3) Reads from another thread while the EDT holds a write session open raised no exception, and `getElementByID` stayed consistent, but they saw the write's uncommitted elements: all 40 children of an open session were visible before `closeSession`. (DECISION, D-026) Reads are not isolated from writes in progress. A read that overlaps a write may include elements that write adds, even ones a later cancel removes; a client that needs certainty reads again after the write has replied.
- **G-006 (DECISION) Atomicity.** A failed write leaves the model unchanged and no session open. The mechanism is LIVE (P-SES-001, 2026-12-23, Cameo 2024x Refresh 3 HF3): `SessionManager.cancelSession` removes an element added in the session, leaves it with no owner, and no session stays open.
- **G-007 (REF) Guarded writes.** Families marked guarded default to preview and refuse to write unless the request carries `allow_write=true`. The reference applies this to report generation and requirements import.
- **G-008 (DECISION) Timeouts.** Python-side request timeout is 30 s for writes and 10 s for reads (CL-MCP-003 B6). (LIVE, P-THR-002, 2026-12-23, Cameo 2024x Refresh 3 HF3) A write queued on a busy EDT that times out before it starts can be cancelled so it never runs, leaving nothing and no session; a write that has started cannot be stopped: at the timeout its session is still open, and it commits afterwards. (DECISION, D-027) The plugin waits at most 25 s for a write (under the server's 30 s, so the plugin's reply arrives first) and then returns 504 TIMEOUT with `details` `{"started": false}` when the write was cancelled before it ran (nothing written, safe to retry) or `{"started": true}` when it had started (it may still commit; read back before retrying). The plugin uses the same claim as P-THR-002: whichever of the EDT task and the timeout claims first decides.
- **G-009 (REF) Fail closed.** Optional capabilities (for example Teamwork, DataHub, simulation) report as unavailable with a structured refusal when the product or licence is missing. The refusal payload is part of the contract.

* **G-010 (DECISION) Error precedence.** When several errors apply, INVALID\_REQUEST comes first, then NO\_ACTIVE\_PROJECT, then the clause's own checks in the order the clause gives (CL-ELM-001 B11, CL-ELM-002 B11, CL-ELM-003 B11). Tests: T-ELM-001-10a to -10d and each clause's no-project tests.
* **G-011 (DECISION) Routing.** An unknown route returns 404 ROUTE\_NOT\_FOUND, and a known route called with the wrong method returns 405 METHOD\_NOT\_ALLOWED, both in the G-001 envelope with empty `details`. Paths match exactly and case-sensitively, with no trailing-slash normalisation. The raw path is split on "/" before each segment is percent-decoded, so an ID may contain an encoded "/". Where a literal segment and a `{id}` template both match, the literal wins, so `/api/v1/elements/query` is never an element ID (D-013). Tests: T-GLB-001-01 to -04, T-ELM-002-02b and -02c.

- **G-012 (DECISION) Phase 1 error codes.** Added to the G-002 mapping: 404 ELEMENT\_NOT\_FOUND; 422 PROTECTED\_ELEMENT and ELEMENT\_READ\_ONLY. PLUGIN\_UNREACHABLE, PLUGIN\_OUT\_OF\_SYNC, PLUGIN\_INCOMPATIBLE and PLUGIN\_PROTOCOL\_ERROR are raised by the Python server, never by the plugin, and travel in tool results rather than HTTP replies (CL-MCP-002).
- **G-013 (DECISION) No browser access.** Unlike the reference, which sends a wildcard CORS header, the plugin sends no CORS headers and accepts request bodies only as `application/json`, so a web page in a local browser cannot drive it (D-011).

* **G-014 (DECISION) Validation does not depend on key order.** JSON key order carries no meaning, because not every JSON library preserves it. When several fields are unknown, the alphabetically first is reported; otherwise the order each clause gives decides. JSON null counts as `wrong_type` for every field except a query `cursor` (D-014). Tests: T-ELM-001-09 and T-ELM-002-09.

## 5. Clause catalogue (vertical slice)

| ID | Clause | Phase | Class of tool it calibrates | Status |
| --- | --- | --- | --- | --- |
| CL-GLB-001 | Envelope and routing | 1 Basics | Cross-cutting reply rules | DRAFT (tests written, 6.2) |
| CL-HSK-001 | Status | 1 Basics | Health check, no model access | DRAFT (tests written, 6) |
| CL-HSK-002 | Capabilities and compatibility | 1 Basics | Versioning, fail-fast | DRAFT (tests written, 5.2) |
| CL-PRJ-001 | Get project | 1 Basics | Read that supplies the root model ID | DRAFT (tests written, 6.1) |
| CL-ELM-001 | Create element | 1 Basics | Session-wrapped write | DRAFT (tests written, 7) |
| CL-ELM-002 | Get and query elements | 1 Basics | Read with paging | DRAFT (tests written, 5.2) |
| CL-ELM-003 | Delete element, guarded | 1 Basics | Guarded write (absorbs CL-GRD-001) | DRAFT (tests written, 5.2) |
| CL-MCP-001 | Server transport, lifecycle and configuration | 1 Basics | MCP stdio server | DRAFT (tests written, 5.3) |
| CL-MCP-002 | Tool surface and result mapping | 1 Basics | Tool-to-route adapter | DRAFT (tests written, 5.3) |
| CL-MCP-003 | Plugin guard: compatibility, reachability, timeouts | 1 Basics | Fail-fast client of the plugin | DRAFT (tests written, 5.3) |
| CL-REL-001 | Create relationship (Generalization and Composition first) | 2 Diagrams | Write with ownership rules | Not started |
| CL-DGM-001 | Create diagram (BDD first) | 2 Diagrams | Diagram as a model element | Not started |
| CL-DGM-002 | Add element to diagram | 2 Diagrams | Presentation objects and geometry | Not started |
| CL-DGM-003 | Add relationship path to diagram | 2 Diagrams | Paths between shapes | Not started |
| CL-DGM-004 | Get diagram contents | 2 Diagrams | Reading presentation state | Not started |
| CL-VER-001 | Verify requirement quality | 5 Checks | Pure-logic heuristic over readback | Outline |

Calibration note for CL-VER-001: the reference describes this check only as testing requirement IDs, non-blank text and basic measurability. A contract for a heuristic tool must contain the rule table itself (each rule, its input, its threshold and its finding code). Otherwise the implementer invents the heuristic.

### 5.1 Delivery phases

The bridge is built in phases (D-009, D-031). Each phase ends with a blind build round, so the defect log measures contract detail per phase.

**Phase 1, Basics.** A client can check health and compatibility, find the root, create an element, read it back, and delete it safely. Exit criteria:

- Every Phase 1 clause is READY: all statements LIVE or DECISION, every statement tested.
- The conformance suite covers every Phase 1 clause and passes against the fake plugin in all three scenarios.
- An end-to-end run on a live Cameo passes (automated as conformance test T-PH1-001): status, capabilities, project, create a Package and a Block inside it, get both back, query the Package's children, preview the Package's deletion, commit it, and confirm both elements are gone.
- One blind build round with its defects logged in Section 11.

**Phase 2, Diagrams from scratch.** The local requirement: build a BDD with blocks and relationships on it, then read it back. Its acceptance scenario creates a Package, three Blocks, a Generalization and a Composition, then a BDD; adds three shapes and two paths; reads the diagram back and checks it; then deletes the Package. Open questions to probe first: element ID versus presentation ID (and adding the same element twice), geometry (origin, units, default and minimum sizes, auto-resize), which element types each diagram type accepts, and whether a diagram must be open in the UI to be edited.

**Later phases (D-031), in order.** Each gets its clauses, tests and probes when it starts.

| Phase | Adds | Needs |
| --- | --- | --- |
| 3 Full model editing | Modify elements; read and set specifications, stereotypes, tagged values and profiles; transition triggers and state behaviors; the containment tree; save | 1; 2 for transitions |
| 4a Diagram editing and images | Move, resize, delete, reparent and route; automatic layout; shape properties and compartments; image export; what is open in the UI | 2 |
| 4b Label presets and repairs | Convenience operations over 4a, each built only when real diagrams need it | 4a |
| 5 Checks | Rule checks over readback (CL-VER-001 first), traceability, Cameo's native validation | 2, 3; 4a for visual checks |
| 6 Tables, requirements exchange and reports | Matrices, generic tables, CSV and JSON requirements, report generation | 2, 3 |
| 7 Relation Maps | Create, configure, render and check native Relation Maps | 2, 4a |

CL-VER-001 needs Phase 3, because requirement IDs and text are read from the specification. On hold until the product is available and wanted: Simulation, Teamwork, DataHub, variants, safety and cyber extensions. Not planned: arbitrary macro execution, which has no place in a bridge built from a contract; forcing another session closed (D-028); methodology recipes; snapshots; and previews that never write. Triggers and state behaviors therefore get routes of their own, not macros.

### 5.2 Phase 1 clauses: capabilities, read, delete

These three clauses are written at full depth. Every test ID below is a test method in the implementer package's conformance suite, and the fake plugin passes all of them. Fixtures are illustrative until live captures replace them. The open items left are ASSUMED statements waiting on probes; each names its probe.

#### CL-HSK-002 Capabilities and compatibility

**T1 Intent.** The Python server and the Java plugin are built and deployed separately. A mismatch must be detected before any model call, instead of surfacing later as a confusing 404 (the failure the reference warns about after updates).

**T2 Interface.** MCP tool `cameo_get_capabilities` (REF). HTTP `GET /api/v1/capabilities` (REF; the legacy `/capabilities` alias is optional, as for status, D-002).

| Field | Type | Rule | Tag |
| --- | --- | --- | --- |
| plugin\_version | string | Free text, for display only | DECISION |
| api\_version | integer | 1 for this contract | DECISION |
| min\_client\_api\_version | integer | Lowest Python-server API version the plugin accepts; never above api\_version; 1 for this contract | DECISION |
| routes | array of `{method, path}` | Exactly the 5.2.1 catalogue, in any order, no duplicates | DECISION |
| element\_types | array of string | Exactly the 7.2.1 tokens, in any order, no duplicates | DECISION |

**5.2.1 Route catalogue for api\_version 1 (DECISION).** Path templates use `{id}` for one percent-encoded path segment (G-011).

| Method | Path | Clause |
| --- | --- | --- |
| GET | /api/v1/status | CL-HSK-001 |
| GET | /api/v1/capabilities | CL-HSK-002 |
| GET | /api/v1/project | CL-PRJ-001 |
| POST | /api/v1/elements | CL-ELM-001 |
| GET | /api/v1/elements/{id} | CL-ELM-002 |
| POST | /api/v1/elements/query | CL-ELM-002 |
| POST | /api/v1/elements/{id}/delete | CL-ELM-003 |

**T3 Behavior.**

- B1 (DECISION): before its first non-status tool call, the Python server reads capabilities. If its own API version is below `min_client_api_version`, or a route it needs is missing, it refuses every non-status tool with PLUGIN\_INCOMPATIBLE, with `details` `{"plugin_api_version": n, "missing_routes": [...]}`. CL-MCP-003 B1 and B2 give the exact rules, including when the check reruns and how `missing_routes` is ordered.
- B2 (REF): `compatibility.clientCompatible` in the status tool (CL-HSK-001 B3) is the result of this check.
- B3 (DECISION): works with no project open and never opens a session.
- B4 (DECISION): `routes` lists exactly the routes the plugin serves. A listed route never answers ROUTE\_NOT\_FOUND or METHOD\_NOT\_ALLOWED for its listed method.
- B5 (DECISION): adding a route raises `api_version`; removing or changing one also raises `min_client_api_version`.

**T4 Examples.** F-HSK-002-a (no project open).

**T5 Non-functional.** Read only; local response under 1 s.

| Test | Layer | Asserts |
| --- | --- | --- |
| T-HSK-002-01 | P | Field set and types; min\_client\_api\_version at most api\_version |
| T-HSK-002-02 | P | Every listed route is served (probed with a dummy ID and `{}` bodies, which never mutate) |
| T-HSK-002-03 | P | Routes equal the 5.2.1 catalogue exactly, with no duplicates |
| T-HSK-002-04 | P | element\_types equal the 7.2.1 tokens exactly |
| T-HSK-002-05 | C | The Python server refuses non-status tools when a route is missing (server\_conformance, CL-MCP-003) |

Needs no probes: it describes the bridge, not Cameo.

#### CL-ELM-002 Get and query elements

**T1 Intent.** Read back what was created, by ID or by listing a parent's children. It also makes "a failed write left nothing behind" observable over HTTP, which closes defect CD-005.

**T2 Interface.** MCP tools `cameo_get_element` and `cameo_query_elements` (REF; the reference queries by type, name, package and stereotype, with paging and compact or full views; compact and full views are deferred here).

- `GET /api/v1/elements/{id}` (DECISION) returns an element object: the five fields of the create response in 7.2.
- `POST /api/v1/elements/query` (DECISION; POST so filters travel as a JSON body). Response: `items` (array of element objects) and `next_cursor` (string, or null).

| Field | Type | Required | Rule |
| --- | --- | --- | --- |
| parent\_id | string | yes | Direct children of this element only |
| type | string | no | Exact match on the reported type (B5); no subtyping |
| name | string | no | Exact, case-sensitive match |
| stereotype | string | no | The element's applied\_stereotypes contains it |
| limit | integer | no | 1 to 500; default 100 |
| cursor | string or null | no | A previous page's next\_cursor; absent or null means the first page |

Errors: INVALID\_REQUEST, NO\_ACTIVE\_PROJECT, ELEMENT\_NOT\_FOUND (get), PARENT\_NOT\_FOUND (query).

**T3 Behavior.**

- **B1 Unknown ID.** (DECISION) 404 ELEMENT\_NOT\_FOUND with `details` `{"id": ...}`, the ID after percent-decoding.
- **B2 Round trip.** (DECISION) For any element a create returned, a get returns an identical object, field for field.
- **B3 Order.** (LIVE, P-ELM-012, 2026-12-23, Cameo 2024x Refresh 3 HF3) Children come back in Cameo's containment order, which is the order they were added (`c2`, `c0`, `c1` in, the same out), and repeated reads give the same order. `getOwnedElement` and `getPackagedElement` agree.
- **B4 Unknown parent.** (DECISION) 404 PARENT\_NOT\_FOUND with `details` `{"parent_id": ...}`.
- **B5 Reported type.** (DECISION) An element created from a 7.2.1 token reports that token in canonical form (D-012); a SysML element reports its SysML token, so a Block is "Block" and never "Class"; the root model reports "Model" with `parent_id` null. Any other element reports its UML metaclass name, which Cameo exposes as the element's EMF eClass name (LIVE, P-ELM-013, 2026-12-23, Cameo 2024x Refresh 3 HF3: `Class` for a class and `Model` for the root; the human type agrees, the Java class is an `...Impl`).
- **B6 Threading.** (REF) Reads run off the EDT (G-005).
- **B7 Stereotype order.** (DECISION) `applied_stereotypes` is sorted by name, in create, get and query alike.
- **B8 Cursors.** (DECISION) Opaque strings. A cursor is bound to `parent_id` and the three filters, not to `limit`, so the limit may change between pages. A cursor the plugin did not issue, or one reused with a different parent or filter, returns INVALID\_REQUEST with `details` `{"field": "cursor", "reason": "invalid"}`.
- **B9 Paging.** (DECISION) A page holds at most `limit` items. `next_cursor` is null exactly when no matching items remain, so there is never an empty last page. Paging is consistent only while the parent's children do not change: if they change between pages, items may be skipped or repeated, and a client that needs a consistent list queries again from the first page.
- **B10 Validation.** (DECISION) The first failing check returns INVALID\_REQUEST: (1) the body is not a JSON object (`not_a_json_object`); (2) an unknown field (`unknown`, G-014); (3) `parent_id` missing, `wrong_type` or `blank`; (4) `type`, `name` and `stereotype`, in that order, when present: `wrong_type` (null included) or `blank`; (5) `limit`: `wrong_type` unless a JSON integer (booleans and fractions are `wrong_type`), `out_of_range` outside 1 to 500; (6) `cursor`: `wrong_type` unless a string or null.
- **B11 Precedence.** (DECISION) INVALID\_REQUEST from B10, then NO\_ACTIVE\_PROJECT, then PARENT\_NOT\_FOUND, then INVALID\_REQUEST for an invalid cursor (B8).
- **B12 Filters.** (DECISION) Filters combine with AND. A `type` value outside the known tokens is allowed and simply matches nothing.

**T4 Examples.** F-ELM-002-a get, F-ELM-002-b unknown ID, F-ELM-002-c a first page with `limit` 1 and a `next_cursor`, F-ELM-002-d two filters combined.

**T5 Non-functional.** Read only. Pages are capped at 500 items; response time is not asserted.

| Test | Layer | Asserts | Backed by |
| --- | --- | --- | --- |
| T-ELM-002-01 | P | For every token that can be created under the root, the create type is canonical and a get returns the identical object | B2, B5, D-012 |
| T-ELM-002-01b | P | The root reports type Model and parent\_id null | B5 |
| T-ELM-002-02 | P | Unknown ID | B1 |
| T-ELM-002-02b | P | An encoded "/" stays inside one ID | B1, G-011 |
| T-ELM-002-02c | P | GET /api/v1/elements/query is METHOD\_NOT\_ALLOWED, never a lookup of an element called "query" | G-011 |
| T-ELM-002-03 | P | Name and type filters, combined with AND, case-sensitive, unknown type matches nothing; queried items equal their get | B2, B12 |
| T-ELM-002-03b | P | Type and stereotype filters do not follow subtyping (sysml-project) | B5, B12 |
| T-ELM-002-04 | P | Paging with limits 1 to 100 returns every child once, with no empty last page | B9 |
| T-ELM-002-04b | P | Order is the same between queries | B3 |
| T-ELM-002-05 | P | Foreign, cross-parent and cross-filter cursors are invalid; changing the limit is allowed | B8 |
| T-ELM-002-06 | P | A refused create (REQUIRED\_PROFILE\_MISSING) leaves nothing to find | CL-ELM-001 B1, B2 |
| T-ELM-002-07 | P | No project open | B11 |
| T-ELM-002-08 | P | Unknown parent | B4 |
| T-ELM-002-09 | P | Sixteen invalid bodies, each with its exact details | B10, G-014 |
| T-ELM-002-09b | P | A null cursor and the maximum limit are accepted | B9, B10 |

#### CL-ELM-003 Delete element, guarded

**T1 Intent.** Remove an element and everything it owns. It gives tests and users a cleanup path, and it is the first function to apply the guarded-write rule (G-007), which is why it absorbs the old CL-GRD-001 outline (D-010).

**T2 Interface.** MCP tool `cameo_delete_element` (REF; the reference deletes an element and its children with no preview step, so the guard is a DECISION here). HTTP `POST /api/v1/elements/{id}/delete` (DECISION). The body is a required JSON object; `{}` previews.

| Field | Type | Required | Rule |
| --- | --- | --- | --- |
| allow\_write | JSON boolean | no | Default false. Only `true` commits |

- Preview reply: `preview` (true), `would_delete` (array of `{id, type, name}`), `count` (integer, always the full total), `truncated` (boolean).
- Commit reply: exactly `{"preview": false, "deleted_count": n}`.

Errors: INVALID\_REQUEST, NO\_ACTIVE\_PROJECT, ELEMENT\_NOT\_FOUND, PROTECTED\_ELEMENT, ELEMENT\_READ\_ONLY, SESSION\_CONFLICT, TIMEOUT.

**T3 Behavior.**

- **B1 Preview by default.** (DECISION) Without `allow_write` true nothing changes, and a preview opens no write session.
- **B2 Ownership.** (REF) Owned elements are deleted with their owner.
- **B3 References owned elsewhere.** (LIVE for Generalizations, P-ELM-020, 2026-12-23, Cameo 2024x Refresh 3 HF3) Deleting a class also removes a Generalization owned by another class that points at it, leaving nothing dangling. (ASSUMED) Other relationship kinds and diagram shapes owned elsewhere. (DECISION) Whatever Cameo removes, the preview must list.
- **B4 Protected root.** (DECISION) The root model returns 422 PROTECTED\_ELEMENT with `details` `{"id": ...}`, for a preview as well as a commit, so a preview never promises what a commit would refuse.
- **B5 Atomic.** (DECISION; G-006) A commit deletes everything or nothing, in one session, which Cameo records as one undo step (LIVE, P-SES-002, see CL-ELM-001 B3).
- **B6 Unknown ID.** (DECISION) 404 ELEMENT\_NOT\_FOUND with `details` `{"id": ...}`; deleting the same element again gives the same error.
- **B7 Caps and counts.** (DECISION) A preview lists at most 500 entries and sets `truncated` when `count` exceeds 500. Commits are not capped. A preview's `count` equals the next commit's `deleted_count` when nothing changed in between.
- **B8 Read-only elements.** (DECISION) Elements Cameo will not let you delete, such as those in a used profile, return 422 ELEMENT\_READ\_ONLY with `details` `{"id": ...}`. (LIVE, P-ELM-021, 2026-12-23, Cameo 2024x Refresh 3 HF3) For an element of an attached profile (StandardProfile), `isEditable()` is false, `ProjectUtilities.isElementInAttachedProject` is true, and `ModelElementsManager.removeElement` throws `com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException` (no message) and removes nothing. So the plugin can find read-only elements with `isEditable()` before any removal, which a preview needs, and still map that exception to ELEMENT\_READ\_ONLY if one slips through.
- **B9 Listing order.** (DECISION) `would_delete` lists the target first, then its owned elements depth-first in containment order.
- **B10 Validation.** (DECISION) The first failing check returns INVALID\_REQUEST: (1) the body is not a JSON object, an empty body included (`not_a_json_object`); (2) an unknown field (`unknown`, G-014); (3) `allow_write` is not a JSON boolean (`wrong_type`), so the string "true", the number 1 and null never commit.
- **B11 Precedence.** (DECISION) INVALID\_REQUEST, NO\_ACTIVE\_PROJECT, ELEMENT\_NOT\_FOUND, PROTECTED\_ELEMENT, ELEMENT\_READ\_ONLY.

**T4 Examples.** F-ELM-003-a preview of a three-element tree, F-ELM-003-b its commit, F-ELM-003-c the protected root, F-ELM-003-d the string "true" rejected.

**T5 Non-functional.** Write timeout as G-008. Previews are capped at 500 entries.

| Test | Layer | Asserts | Backed by |
| --- | --- | --- | --- |
| T-ELM-003-01 | P | `{}` and `allow_write` false preview, list in B9 order and change nothing | B1, B9 |
| T-ELM-003-02 | P | A commit returns exactly `{preview: false, deleted_count: 1}`; a second delete is not found | B6 |
| T-ELM-003-03 | P | Owned elements are gone; siblings remain | B2 |
| T-ELM-003-04 | P | The root is protected in preview and commit | B4 |
| T-ELM-003-05 | P | Unknown ID in preview and commit | B6 |
| T-ELM-003-06 | P | Preview count equals the commit's deleted\_count | B7 |
| T-ELM-003-06b | P | 502 elements: the preview lists 500 and is truncated; the commit deletes all 502 | B7 |
| T-ELM-003-07 | P | Six invalid bodies, including non-boolean values that must not commit | B10 |
| T-ELM-003-08 | P | No project open | B11 |
| T-PH1-001 | P | The Phase 1 exit scenario in 5.1, end to end through every Phase 1 route | 5.1 |

### 5.3 Phase 1 clauses: the Python MCP server

Sections 5.2, 6 and 7 specify the HTTP boundary, which the plugin serves. This section specifies the other side: the Python MCP server that an MCP client launches, which turns each tool call into one plugin request. Every statement here is a DECISION. None depends on Cameo, so none needs a probe. The tests are layer C (Section 7.6): they launch the implementer's server as a subprocess, speak MCP to it over stdio, and point it at either the fake plugin or a scripted stub plugin. They live in the implementer package's `server_conformance/` suite.

#### CL-MCP-001 Transport, lifecycle and configuration

**T1 Intent.** Any MCP client must be able to launch the server, complete the handshake and list its tools, with or without a plugin running. Configuration must be small and fail loudly.

**T2 Interface.**

- **Transport (DECISION).** MCP over stdio, protocol revision `2025-06-18`. Each JSON-RPC 2.0 message is one line of UTF-8 JSON, terminated by `\n`, with no embedded newline. The server writes nothing to stdout except such messages; logs and diagnostics go to stderr.
- **Launch (DECISION).** The implementer documents one command that starts the server, with `-S` (A-005; for example `py -S -m cameo_mcp_server`). The conformance suite reads it from `CAMEO_SERVER_CMD`.
- **Configuration (DECISION).** Environment variables only:

| Variable | Default | Rule |
| --- | --- | --- |
| CAMEO\_BRIDGE\_PORT | 18740 | Decimal integer 1 to 65535: the plugin's port (A-002) |
| CAMEO\_BRIDGE\_READ\_TIMEOUT\_S | 10 | Positive decimal number of seconds, for read tools (G-008) |
| CAMEO\_BRIDGE\_WRITE\_TIMEOUT\_S | 30 | Positive decimal number of seconds, for write tools (G-008) |

The server always connects to `127.0.0.1` (A-003, A-004). It has no host setting.

**T3 Behavior.**

- B1 Initialize. (DECISION) The server answers `initialize` with `protocolVersion` `"2025-06-18"` whatever version the client requests; a client that cannot use it disconnects, as MCP version negotiation provides. `capabilities` contains `tools` (an object). `serverInfo` has string `name` and `version`.
- B2 No plugin needed to start. (DECISION) `initialize`, `notifications/initialized`, `ping` and `tools/list` never contact the plugin, so they succeed with no plugin running.
- B3 JSON-RPC hygiene. (DECISION) `ping` returns an empty result object. An unknown method returns JSON-RPC error -32601. A notification never gets a reply. Every reply carries the request's `id`.
- B4 Shutdown. (DECISION) When stdin reaches end of file, the server exits with status 0 within 5 s.
- B5 Bad configuration. (DECISION) An invalid value for any T2 variable, an empty one included, makes the server exit with a non-zero status before it reads stdin. An unset variable takes its default. It writes nothing to stdout and says why on stderr.
- B6 Start-up noise. (DECISION) Interpreter start-up code outside the server, such as a site-wide `sitecustomize` module that prints, never reaches stdout when the server is started with its documented command (A-005).

**T4 Examples.** None beyond the MCP specification's own.

**T5 Non-functional.** The server may handle requests one at a time. A client that needs concurrency must not expect it (CL-ELM-001 B9 serializes writes on the plugin side anyway).

| Test | Layer | Asserts | Backed by |
| --- | --- | --- | --- |
| T-MCP-001-01 | C | Initialize reply: protocol version, tools capability, serverInfo | B1 |
| T-MCP-001-02 | C | An unknown requested version still gets `2025-06-18` | B1 |
| T-MCP-001-03 | C | Initialize, ping and tools/list make no plugin request, and work with no plugin | B2 |
| T-MCP-001-04 | C | Ping, unknown method -32601, no reply to a notification, ids echoed | B3 |
| T-MCP-001-05 | C | Every stdout line of a whole session is one JSON-RPC 2.0 message | T2 transport |
| T-MCP-001-06 | C | Exits 0 within 5 s of stdin closing | B4 |
| T-MCP-001-07 | C | Invalid port and timeout values exit non-zero with empty stdout | B5 |
| T-MCP-001-08 | C | Requests go to `127.0.0.1` on CAMEO\_BRIDGE\_PORT | T2 configuration |
| T-MCP-001-09 | C | With a `sitecustomize.py` that prints to stdout placed first on PYTHONPATH, every stdout line is still a JSON-RPC message | B6, A-005 |

#### CL-MCP-002 Tool surface and result mapping

**T1 Intent.** Give every Phase 1 route exactly one tool, and make tool results machine-readable and identical in content to the plugin's replies, so that one contract covers both layers and the server adds no rules of its own.

**T2 Interface.**

**5.3.1 Tool catalogue for api\_version 1 (DECISION; tool names REF).** Every input schema is a JSON Schema object with `"type": "object"`, exactly the listed `properties`, exactly the listed `required` set, and `"additionalProperties": false`. Property types are as in the clause the route belongs to.

| Tool | Properties (required in bold) | Route | Kind |
| --- | --- | --- | --- |
| cameo\_status | none | GET /api/v1/status, then GET /api/v1/capabilities | read |
| cameo\_get\_capabilities | none | GET /api/v1/capabilities | read |
| cameo\_get\_project | none | GET /api/v1/project | read |
| cameo\_create\_element | **type**, **name**, **parent\_id**, metaclasses | POST /api/v1/elements | write |
| cameo\_get\_element | **id** | GET /api/v1/elements/{id} | read |
| cameo\_query\_elements | **parent\_id**, type, name, stereotype, limit, cursor | POST /api/v1/elements/query | read |
| cameo\_delete\_element | **id**, allow\_write | POST /api/v1/elements/{id}/delete | write |

**Tool results (DECISION).** Every `tools/call` that names a catalogue tool returns a result, never a JSON-RPC error, even when the call fails:

- Success: `isError` false, `structuredContent` the plugin's `data` object, and `content` exactly one item `{"type": "text", "text": <JSON of structuredContent>}`.
- Failure: `isError` true, `structuredContent` an error object `{"code", "message", "details"}` exactly as in G-001, and `content` exactly one text item holding its JSON.

Tests compare `structuredContent` and the parsed text, and never the text's formatting.

**Server error codes (DECISION).** These are added to G-012's list of codes the server raises and the plugin never does:

| Code | When | details |
| --- | --- | --- |
| PLUGIN\_UNREACHABLE | Nothing accepts a connection on the port, or the connection drops before a full reply | `{"port": n}` |
| PLUGIN\_OUT\_OF\_SYNC | The plugin answers a catalogue route with ROUTE\_NOT\_FOUND, METHOD\_NOT\_ALLOWED, or a 404 that is not a G-001 envelope | `{"method": "...", "path": "<template from 5.2.1>"}` |
| PLUGIN\_INCOMPATIBLE | CL-MCP-003 B2 | `{"plugin_api_version": n or null, "missing_routes": [...]}` |
| PLUGIN\_PROTOCOL\_ERROR | Any other reply that is not a G-001 envelope | `{"http_status": n}` |

Server-side TIMEOUT reuses the plugin's code with `details` `{"timeout_s": x}` (CL-MCP-003 B6).

**T3 Behavior.**

- B1 One tool, one request. (DECISION) A catalogue tool sends exactly one plugin request for its route (cameo\_status sends two, CL-MCP-003 B5) and never retries, because writes are not idempotent (CL-ELM-001 B7).
- B2 Bodies pass through. (DECISION) For cameo\_create\_element and cameo\_query\_elements the server sends the call's `arguments` object, unchanged, as the request body. It does not validate them. The plugin's B10 checks and their `details` reach the client unchanged, so INVALID\_REQUEST means the same thing in both layers.
- B3 Path IDs. (DECISION) For cameo\_get\_element and cameo\_delete\_element the server removes `id` from the arguments and percent-encodes it as one path segment: every byte of its UTF-8 form outside RFC 3986's unreserved set (`A-Z a-z 0-9 - . _ ~`) becomes `%XX`, so "/" is sent as `%2F`. cameo\_delete\_element sends what is left of the arguments as its body: `{}` when only `id` was given.
- B4 Server-side validation. (DECISION) Only arguments that never reach a body are checked by the server, before any plugin request. Each failure is INVALID\_REQUEST with the plugin's `details` conventions (G-014): (1) an argument outside the tool's properties, the alphabetically first one reported (`unknown`), for cameo\_status, cameo\_get\_capabilities, cameo\_get\_project, cameo\_get\_element and cameo\_delete\_element; (2) `id` absent (`missing`), not a string, null included (`wrong_type`), or blank after trimming (`blank`). An absent `arguments` counts as `{}`.
- B5 Plugin errors pass through. (DECISION) A G-001 failure envelope becomes a failed tool result with the plugin's error object unchanged, except ROUTE\_NOT\_FOUND and METHOD\_NOT\_ALLOWED, which become PLUGIN\_OUT\_OF\_SYNC (CL-HSK-001 B4).
- B6 Unknown tool. (DECISION) A `tools/call` naming a tool outside the catalogue, or whose `arguments` is present but not an object, returns JSON-RPC error -32602 and makes no plugin request.
- B7 Listing. (DECISION) `tools/list` returns the catalogue in one page, with no `nextCursor`.

**T4 Examples.** F-MCP-002-a: `cameo_get_element` with `{"id": "a/b"}` against a plugin with no such element sends `GET /api/v1/elements/a%2Fb` and returns `isError` true with `structuredContent` `{"code": "ELEMENT_NOT_FOUND", "message": "...", "details": {"id": "a/b"}}`.

**T5 Non-functional.** No limits beyond the plugin's.

| Test | Layer | Asserts | Backed by |
| --- | --- | --- | --- |
| T-MCP-002-01 | C | tools/list is exactly 5.3.1: names, properties, required, additionalProperties false, one page | 5.3.1, B7 |
| T-MCP-002-02 | C | A success result carries the plugin's data as structuredContent and as JSON text | Tool results |
| T-MCP-002-03 | C | Plugin errors (invalid create, unknown element, no project) reach the client unchanged | B5, B2 |
| T-MCP-002-04 | C | IDs are percent-encoded as one segment, including "/", space, "%" and non-ASCII | B3, F-MCP-002-a |
| T-MCP-002-05 | C | Create and query arguments are sent verbatim, invalid ones included | B2 |
| T-MCP-002-06 | C | Delete sends its remaining arguments as the body, `{}` when only `id` is given | B3 |
| T-MCP-002-07 | C | Server-side validation: unknown arguments and bad IDs, with no plugin request | B4 |
| T-MCP-002-08 | C | Unknown tool and non-object arguments are -32602; absent arguments mean `{}` | B6, B4 |
| T-MCP-002-09 | C | The Phase 1 exit scenario (5.1) end to end through the MCP tools, against the fake plugin | 5.1, B1 |
| T-MCP-002-10 | C | Each tool sends exactly one request (status two) and never retries | B1 |

#### CL-MCP-003 Plugin guard: compatibility, reachability and timeouts

**T1 Intent.** Detect a mismatched or missing plugin before any model call, turn every way the plugin can fail into a stable error code, and never leave a client waiting longer than G-008 allows. This clause makes CL-HSK-001 B3 and B4 and CL-HSK-002 B1 and B2 precise.

**T2 Interface.** No tools of its own. The server's own API version is 1, and it needs all seven routes in 5.2.1.

**T3 Behavior.**

- B1 When the check runs. (DECISION) Before the first call of any tool other than cameo\_status, and whenever no check result is held, the server reads GET /api/v1/capabilities. It holds the result, compatible or not, until cameo\_status runs again (which always checks afresh) or any plugin request fails as PLUGIN\_UNREACHABLE (which drops it). A failed capabilities request is not held as a result.
- B2 Compatibility. (DECISION) The plugin is compatible when the capabilities reply is a success envelope whose `api_version` and `min_client_api_version` are integers, whose `min_client_api_version` is at most 1, and whose `routes` contain every 5.2.1 route. Otherwise every tool except cameo\_status returns PLUGIN\_INCOMPATIBLE without calling its route. `plugin_api_version` is the reply's `api_version` when that is an integer, and null otherwise. `missing_routes` lists the needed routes that are not offered, as `{"method", "path"}` objects sorted by path and then method (all seven when `routes` is absent or not a list). This is the `details` CL-HSK-002 B1 names.
- B3 Check failures. (DECISION) If the capabilities request fails, the tool returns that failure (PLUGIN\_UNREACHABLE, PLUGIN\_OUT\_OF\_SYNC, PLUGIN\_PROTOCOL\_ERROR or TIMEOUT) and the check runs again on the next call.
- B4 Precedence. (DECISION) For any tool call: (1) JSON-RPC errors (CL-MCP-002 B6), (2) server-side INVALID\_REQUEST (CL-MCP-002 B4), (3) the compatibility check (B1 to B3), (4) the route request and its result (CL-MCP-002 B5). This mirrors G-010: checks that need no I/O come first.
- B5 Status. (DECISION) cameo\_status is never refused for incompatibility. It sends GET /api/v1/status and, if that succeeds, runs a fresh check (B1). Its result is the status `data` plus `compatibility`: `{"clientCompatible": bool, "client_api_version": 1, "plugin_api_version": n or null, "missing_routes": [...]}`, with the B2 rules. If the check fails as in B3, clientCompatible is false, plugin\_api\_version is null and all seven routes are missing. A failed status request makes the tool fail with that error. Once a status call finds the plugin compatible, the other tools work again: this is how a client recovers after redeploying (CL-HSK-001 B3).
- B6 Timeouts. (DECISION) The server waits at most CAMEO\_BRIDGE\_WRITE\_TIMEOUT\_S for a write tool's request and CAMEO\_BRIDGE\_READ\_TIMEOUT\_S for every other request, the capabilities check included (5.3.1 Kind). When that time passes, the tool returns TIMEOUT with `details` `{"timeout_s": x}`, where x is the limit as configured. A write that timed out may still have been committed by the plugin, so the client must read back before repeating it. A TIMEOUT from the plugin itself (G-008, after 25 s) passes through unchanged, with its `{"started"}` details.
- B7 Unreachable. (DECISION) A refused connection, or one that drops before a complete reply, is PLUGIN\_UNREACHABLE. It is never cached (B1): the next call tries again.

**T4 Examples.** F-MCP-003-a: a plugin whose capabilities omit `POST /api/v1/elements/{id}/delete` makes cameo\_get\_project return PLUGIN\_INCOMPATIBLE with `details` `{"plugin_api_version": 1, "missing_routes": [{"method": "POST", "path": "/api/v1/elements/{id}/delete"}]}`, and GET /api/v1/project is never sent.

**T5 Non-functional.** Timeouts as B6. The check adds one read before the first tool call and after each reconnect.

| Test | Layer | Asserts | Backed by |
| --- | --- | --- | --- |
| T-MCP-003-01 | C | One capabilities read before the first tool call, then none until status runs | B1 |
| T-HSK-002-05 | C | A missing route refuses every non-status tool with PLUGIN\_INCOMPATIBLE and exact details, and sends no route request | B2, F-MCP-003-a |
| T-MCP-003-02 | C | `min_client_api_version` above 1, and malformed capabilities, are incompatible | B2 |
| T-HSK-001-04 | C | Status reports clientCompatible false and other tools are refused; after a fix, a status call restores them | B5, CL-HSK-001 B3 |
| T-MCP-003-03 | C | No plugin: PLUGIN\_UNREACHABLE with the port, for status and other tools; a plugin started later is used at once | B3, B7 |
| T-MCP-003-04 | C | ROUTE\_NOT\_FOUND, METHOD\_NOT\_ALLOWED and an HTML 404 are PLUGIN\_OUT\_OF\_SYNC with the route template | CL-MCP-002 B5, CL-HSK-001 B4 |
| T-MCP-003-05 | C | An HTML 500 and a 200 that is not JSON are PLUGIN\_PROTOCOL\_ERROR | Server error codes |
| T-MCP-003-06 | C | Read timeout gives TIMEOUT; a write slower than the read limit but within the write limit succeeds, and nothing is retried | B6, CL-MCP-002 B1 |
| T-MCP-003-07 | C | Server-side INVALID\_REQUEST comes before the compatibility check | B4 |
| T-MCP-003-08 | C | The status result: status data plus the compatibility object, in compatible and failed-check cases | B5 |

## 6. Worked clause: CL-HSK-001 Status

**T1 Intent.** Let a client learn, cheaply and without touching the model, whether the plugin is alive and whether it matches the client.

**T2 Interface.**

- MCP tool `cameo_status` (REF), no parameters.
- HTTP `GET /api/v1/status` (REF). The reference also serves a legacy `/status` alias; this contract does not require it (D-002).
- Success data (DECISION; field set partly pending probes): `plugin_version` (string), `api_version` (integer), `cameo_version` (string or null), `project_open` (boolean), `port` (integer).
- The MCP tool returns that data plus `compatibility.clientCompatible` (boolean; field name REF).

**T3 Behavior.**

- B1 (DECISION): status works with no project open and reports `project_open=false`.
- B2 (DECISION): status never touches the EDT or a session, so it answers while the EDT is busy. The reference notes that Relation Map refresh can block the EDT.
- B3 (DECISION): when `clientCompatible` is false, the Python server refuses every non-status tool until the plugin is redeployed. The reference tells the operator to stop and redeploy in that case.
- B4 (DECISION): an unreachable plugin yields PLUGIN\_UNREACHABLE. HTTP 404 on a route the client knows yields PLUGIN\_OUT\_OF\_SYNC; the reference diagnoses a 404 after an update as a client and plugin mismatch.
- B5 (LIVE, P-ENV-001, Cameo 2024x Refresh 3 HF3): the public API does not expose the product version. `Application.getOpenAPIVersion()` returns the API version (`1.2`), and `Application.getVersionManager()` returns an obfuscated class with no public interface. The build appears only in the file name of the jar that holds `com.nomagic.magicdraw.core.Application`: `core-2024.3.0-36-a3eb0400.jar`.
- B6 (DECISION, D-025): `cameo_version` comes from that jar's file name, not its path. If the whole name matches `core-(\d+(?:\.\d+)*)-(\d+)-[0-9a-f]+\.jar`, `cameo_version` is the first group, a hyphen and the second group (`"2024.3.0-36"` above). In every other case, `cameo_version` is null: another name, a class with no code source, or any error while reading it. Reading it never fails the status call. The pattern is `CAMEO_VERSION_JAR_RE` in `contract_constants.py`.

**T4 Examples.** F-HSK-001-a healthy with a project; F-HSK-001-b healthy with no project; F-HSK-001-c incompatible client; F-HSK-001-d plugin down. Payloads are captured after the first reviewed live run.

**T5 Non-functional.** Loopback bind only; local response under 1 s (DECISION).

**Tests.** T-HSK-001-01 schema validates (contract layer). T-HSK-001-02 no-project case (Java handler against the fake executor). T-HSK-001-03 answers while the fake EDT is blocked. T-HSK-001-04 mismatch refuses other tools (layer C, CL-MCP-003 B5). T-HSK-001-05 non-loopback bind is rejected. T-HSK-001-06 live conformance of -01 and -02. T-HSK-001-07 (Java handler against the fake executor) checks B6: `core-2024.3.0-36-a3eb0400.jar` gives `"2024.3.0-36"`; `core-2024.3.0-36.jar`, `other-2024.3.0-36-a3eb0400.jar`, a missing code source and a throwing lookup each give null. On a live Cameo, T-HSK-001-06 also checks that `cameo_version` matches what P-ENV-001 derives from `installTail`.

### 6.1 CL-PRJ-001 Get project

**T1 Intent.** Tell a client which project is open and hand it the root model ID that every create request needs as its first parent (defect CD-002).

**T2 Interface.** MCP tool `cameo_get_project` (REF; the reference returns the project name, file path and root model ID). HTTP `GET /api/v1/project` (DECISION). Success data (DECISION): `name` (string), `file_path` (string, or null for a project never saved), `root_model_id` (string).

**T3 Behavior.** B1 (DECISION): with no project open the reply is 409 NO\_ACTIVE\_PROJECT with empty `details`. B2 (DECISION): read only, served off the EDT (G-005). B3 (LIVE, P-PRJ-001, 2026-12-23, Cameo 2024x Refresh 3 HF3): `Project.getFileName()` returns the project's absolute `.mdzip` path; `getFilePath` and `getLocationURI` do not exist. A project made with File > New Project already has its path, so the UI offers no never-saved project. (DECISION) `file_path` is `getFileName()`, or null when that is null or empty.

**T4 Examples and T5 Non-functional.** F-PRJ-001-a and -b (illustrative). Local response under 1 s (DECISION).

**Tests.** T-PRJ-001-01 schema. T-PRJ-001-02 no project returns 409.

### 6.2 CL-GLB-001 Envelope and routing

**T1 Intent.** Make every reply, including failures and unroutable requests, machine-readable in one envelope with a stable status mapping.

**T2 Interface.** Rules G-001, G-002, G-010 and G-011 apply to every route under `/api/v1`.

**T3 Behavior.** B1 (DECISION): an unknown route returns 404 ROUTE\_NOT\_FOUND in the envelope, never an HTML page. B2 (DECISION): a known route with the wrong method returns 405 METHOD\_NOT\_ALLOWED. B3 (DECISION): every success reply is `ok` true with an object `data`; every failure has string `code` and `message` and object `details`; an unexpected failure is 500 INTERNAL\_ERROR with no stack trace.

**T4 Examples and T5 Non-functional.** None needed beyond the envelope in G-001.

**Tests.** T-GLB-001-01 unknown route. T-GLB-001-02 wrong method. T-GLB-001-03 success envelope.

## 7. Worked clause: CL-ELM-001 Create element

### 7.1 T1 Intent

Create one model element of a supported type under a given parent, as a single undoable change, and return its identity. Every later modeling capability depends on this one.

### 7.2 T2 Interface

MCP tool `cameo_create_element` (REF). HTTP `POST /api/v1/elements` (DECISION).

| Field | Type | Required | Rule | Tag |
| --- | --- | --- | --- | --- |
| type | string | yes | Exactly one token from 7.2.1, case-sensitive; otherwise UNSUPPORTED\_TYPE | DECISION |
| name | string | see B8 | Stored exactly as given, no trimming | DECISION |
| parent\_id | string | yes | ID of an existing element in the active project | REF (the reference example uses the root model ID) |
| metaclasses | array of string | only for Stereotype | UML metaclass names to bind; allowed values OPEN | REF |

Response `data` (DECISION): `id`, `type` (canonical token), `name`, `parent_id`, `applied_stereotypes` (array of names).

Error codes (all DECISION; Cameo exceptions observed live: `IllegalArgumentException` from `addElement` for an incompatible parent (B6), `IllegalStateException` from `createSession` when a session is open (G-004), `ReadOnlyElementException` for a read-only element (CL-ELM-003 B8)): INVALID\_REQUEST, UNSUPPORTED\_TYPE, PARENT\_NOT\_FOUND, NO\_ACTIVE\_PROJECT, REQUIRED\_PROFILE\_MISSING, INVALID\_PARENT\_FOR\_TYPE, SESSION\_CONFLICT, TIMEOUT, INTERNAL\_ERROR.

**7.2.1 Supported type tokens (REF, from the reference README):** Package, Profile, Stereotype, Class, Block, Property, FlowProperty, Port, Interface, Activity, UseCase, Actor, StateMachine, Region, State, Pseudostate, InitialState, Requirement, InterfaceBlock, ConstraintBlock, ValueType, DataType, Signal, Enumeration, Component, Comment, Constraint, CallBehaviorAction, OpaqueAction, ActivityPartition, InitialNode, ActivityFinalNode, FlowFinalNode, DecisionNode, MergeNode, ForkNode, JoinNode, InputPin, OutputPin, Operation. The SysML aliases the reference names are Block, Requirement, ConstraintBlock, InterfaceBlock, ValueType and FlowProperty; the complete SysML set is OPEN. Region is not in the reference's list; the contract adds it (DECISION, D-030), so that States have a parent (B12).

### 7.3 T3 Behavior

- **B1 SysML types need their stereotype.** (LIVE, P-ELM-002 and P-ELM-004, 2026-12-23, Cameo 2024x Refresh 3 HF3) Without SysML, `StereotypesHelper.getStereotype(project, "Block", "SysML")` returns null, and applying a null stereotype throws `IllegalArgumentException` and applies nothing. With SysML, all six SysML stereotypes in 7.2.1 resolve under profile name "SysML", although they are owned by its sub-packages (Block and ValueType in Blocks, ConstraintBlock in ConstraintBlocks, InterfaceBlock and FlowProperty in Ports&Flows, Requirement in Requirements); `addStereotype` on a new Class makes a Block whose eClass stays `Class` while its human type becomes `Block`. (DECISION) For each SysML type the element is created with the matching SysML stereotype applied. If the stereotype cannot be resolved the request fails with REQUIRED\_PROFILE\_MISSING and creates nothing. It must never fall back to a plain UML element. Cameo supplies the lookup; the error is a bridge rule layered on top of it, because Cameo would only throw.
- **B2 Atomic on failure.** (DECISION; mechanism LIVE through P-SES-001, see G-006) Any failure after the session opens cancels it and leaves the model unchanged.
- **B3 One session, one undo step.** (LIVE, P-SES-002, 2026-12-23, Cameo 2024x Refresh 3 HF3) Each request opens and closes exactly one session, so Cameo's undo reverts the whole creation: after two committed sessions, one `project.getCommandHistory().undo()` (class `com.nomagic.magicdraw.commands.CommandHistory`) removed the whole second session, a package and the class inside it, and kept the first.
- **B4 Pseudostate.** (REF plus DECISION D-004) Creates an initial pseudostate and echoes type Pseudostate. InitialState creates the same thing and is an alias: the create response and every later read report it as Pseudostate (D-012). Other pseudostate kinds are out of scope and are rejected with UNSUPPORTED\_TYPE. Its parent must be a Region (B12).
- **B5 Duplicate names.** (LIVE, P-ELM-003, 2026-12-23, Cameo 2024x Refresh 3 HF3) Cameo lets two siblings share a name; each gets its own ID. (DECISION) The bridge adopts this: a create never fails because a sibling has the same name. Test T-ELM-001-11.
- **B6 Parent compatibility.** (DECISION, D-029) Cameo decides: the plugin adds the element with `ModelElementsManager.addElement` and, if that throws `IllegalArgumentException`, cancels the session and returns 422 INVALID\_PARENT\_FOR\_TYPE with `details` `{"type": <token>, "parent_type": <the parent's reported type>}`. SysML tokens and InitialState take their base metaclass's row and column (`BASE_METACLASS` in `contract_constants.py`). (LIVE, P-ELM-010 r1 and r2, 2026-12-23, Cameo 2024x Refresh 3 HF3) What Cameo accepts for all 32 metaclass tokens under 11 parent kinds; every other pair threw `IllegalArgumentException` (also `PARENT_RULES` in `contract_constants.py`):

| Types | Accepted parents (of Model, Package, Profile, Class, Interface, Component, Activity, StateMachine, Region, UseCase, OpaqueAction) |
| --- | --- |
| Comment, Constraint | all eleven |
| Activity, StateMachine, UseCase | Activity, Class, Component, Interface, Model, Package, Profile, StateMachine, UseCase |
| Actor, Class, Component, DataType, Enumeration, Interface, Signal, Stereotype | Activity, Class, Component, Interface, Model, Package, Profile, StateMachine |
| Operation, Port, Property | Activity, Class, Component, Interface, StateMachine |
| Package, Profile | Component, Model, Package, Profile |
| InputPin, OutputPin | Activity, OpaqueAction |
| Pseudostate | Region, StateMachine |
| ActivityFinalNode, ActivityPartition, CallBehaviorAction, DecisionNode, FlowFinalNode, ForkNode, InitialNode, JoinNode, MergeNode, OpaqueAction | Activity |
| State | Region |

  Not yet probed: parent kinds outside these eleven (for example an Enumeration, a Signal or a CallBehaviorAction as the parent); the plugin still lets Cameo decide, and the fake answers 501. Region as a child is known only under a StateMachine (B12); the fake answers 501 for its other parents until P-ELM-014.
- **B7 Not idempotent.** (DECISION) Repeating a request creates another element, subject to B5.
- **B8 Names.** (LIVE, P-ELM-011 r1 and r2, 2026-12-23, Cameo 2024x Refresh 3 HF3) Cameo accepts every one of the 31 named metaclass tokens with no name, a null, an empty or an all-spaces name. It stores "" for no name and for null, and keeps "" and "   " as given; a read never returns a null name for a named element. Comment is not a named element. (DECISION) The bridge stays stricter than Cameo: `name` is required and non-blank (B10).
- **B9 Serialization.** (REF) Concurrent create requests are serialized; the second waits, and neither interleaves with the other's session.

* **B10 Request validation.** (DECISION) The first failing check returns INVALID\_REQUEST with `details` `{"reason": ...}`, plus `"field"` where a field applies. In order: (1) the body is not a JSON object (`not_a_json_object`, no field); (2) a field other than type, name, parent\_id or metaclasses is present, the alphabetically first one reported (G-014) (`unknown`); (3) for type, name and parent\_id in that order, the field is absent (`missing`), is not a string (`wrong_type`) or is blank after trimming (`blank`); (4) metaclasses is present on a type other than Stereotype (`not_allowed`) or is not an array of strings (`wrong_type`). Tests: T-ELM-001-09.
* **B11 Error precedence.** (DECISION) First match wins, in this order: INVALID\_REQUEST, NO\_ACTIVE\_PROJECT, UNSUPPORTED\_TYPE, PARENT\_NOT\_FOUND, REQUIRED\_PROFILE\_MISSING, INVALID\_PARENT\_FOR\_TYPE. Tests: T-ELM-001-10a to -10d.
* **B12 State machines.** (DECISION, D-030) UML puts states in Regions, not directly in a StateMachine, and Cameo accepts a State only in a Region (B6, LIVE). So: (1) creating a StateMachine also creates one Region inside it, named after the machine: its name plus " region", so machine "M" gets "M region" (`DEFAULT_REGION_NAME`; non-blank because the machine's name is, B8), in the same session. If Cameo's factory already supplies a Region, the plugin names that one rather than adding a second; the reply is the StateMachine, and a client finds the Region by listing its children. (2) Region is a token: a further Region can be created in a StateMachine (and, once P-ELM-014 confirms it, in a State, making it composite). (3) State and the initial pseudostate (Pseudostate or InitialState) need a Region parent. Cameo accepts an initial pseudostate directly under a StateMachine, where it would become a connection point, which UML reserves for entry and exit points; the bridge refuses that pair with INVALID\_PARENT\_FOR\_TYPE (`BRIDGE_REFUSED_PAIRS` in `contract_constants.py`). (ASSUMED until P-ELM-014) Whether `createStateMachineInstance()` already comes with a Region, whether a State accepts a Region, and whether `setKind(PseudostateKindEnum.INITIAL)` works as written. Test: T-ELM-001-16.

### 7.4 T4 Examples

Illustrative payloads in the DECISION schema. They are replaced by captured payloads after the first reviewed live run.

- **F-ELM-001-a, success.** Request `{"type":"Block","name":"Sensor","parent_id":"<ID:1>"}`. Response `{"ok":true,"data":{"id":"<ID:2>","type":"Block","name":"Sensor","parent_id":"<ID:1>","applied_stereotypes":["Block"]}}`.
- **F-ELM-001-b, no SysML profile.** Same request. Response `{"ok":false,"error":{"code":"REQUIRED_PROFILE_MISSING","details":{"stereotype":"Block"}}}`, and the model is unchanged.
- **F-ELM-001-c, unsupported type.** Request type `Widget`. Response error code UNSUPPORTED\_TYPE with details `{"type":"Widget"}`.
- **F-ELM-001-d, unknown parent.** Response error code PARENT\_NOT\_FOUND with details `{"parent_id":"<ID:9>"}`.

### 7.5 T5 Non-functional

- The plugin waits at most 25 s for a write (G-008). On timeout it returns TIMEOUT with `details` `{"started": false}` (cancelled, nothing written, no session) or `{"started": true}` (the write may still commit).
- Requests are accepted only on loopback (A-004).
- Size limits on names are OPEN and not asserted.

### 7.6 Test obligations

Layers: C is the Python server against the fake plugin or a scripted stub plugin, driven over MCP stdio (Section 5.3), J is the Java handler against the fake Cameo executor, L is live conformance, and P is the black-box conformance suite against a plugin's HTTP boundary (it runs against the fake plugin, the implementer's plugin and a live Cameo).

| Test | Layer | Asserts | Backed by |
| --- | --- | --- | --- |
| T-ELM-001-01 | C, J | A valid request returns the schema in 7.2 | F-ELM-001-a |
| T-ELM-001-02 | C | No token in 7.2.1 is rejected as UNSUPPORTED\_TYPE (acceptance also depends on B6); any other token is | 7.2.1, F-ELM-001-c |
| T-ELM-001-03 | J | A SysML type without the profile fails with REQUIRED\_PROFILE\_MISSING and creates nothing | B1, F-ELM-001-b |
| T-ELM-001-04 | C, J | An unknown parent returns PARENT\_NOT\_FOUND | F-ELM-001-d |
| T-ELM-001-05 | J | A forced mid-request failure leaves the model unchanged and no open session | B2 |
| T-ELM-001-06 | J | One session is opened and closed per request | B3 |
| T-ELM-001-07 | J | Two concurrent requests are serialized | B9 |
| T-ELM-001-08 | L | T-ELM-001-01 and -03 pass on a live Cameo | every LIVE statement |
| T-ELM-001-01b | P | The name is returned exactly as given, including spaces and accents | 7.2 name rule |
| T-ELM-001-09 | P | Each invalid body listed in B10 returns INVALID\_REQUEST with the stated details | B10 |
| T-ELM-001-10a to -10d | P | Error precedence: validation, then project, then type, then parent, then profile | B11, G-010 |
| T-ELM-001-11 | P | Two creates with the same name under one parent both succeed, with different IDs, and a name query finds both | B5 |
| T-ELM-001-12 | P | Package under a Class and Property under a Package return INVALID\_PARENT\_FOR\_TYPE with `{"type", "parent_type"}` and create nothing; Property under a Class succeeds | B6 |
| T-ELM-001-13 | J | A write that cannot start within 25 s returns TIMEOUT `{"started": false}` and never runs | G-008 |
| T-ELM-001-14 | J | A write that overruns 25 s returns TIMEOUT `{"started": true}` | G-008 |
| T-ELM-001-15 | J | With a session already open, a create returns 409 SESSION\_CONFLICT and the open session is untouched | G-004 |
| T-ELM-001-16 | P | A StateMachine "M" comes with one Region named "M region"; State and InitialState go in it; State, InitialState and Pseudostate directly under the StateMachine are refused; a second Region can be added | B12 |

### 7.7 Open items blocking READY

- B1: closed. P-ELM-002 and P-ELM-004 reviewed (LIVE).
- B2: P-SES-001 reviewed; the cancel mechanism is LIVE (G-006).
- B3: closed. P-SES-002 reviewed (LIVE).
- B5: closed. P-ELM-003 reviewed (LIVE); T-ELM-001-11 tests it.
- B6 and B8: closed for all 32 metaclass tokens (P-ELM-010 and P-ELM-011 r1 and r2, LIVE). The fake answers 501 only for parent kinds not probed. The State and Region gap is closed by B12 (D-030); P-ELM-014 confirms its assumptions.
- The mapping from Cameo exceptions to error codes needs the failing cases from the probes above.

* Closed in v0.4: whether a failed create left nothing behind is now checked through CL-ELM-002 (T-ELM-002-06), which closes CD-005.

## 8. Probe backlog

| Probe | Hypothesis | Informs | Phase | State |
| --- | --- | --- | --- | --- |
| P-ENV-001 | Environment fingerprint: Java, Groovy, bound variables, where the Cameo version can be read, root element ID format | G-003, CL-HSK-001 B5 | 1 | **Reviewed** (2026-12-23; three live runs, r1 to r3, each stable; Cameo 2024x Refresh 3 HF3, core 2024.3.0-36, Java 17.0.19, Groovy 5.0.6). The bindings hold. The root model ID is `eee_1045467100313_135436_1`, and the normalizer recognises it. No public API gives the product version; the build is in the core jar's file name (CL-HSK-001 B5 LIVE, B6 D-025) |
| P-PRJ-001 | Name, file path and root ID can be read; the file path is null or empty for an unsaved project | CL-PRJ-001 B3 | 1 | **Reviewed** (r2, LIVE 2026-12-23): `getFileName()` gives the absolute `.mdzip` path, for a new UML project too; a never-saved project is not reachable from the UI, so B3's null case is a DECISION |
| P-SES-001 | A cancelled session leaves no element behind and no session open | G-006, CL-ELM-001 B2 | 1 | **Reviewed** (r2, LIVE 2026-12-23): present in the root during the session, gone with no owner after the cancel, no session open; stable over 3 runs |
| P-ELM-001 | A plain Class created in the root model returns an ID and is owned by the root | CL-ELM-001 | 1 | **Reviewed** (r2, LIVE 2026-12-23): ID shape `_####x_#_x#x##xx_#############_######_####`, now normalized whole; owned by the root; found once |
| P-ELM-002 | Without the SysML profile the Block stereotype does not resolve and applying it fails | CL-ELM-001 B1 | 1 | **Reviewed** (r2, LIVE 2026-12-23, UML project): the Block lookup returns null; applying null throws `IllegalArgumentException`; nothing applied |
| P-ELM-003 | Two siblings can share a name | CL-ELM-001 B5 | 1 | **Reviewed** (LIVE 2026-12-23): two same-name siblings both created, distinct IDs |
| P-ELM-012 | Children come back in creation order, the same on every read | CL-ELM-002 B3 | 1 | **Reviewed** (LIVE 2026-12-23): containment order is the order added, the same on every read |
| P-ELM-013 | Type names Cameo exposes for the root Model and plain UML elements (eClass, human type, Java class) | CL-ELM-002 B5 | 1 | **Reviewed** (LIVE 2026-12-23): eClass and human type both `Class` and `Model` |
| P-ELM-020 | Deleting a class removes a Generalization owned by another class that points at it | CL-ELM-003 B3 | 1 | **Reviewed** (LIVE 2026-12-23): the Generalization owned by B is removed with A |
| P-ELM-021 | Elements of a used profile are not editable, and how Cameo signals an attempt to remove one | CL-ELM-003 B8 | 1 | **Reviewed** (LIVE 2026-12-23): StandardProfile is not editable; `removeElement` throws `ReadOnlyElementException` and removes nothing |
| P-SES-002 | Closing a session commits one undo step | CL-ELM-001 B3, CL-ELM-003 B5 | 1 | **Reviewed** (LIVE 2026-12-23): one `CommandHistory.undo()` reverts exactly the last session |
| P-SES-003 | Stuck-session and reset behavior, including the double-commit exception | G-006 | 1 | **Reviewed** (LIVE 2026-12-23): one session at a time; misuse throws `IllegalStateException`; cancel recovers a stuck session |
| P-THR-001 | Reads off the EDT are safe while a write is in flight | G-005 | 1 | **Reviewed** (LIVE 2026-12-23): no read errors off the EDT, but reads see uncommitted elements (D-026) |
| P-THR-002 | An EDT dispatch that overruns the timeout can be abandoned cleanly | G-008 | 1 | **Reviewed** (LIVE 2026-12-23): a queued write is cancelled cleanly; a started write commits after the timeout (D-027) |
| P-ELM-004 | With SysML present, Block creation applies the stereotype | CL-ELM-001 B1 | 1 | **Reviewed** (LIVE 2026-12-23): Block applied, eClass Class, human type Block; all six SysML stereotypes resolve |
| P-ELM-010 | (type, parent type) compatibility matrix | CL-ELM-001 B6 | 1 | **Reviewed** (r1 and r2, LIVE 2026-12-23): 32 tokens × 11 parent kinds; refusals are `IllegalArgumentException` (D-029) |
| P-ELM-011 | Unnamed and blank-name creation by type | CL-ELM-001 B8 | 1 | **Reviewed** (r1 and r2, LIVE 2026-12-23): all 31 named types accept any name; unset and null stored as "" |
| P-ELM-014 | How Cameo builds state machines: Regions from the factory, a Region in a StateMachine and in a State, nested States, the initial pseudostate kind, an initial pseudostate under a StateMachine | CL-ELM-001 B12 | 1 | Written (2026-12-23); testbed passes; live run pending |

The draft probes use Cameo API names written from general knowledge. They are unverified until a human reviews them against a live run.

## 9. Traceability matrix

| Requirement | Clause | Tests | Probes and fixtures |
| --- | --- | --- | --- |
| Create a typed element atomically | CL-ELM-001 | T-ELM-001-01 to -08, -11 to -16 | P-ELM-001, P-SES-001; F-ELM-001-a |
| Reject SysML elements without a profile | CL-ELM-001 B1 | T-ELM-001-03 | P-ELM-002; F-ELM-001-b |
| Health check without model access | CL-HSK-001 | T-HSK-001-01 to -07 | P-ENV-001; F-HSK-001-a to -d |
| Every reply uses one envelope and a stable status mapping | CL-GLB-001 | T-GLB-001-01 to -03 | None needed |
| A client can learn the root model ID | CL-PRJ-001 | T-PRJ-001-01, -02 | F-PRJ-001-a, -b |
| Discover the plugin's routes and refuse a mismatch | CL-HSK-002 | T-HSK-002-01 to -05 | None needed; F-HSK-002-a |
| Read back an element and list a parent's children | CL-ELM-002 | T-ELM-002-01 to -09b | P-ELM-012, P-ELM-013; F-ELM-002-a to -d |
| Delete safely: preview first, root protected | CL-ELM-003 | T-ELM-003-01 to -08 | P-ELM-020, P-ELM-021; F-ELM-003-a to -d |
| Phase 1 works end to end | 5.1 exit criteria | T-PH1-001, T-MCP-002-09 | All Phase 1 probes |
| An MCP client can launch and talk to the server | CL-MCP-001, A-005 | T-MCP-001-01 to -09 | None needed |
| Every route has one tool; results and errors are machine-readable | CL-MCP-002 | T-MCP-002-01 to -10 | None needed; F-MCP-002-a |
| A mismatched, missing or slow plugin fails fast with a stable code | CL-MCP-003 | T-MCP-003-01 to -08, T-HSK-001-04, T-HSK-002-05 | None needed; F-MCP-003-a |

## 10. Decisions log

| ID | Decision | State |
| --- | --- | --- |
| D-001 | Clean-room: the reference may inform the contract; implementation is built only from the contract | Decided |
| D-002 | The legacy `/status` alias is optional | Proposed |
| D-003 | Response envelope in G-001 | Proposed |
| D-004 | `Pseudostate` means initial pseudostate only | Proposed |
| D-005 | Probe executor transport: a Groovy macro shim run inside Cameo (authors only). The implementers' deliverable remains a Java plugin | Decided |
| D-006 | Tests assert error `code` and `details`, never `message` | Proposed |
| D-007 | The contract defines its own envelope, routes and error codes, so the reference cannot pass the conformance suite without an adapter. Decide whether to write one (the reference then validates the tests) or to validate the tests only on the fake and a live Cameo | Open |
| D-008 | Two packages with no shared code: cameo-probe for authors, and an implementer package (conformance suite, fake plugin, fixtures) | Proposed |
| D-009 | Deliver in phases: Basics, then Diagrams from scratch, then later work (5.1) | Decided |
| D-010 | Guarded delete (CL-ELM-003) replaces the separate guarded-write outline CL-GRD-001 | Proposed |
| D-011 | No CORS headers and JSON-only bodies, unlike the reference (G-013) | Proposed |
| D-012 | InitialState is an alias of Pseudostate; responses and reads report the canonical Pseudostate | Proposed |
| D-013 | Exact path matching; split the raw path before decoding; literal segments beat templates (G-011) | Proposed |
| D-014 | Validation is independent of JSON key order; the alphabetically first unknown field is reported (G-014) | Proposed |
| D-015 | Query semantics: exact filters with no subtyping, cursors bound to parent and filters but not limit, no empty last page, paging consistent only while children are unchanged (CL-ELM-002 B8, B9, B12) | Proposed |
| D-016 | Delete: a body is required, only a JSON boolean true commits, and the root is protected in preview too (CL-ELM-003 B4, B10) | Proposed |
| D-017 | The Phase 1 exit scenario is itself a conformance test (T-PH1-001), run against the fake and later against a live Cameo | Decided |
| D-018 | MCP over stdio at protocol revision 2025-06-18; configuration by environment only; the server always connects to 127.0.0.1 (CL-MCP-001) | Proposed |
| D-019 | Every tool failure is a tool result with isError and the G-001 error object, never a JSON-RPC error; only an unknown tool or non-object arguments are JSON-RPC errors (CL-MCP-002) | Proposed |
| D-020 | The server validates only what never reaches a body (unknown arguments of body-less tools, path IDs) and passes create and query arguments through unchanged, so INVALID\_REQUEST details have one source (CL-MCP-002 B2, B4) | Proposed |
| D-021 | New server code PLUGIN\_PROTOCOL\_ERROR for replies that are not envelopes; a non-envelope 404 is PLUGIN\_OUT\_OF\_SYNC (CL-MCP-002) | Proposed |
| D-022 | The compatibility result is held until a status call or an unreachable plugin; status always rechecks and is the recovery path after a redeploy (CL-MCP-003 B1, B5) | Proposed |
| D-023 | Timeouts are configurable (CAMEO\_BRIDGE\_READ\_TIMEOUT\_S, CAMEO\_BRIDGE\_WRITE\_TIMEOUT\_S); create and delete are writes, everything else reads; no retries (CL-MCP-003 B6) | Proposed |
| D-024 | The Python server is standard-library only and launched with `python -S`, because the target workstation blocks pip and prints to stdout from a site-wide `sitecustomize.py` (A-005, CL-MCP-001 B6) | Proposed |
| D-025 | `cameo_version` is derived from the file name of the jar that holds Application (`core-<version>-<build>-<hash>.jar` gives `<version>-<build>`), and is null otherwise, because no public API exposes the product version (CL-HSK-001 B5, B6) | Decided |
| D-026 | Reads are not isolated from writes in progress: an off-EDT read may see a concurrent write's uncommitted elements (G-005, P-THR-001) | Decided |
| D-027 | The plugin waits at most 25 s for a write and returns TIMEOUT with `{"started": false}` (cancelled before it ran) or `{"started": true}` (may still commit) (G-008, P-THR-002) | Decided |
| D-028 | A write that finds a session already open returns 409 SESSION\_CONFLICT and never touches that session (G-004, P-SES-003) | Decided |
| D-029 | Parent compatibility is whatever Cameo's `addElement` accepts; its `IllegalArgumentException` becomes 422 INVALID\_PARENT\_FOR\_TYPE `{"type", "parent_type"}`; the observed table is evidence and the fake's model (CL-ELM-001 B6, P-ELM-010) | Decided |
| D-030 | State machines: a new StateMachine comes with one Region; Region is a token; State and the initial pseudostate need a Region parent, and the bridge refuses an initial pseudostate directly under a StateMachine even though Cameo accepts it (CL-ELM-001 B12) | Decided |
| D-031 | Phases 3 to 7 replace "Phase 3, Later" (5.1): model editing, diagram editing, checks, tables and exchange, Relation Maps | Decided |

## 11. Contract defect log (blind builds)

One row per question, assumption or deviation raised by an implementer.

| Defect | Build round | Clause | Symptom | Fix | Closed in |
| --- | --- | --- | --- | --- | --- |
| CD-001 | Author build 1 | G-002 | Unknown routes had a status but no error code | Added ROUTE\_NOT\_FOUND and METHOD\_NOT\_ALLOWED (G-002, G-011) | v0.2 |
| CD-002 | Author build 1 | CL-ELM-001 | No clause told a client how to obtain the root model ID that parent\_id needs | Added CL-PRJ-001 | v0.2 |
| CD-003 | Author build 1 | CL-ELM-001 | INVALID\_REQUEST was listed but nothing defined an invalid request or its details | Added B10 | v0.2 |
| CD-004 | Author build 1 | CL-ELM-001 | No order was given when several errors apply | Added B11 and G-010 | v0.2 |
| CD-005 | Author build 1 | CL-ELM-001 B1, B2 | "Creates nothing" and "model unchanged" could not be observed over HTTP | CL-ELM-002 and T-ELM-002-06 | v0.4 |
| CD-006 | Author build 1 | CL-ELM-001 test -02 | "Every token is accepted" depends on parent compatibility (B6), which is OPEN | Reworded to "no token is rejected as UNSUPPORTED\_TYPE" | v0.2 |
| CD-007 | Author build 2 | CL-ELM-001 B4 | Pseudostate and InitialState create the same thing, so a get could not round-trip both | InitialState is an alias reported as Pseudostate (D-012) | v0.4 |
| CD-008 | Author build 2 | G-011 | `/api/v1/elements/query` also matched `/api/v1/elements/{id}`, so "query" could be read as an element ID | Literal segments win; raw path split before decoding (D-013) | v0.4 |
| CD-009 | Author build 2 | CL-ELM-001 B10 | "The first unknown field" depended on JSON key order, which not every library keeps | Alphabetically first is reported (G-014) | v0.4 |
| CD-010 | Author build 2 | CL-ELM-002 | Nothing said whether a cursor survives a changed limit or filter, whether a last page can be empty, or what happens if children change mid-paging | B8 and B9 (D-015) | v0.4 |
| CD-011 | Author build 2 | CL-ELM-003 | Nothing said whether a root preview succeeds, or whether `"true"` as a string commits | B4 and B10 (D-016) | v0.4 |
| CD-012 | Author build 2 | T-ELM-002-03 (a test) | The test itself relied on duplicate sibling names, an OPEN item (CL-ELM-001 B5); the fake refused with 501 UNMODELED | Test rewritten with distinct names | v0.4 |

## 12. Feasibility metrics

- Share of normative statements tagged LIVE or DECISION.
- Defects per clause per blind-build round, by tier.
- Share of fake-executor behaviors confirmed on a live Cameo.
- Probe-discovered behaviors that no reference documentation mentions.
- Implementer edits to approved tests (target: zero).

## 13. Executable artifacts (status at v0.5)

Two packages, built tests first and each verified from a fresh unzip. Only the authors' probe shim and doctor have run against a live Cameo so far.

| Artifact | Package | Covers | Result |
| --- | --- | --- | --- |
| Conformance suite | Implementer | 52 black-box test methods: CL-GLB-001 (4), CL-HSK-001 (3), CL-HSK-002 (4), CL-PRJ-001 (2), CL-ELM-001 (14), CL-ELM-002 (15), CL-ELM-003 (9) and T-PH1-001 (1) | Every test runs in at least one of the three scenarios |
| Fake plugin | Implementer | All seven Phase 1 routes per the contract; the observed CL-ELM-001 B6 table, with 501 UNMODELED only for parent kinds not probed | Passes the suite in all three scenarios |
| Fixtures | Implementer | 18 request and response pairs for six clauses, some with setup steps | Illustrative; a test checks they match the fake, and regeneration is byte-identical |
| Fault injection | Implementer | 22 deliberate defects in the fake, each breaking one rule | All 22 caught by the intended test |
| Server conformance suite | Implementer | 29 layer-C test methods over MCP stdio: CL-MCP-001 (9), CL-MCP-002 (10), CL-MCP-003 (8, plus T-HSK-001-04 and T-HSK-002-05), against the fake plugin and a scripted stub plugin | Every test passes against the reference server; none is skipped |
| Reference MCP server | Authors | A contract-derived server used only to validate the server suite; never given to implementers (it is the implementer's deliverable) | Passes the server suite when launched with `-S`; 16 injected faults, each caught by the intended test, and a launch without `-S` is caught by T-MCP-001-09 |
| Probe harness | Authors | 18 probes: P-ENV-001, P-PRJ-001, P-SES-001 to -003, P-THR-001, -002, P-ELM-001 to -004, -010 to -014, -020 and -021 | 17 probes reviewed against live evidence; P-ELM-014 awaits its live run; 94 harness tests pass |
| Probe shim and doctor | Authors | A Groovy macro that runs the harness's snippets inside Cameo, and 18 acceptance checks (doctor) for it | Doctor passes 18 of 18 on a live Cameo (Java 17.0.19, Groovy 5.0.6). The shim carries its own JSON code, because Cameo's macro engine has no `groovy.json`. Also passes in a Docker testbed on Groovy 2.5, 3.0, 4.0 and 5.0 with `groovy-json` removed |

Test names carry the contract test IDs (`test_t_elm_001_09_invalid_requests` is T-ELM-001-09). Still to build: the fake Cameo executor (layer J, from probe evidence), tests T-ELM-001-05 to -07, T-ELM-001-13 to -15, T-HSK-001-03 and T-HSK-001-07, and the clauses still marked Outline.


