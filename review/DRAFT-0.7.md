# Draft of release 0.7: snapshots and Relation Maps

Written on 2026-12-31 without Cameo. Authors only. Part 1 is in the contract since the same day (5.13); the owner accepted its three main rules (D-129 to D-131).

| Part | State | Needs Cameo before the clause is written |
| --- | --- | --- |
| 1 Snapshots | Contract 5.13 | No. They only use reads that the contract already has |
| 2 Relation Maps | Questions | Yes |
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

1. **Time.** One specification takes one request. How many a live Cameo answers in the 50 s of 5.7.6 B12 is not measured. If 5,000 elements do not fit, a route that reads
   many specifications at once is needed, and then snapshots do need a plugin version.
2. **What another client sees.** Each server process has its own snapshots. The proposal is to keep it so: nothing is shared.

## 2 Relation Maps: what a probe must answer

The vendor's public documentation (2024x) has one call for a map, `RelationshipMapUtilities.refreshMap`. Context, depth and criteria are not in it, so they can be reached only
as tags of the map's stereotype. P-MAP-001 ran on 2027-01-01: the tags can be read and written while the map is closed, but it has no shapes then, also after a refresh. A second probe, whether a refresh runs a stored expression,
can be written only when the first has shown how one is stored.

1. Which calls create a map, set its context, depth and criteria, and read its nodes and lines; whether that works with the map closed.
2. Whether a map saves its nodes, or builds them each time it is opened.
3. What a refresh changes in the model, how long it takes with 500 elements, and whether it can be stopped. Without a way to stop it, the depth and the number of elements get a hard limit before it starts.

## 3 Criteria: closed until the gate is passed

A criterion can be a relationship type, but also an expression or a script. So the working assumption is that **a criterion is code**.

- A client chooses only from the relationship types of this contract, never by text (D-058). So `build_criteria_expression` and `parse_criteria_expression` would not be offered.
- What a probe must show: whether opening or refreshing a map from somebody else's model runs what is stored in it. If it does, the bridge refreshes only maps
  whose criteria are all plain relationship types, and names the others without running them.
- Raw settings are reported by name. The text of an expression is marked as text from the model (G-022).

## Decisions to take

| Proposal | Safer because | Costs |
| --- | --- | --- |
| Snapshots only in memory (S1) | No copy of a model is left on a disk | They are gone when the server ends |
| Refuse the eleventh (S2) | Nothing disappears unnoticed | The client must delete one first |
| No comparison across projects (S3) | IDs in two copies of a project look the same but mean different things | Two versions of a file cannot be compared |
| No criteria as text | No code from a client | Some maps can only be made by hand in Cameo |
