# Adapted from crapper's src/crapper/coverage.py (0BSD): its LCOV reader.
"""Read an LCOV report: each file's `Record`, with the tool that measured it."""

from __future__ import annotations

import re

from dreck.outcomes import Record, Tool, add_call

_DA = re.compile(r"DA:(\d+),(\d+)")
_LF = re.compile(r"LF:(\d+)")
_FNF = re.compile(r"FNF:(\d+)")
_FN = re.compile(r"FN:(\d+),(.*)")
_FNDA = re.compile(r"FNDA:(\d+),(.*)")
_BRDA = re.compile(r"BRDA:(\d+),([^,]*),([^,]*),(-|\d+)")


def _add_calls(record: Record, listed: list[tuple[int, str]], counts: list[tuple[int, str]], found: int) -> None:
    """Each function a record lists, of the `found` it says it has (`FNF`).

    Names repeat in a file, so the lines and the counts are paired by order,
    and give nothing when their names do not line up.
    """

    if [name for _line, name in listed] != [name for _count, name in counts]:
        return
    record.lists_calls = len(listed) == found
    for (line, name), (count, _same) in zip(listed, counts):
        add_call(record, name, line, count)


def _tool(record: Record, size: int, branches_last: bool) -> Tool:
    """V8 when every branch has one outcome and the record counts every line of the file.

    Another tool, such as Istanbul, counts only the lines where a statement
    starts. Node's runner gives its branches before its lines, and always one for
    the file; a converted record can have none.
    `size` is how many lines the record says it counts (`LF`).
    """

    single = all(outcomes == 1 for branches in record.outcomes.values() for _times, outcomes in branches.values())
    if not single or size < max(record, default=0):
        return Tool.OTHER
    return Tool.CONVERTED_V8 if branches_last or not record.outcomes else Tool.NODE


def _add_branch(record: Record, line: int, branch: str, times: int) -> None:
    """One `BRDA` row: one outcome of a branch, and how often it happened."""

    covered, total = record.branches.get(line, (0, 0))
    record.branches[line] = (covered + (times > 0), total + 1)
    branches = record.outcomes.setdefault(line, {})
    happened, count = branches.get(branch, (0, 0))
    branches[branch] = (happened + times, count + 1)


def read_record(rows: list[str]) -> Record:
    """One record, from the rows between its `SF:` and its `end_of_record`."""

    record = Record()
    listed: list[tuple[int, str]] = []
    counts: list[tuple[int, str]] = []
    size, found, branches_last = 0, -1, False
    for row in rows:
        if hit := _DA.match(row):
            line, hits = int(hit[1]), int(hit[2])
            record.hits[line] = hits
            record[line] = (1 if hits > 0 else 0, 1)
        elif branch := _BRDA.match(row):
            branches_last = bool(record)
            _add_branch(record, int(branch[1]), branch[2], 0 if branch[4] == "-" else int(branch[4]))
        elif lines := _LF.match(row):
            size = int(lines[1])
        elif functions := _FNF.match(row):
            found = int(functions[1])
        elif function := _FN.match(row):
            listed.append((int(function[1]), function[2]))
        elif called := _FNDA.match(row):
            counts.append((int(called[1]), called[2]))
    _add_calls(record, listed, counts, found)
    record.tool = _tool(record, size, branches_last)
    return record


def read_lcov(text: str) -> dict[str, Record]:
    """Each `SF:` record, keyed by the path it names; a record lacking `end_of_record` is kept."""

    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    for raw in text.splitlines():
        row = raw.strip()
        if row.startswith("SF:"):
            current = found[row[3:]] = []
        elif row == "end_of_record":
            current = None
        elif current is not None:
            current.append(row)
    return {path: read_record(rows) for path, rows in found.items()}
