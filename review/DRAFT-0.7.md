# Draft of release 0.7: snapshots and Relation Maps

Written on 2026-12-31 without Cameo. Authors only. Part 1 is in the contract since the same day (5.13); the owner accepted its three main rules (D-129 to D-131).

| Part | State | Needs Cameo before the clause is written |
| --- | --- | --- |
| 1 Snapshots | Contract 5.13 | No. They only use reads that the contract already has |
| 2 Relation Maps | Draft rules, two probes written | Yes |
| 3 Criteria | Closed by the security gate until a probe has run | Yes |

## 1 Snapshots

A snapshot is what the bridge can read of one element and everything under it, at one time. Comparing two shows what a person or a tool changed.
They run in the Python server, over reads. So there is no new plugin route, and they work with a read-only bridge (G-030).

| Tool | Arguments | Result |
| --- | --- | --- |
| `cameo_create_snapshot` | `root_id`, `label` | `snapshot_id`, when it was made, how many elements, `complete` |
| `cameo_list_snapshots` | none | The same for each, oldest first |
| `cameo_diff_snapshots` | `before_id`, `after_id` (absent: the model as it is now) | What was added, removed and changed |
| `cameo_delete_snapshot` | `snapshot_id` | Whether it was there |

The reference also has `get_snapshot`. It is left out: the reads of the contract give the same for the model as it is, and a comparison gives what differs.

What changed from the rules below: a scope that cannot be read whole gives no snapshot at all, instead of one marked incomplete (S4), so no
result needs a `complete`. Snapshots of different roots are not compared either.

### Rules

- **S1 Only in memory.** A snapshot lives in the server's process and is gone when that ends. It is never written to a file (R1 of `DRAFT-0.6.md`). So no copy of
  a model stays behind on a disk without the user knowing.
- **S2 Limits.** At most 5,000 elements each (5.7.4 B2) and 10 snapshots. An eleventh is refused; an older one is never dropped silently.
- **S3 One project.** A snapshot keeps the `project_id` it was made in, read before and after. If the two differ, no snapshot is made. A comparison
  across projects is refused: element IDs do not tell projects apart (G-023).
- **S4 Half a scope proves nothing.** If a scope was not read to its end, nothing is called added or removed. Only elements that both have are compared, and `complete` is false.
- **S5 It does not restore.** Nothing turns a snapshot back into a model. Undo does that in Cameo.
- **S6 What is compared.** Name, type, parent, the properties of the specification, stereotypes with their tag values, and the documentation. Matched by element ID, never by name (D-047).
  Layouts of diagrams are not compared at first: one read for each diagram would use up the time limit.
- **S7 Texts are data.** G-022 holds. Long texts are cut in the comparison, and marked as cut.
- **S8 Not one moment.** A model can change while it is read (5.7.6 B11), so a snapshot is roughly, not exactly, one moment.

### Open

1. **Time.** One specification takes one request. Measured on 2027-01-01: about 150 elements a second, so 5,000 would take about 33 of the 50 s of 5.7.6 B12.
   The largest package tried had 1,858. No other route is needed.
2. **What another client sees.** Each server process has its own snapshots. The proposal is to keep it so: nothing is shared.

## 2 Relation Maps: what a probe must answer

The vendor's public documentation (2024x) has one call for a map, `RelationshipMapUtilities.refreshMap`. Context, depth and criteria are not in it, so they can be reached only
as tags of the map's stereotype. P-MAP-001 ran on 2027-01-01: the tags can be read and written while the map is closed, but it has no shapes then, also after a refresh. A second probe, whether a refresh runs a stored expression,
can be written only when the first has shown how one is stored.

1. Which calls create a map, set its context, depth and criteria, and read its nodes and lines; whether that works with the map closed.
2. Whether a map saves its nodes, or builds them each time it is opened.
3. What a refresh changes in the model, how long it takes with 500 elements, and whether it can be stopped. Without a way to stop it, the depth and the number of elements get a hard limit before it starts.

### Draft rules (2027-01-01, not in the contract yet)

Cameo's public documentation for 2024x has one class for maps with one method, `refreshMap(Diagram)`: nothing to set one up, to read its nodes, or to expand them.
So each rule here rests on tags, and on what the contract can already read.

- **M1 The bridge never lets Cameo evaluate a map.** It neither opens nor refreshes one. So a map from somebody else's model cannot run anything because a client looked at it.
- **M2 What a map shows is worked out by the bridge,** from its context, scope, depth and relationship types, over the reads of CL-REL-002, as `cameo_get_trace_graph` does.
  The result says so (`source` `model`): a person's own expansions, hidden elements and styles are not in it.
- **M3 Only what it can work out.** A map whose criteria are not all plain (the list of CL-MTX-003 B2, without what runs an element or follows parts) has its settings
  reported, with `readable` false and the reason `stored_script`. So do maps without a context.
- **M4 Making one.** `name`, `parent_id`, `context_id`, `scope_ids` (1 to 20), `depth` 1 to 5 and `kinds`, from the relationship types of the contract. No text of a criterion (D-058).
  It is made closed, in one session, read back, and undone if anything differs.
- **M5 Where a criterion comes from.** A new map has none, and Cameo writes none for it. Two ways: (a) copy the plain one that Cameo writes for a matrix, which exists for
  Satisfy; (b) a fixed text of the plugin with nothing in it but the ID of a SysML stereotype. (a) is safer and reaches few types. Proposed: (a) first, and (b) only if the owner wants it.
- **M6 Limits.** Depth 5, 500 nodes, 2,000 elements under the scopes. Cameo draws a map when a person opens it, and a large one can hold Cameo up, so the limit is checked
  when the map is made, too: more is refused, not cut.
- **M7 Pictures.** No image of a map (CL-DGM-009) until a probe has shown whether making one evaluates the criteria.

Left out with these rules: `render`, `refresh`, `expand` and `collapse`, and `set_criteria` with a text. `verify` and `compare` follow from M2 and the snapshots.

| Probe | What it does in Cameo | What it decides |
| --- | --- | --- |
| P-MAP-002 (run on 2027-01-02: everything was kept, and a refresh of the closed map changed nothing) | One Block, one Requirement, one Satisfy, one closed map; its tags set and read, one refresh | M4, M5 (a) |
| P-MAP-003 (by hand, tell the person first) | The same, and opens the map once | Whether the map then shows what M2 works out |
| Later | Whether a refresh or an opening runs a stored script. It needs a map with a harmless script of our own, so only after the owner agreed | How strict M1 and M7 must be |

## 3 Criteria: closed until the gate is passed

A criterion can be a relationship type, but also an expression or a script. So the working assumption is that **a criterion is code**.

- A client chooses only from the relationship types of this contract, never by text (D-058). So `build_criteria_expression` and `parse_criteria_expression` would not be offered.
- What a probe must show: whether opening or refreshing a map from somebody else's model runs what is stored in it. If it does, the bridge refreshes only maps
  whose criteria are all plain relationship types, and names the others without running them.
- Raw settings are reported by name. The text of an expression is marked as text from the model (G-022).

## Decisions to take

| Proposal | Safer because | Costs |
| --- | --- | --- |
| The bridge never opens or refreshes a map (M1) | Nothing stored in a model runs because of a client | No picture of a map, and what a person expanded or hid is not seen |
| The bridge works out the nodes itself (M2) | The same reads as everywhere, with limits and a time-out | It may differ from what Cameo draws for unusual criteria |
| Snapshots only in memory (S1) | No copy of a model is left on a disk | They are gone when the server ends |
| Refuse the eleventh (S2) | Nothing disappears unnoticed | The client must delete one first |
| No comparison across projects (S3) | IDs in two copies of a project look the same but mean different things | Two versions of a file cannot be compared |
| No criteria as text | No code from a client | Some maps can only be made by hand in Cameo |
