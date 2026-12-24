# Adapted from crapper's src/crapper/model.py (0BSD).
from dataclasses import dataclass
from typing import NamedTuple


@dataclass(frozen=True)
class Landmarks:
    """Lines of the source that tell apart the branches a report gives a single outcome.

    `plain_ifs` are those where each `if` without an `else` starts in a
    function, except one whose author asked to leave an outcome out.
    That one goes in `single_outcomes`, with the other branches that have one
    outcome in any report, such as a default value: they do not count.
    When a line is in both, as when a default value starts on the line of a
    plain `if`, and the report gives a branch there a single outcome, no
    branch of a single outcome counts in the function. `file_start` is the
    line where a report puts the file's own branch. `creation_branches` are
    the first and last line of each branch in the code that creates a value,
    outside its `blocks`.
    """

    plain_ifs: tuple[int, ...] = ()
    single_outcomes: tuple[int, ...] = ()
    file_start: int = 1
    creation_branches: tuple[tuple[int, int], ...] = ()


class Block(NamedTuple):
    """The first and last line of a piece of code that a report lists as a function
    of its own. `code` is the first line of what it runs, below `start` when it
    only opens there; 0 when its lookup does not read it.
    """

    start: int
    end: int
    code: int = 0


@dataclass(frozen=True)
class Function:
    """`path` is the file as the report prints it. `jvm_class` is the class a JVM
    coverage report files the function under, for the languages that compile
    to one; None otherwise. `landmarks` are for the languages whose lookup
    leaves out the branches of a single outcome; None otherwise.
    `named_by_lambdas` is True for a function a report can name only by the
    lambdas in it, such as a property whose value holds one. When the report
    names none of them, nothing tells whether the function ran, so it is
    unscored, not at 0%. `shares_creation_line`, set only when
    `named_by_lambdas` is True, says that one of those lambdas has code on the
    line that creates it: a report that counts by line says that code ran as
    soon as the lambda is created. `blocks` are the pieces of
    code in a property or value that a report lists as functions of their own; with a
    lookup that reads them, they alone decide its coverage. Empty for any
    other function. `shared_lines` are those that also hold code a report lists
    under the same kind of name, though it is no block. `members` are the methods of
    the objects in a value, each a function of its own though one block holds them. `is_just_a_lambda` is
    True for a value that is its first block, with nothing around it.
    """

    name: str
    complexity: int
    start_line: int
    end_line: int
    path: str
    jvm_class: str | None = None
    landmarks: Landmarks | None = None
    named_by_lambdas: bool = False
    shares_creation_line: bool = False
    blocks: tuple[Block, ...] = ()
    shared_lines: frozenset[int] = frozenset()
    members: tuple[Block, ...] = ()
    is_just_a_lambda: bool = False


@dataclass(frozen=True)
class Score:
    """`coverage` (0 to 100) and `crap` are None when the function is unscored."""

    name: str
    complexity: int
    coverage: float | None
    crap: float | None
    path: str
    start_line: int
    end_line: int
