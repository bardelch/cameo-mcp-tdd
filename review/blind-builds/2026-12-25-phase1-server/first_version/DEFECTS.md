# Contract defects found in the blind build of the Phase 1 MCP server

Severity: **blocker** (cannot build without an answer), **guess** (built, but a reader could
reasonably have done otherwise), **nit** (findable or harmless).

## Part A. Found while reading and designing, before any test was opened or run

**A-1. CL-MCP-003 B2 against B3: a capabilities reply that is a failure envelope. guess**
- Quotes: B2 "compatible when the capabilities reply is a success envelope ... Otherwise every tool except
  cameo_status returns PLUGIN_INCOMPATIBLE"; B3 "If the capabilities request fails, the tool returns that failure
  (PLUGIN_UNREACHABLE, PLUGIN_OUT_OF_SYNC, PLUGIN_PROTOCOL_ERROR or TIMEOUT)".
- Unclear: capabilities answers 500 `{"ok": false, "error": {"code": "INTERNAL_ERROR"}}`. By B2 it is
  PLUGIN_INCOMPATIBLE, and held until a status call; INTERNAL_ERROR is not in B3's list.
- Chose: B2 to the letter (incompatible, null version, seven missing routes, held), except the codes B3 lists.
- Otherwise: treat any failure envelope as a failed request (pass INTERNAL_ERROR on, do not hold). That is arguably
  the better behaviour, since one transient 500 now locks out every tool until cameo_status.

**A-2. CL-MCP-002 B1 with CL-MCP-003 B1: cameo_get_capabilities as the first call. guess**
- Quotes: "A catalogue tool sends exactly one plugin request for its route"; "Before the first call of any tool
  other than cameo_status ... the server reads GET /api/v1/capabilities".
- Unclear: the check and the tool use the same route. One request or two? And does the tool's own reply refresh the
  held result?
- Chose: two (check, then route); the tool's reply does not touch the held result.
- Otherwise: reuse the check's reply, or refresh the held result from the tool's reply.

**A-3. CL-MCP-001 B4 with CL-MCP-003 B6: stdin closes while a plugin request runs. guess**
- Quotes: "When stdin reaches end of file, the server exits with status 0 within 5 s"; write limit 30 s; "The server
  may handle requests one at a time."
- Unclear: a simple single-threaded server cannot see end of file while it waits up to 30 s, so it breaks B4. Nothing
  says whether queued and running requests are answered first, or whether a running write is abandoned.
- Chose: stdin is read on its own thread; after end of file, pending requests get up to 4 s to finish, then exit 0.
- Otherwise: exit at once and drop replies, or read B4 as applying only to an idle server.

**A-4. CL-MCP-002 error table and CL-MCP-003 B6: a connection attempt that itself times out. guess**
- Quotes: "Nothing accepts a connection on the port"; "When that time passes, the tool returns TIMEOUT".
- Unclear: which code when the limit passes during connect. It matters on Windows, where a refused loopback connect
  is retried for about 2 s, so with a limit below that a missing plugin could look like TIMEOUT.
- Chose: PLUGIN_UNREACHABLE when no connection was made; TIMEOUT only after connecting.
- Otherwise: TIMEOUT whenever the limit passes.

**A-5. G-011 with CL-MCP-002 B3 and B5: an element ID equal to "query". guess**
- Quotes: "`/api/v1/elements/query` is never an element ID"; METHOD_NOT_ALLOWED "become[s] PLUGIN_OUT_OF_SYNC".
- Unclear: `cameo_get_element {"id": "query"}` sends GET /api/v1/elements/query, gets 405, and so tells the user the
  plugin is out of sync, although the plugin is healthy and the ID merely does not exist.
- Chose: followed the letter (PLUGIN_OUT_OF_SYNC).
- Otherwise: ELEMENT_NOT_FOUND, or encode "query" as `%71uery`, which B3 forbids.

**A-6. G-001, CL-GLB-001 B3, CL-MCP-002: what counts as "a G-001 envelope". guess**
- Quote: "Any other reply that is not a G-001 envelope".
- Unclear: is an error without `message` or `details` an envelope? The contract's own examples (F-ELM-001-b, -c) and
  every fixture leave `message` out, F-ELM-001-c in prose only. Must the HTTP status agree with `ok` and the code
  (200 with `ok: false`)? Are extra keys allowed?
- Chose: judged by the body only: `ok` true with an object `data`, or `ok` false with string `code`, string `message`,
  object `details`. Extra keys allowed, HTTP status not compared.
- Otherwise: accept anything with a `code`, or require the G-002 status.

**A-7. CL-MCP-002 error table: a reply with no HTTP status. guess**
- Quote: PLUGIN_PROTOCOL_ERROR details `{"http_status": n}`.
- Unclear: another program on the port answers something that is not HTTP; there is no `n`.
- Chose: PLUGIN_PROTOCOL_ERROR with `http_status` null.
- Otherwise: PLUGIN_UNREACHABLE ("drops before a full reply").

**A-8. CL-MCP-003 B1 and B5: is the held result dropped when cameo_status fails? guess**
- Quotes: "holds the result ... until cameo_status runs again"; "if that succeeds, runs a fresh check".
- Unclear: GET status gives an HTML 500 or times out, so no fresh check runs. Is the old result still held?
- Chose: dropped as soon as cameo_status passes its argument check. Otherwise: replaced only by the new check.

**A-9. CL-MCP-001 B3: malformed JSON-RPC input. guess**
- Quote: "Every reply carries the request's `id`."
- Unclear: nothing on unparsable lines, non-objects, batches, a missing `method`, or a null/bool/object `id`.
- Chose: JSON-RPC's own codes: -32700 and -32600 with `id` null when no valid id is known; batches are -32600
  (revision 2025-06-18 has none); blank lines and stray responses are ignored.
- Otherwise: ignore bad lines silently ("every reply carries the request's id" suggests no reply is possible).

**A-10. CL-MCP-001 B3: a tools/call sent as a notification. nit**
- Unclear: it gets no reply, but does it run? Chose: not run, so no unseen write. Otherwise: run and stay silent.

**A-11. CL-MCP-001: requests before `initialize`. nit**
- Silent on whether tools/list or tools/call before the handshake is refused. Chose: served.

**A-12. CL-MCP-001 T2: "Positive decimal number of seconds". nit**
- Unclear: `.5`, `5.`, `1e1`, `+5`, surrounding spaces, `inf`, `nan`; for the port `+1`, leading zeros.
- Chose: ASCII digits with an optional `.digits`; port digits only, leading zeros accepted; all else is invalid.

**A-13. CL-MCP-003 B6: "waits at most". guess**
- Unclear: limit on the whole request or on each socket operation? A plugin that dribbles bytes defeats the usual
  per-operation timeout of `http.client`/`urllib`.
- Chose: a deadline for the whole request, from connecting to the last byte.

**A-14. CL-MCP-003 T1 against B1/B6: one call can take two limits. nit**
- Quote: "never leave a client waiting longer than G-008 allows". The limit is per request, so a first write can take
  10 + 30 s and a status 20 s. Chose per request, as B6 says.

**A-15. CL-HSK-001 B4 against CL-MCP-002 B5: contradictory if read alone. nit**
- Quote: "HTTP 404 on a route the client knows yields PLUGIN_OUT_OF_SYNC". ELEMENT_NOT_FOUND and PARENT_NOT_FOUND are
  404 too. Chose CL-MCP-002, which CL-MCP-003 T1 says makes this precise. Likewise CL-HSK-001 B3 ("until the plugin is
  redeployed") against CL-MCP-003 B5 (until a status call).

**A-16. CL-MCP-002 B4: details shape is hard to find. nit**
- Quote: "with the plugin's `details` conventions (G-014)". G-014 does not state the shape; `{"field", "reason"}` is in
  CL-ELM-001 B10 (Section 7.3). Chose that shape.

**A-17. CL-MCP-002 5.3.1: "Property types are as in the clause the route belongs to." guess**
- Unclear: whether limits (1 to 500), defaults and the type tokens belong in the schema, whether `description` is
  wanted, and whether an empty required set is `[]` or absent.
- Chose: `type` only (`cursor` is `["string","null"]`, `metaclasses` has string `items`), descriptions, `required: []`.
- Otherwise: `minimum`/`maximum`/`enum`, which would let a client refuse calls the plugin should judge (B2).

**A-18. CL-MCP-002 B2: "unchanged". nit**
- Same bytes or same JSON value? Chose same value (re-serialised). A number too large for a float (1e400) and NaN are
  treated as unparsable JSON.

**A-19. CL-MCP-002 B3: IDs that UTF-8 or a path cannot carry. nit**
- A lone surrogate has no UTF-8 form. IDs "." and ".." must be sent raw because "." is unreserved, and an HTTP library
  on either side may normalise them. Chose: surrogates encoded as three bytes; dots sent raw.

**A-20. CL-MCP-003 B2: "integers". nit**
- Is 1.0 an integer (JSON Schema says yes)? Are booleans? Chose integer literals only, no booleans.

**A-21. A-005, CL-MCP-001 T2 Launch: how the package is found. nit**
- With `-S` and no pip, `-m cameo_mcp_server` finds the package only through PYTHONPATH or the working directory.
  Neither contract nor README says so. Taken from the task text.

**A-22. Fixtures promised but absent. nit**
- F-HSK-001-c, F-HSK-001-d (Section 6 T4), F-MCP-002-a and F-MCP-003-a are named in the contract, but fixtures/ has no
  such entries. README says fixtures are "per clause". The two MCP ones are at least written out in 5.3.

**A-23. CL-MCP-002 Tool results: an unexpected fault inside the server. nit**
- "never a JSON-RPC error", but no code is given. Chose INTERNAL_ERROR with empty details.

**A-24. CL-MCP-001 B5: empty value on Windows. nit**
- "an empty one included": `$env:X = ""` in Windows PowerShell removes the variable, so the server sees it as unset.
  Nothing to build differently.

**A-25. CL-MCP-003 B2: "refused" includes cameo_get_capabilities. nit**
- The one tool that would show why the plugin does not fit is itself refused. The text is clear, but surprising.

**A-26. CL-MCP-002 B4/G-014: "alphabetically first" and "blank after trimming". nit**
- Code point or locale order? Which characters are white space (Java `trim` and Python `strip` differ, e.g. U+00A0)?
  Chose code point order and Python `strip`; the ID itself is sent untrimmed.
