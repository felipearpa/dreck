# Adapted from crapper's src/crapper/model.py (0BSD).
from dataclasses import dataclass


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


@dataclass(frozen=True)
class Function:
    """`path` is the file as the report prints it. `jvm_class` is the class a JVM
    coverage report files the function under, for the languages that compile
    to one; None otherwise. `landmarks` are for the languages whose lookup
    leaves out the branches of a single outcome; None otherwise.
    """

    name: str
    complexity: int
    start_line: int
    end_line: int
    path: str
    jvm_class: str | None = None
    landmarks: Landmarks | None = None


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
