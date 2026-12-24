# Adapted from crapper's src/crapper/coverage.py (0BSD): its lookup by file and line range.
"""One source file's line and branch counts, whichever report gave them, and a function's coverage from them."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from typing import NamedTuple

from dreck.model import Function

Counts = dict[int, tuple[int, int]]


def percent(covered: int, total: int) -> float:
    return 100.0 * covered / total if total > 0 else 0.0


def sum_within(counts: Counts, function: Function) -> tuple[int, int]:
    """The counts on the function's lines, added up."""

    covered = total = 0
    for number in range(function.start_line, function.end_line + 1):
        entry = counts.get(number)
        if entry is not None:
            covered += entry[0]
            total += entry[1]
    return covered, total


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
        return percent_of([self], function)


def percent_of(parts: Sequence[Lines], function: Function) -> float:
    """Branch coverage of the function's lines when they hold a branch, line
    coverage otherwise. The parts add up, each with its own counts."""

    def share(counts: list[Counts]) -> tuple[int, int]:
        sums = [sum_within(part, function) for part in counts]
        return sum(covered for covered, _total in sums), sum(total for _covered, total in sums)

    covered, total = share([part.branches for part in parts])
    return percent(covered, total) if total else percent(*share([*parts]))


def blocks_percent(lines: Lines, function: Function, is_block: Callable[[str], bool]) -> float | None:
    """The share of the lines inside the function's `blocks` that ran; None when the report does not list every one.

    The blocks add up, each with its own lines. The line a block opens on also
    creates it, so it ran when the report lists a call of a block there; the
    others go by their counts, and none ran in a block never called.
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
    ran = total = 0
    for start, end, _code in function.blocks:
        inside = [lines[number][0] for number in range(start + 1, end + 1) if number in lines]
        total += 1 + len(inside)
        if any(listed[start].values()):
            ran += 1 + sum(inside)
    return percent(ran, total)
