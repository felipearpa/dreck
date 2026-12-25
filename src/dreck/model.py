# Adapted from crapper's src/crapper/model.py (0BSD).
from dataclasses import dataclass
from enum import Enum, auto
from typing import NamedTuple


class Lambdas(Enum):
    """Where the lambdas a value holds have their code.

    A report that counts by line says that code on the line that creates a
    lambda ran as soon as the lambda is created.
    """

    # Each has all of it below the line that creates it.
    APART = auto()
    # One of them has code there.
    ON_CREATION_LINE = auto()


@dataclass(frozen=True)
class Jvm:
    """What a JVM report files a function under: its class (`pkg.Outer$Inner`), and
    its name or, for a value, only its `lambdas`. When the report names none of
    those, the value is unscored, not at 0%. `name` is the compiled one, and
    `inner_name` what the names of the lambdas and functions in it start with,
    where a compiler replaces the characters it does not accept.
    """

    class_name: str
    name: str
    inner_name: str
    lambdas: Lambdas | None = None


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
    line where a report puts the file's own branch.
    """

    plain_ifs: tuple[int, ...] = ()
    single_outcomes: tuple[int, ...] = ()
    file_start: int = 1


class Span(NamedTuple):
    """The first and last line of a function in a value. `code` is the first line of
    what it runs, below `start` when it only opens there; 0 when its lookup does not
    read it.
    """

    start: int
    end: int
    code: int = 0


@dataclass(frozen=True)
class Held:
    """What a value holds: its held functions alone decide its coverage.

    `spans` has one for each held function, at least one. For a lookup by the
    methods a compiler makes, it has one for each function and object in the value,
    nested ones too; the held functions are then the outermost functions that are no
    object, and `object_members`, the methods of the objects in no function.
    `is_just_a_lambda` says that the value is set to the first function, with
    nothing around it. The rest is of the code that creates the value:
    `creation_branches`, the first and last line of each branch in it, and
    `shared_lines`, those with code of it that a report lists under the same kind
    of name as a function in the value. A field its lookup does not read keeps its
    default.
    """

    spans: tuple[Span, ...]
    is_just_a_lambda: bool = False
    object_members: tuple[Span, ...] = ()
    creation_branches: tuple[tuple[int, int], ...] = ()
    shared_lines: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Function:
    """`path` is the file as the report prints it. What follows is for the lookups
    that read it: `jvm`, by JVM class; `landmarks`, by the outcomes of branches
    a report may give a single one; `held`, by the held functions of a value, None
    for a function that is no value.
    """

    name: str
    complexity: int
    start_line: int
    end_line: int
    path: str
    jvm: Jvm | None = None
    landmarks: Landmarks = Landmarks()
    held: Held | None = None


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
