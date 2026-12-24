# Adapted from crapper's src/crapper/coverage.py (0BSD): its LCOV reader.
"""Read an LCOV report, and score a function from its file's record.

`read_lcov` gives each file's `Record`, which tells the tool that measured it.
Any language can score its functions by the record's lines and branches, as
`Lines.percent` does. `outcomes_percent` is for a language whose tools may give a
branch one outcome only, and list each function's calls.
"""

from __future__ import annotations

import re
from collections import Counter
from enum import Enum, auto

from dreck.lines import Lines, percent, sum_within
from dreck.model import Function, Landmarks


class Tool(Enum):
    """What measured a record. V8 counts the functions and blocks that ran, not the outcomes of an `if`."""

    # Any tool but V8, such as Istanbul.
    OTHER = auto()
    # Node's own runner, which lists every function.
    NODE = auto()
    # V8's counts converted, as by v8-to-istanbul. Lists only the functions with a name, but holds a
    # branch for each one that ran, and one for the file itself.
    CONVERTED_V8 = auto()


class Record(Lines):
    """One file's record. `outcomes` splits its branches' counts by branch,
    `line → branch → (times its outcomes happened, outcomes)`; `hits` holds how often
    each line ran; `calls` the first line and the calls of each function it
    lists; `tool` what measured it.
    """

    def __init__(self):
        super().__init__()
        self.outcomes: dict[int, dict[str, tuple[int, int]]] = {}
        self.hits: dict[int, int] = {}
        self.calls: list[tuple[int, int]] = []
        self.tool = Tool.OTHER


_DA = re.compile(r"DA:(\d+),(\d+)")
_LF = re.compile(r"LF:(\d+)")
_FN = re.compile(r"FN:(\d+),(.*)")
_FNDA = re.compile(r"FNDA:(\d+),(.*)")
_BRDA = re.compile(r"BRDA:(\d+),([^,]*),([^,]*),(-|\d+)")
# V8's own functions, which set the fields of a class and run its static blocks, listed on the line of the first.
_INITIALIZERS = {"<instance_members_initializer>", "<static_initializer>"}


def _calls(listed: list[tuple[int, str]], counts: list[tuple[int, str]]) -> list[tuple[int, int]]:
    """The first line and the calls of each function a record lists.

    Names repeat in a file, so the lines and the counts are paired by order,
    and give nothing when their names do not line up. One of V8's
    initializers is left out when it ran, as that is no call of the field on its
    line. When it never ran it is kept: V8 lists none of the fields' functions
    then, and it alone tells that the first was never called.
    """

    if [name for _line, name in listed] != [name for _count, name in counts]:
        return []
    return [
        (line, count)
        for (line, name), (count, _same) in zip(listed, counts)
        if not (count and name in _INITIALIZERS)
    ]


def _tool(record: Record, size: int, branches_last: bool) -> Tool:
    """V8 when every branch has one outcome and the record counts every line of the file.

    Another tool, such as Istanbul, counts only the lines where a statement
    starts. Node's runner gives its branches before its lines.
    `size` is how many lines the record says it counts (`LF`).
    """

    single = all(outcomes == 1 for branches in record.outcomes.values() for _times, outcomes in branches.values())
    if not single or size < max(record, default=0):
        return Tool.OTHER
    return Tool.CONVERTED_V8 if branches_last else Tool.NODE


def _add_branch(record: Record, line: int, branch: str, times: int) -> None:
    """One `BRDA` row: one outcome of a branch, and how often it happened."""

    covered, total = record.branches.get(line, (0, 0))
    record.branches[line] = (covered + (times > 0), total + 1)
    branches = record.outcomes.setdefault(line, {})
    happened, count = branches.get(branch, (0, 0))
    branches[branch] = (happened + times, count + 1)


def _record(rows: list[str]) -> Record:
    record = Record()
    listed: list[tuple[int, str]] = []
    counts: list[tuple[int, str]] = []
    size, branches_last = 0, False
    for row in rows:
        if hit := _DA.match(row):
            line, hits = int(hit[1]), int(hit[2])
            record.hits[line] = hits
            record[line] = (1 if hits > 0 else 0, 1)
        elif branch := _BRDA.match(row):
            branches_last = bool(record)
            _add_branch(record, int(branch[1]), branch[2], 0 if branch[4] == "-" else int(branch[4]))
        elif found := _LF.match(row):
            size = int(found[1])
        elif function := _FN.match(row):
            listed.append((int(function[1]), function[2]))
        elif called := _FNDA.match(row):
            counts.append((int(called[1]), called[2]))
    record.calls = _calls(listed, counts)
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
    return {path: _record(rows) for path, rows in found.items()}


def _tells_plain_ifs(record: Record, landmarks: Landmarks, singles: Counter[int]) -> bool:
    """Whether the record holds every plain `if` of the function, given its branches of one outcome counted by line.

    A plain `if` and another branch of one outcome on one line cannot be told apart.
    """

    if record.tool is not Tool.OTHER:
        return False
    for line, count in Counter(landmarks.plain_ifs).items():
        if len(record.outcomes.get(line, {})) < count:
            return False
        if singles[line] and (line in landmarks.single_outcomes or singles[line] != count):
            return False
    return True


def _outcomes(record: Record, function: Function, landmarks: Landmarks) -> tuple[int, int]:
    """The outcomes of the function's branches, leaving out a branch of one outcome unless it is a plain `if`.

    A plain `if` counts as two: being skipped happened when its line ran more
    often than its block was entered.
    """

    singles = [
        (line, times)
        for line in range(function.start_line, function.end_line + 1)
        for times, outcomes in record.outcomes.get(line, {}).values()
        if outcomes == 1
    ]
    covered, total = sum_within(record.branches, function)
    covered, total = covered - sum(times > 0 for _line, times in singles), total - len(singles)
    if _tells_plain_ifs(record, landmarks, Counter(line for line, _times in singles)):
        for line, entered in singles:
            if line in landmarks.plain_ifs:
                covered += (entered > 0) + (record.hits.get(line, 0) > entered)
                total += 2
    return covered, total


def _unlisted_ran(record: Record, function: Function, landmarks: Landmarks) -> bool:
    """Whether V8 saw something run on the function's lines, in a record that may leave functions out."""

    if record.tool is not Tool.CONVERTED_V8:
        return False
    span = range(function.start_line, function.end_line + 1)
    ran = [line for line in span for times, _outcomes in record.outcomes.get(line, {}).values() if times]
    return len(ran) > (landmarks.file_start in ran)


def outcomes_percent(record: Record, function: Function) -> float:
    """0% when the record lists functions on the function's lines and none was called, else the
    share of its branches' outcomes that happened, or of its lines that ran.

    A function with nothing recorded but its own call is empty, and ran.
    """

    landmarks = function.landmarks or Landmarks()
    span = range(function.start_line, function.end_line + 1)
    calls = [count for line, count in record.calls if line in span]
    if calls and not any(calls) and not _unlisted_ran(record, function, landmarks):
        return 0.0
    if len(calls) == 1 and not any(line in record or line in record.branches for line in span):
        return 100.0
    covered, total = _outcomes(record, function, landmarks)
    return percent(covered, total) if total else percent(*sum_within(record, function))
