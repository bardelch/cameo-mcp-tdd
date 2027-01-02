# Draft of release 0.6: data in and out

Written on 2026-12-31 without Cameo. Authors only. Part 1 is in the contract since the same day. Parts 2 to 4
wait for probes.

| Part | State | Needs Cameo before the clause is written |
| --- | --- | --- |
| 1 Requirements as CSV or JSON | Contract 5.12 | No. Every call it uses is LIVE already (names, tags, `Id` in a second session) |
| 2 Tables | Questions | Yes |
| 3 Matrices | Questions | Yes |
| 4 Reports | Moved to release 0.9 (D-142). Closed by the security gate until a probe has run | Yes |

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

Now contract 5.12, with its tests (`api_version` 10). What changed from the draft, each time toward the safer side: a blank cell never clears a value; a new row
can name its parent by number; a table may have 5,000 rows, but one import makes at most 500 changes; duplicate Ids that the model already has do not
stop a table that leaves them alone; full-width formula characters are made harmless too.

## 2 Tables: what a probe must answer

P-TAB-001 and P-TAB-002 ran on 2027-01-01. **Question 1: yes**, inside a session and with the table closed, and P-TAB-003 read it whole with one `getCellValues`: 200 rows in
about 0.5 s. **Never cell by cell:** each `getCellValue` builds the whole table, and 2,000 of them held Cameo up for about 20 minutes. Requirement text is the column
`QPROP:Element:Text`; the column of the tag stays empty. **Question 2 is open:** a column's ID does not tell a derived column from a plain one, so a list of permitted columns is the safe way.
A table is made in the root model and then moved, and accepts a column that does not exist without a word. How long one call takes for 2,000 rows is not
measured yet, and a size limit will be needed, because nothing can stop it.

1. Which calls create a generic table, add rows and columns, and read a cell; whether that works with the table closed (as for diagrams, D-108).
2. What reading a cell runs. A column can be an expression or a query somebody stored. **If reading a table evaluates such text, the bridge reads only
   columns that are plain properties, and names the others without a value.**
3. Whether a row can be a scope with a query, and whether opening the table runs it.
4. What a table changes in the model besides itself, and how long 2,000 rows take on the EDT.

A client may only name plain properties as columns, never an expression (D-058).

## 3 Matrices: what a probe must answer

P-MTX-001 and P-MTX-002 ran on 2027-01-01. **Questions 1 and 3: yes**, a matrix is made, set up and read while closed, and a cell gives its relationships. **Question 2: yes, its
criteria are expressions** that Cameo evaluates. So a client would choose only from Cameo's own kinds of matrix, whose criteria are copied.
Those classes can also store a **query expression** for rows and columns. Until a probe shows what runs it, no clause may let a client write or trigger one.

1. Which kinds exist, and how a dependency matrix is created, filled and read without its window.
2. Whether its criteria may hold script or an expression. If so, a client chooses only from relationship types of this contract.
3. Whether a cell can be read as "these relationships", so that the server can compare it with CL-REL-002 (`verify_matrix_consistency`).

If a matrix cannot be read safely, the server can still build the same view from CL-REL-002, without any object in the model.

## 4 Reports: closed until the gate is passed

Report templates are written in a template language that can call methods of the objects it is given. So the working assumption is that **a template is code**.

- A client never supplies a template, a template path or template text (D-058). No probe can change that.
- What a probe must show: whether running a template that Cameo itself installed also runs text from the open model. If it does, reports need a switch of
  their own, off by default, as model suites do (D-093), because the model may come from somebody else.
- P-RPT-001 ran on 2027-01-01: 139 of 195 templates import a tool, 59 define macros, and single ones name Groovy, a script and a query. So **a template is code** is confirmed, and the
  gate stays closed.
- A report is a file, which R1 forbids. The proposal is one folder, set when Cameo is started and never by a request; without it the function is off. File names are
  made by the plugin, and nothing is overwritten.
- It runs long. The proposal is one job at a time, with a time limit, and a route that reports its state.

## Decisions to take

The first four are D-125 to D-127 in the contract, accepted on 2027-01-01. The last is for part 4.

| Proposal | Safer because | Costs |
| --- | --- | --- |
| No file paths anywhere (R1) | A client cannot reach the user's files | Large exports pass through the client |
| CSV cells are made harmless by default (R5) | A stranger's model cannot plant a formula | Such cells show a `'` in a spreadsheet |
| Import never deletes or moves (R2) | A short file cannot empty a model | Removing takes a second, deliberate step |
| A file with one bad row is refused whole | No half-imported file | The user corrects the file first |
| Reports only from Cameo's own templates, into one folder | No code and no path from a client | No templates of one's own through the bridge |
