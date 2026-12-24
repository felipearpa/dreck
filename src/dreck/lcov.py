# Adapted from crapper's src/crapper/coverage.py (0BSD): its LCOV reader.
"""Read an LCOV report, and score a function from its file's record.

`read_lcov` gives each file's `Record`, which tells the tool that measured it.
Any language can score its functions by the record's lines and branches, as
`Lines.percent` does. `outcomes_percent` is for a language whose tools may give a
branch one outcome only, and list each function's calls, and `value_percent` for
its values that hold functions.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection
from enum import Enum, auto

from dreck.lines import Call, Counts, Lines, added, called_lines, outcomes_or_lines_percent, percent, ran_between, sum_within
from dreck.model import Block, Function, Landmarks


class Tool(Enum):
    """What measured a record. V8 counts the functions and blocks that ran, not the outcomes of an `if`."""

    # Any tool but V8, such as Istanbul.
    OTHER = auto()
    # Node's own runner, which lists every function.
    NODE = auto()
    # V8's counts converted, as by v8-to-istanbul. Lists only the functions with a name, but holds a
    # branch for each one that ran, and one for the file itself.
    CONVERTED_V8 = auto()
    # The same in a Cobertura report, which adds up the branches of a line, and so does not tell
    # what each one is.
    UNSPLIT_V8 = auto()


class Record(Lines):
    """One file's record, whichever report gave it. What follows keeps its first value
    for any report but LCOV; a Cobertura one also sets `tool`, and `initializers` until
    its records are merged. `outcomes` splits its branches' counts by branch,
    `line → branch → (times its outcomes happened, outcomes)`; `hits` holds how often
    each line ran; `tool` what measured it. `initializers` counts by line those
    of V8's own functions that ran; `lists_calls` says whether the record
    lists as many functions as it found, each with its calls.
    """

    def __init__(self):
        super().__init__()
        self.outcomes: dict[int, dict[str, tuple[int, int]]] = {}
        self.hits: dict[int, int] = {}
        self.tool = Tool.OTHER
        self.initializers: Counter[int] = Counter()
        self.lists_calls = False


_DA = re.compile(r"DA:(\d+),(\d+)")
_LF = re.compile(r"LF:(\d+)")
_FNF = re.compile(r"FNF:(\d+)")
_FN = re.compile(r"FN:(\d+),(.*)")
_FNDA = re.compile(r"FNDA:(\d+),(.*)")
_BRDA = re.compile(r"BRDA:(\d+),([^,]*),([^,]*),(-|\d+)")
# V8's own functions, which set the fields of a class and run its static blocks, listed on the line of the first.
_INITIALIZERS = {"<instance_members_initializer>", "<static_initializer>"}


def add_call(record: Record, name: str, line: int, count: int) -> None:
    """A function a report lists. One of V8's initializers is left out when it ran,
    as that is no call of the field on its line. When it never ran it is kept: V8
    lists none of the fields' functions then, and it alone tells that the first was
    never called.
    """

    if count and name in _INITIALIZERS:
        record.initializers[line] += 1
    else:
        record.calls.append(Call(name, line, count))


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


def _outcomes(record: Record, landmarks: Landmarks, lines: Collection[int], reached: Collection[int]) -> Counts:
    """The outcomes of the branches on each of `lines` that has one, leaving out a branch of one outcome unless it is a plain `if`.

    A plain `if` counts as two: being skipped happened when its line ran more
    often than its block was entered. No outcome happened on a line that is not
    in `reached`.
    """

    singles = {line: [times for times, outcomes in record.outcomes.get(line, {}).values() if outcomes == 1] for line in lines}
    tells_plain_ifs = _tells_plain_ifs(record, landmarks, Counter({line: len(entered) for line, entered in singles.items()}))
    found: Counts = {}
    for line, entered in singles.items():
        happened, total = record.branches.get(line, (0, 0))
        happened -= sum(times > 0 for times in entered)
        total -= len(entered)
        if tells_plain_ifs and line in landmarks.plain_ifs:
            happened += sum((times > 0) + (record.hits.get(line, 0) > times) for times in entered)
            total += 2 * len(entered)
        if total:
            found[line] = (happened if line in reached else 0, total)
    return found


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
    calls = [call.count for call in record.calls if call.line in span]
    if calls and not any(calls) and not _unlisted_ran(record, function, landmarks):
        return 0.0
    if len(calls) == 1 and not any(line in record or line in record.branches for line in span):
        return 100.0
    covered, total = added(_outcomes(record, landmarks, span, span).values())
    return percent(covered, total) if total else percent(*sum_within(record, function))


def _was_called(record: Record, function: Function, landmarks: Landmarks, line: int) -> bool | None:
    """Whether a function that opens on `line` in a value was called; None when the record does not tell.

    A converted V8 record leaves out a function without a name, but holds a
    branch on its line when it ran. The file's own branch, and those of the code
    that creates the value, may be on that line too and cannot be told from it.
    A record that lists no calls tells by the lines inside the function. One of V8's
    counts that does not split its branches tells only by a call it lists.
    """

    calls = [call.count for call in record.calls if call.line == line]
    # A value that is a function itself has a name.
    is_named = bool(calls) and function.is_just_a_lambda
    # Where nothing ran, no function was created.
    is_created = record.get(line, (1, 1))[0] > 0
    if record.tool is Tool.UNSPLIT_V8:
        return any(calls) if is_named else None if is_created else False
    if any(calls):
        return True
    if record.lists_calls and record.tool is Tool.CONVERTED_V8 and not is_named:
        ran = sum(times > 0 for times, _outcomes in record.outcomes.get(line, {}).values()) - record.initializers[line]
        if ran > 0 and any(first <= line <= last for first, last in landmarks.creation_branches):
            return None
        return None if ran == 1 and line == landmarks.file_start else ran > 0
    if not is_created:
        return False
    opened = [block for block in function.blocks if block.start == line]
    if not record.calls:
        ran_inside = [ran_between(record, block) for block in opened]
        return True if True in ran_inside else None if None in ran_inside else False
    return None if len(calls) < len(opened) else False


def _own_lines(block: Block, opened: Collection[int]) -> set[int]:
    """The lines of a block whose branches are taken for its own: not one where only
    another opens, as where this one closes. `opened` are the lines where one opens."""

    return set(range(block.start, block.end + 1)).difference(opened) | {block.start}


def value_percent(record: Record, function: Function) -> float | None:
    """The coverage of the function's `blocks` alone, by their branches' outcomes
    and the lines of those without a branch; None when the record does not tell whether one of them was called.

    None happened or ran in a block never called. On the first line of a
    branch of the code that creates the value, no branch counts, as a record
    does not tell whose each one is.
    """

    landmarks = function.landmarks or Landmarks()
    called = {block.start: _was_called(record, function, landmarks, block.start) for block in function.blocks}
    if None in called.values():
        return None
    creation = {first for first, _last in landmarks.creation_branches}
    inside = {line for block in function.blocks for line in range(block.start, block.end + 1)} - creation
    reached = {line for block in function.blocks if called[block.start] for line in range(block.start, block.end + 1)}
    outcomes = {} if record.tool is Tool.UNSPLIT_V8 else _outcomes(record, landmarks, inside, reached)
    branchless = [block for block in function.blocks if outcomes.keys().isdisjoint(_own_lines(block, called.keys()))]
    return outcomes_or_lines_percent(
        added(outcomes.values()), [called_lines(record, block, called[block.start]) for block in branchless]
    )
