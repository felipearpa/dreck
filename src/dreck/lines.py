# Adapted from crapper's src/crapper/coverage.py (0BSD): its lookup by file and line range.
"""One source file's line and branch counts, whichever report gave them, and a function's coverage from them."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from typing import NamedTuple

from dreck.model import Block, Function

Counts = dict[int, tuple[int, int]]


def percent(covered: int, total: int) -> float:
    return 100.0 * covered / total if total > 0 else 0.0


def added(counts: Iterable[tuple[int, int]]) -> tuple[int, int]:
    covered = total = 0
    for each in counts:
        covered += each[0]
        total += each[1]
    return covered, total


def sum_within(counts: Counts, function: Function) -> tuple[int, int]:
    """The counts on the function's lines, added up."""

    return added(counts[number] for number in range(function.start_line, function.end_line + 1) if number in counts)


def outcomes_or_lines_percent(outcomes: tuple[int, int], branchless: Sequence[tuple[int, int]]) -> float:
    """The coverage of the functions of a value together: `outcomes` are those of all their branches,
    `branchless` the lines of each function that has none, both as (covered, total).

    Outcomes decide when there are any, and a function without a branch then
    counts as one more, covered by the share of its lines that ran.
    """

    covered, total = outcomes
    if not total:
        return percent(*added(branchless))
    return percent(covered + sum(percent(*lines) for lines in branchless) / 100, total + len(branchless))


class Call(NamedTuple):
    """A function a report lists, under the name the compiler or the tool gave it: its first line, and how often it was called."""

    name: str
    line: int
    count: int


class Method(NamedTuple):
    """A method a report lists, under its class. `own_counts` says whether the
    report counts each method's lines apart. When it does not, a line is listed
    under one method alone, with the hits of all the code on it."""

    owner: str
    name: str
    signature: str
    own_counts: bool


class Lines(dict):
    """One file's lines, `line → (covered, total)`; in `branches` the outcomes of its
    branches, `line → (how many happened, how many there are)`; in `calls` the
    functions the report lists, none when it lists no functions; and in `methods`
    the lines of each method, for a report that lists them by method."""

    def __init__(self):
        super().__init__()
        self.branches: Counts = {}
        self.calls: list[Call] = []
        self.methods: dict[Method, Lines] = {}

    def percent(self, function: Function) -> float:
        """Branch coverage of the function's lines when they hold a branch, line coverage otherwise."""

        covered, total = sum_within(self.branches, function)
        return percent(covered, total) if total else percent(*sum_within(self, function))


def ran_between(lines: Lines, block: Block) -> bool | None:
    """Whether a line strictly between the block's first and last ran; None when the report lists none.

    The code that creates a block runs on the lines it opens and closes on,
    so only those between are the block's alone.
    """

    between = [lines[number][0] for number in range(block.start + 1, block.end) if number in lines]
    return any(between) if between else None


def called_lines(lines: Lines, block: Block, was_called: bool) -> tuple[int, int]:
    """The lines inside a block, how many ran and how many there are.

    The line a block opens on also creates it, so `was_called`, whether a block
    that opens there was, tells whether it ran. It counts when the report has
    it, or when the block has no other. The others go by their counts, and none
    ran in a block never called.
    """

    inside = [lines[number][0] for number in range(block.start + 1, block.end + 1) if number in lines]
    opening = 1 if block.start in lines or not inside else 0
    return opening + sum(inside) if was_called else 0, opening + len(inside)


def blocks_percent(lines: Lines, function: Function, is_block: Callable[[str], bool]) -> float | None:
    """The share of the lines inside the function's `blocks` that ran; None when the report does not list every one.

    `is_block` tells a listed block by its name. A line that lists fewer names
    than the function opens blocks there leaves one out.
    """

    listed: dict[int, dict[str, int]] = {}
    for call in lines.calls:
        if is_block(call.name):
            names = listed.setdefault(call.line, {})
            names[call.name] = names.get(call.name, 0) + call.count
    opened = Counter(block.start for block in function.blocks)
    if any(len(listed.get(start, {})) < count for start, count in opened.items()):
        return None
    return percent(*added(called_lines(lines, block, any(listed[block.start].values())) for block in function.blocks))
