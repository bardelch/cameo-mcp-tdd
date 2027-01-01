"""Requirements as a table: export, and the plan of an import (contract 5.12.1 and 5.12.2, CL-REQ-001 and -002).

Everything here reads. The plugin makes the changes, from the plan's items (CL-REQ-003).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any, Dict, FrozenSet, List, NamedTuple, Optional, Set, Tuple

from .checks import SPEC, BadArgument, BadReply, NULLABLE, Read, Scope, _holds, _tag

COLUMNS = ("element_id", "id", "name", "text", "parent_id")
KNOWN = COLUMNS + ("parent_number",)
REQUIRED = ("name", "text")
BYTES_MAX, ROWS_MAX, CHANGES_MAX, LISTED_MAX = 1024 * 1024, 5000, 500, 500
STARTS = "=+\\-@\uff1d\uff0b\uff0d\uff20\t\r\n"                                  # B3, for a character class
FAULTS = (
    "export_skips_the_root", "export_parent_is_the_owner", "export_ends_lines_with_lf", "export_keeps_edges_bare", "formulas_are_exported",
    "formulas_in_ascii_only", "apostrophes_get_lost", "apostrophes_stay", "json_gets_apostrophes", "incomplete_export_looks_whole",
    "tables_match_by_name", "blank_cells_clear", "line_ends_are_changes", "table_ids_untrimmed", "a_part_of_the_table", "old_duplicates_block",
    "new_duplicates_pass", "table_parents_unchecked", "children_come_first", "circles_pass", "plans_on_half_a_scope",
    "unknown_columns_pass", "quotes_are_guessed", "new_ones_lose_their_parent", "table_expects_the_new_form", "tables_of_any_size",
    "tables_ignore_escapes",
)


ESCAPES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"}


def stored(text: str) -> str:
    """How the plugin stores a text (G-031), but for the formatting it turns back: both sides of a comparison go through here."""
    return re.sub("&amp;(amp|lt|gt|quot|#039);", r"&\1;", "".join(ESCAPES.get(c, c) for c in text))


class Problem(NamedTuple):
    row: int
    column: Optional[str]
    problem: str


# ---------------------------------------------------------------- text

def _defuse(cell: str, faults: FrozenSet[str]) -> str:
    """One ' before what a spreadsheet would run, and before what an import would take one from."""
    starts = "=+\\-@" if "formulas_in_ascii_only" in faults else STARTS
    quotes = "" if "apostrophes_get_lost" in faults else "'*"
    return "'" + cell if "formulas_are_exported" not in faults and re.match(f"{quotes}[{starts}]", cell) else cell


def _restore(cell: str, faults: FrozenSet[str]) -> str:
    return cell[1:] if "apostrophes_stay" not in faults and re.match(f"'+[{STARTS}]", cell) else cell


def _csv_cell(value: Optional[str], faults: FrozenSet[str]) -> str:
    cell = _defuse(value or "", faults)
    edges = cell != cell.strip() and "export_keeps_edges_bare" not in faults
    return '"' + cell.replace('"', '""') + '"' if edges or re.search('[,"\r\n]', cell) else cell


def _parse(text: str, faults: FrozenSet[str]) -> Tuple[List[List[str]], bool]:
    """The records of a CSV text, and whether it could be read to its end. A wrong quote ends the reading."""
    records: List[List[str]] = []
    record: List[str] = []
    at, end = (1 if text.startswith("\ufeff") else 0), len(text)
    while at < end or record:
        if text[at:at + 1] == '"':
            cell, at = "", at + 1
            while True:
                close = text.find('"', at)
                if close < 0:
                    return records, False
                cell, at = cell + text[at:close], close + 1
                if text[at:at + 1] != '"':
                    break
                cell, at = cell + '"', at + 1
            if at < end and not re.compile(",|\r?\n").match(text, at):
                if "quotes_are_guessed" not in faults:
                    return records, False
        else:
            found = re.compile("[^,\n]*?(?=,|\r?\n|\\Z)").match(text, at)
            cell, at = found.group(), found.end()
            if '"' in cell and "quotes_are_guessed" not in faults:
                return records, False
        record.append(_restore(cell, faults))
        if text[at:at + 1] == ",":
            at += 1
            continue
        records.append(record)
        record = []
        at += 2 if text[at:at + 2] == "\r\n" else 1
    return records, True


# ---------------------------------------------------------------- arguments (5.12.4)

def validate(name: str, args: Dict[str, Any], faults: FrozenSet[str]) -> None:
    form = args.get("format", "csv")
    if not isinstance(form, str):
        raise BadArgument("format", "wrong_type")
    if form not in ("csv", "json"):
        raise BadArgument("format", "not_allowed")
    if name == "cameo_plan_requirements_import":
        if "data" not in args:
            raise BadArgument("data", "missing")
        data = args["data"]
        if not isinstance(data, str if form == "csv" else list):
            raise BadArgument("data", "wrong_type")
        if "tables_of_any_size" in faults:
            return
        if form == "csv" and len(data.encode("utf-8", "surrogatepass")) > BYTES_MAX or (
                len(data) if form == "json" else len(_parse(data, faults)[0]) - 1) > ROWS_MAX:
            raise BadArgument("data", "out_of_range")


# ---------------------------------------------------------------- the model's side

def _requirements(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Tuple[Scope, List[Dict[str, Any]]]:
    """The scope, and its requirements as rows."""
    scope, rows = Scope(read, args["root_id"], faults), []

    def above(element: Dict[str, Any]) -> Optional[str]:
        owner = scope.by_id.get(element["parent_id"]) if element["id"] != args["root_id"] else None
        while owner is not None and owner["type"] != "Requirement" and "export_parent_is_the_owner" not in faults:
            owner = scope.by_id.get(owner["parent_id"]) if owner["id"] != args["root_id"] else None
        return owner and owner["id"]
    wanted = [e for e in scope.by_id.values() if e["type"] == "Requirement"
              and not (e["id"] == args["root_id"] and "export_skips_the_root" in faults)]
    for e, spec in scope.each(wanted, lambda e: read("GET", SPEC, e["id"], None)):
        if not _holds(spec, {"name": NULLABLE}):
            raise BadReply(SPEC)
        rows.append({"element_id": e["id"], "id": _tag(spec, "Requirement", "Id"), "name": spec["name"], "text": _tag(spec, "Requirement", "Text"),
                     "parent_id": above(e)})
    return scope, rows


def export(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    scope, rows = _requirements(read, args, faults)
    form = args.get("format", "csv")
    if form == "json":
        change = (lambda v: _defuse(v, faults)) if "json_gets_apostrophes" in faults else (lambda v: v)
        data: Any = [{c: change(row[c]) if row[c] else None for c in COLUMNS} for row in rows]
    else:
        end = "\n" if "export_ends_lines_with_lf" in faults else "\r\n"
        data = "".join(",".join(line) + end for line in [COLUMNS] + [[_csv_cell(row[c], faults) for c in COLUMNS] for row in rows])
    return {"root_id": args["root_id"], "format": form, "complete": scope.complete or "incomplete_export_looks_whole" in faults,
            "count": len(rows), "data": data}


# ---------------------------------------------------------------- the table's side

def _table(args: Dict[str, Any], faults: FrozenSet[str]) -> Tuple[List[Tuple[int, Dict[str, Optional[str]]]], List[Problem]]:
    """The rows by their number, and what is wrong with the table itself (B1)."""
    rows, problems = [], []
    if args.get("format", "csv") == "json":
        for number, given in enumerate(args["data"], 1):
            if not isinstance(given, dict):
                problems.append(Problem(number, None, "bad_row"))
                continue
            problems += [Problem(number, k, "unknown_column") for k in given if k not in KNOWN and "unknown_columns_pass" not in faults]
            problems += [Problem(number, k, "missing_column") for k in REQUIRED if k not in given]
            problems += [Problem(number, k, "bad_row") for k in KNOWN if not isinstance(given.get(k), NULLABLE)]
            rows.append((number, given))
        return rows, problems
    records, whole = _parse(args["data"], faults)
    if not whole:
        problems.append(Problem(len(records) + 1, None, "bad_row"))
    if records or whole:
        header = records[0] if records else []
        for i, column in enumerate(header):
            if (column not in KNOWN or column in header[:i]) and "unknown_columns_pass" not in faults:
                problems.append(Problem(1, column, "unknown_column"))
        problems += [Problem(1, k, "missing_column") for k in REQUIRED if k not in header]
        for number, record in enumerate(records[1:], 2):
            if len(record) != len(header):
                problems.append(Problem(number, None, "bad_row"))
            rows.append((number, dict(zip(header, record))))
    return rows, problems


def _filled(text: Optional[str]) -> Optional[str]:
    return text if text and text.strip() else None


class _Row:
    def __init__(self, number: int, cells: Dict[str, Optional[str]]) -> None:
        self.number, self.cells = number, cells
        self.there: Optional[Dict[str, Any]] = None                         # the requirement it means; None: a new one
        self.values: Dict[str, str] = {}
        self.expected: Dict[str, Optional[str]] = {}
        self.parent: Any = None                                             # an element ID, a new _Row, or None for the root


class _Plan:
    def __init__(self, root_id: str, model: List[Dict[str, Any]], faults: FrozenSet[str]) -> None:
        self.root_id, self.model, self.faults = root_id, model, faults
        self.problems: List[Problem] = []
        self.by_id = {m["element_id"]: m for m in model}
        self.rows: List[_Row] = []
        self.taken: Set[str] = set()
        self.unclear: Set[Optional[str]] = set()                            # the Ids of rows that mean nothing by themselves
        self.numbered: Dict[Optional[str], List[Dict[str, Any]]] = defaultdict(list)
        for m in model:
            self.numbered[self._number(m["id"])].append(m)

    def _form(self, column: str, text: str) -> str:
        """How a value is compared and imported (B3)."""
        if column == "id":
            return text if "table_ids_untrimmed" in self.faults else text.strip()
        return text if "line_ends_are_changes" in self.faults else text.replace("\r\n", "\n").replace("\r", "\n")

    def _same_form(self, column: str, text: str) -> str:
        """Equal for a text and for what the plugin made of it."""
        return self._form(column, text) if "tables_ignore_escapes" in self.faults else stored(self._form(column, text))

    def _number(self, text: Optional[str]) -> Optional[str]:
        return self._same_form("id", text) if _filled(text) else None

    def _report(self, row: _Row, column: Optional[str], problem: str) -> None:
        self.problems.append(Problem(row.number, column, problem))

    def _meant(self, row: _Row) -> bool:
        """B2. False if it cannot be said which one the row means."""
        element_id, number = _filled(row.cells.get("element_id")), self._number(row.cells.get("id"))
        if element_id:
            row.there = self.by_id.get(element_id)
            if row.there is None:
                self._report(row, "element_id", "unknown_element")
                return False
        elif number:
            found = self.numbered.get(number, [])
            if "tables_match_by_name" in self.faults and not found:
                found = [m for m in self.model if m["name"] == row.cells["name"]][:1]
            if len(found) > 1:
                self._report(row, "id", "ambiguous")
                return False
            row.there = found[0] if found else None
        if row.there is not None:
            if row.there["element_id"] in self.taken:
                self._report(row, None, "duplicate")
                return False
            self.taken.add(row.there["element_id"])
        return True

    def _compare(self, row: _Row) -> None:
        """B3"""
        for column in ("name", "text", "id"):
            cell = _filled(row.cells.get(column))
            wanted = self._form(column, cell) if cell else None
            if row.there is None:
                if column == "name" and wanted is None:
                    self._report(row, column, "value_missing")
                elif wanted is not None:
                    row.values[column] = wanted
                continue
            now = _filled(row.there[column])
            if column not in row.cells or (wanted is None and now is None):
                continue
            if wanted is None:
                if "blank_cells_clear" not in self.faults:
                    self._report(row, column, "value_missing")
            elif now is None or self._same_form(column, now) != self._same_form(column, wanted):
                row.values[column] = wanted
                raw = row.there[column] or None
                row.expected[column] = self._form(column, raw) if raw and "table_expects_the_new_form" in self.faults else raw

    def _parent(self, row: _Row) -> None:
        """B4"""
        by_id, by_number = _filled(row.cells.get("parent_id")), self._number(row.cells.get("parent_number"))
        column = "parent_id" if by_id or "parent_id" in row.cells and not by_number else "parent_number"
        if by_id and by_number:
            return self._report(row, "parent_number", "unknown_parent")
        if by_id:
            if by_id not in self.by_id and by_id != self.root_id:
                return self._report(row, column, "unknown_parent")
            row.parent = by_id
        elif by_number:
            if by_number in self.unclear:
                return None
            found = [r.there["element_id"] if r.there else r for r in self.with_number.get(by_number, ())] or [
                m["element_id"] for m in self.numbered.get(by_number, ())]
            if len(found) != 1:
                return self._report(row, column, "ambiguous" if found else "unknown_parent")
            row.parent = found[0]
        row.parent = None if row.parent == self.root_id else row.parent
        if row.there is not None and column in row.cells and "table_parents_unchecked" not in self.faults:
            now = row.there["parent_id"]
            if row.parent != (None if now == self.root_id else now):
                self._report(row, column, "parent_differs")

    def _duplicates(self) -> None:
        changed = {r.there["element_id"]: r for r in self.rows if r.there is not None}
        numbers = Counter(self._number(changed[m["element_id"]].values["id"] if m["element_id"] in changed and "id" in changed[m["element_id"]].values
                                        else m["id"]) for m in self.model)
        numbers.update(r.values["id"] for r in self.rows if r.there is None and "id" in r.values)
        for row in self.rows:
            number = row.values.get("id")
            if number is None and "old_duplicates_block" in self.faults and row.there is not None:
                number = self._number(row.there["id"])
            if number is not None and numbers[number] > 1 and "new_duplicates_pass" not in self.faults:
                self._report(row, "id", "duplicate")

    def _circles(self) -> None:
        for row in self.rows:
            above, seen = row.parent, set()
            while isinstance(above, _Row) and above is not row and id(above) not in seen:
                seen.add(id(above))
                above = above.parent
            if above is row and row.there is None and "circles_pass" not in self.faults:
                self._report(row, "parent_number", "unknown_parent")

    def read(self, table: List[Tuple[int, Dict[str, Optional[str]]]]) -> None:
        for number, cells in table:
            row = _Row(number, cells)
            if self._meant(row):
                self.rows.append(row)
            else:
                self.unclear.add(self._number(cells.get("id")))
        self.with_number: Dict[Optional[str], List[_Row]] = defaultdict(list)
        for row in self.rows:
            self.with_number[self._number(row.cells.get("id"))].append(row)
        for row in self.rows:
            self._compare(row)
        for row in self.rows:
            self._parent(row)
        self._duplicates()
        self._circles()

    def items(self) -> List[Dict[str, Any]]:
        """B6"""
        items: List[Dict[str, Any]] = []
        placed: Dict[int, int] = {}

        def place(row: _Row) -> None:
            if id(row) in placed or row.there is not None and not row.values:
                return
            if row.there is not None:
                items.append({"element_id": row.there["element_id"], "values": row.values, "expected": row.expected})
                return
            placed[id(row)] = -1
            if isinstance(row.parent, _Row) and "children_come_first" not in self.faults:
                place(row.parent)
            item: Dict[str, Any] = {"name": row.values["name"], "text": row.values.get("text"), "id": row.values.get("id")}
            if isinstance(row.parent, _Row) and "new_ones_lose_their_parent" not in self.faults:
                item["parent_item"] = placed.get(id(row.parent), len(items) + 1)
            else:
                item["parent_id"] = row.parent if isinstance(row.parent, str) else self.root_id
            placed[id(row)] = len(items)
            items.append(item)
        for row in self.rows:
            place(row)
        return items


def plan(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    table, problems = _table(args, faults)
    complete, items, missing, same = False, [], [], 0
    if not problems:
        scope, model = _requirements(read, args, faults)
        complete = scope.complete
        if complete or "plans_on_half_a_scope" in faults:
            made = _Plan(args["root_id"], model, faults)
            made.read(table)
            problems = made.problems
            if not problems or "a_part_of_the_table" in faults:
                bad = {p.row for p in problems}
                made.rows = [r for r in made.rows if r.number not in bad]
                if sum(r.there is None or bool(r.values) for r in made.rows) > CHANGES_MAX:
                    problems = [Problem(1, None, "too_many_changes")]
                else:
                    items = made.items()
                    known = {id(r.there) for r in made.rows if r.there is not None}
                    missing = [m["element_id"] for m in model if id(m) not in known]
                    same = len(made.rows) - len(items)
    problems.sort(key=lambda p: (p.row, p.column is not None, p.column or "", p.problem))
    changed = sum("element_id" in i for i in items)
    return {"root_id": args["root_id"], "complete": complete, "new_count": len(items) - changed, "changed_count": changed, "same_count": same,
            "not_in_table": missing[:LISTED_MAX], "not_in_table_count": len(missing), "problem_count": len(problems),
            "problems": [p._asdict() for p in problems[:LISTED_MAX]], "items": items}


TOOLS = {"cameo_export_requirements": export, "cameo_plan_requirements_import": plan}
