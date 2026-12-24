# Adapted from crapper's src/crapper/coverage.py (0BSD): its lookup by file and line range.
"""One source file's line and branch counts, whichever report gave them, and a function's coverage from them."""

from __future__ import annotations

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


class Lines(dict):
    """One file's lines, `line → (covered, total)`, and in `branches` the outcomes of its
    branches, `line → (how many happened, how many there are)`."""

    def __init__(self):
        super().__init__()
        self.branches: Counts = {}

    def percent(self, function: Function) -> float:
        """Branch coverage of the function's lines when they hold a branch, line coverage otherwise."""

        covered, total = sum_within(self.branches, function)
        return percent(covered, total) if total else percent(*sum_within(self, function))
