# Adapted from crapper's src/crapper/model.py (0BSD).
from dataclasses import dataclass


@dataclass(frozen=True)
class Function:
    """`path` is the file as the report prints it. `jvm_class` is the class a JVM
    coverage report files the function under, for the languages that compile
    to one; None otherwise. `plain_ifs` are the lines where each `if`
    without an `else` starts in it, and `single_paths` those where a branch that
    has one path in any report starts, such as a default value or an `if` whose
    author asked to leave a side out. They are for the languages whose reports
    may give a plain `if` a single path; empty otherwise. `file_start` is the
    line where a V8 report puts the path of the file itself.
    """

    name: str
    complexity: int
    start_line: int
    end_line: int
    path: str
    jvm_class: str | None = None
    plain_ifs: tuple[int, ...] = ()
    single_paths: tuple[int, ...] = ()
    file_start: int = 1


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
