# Defect record, blind build of the version 5 MCP server

Severity: **blocker** (could not build without an answer), **guess** (I chose; another reader could choose
differently and a client would see it), **nit** (wording, or a corner that hardly matters).

Part A was written while reading and building, before any suite, test or fake source was opened.

## Part A. Found from the text

### A01. CL-VER-006 B2: "when the limit is reached" and `truncated` (guess)
> "When the limit is reached, the nodes with the lowest IDs at that distance are kept, nothing further out is read, and `truncated` is true."

Unclear: a graph with exactly `limit` nodes *reaches* the limit without losing anything. Literally `truncated` is then
true and the last level's relationships are not read, so edges between its nodes are missing. CL-TRE-001 and CL-VAL-002
use `truncated` for "something was cut".
Chose: the limit acts when it would be **exceeded**. With exactly `limit` nodes I go on reading (up to `depth`);
`truncated` becomes true only when a node had to be left out.
Otherwise: stop and say `truncated` true as soon as the count equals `limit`.

### A02. 5.7.4 B2: which 5,000 elements (guess)
> "covers the root itself and everything under it, up to 5,000 elements. Beyond that it checks what it has read"

Unclear: "what it has read" depends on the reading strategy, so two correct servers give different findings and counts
for the same large model. Chose: the first 5,000 in the depth-first order of CL-TRE-001. Otherwise: breadth first, or
whatever 500-item replies happened to hold.

### A03. 5.7.4 B2 and CL-TRE-001: how to read a parent with more than 500 children (guess, hard to find)
> "There is no cursor: ask again from a lower root, or list one parent's children with CL-ELM-002."

The tree route cannot give children 501 onward of one parent. The table of 5.7.6 names only the tree and specification
routes; the way out (POST /elements/query) is allowed only by three words in B11, "and the Phase 1 reads". Query items
have no `child_count`, so each child after the cut needs its own tree request: 5,000 flat requirements cost about 4,500
tree requests besides the 5,000 specifications. Chose that. Otherwise: assume the remaining children are leaves
(wrong, silently), or report `complete` false.

### A04. 5.7.4 B2: rules that depend on children that were not read (guess)
When the 5,000 cap cuts inside a Requirement or an InterfaceBlock, "does not itself contain Requirements"
(CL-VER-002) and "owns none" (CL-VER-004) cannot be decided. Chose: do not judge such a Requirement (nor count it), and
do not report `no_flow_properties` for such an InterfaceBlock, because an `error` is said to be "a defect in any model".
Otherwise: judge from what was read, with false findings.

### A05. CL-VER-002: "does not itself contain Requirements" (guess)
Directly, or at any depth (a Requirement in a Class in a Requirement)? Chose any depth. "itself" can be read as directly.

### A06. 5.7.4 `checked_count` (guess)
> "How many elements the check applied its rules to"

Not said per check. Chose: requirements = Requirements in scope; traceability = Requirements that are judged, groups not
counted; activity = the nodes, without the Activity (though two rules are reported on it) and without pins; interfaces =
InterfaceBlocks **plus** their FlowProperties; diagram = shapes plus paths (which are not "elements"). For interfaces
and diagram another reader could count only InterfaceBlocks, or only shapes, or distinct elements.

### A07. 5.7.4 B4: sorting by `details` (guess)
> "Findings are sorted by severity (errors first), rule, `element_id`, and then `details`."

Objects have no order. Chose the text of the JSON with sorted keys, in code-point order. A null `element_id` (a drawn
shape without an element, CL-DGM-004 B1) sorts first, borrowed from CL-VAL-002 B2.

### A08. 5.7.4 B3 against CL-VER-005 `element_missing` (nit, contradiction)
> B3 "the only finding is `nothing_to_check`" / table: "reported once each, also with `nothing_to_check`"

The table makes an exception that B3 does not announce. Followed the table. For the diagram check `nothing_to_check`
is "on the root": taken as the diagram's ID, with `element_name` null.

### A09. CL-VER-001 / CL-VER-004: are two missing values duplicates? (guess)
"exactly the same Id" / "exactly the same name": two blank Ids are equal strings. Chose: a missing one is reported as
missing only. Ids are compared trimmed ("its Id and Text tags, trimmed"); FlowProperty names as they are, since
no trimming is mentioned there. `other_ids` are element IDs, which for `id_duplicate`, next to `requirement_id` (the
tag), a reader could take for requirement Ids.

### A10. CL-VER-001: which stereotype carries the tags (guess)
`stereotypes` is a list; a profile may have its own `Id` tag, or a specialised requirement stereotype that inherits it.
Chose: the stereotype named like the type in profile SysML; otherwise the first in the list with a value for that tag.

### A11. CL-VER-003: activity check and the shared scope rules (guess)
B2 speaks of "a check with `root_id`"; this one has `activity_id`. Chose to apply the 5,000 cap and `complete` here too,
counting everything under the Activity, nested Activities included.

### A12. CL-VER-003: flows by way of elements that are not nodes (guess)
A drawing by hand can lead a flow through an ActivityParameterNode or a pin that belongs to the Activity itself (the
B6 table allows that pin). "A flow to or from a pin counts as its action's" has no action there. Chose: such an element
is passed through when following paths, and a flow to or from it makes the node connected; it is not itself judged.
Otherwise: ignore those flows, and report the node as unconnected.

### A13. CL-MCP-002 B3 and the check tools: IDs `query` and `tree` (guess)
B3's exception names only cameo_get_element and cameo_get_diagram, but cameo_check_diagram and cameo_get_trace_graph
send the same two GETs. Following the letter, `diagram_id` "query" gives PLUGIN_OUT_OF_SYNC for a healthy plugin, which is
the very defect CD-016 closed. Chose: the same answer without a request, `{"id"}` details.

### A14. 5.7.6 CL-MCP-003 B11: `missing_relationship_types` when routes are missing too (guess)
> "in the second case its `details` also have `missing_relationship_types`"

A version 1 plugin misses both. Chose: the field is there whenever a type is lacking, also next to missing routes, and
also when the whole plugin is incompatible; it is absent otherwise. Otherwise: only when no route is missing.
A `relationship_types` that is absent or not a list lacks everything.

### A15. 5.7.6 B12: how to read the parenthesis (guess)
> "then the others in table order (`wrong_type`, `blank` for a list's items, as `types[0]`; `not_allowed`; `out_of_range`)"

Chose: the list itself `wrong_type` as `types`; each item in order `wrong_type`, then `blank`, as `types[i]`;
`direction` `wrong_type` or `not_allowed` (a blank string too); `depth` and `limit` `wrong_type` or `out_of_range`; null
is `wrong_type` throughout (G-014).

### A16. CL-VER-006: an empty `types` list (guess)
Not refused by B12. Is it "no type" or "default every type"? Chose literally: nothing is followed, the root alone is
returned. An unknown type matches nothing (from CL-REL-002 B3).

### A17. 5.7.6 B11: a success envelope whose `data` is not what the clause promises (guess)
A pass-through tool need not care, a check must. No code is given. Chose PLUGIN_PROTOCOL_ERROR with
`{"http_status": 200}`, after B10's example for pictures; a repeated `next_cursor` is treated the same, since it would
never end. Otherwise: INTERNAL_ERROR.

### A18. 5.7.6 B11: no limit on a whole check (guess)
> "The read limit applies to each request."

A check of 5,000 requirements sends 5,000 to 10,000 requests one after the other and may take minutes, longer than many
MCP clients wait; no progress, cancellation or total limit is mentioned, although CL-MCP-003 T1 promises to "never leave
a client waiting longer than G-008 allows". Chose no total limit. On Windows a new connection per request may also
use up the local ports; whether one connection may be reused is not said (CL-MCP-003 B6 "from connecting to the last
byte" suggests one each, which I do).

### A19. CL-HSK-002 B1 against 5.4.6 B9 (nit, contradiction)
> "or a route it needs is missing, it refuses every non-status tool"

5.4.6 B9 says it replaces CL-MCP-003 B2; CL-HSK-002 B1 and T-HSK-002-05 still have the old rule. Followed 5.4.6.

### A20. 5.4.6 applied "with version 5 in place of 2" (nit)
The numbers inside have to be substituted by the reader: `client_api_version`, "above 2", "of the fourteen", "all seven
routes are missing" (CL-MCP-003 B5). Chose 5 and all 34 routes everywhere, a failed check in status included; 5.3's "all
seven" for a failed check could be kept by a literal reader. No place states the total of 34 routes.

### A21. Clause numbers used twice (nit, hard to find)
"B8", "B9", "B10" and "B11" each exist in CL-MCP-002 and CL-MCP-003, and the extensions sit in 5.4.6, 5.6.8 and 5.7.6, away
from the clause. One must read four places to know what CL-MCP-002 says.

### A22. Property types in the tool schemas (nit)
> "Property types are as in the clause the route belongs to."

Some are not stated: `scale` ("a percentage from 25 to 400") - chose integer; whether `triggers` may be null ("null clears
a field that can be empty") - chose array only. For fields where null is meaningful I declare `["string", "null"]` or
`["object", "null"]`. Whether types of array items may be declared is not said; I do, since they are types.

### A23. Types against constants (nit)
`contract_constants.py` gives cameo_get_diagram_image and cameo_run_validation the kind "write"; the document says "read,
with the write limit". Same effect. SERVER_API_VERSION is 1, with no counterpart for 5.

### A24. CL-MCP-002, unusual corners (nit)
(a) An `error` object with extra keys: "`{code, message, details}` exactly" against "unchanged": passed on unchanged.
(b) `jsonrpc` missing or not "2.0": not in B7's list, so tolerated. (c) `params` of tools/call missing or without a string
`name`: -32602. (d) An ID holding a lone surrogate has no UTF-8 form, so it cannot be encoded: `wrong_type`.
(e) "blank after trimming" does not say which characters; I use Unicode white space.
(f) `notifications/cancelled` is not mentioned; ignored.

### A25. CL-MCP-001 B4: requests still queued when stdin closes (nit)
"Requests not finished by then are abandoned": by the end of file, or by the 5 s? Chose: go on for at most 3.5 s, then exit.

### A26. CL-MCP-003 B7: a reply cut inside the status line or headers (nit)
"HTTP/1." and then the end is both "not HTTP" and "cut off". Chose: a prefix of an HTTP reply is cut off
(PLUGIN_UNREACHABLE); anything else is not HTTP. A body without Content-Length or chunks ends with the connection, so
a cut there cannot be seen.

### A27. README (nit)
"Not in this package yet: Phases 4 to 7" though 4a and 5 are in it; "for the Phase 3 tools as well (5.5.8) `"4"`" lacks a word.

### A28. CL-TRE-001, CL-REL-001, CL-REL-002: `details` of ELEMENT_NOT_FOUND (nit)
Stated only for CL-ELM-002 and -003 (`{"id"}`); for a tree root or a relationship's ends the key is not given. It passes
through the server, so it affects the plugin's author, and a client that asks for a check of an unknown root.
