# Draft of release 0.6: data in and out

Written on 2026-12-31 without Cameo. Authors only. Part 1 can move into the contract as section 5.12 once its decisions are accepted. Parts 2 to 4
wait for probes. Nothing here has a test yet.

| Part | State | Needs Cameo before the clause is written |
| --- | --- | --- |
| 1 Requirements as CSV or JSON | Clauses drafted | No. Every call it uses is LIVE already (names, tags, `Id` in a second session) |
| 2 Tables | Questions | Yes |
| 3 Matrices | Questions | Yes |
| 4 Reports | Closed by the security gate until a probe has run | Yes |

## Rules for all four parts

- **R1 No files.** No tool takes a file path or writes a file. Data goes in as an argument and comes out as a result; the client decides where it is
  kept. So a client that was talked into something cannot use the bridge to read or overwrite files on the user's computer.
- **R2 Import never deletes and never moves.** What the file lacks is reported and stays. Deleting is CL-ELM-003, with its preview.
- **R3 Plan first.** The server reads and compares, and returns a plan. The plugin then changes exactly what the plan names, only where the old
  values are still there (G-028), and only with `allow_write` true.
- **R4 Text is data.** Nothing imported is run or read as an expression, a query or a template (G-019). G-022 holds for every cell.
- **R5 Cells that a spreadsheet would run.** A spreadsheet program takes a cell that begins with `=`, `+`, `-`, `@`, a tab or a carriage return for a
  formula. A model from somebody else could hold one, and an export would carry it to the user's spreadsheet. So an export puts one `'` before every
  text that consists of any number of `'` (none included) followed by one of these characters, and an import takes exactly one `'` away from a text
  of one or more `'` followed by one of them. So export and import are each other's inverse, and no text is lost.

## 1 Requirements

### CL-REQ-001 Export

A tool of the server over reads (5.7.6): `cameo_export_requirements` with `root_id` and `format` (`csv`, the default, or `json`).

- Every Requirement in the scope (5.7.4 B2), in depth-first order. Columns, in this order: `element_id`, `id` (the tag Id), `name`, `text` (the tag Text),
  `parent_id` (the element ID of the nearest Requirement above it, or empty).
- Result: `format`, `complete`, `count`, `data`. With `complete` false the export is not a basis for an import, and an import says so.
- CSV as in RFC 4180: comma, `"` doubled inside quotes, CRLF, a header line, UTF-8 without a byte order mark. A cell is quoted when it holds a comma, a
  quote, a line break, or white space at an end. A tag without a value and an empty one both give an empty cell.
- JSON: an array of objects with the same five keys, null where there is no value. R5 is for CSV only.

### CL-REQ-002 Plan an import

`cameo_plan_requirements_import` with `root_id`, `format` and `data` (at most 1 MiB, at most 500 rows). It writes nothing.

- **Columns** are found by the header, in any order. `name` and `text` are required, the other three optional; an unknown column is an error, so a
  misspelled one is not lost silently. A byte order mark, LF line ends and a missing last line end are accepted.
- **Which requirement a row means:** the one with its `element_id`, if it has one; otherwise the one in the scope whose Id equals `id`, trimmed;
  otherwise it is new. Names are never compared (D-047).
- **Result:** `complete`, `new_count`, `changed_count`, `same_count`, `not_in_file` (the element IDs of requirements the file lacks, at most 500), `problems`,
  and `items`, ready for CL-REQ-003. With any problem, `items` is empty: a file is taken whole or not at all.

| Problem | When |
| --- | --- |
| bad\_row | A row has too many or too few cells, or a quote is not closed |
| unknown\_element | `element_id` is not a Requirement in the scope |
| duplicate | Two rows mean the same requirement, or have the same `id` |
| ambiguous | Two requirements in the scope have that `id` |
| name\_missing | `name` is blank |
| unknown\_parent | `parent_id` is neither a Requirement in the scope nor the `element_id` of a row |
| parent\_differs | A requirement that exists lies somewhere else; the import does not move it (R2) |

Each problem gives `row` (the header is row 1) and `column`.

### CL-REQ-003 Apply an import, guarded

A new route, `POST /api/v1/requirements/import`: `root_id`, `items` (1 to 500), `allow_write`.

- A new one: `create` with `name`, `text`, `id` (or null: Cameo numbers it) and `parent`, an element ID or `{"item": n}` for an earlier item.
- A changed one: `element_id`, `values` and `expected`, both with the same fields out of `name`, `text` and `id`. If an expected value is not there: VALUE\_CHANGED.
- **All or nothing, in at most two sessions.** Cameo gives a new Requirement an Id when the session closes, over any set in it (LIVE, P-STR-003). So Ids of
  new ones are set in a second session of the same EDT task; if that fails, the first is undone (as CL-STR-001 B6). The user sees one or two undo steps,
  and the reply says how many, as `undo_steps`.
- Without `allow_write` true everything is checked and nothing changes. Shared checks: REQUIRED\_PROFILE\_MISSING, PROTECTED\_STEREOTYPE, ELEMENT\_READ\_ONLY.
- The reply lists `created` (element IDs, in the order of the items) and `changed_count`.

### Tests to write

Export of a tree with a group; every CSV rule in both directions; texts that begin with `=`, `'=`, `''=` and `'a`, there and back; each problem alone; a plan
after an export is empty; a plan sent as it is, and then an empty plan; a change between plan and import; a failure in either session leaves nothing.

## 2 Tables: what a probe must answer

1. Which calls create a generic table, add rows and columns, and read a cell; whether that works with the table closed (as for diagrams, D-108).
2. What reading a cell runs. A column can be an expression or a query somebody stored. **If reading a table evaluates such text, the bridge reads only
   columns that are plain properties, and names the others without a value.**
3. Whether a row can be a scope with a query, and whether opening the table runs it.
4. What a table changes in the model besides itself, and how long 2,000 rows take on the EDT.

A client may only name plain properties as columns, never an expression (D-058).

## 3 Matrices: what a probe must answer

1. Which kinds exist, and how a dependency matrix is created, filled and read without its window.
2. Whether its criteria may hold script or an expression. If so, a client chooses only from relationship types of this contract.
3. Whether a cell can be read as "these relationships", so that the server can compare it with CL-REL-002 (`verify_matrix_consistency`).

If a matrix cannot be read safely, the server can still build the same view from CL-REL-002, without any object in the model.

## 4 Reports: closed until the gate is passed

Report templates are written in a template language that can call methods of the objects it is given. So the working assumption is that **a template is code**.

- A client never supplies a template, a template path or template text (D-058). No probe can change that.
- What a probe must show: whether running a template that Cameo itself installed also runs text from the open model. If it does, reports need a switch of
  their own, off by default, as model suites do (D-093), because the model may come from somebody else.
- A report is a file, which R1 forbids. The proposal is one folder, set when Cameo is started and never by a request; without it the function is off. File names are
  made by the plugin, and nothing is overwritten.
- It runs long. The proposal is one job at a time, with a time limit, and a route that reports its state.

## Decisions to take

| Proposal | Safer because | Costs |
| --- | --- | --- |
| No file paths anywhere (R1) | A client cannot reach the user's files | Large exports pass through the client |
| CSV cells are made harmless by default (R5) | A stranger's model cannot plant a formula | Such cells show a `'` in a spreadsheet |
| Import never deletes or moves (R2) | A short file cannot empty a model | Removing takes a second, deliberate step |
| A file with one bad row is refused whole | No half-imported file | The user corrects the file first |
| Reports only from Cameo's own templates, into one folder | No code and no path from a client | No templates of one's own through the bridge |
