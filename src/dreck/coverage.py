# Adapted from crapper's src/crapper/coverage.py (0BSD): its format detection and its lookup by file and line range.
"""Read the coverage reports given by path, and find a function in them.

A report is told by its content, not its name. A language spec names the
`Lookup` that finds its functions in the reports.
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import Enum, auto
from functools import cached_property
from pathlib import Path

from dreck import llvm
from dreck.cobertura import merge_record, read_cobertura
from dreck.jacoco import JvmMethod, jvm_percent, read_jacoco
from dreck.lcov import read_lcov
from dreck.lines import Call, Lines, value_lines_percent
from dreck.methods import Origins, value_methods_percent
from dreck.model import Function
from dreck.outcomes import Record, outcomes_percent, value_outcomes_percent
from dreck.paths import display_path
from dreck.report_paths import select_key, source_parts


class ReportError(Exception):
    """A given report path that does not exist, holds no report, names a damaged one,
    or is Xcode derived data that cannot be converted."""


@dataclass
class Reports:
    """`jvm_methods` maps a JVM class (`pkg.Outer$Inner`) to its methods. `lcov` holds each LCOV record
    by the path it names; `counts` each file's line and call counts, by absolute path, from
    LLVM's coverage tools; `cobertura` each Cobertura file by its path relative
    to the current directory. `sources` are the selected files' paths, split
    into folders, so a short path cannot take a longer file's record.
    """

    jvm_methods: dict[str, list[JvmMethod]] = field(default_factory=dict)
    lcov: dict[str, Record] = field(default_factory=dict)
    counts: llvm.Counts = field(default_factory=dict)
    cobertura: dict[str, Record] = field(default_factory=dict)
    sources: list[tuple[str, ...]] = field(default_factory=list)
    _keys: dict[str, str | None] = field(default_factory=dict, repr=False, compare=False)

    def add(self, other: Reports) -> None:
        """Methods add up; the last LCOV record of a file wins; LLVM counts add up and Cobertura lines merge, line by line."""

        for name, methods in other.jvm_methods.items():
            self.jvm_methods.setdefault(name, []).extend(methods)
        self.lcov.update(other.lcov)
        for path, counts in other.counts.items():
            self.counts.setdefault(path, llvm.FileCounts()).add(counts)
        for path, record in other.cobertura.items():
            merge_record(self.cobertura.setdefault(path, Record()), record)

    @cached_property
    def files(self) -> dict[str, Record]:
        """Every file's lines, read once every report is added.

        LLVM counts, keyed by absolute path, replace an LCOV record keyed by
        that same path, and a Cobertura record replaces either keyed by its
        path; a record keyed otherwise stays beside them.
        """

        found = dict(self.lcov)
        for path in sorted(self.counts):
            record = Record()
            for number in sorted(self.counts[path]):
                record[number] = (1 if self.counts[path][number] > 0 else 0, 1)
            record.calls = [Call(name, line, count) for (name, line), count in self.counts[path].calls.items()]
            found[path] = record
        found.update(self.cobertura)
        return found

    def record(self, path: str) -> Record | None:
        """The lines of the source file at `path`, as the report prints it."""

        if path not in self._keys:
            self._keys[path] = select_key(list(self.files), path, self.sources) if self.files else None
        key = self._keys[path]
        return None if key is None else self.files[key]


class Untold(Enum):
    """What a lookup answers when the reports do not tell whether a function ran, whether they hold it, only its file, or neither."""

    CANNOT_TELL = auto()


@dataclass(frozen=True)
class Lookup:
    """How a language's functions are found in the reports.

    `holds` says whether the reports know the function's file or class, which
    makes its language one the reports cover; `percent` is None when they
    hold nothing for the function itself, which scores 0%, and `CANNOT_TELL`
    when that says nothing of whether it ran, which leaves it unscored.
    `may_hold` says, from a file's path alone, whether `holds` can be true for
    one of its functions, so a narrowed run reads no file that cannot answer.
    """

    holds: Callable[[Reports, Function], bool]
    percent: Callable[[Reports, Function], float | Untold | None]
    may_hold: Callable[[Reports, str], bool]


def _jvm_percent(reports: Reports, function: Function) -> float | Untold | None:
    """A value the report names no telling method of is untold; any other function is left out, and scores 0%."""

    told = jvm_percent(reports.jvm_methods.get(function.jvm.class_name, []), function.jvm)
    return Untold.CANNOT_TELL if told is None and function.jvm.lambdas else told


BY_JVM_CLASS = Lookup(
    holds=lambda reports, function: function.jvm.class_name in reports.jvm_methods,
    percent=_jvm_percent,
    may_hold=lambda reports, _path: bool(reports.jvm_methods),
)


def _lines_percent(reports: Reports, function: Function) -> float | None:
    record = reports.record(function.path)
    return None if record is None else record.percent(function)


def _outcomes_percent(reports: Reports, function: Function) -> float | Untold | None:
    record = reports.record(function.path)
    if record is None:
        return None
    if function.held is None:
        return outcomes_percent(record, function)
    told = value_outcomes_percent(record, function)
    return Untold.CANNOT_TELL if told is None else told


BY_FILE_LINES = Lookup(
    holds=lambda reports, function: reports.record(function.path) is not None,
    percent=_lines_percent,
    may_hold=lambda reports, path: reports.record(path) is not None,
)
# For a language whose LCOV writers may give a branch one outcome only, and list each function's calls. A value
# in a file the reports leave out scores 0%: such a file was never loaded.
BY_FILE_OUTCOMES_AND_CALLS = replace(BY_FILE_LINES, percent=_outcomes_percent)


def _with_values_by(share: Callable[[Lines, Function], float | None]) -> Lookup:
    """As BY_FILE_LINES, but `share` scores a value. When it answers None, or the
    reports leave out the value's file, they cannot tell whether it ran."""

    def found(reports: Reports, function: Function) -> float | Untold | None:
        if function.held is None:
            return _lines_percent(reports, function)
        record = reports.record(function.path)
        told = None if record is None else share(record, function)
        return Untold.CANNOT_TELL if told is None else told

    return replace(BY_FILE_LINES, percent=found)


def by_file_lines_and_held_functions(is_held: Callable[[str], bool]) -> Lookup:
    """As BY_FILE_LINES, but a value is scored by the lines of its held functions.

    `is_held` tells, by the name a report gives a function, whether it is a held one.
    """

    return _with_values_by(lambda record, function: value_lines_percent(record, function.held, is_held))


def by_file_lines_and_methods(origins: Origins) -> Lookup:
    """As BY_FILE_LINES, but a value is scored by the methods a compiler made for its held functions.

    `origins` tells where a listed method comes from.
    """

    return _with_values_by(lambda record, function: value_methods_percent(record, function, origins))


_XML_PROLOG = re.compile(r"\s*(?:<\?.*?\?>|<!--.*?-->|<!DOCTYPE[^>]*>|\s)*<([\w.:-]+)", re.DOTALL)
_LCOV_SOURCE = re.compile(r"^\s*SF:", re.MULTILINE)
_EXPORT = re.compile(r'"type"\s*:\s*"llvm\.coverage\.json\.export"')
_EXPORT_HEAD = re.compile(r'\s*\{\s*"data"\s*:\s*\[\s*\{\s*"files"\s*:\s*\[')
_HEAD_BYTES = 4096
# Each reader takes a report's text, its path, the selected files, and the folder dreck runs in.
Reader = Callable[[str, Path, list[Path], Path], Reports]
# Each format: its name in messages and its reader.
_FORMATS: dict[str, tuple[str, Reader]] = {
    "cobertura": ("Cobertura", lambda text, path, _files, root: Reports(cobertura=read_cobertura(text, path, root))),
    "jacoco": ("JaCoCo or Kover", lambda text, _path, _files, _root: Reports(jvm_methods=read_jacoco(text))),
    "lcov": ("LCOV", lambda text, _path, _files, _root: Reports(lcov=read_lcov(text))),
    "export": ("llvm-cov JSON export", lambda text, _path, files, _root: Reports(counts=llvm.read_export(text, files))),
}
_XML_ROOTS = {"coverage": "cobertura", "report": "jacoco"}
_KNOWN = "Xcode derived data, Cobertura, JaCoCo or Kover XML, LCOV, llvm-cov JSON export"


def _tail(path: Path) -> str:
    """The last bytes of a file: an llvm-cov JSON export names its type at its end."""

    with path.open("rb") as handle:
        handle.seek(max(0, path.stat().st_size - _HEAD_BYTES))
        return handle.read().decode("utf-8", errors="replace")


def _format(path: Path) -> tuple[str, Reader] | None:
    """The format of a file, told from its first bytes, or a JSON file's last, not its name."""

    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            head = handle.read(_HEAD_BYTES).lstrip("\ufeff")
        tail = _tail(path) if head.lstrip().startswith("{") else ""
    except OSError:
        return None
    root = _XML_PROLOG.match(head)
    if root is not None:
        found = _XML_ROOTS.get(root.group(1))
        return None if found is None else _FORMATS[found]
    if _LCOV_SOURCE.search(head):
        return _FORMATS["lcov"]
    if _EXPORT_HEAD.match(head) or (tail and _EXPORT.search(head + tail)):
        return _FORMATS["export"]
    return None


def _files_in(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(found for found in path.rglob("*") if found.is_file())
    return [path]


def _read_derived_data(path: Path, read: dict[Path, Reports | str], files: list[Path]) -> list[Path]:
    """Convert Xcode derived data without searching it: its package checkouts hold report-like fixtures."""

    real = path.resolve()
    if real not in read:
        try:
            read[real] = Reports(counts=llvm.read_derived_data(path, files))
        except llvm.ConversionError as exc:
            raise ReportError(f"dreck: --coverage-report {path}: cannot convert Xcode derived data: {exc}.") from exc
    return [real]


def _read_path(path: Path, read: dict[Path, Reports | str], files: list[Path], root: Path) -> list[Path]:
    """Read the reports at one given path into `read`, keyed by real path, each once.

    A damaged report is kept as its message. Named directly it stops the run,
    also when a folder reached it first; inside a folder it is skipped with a
    warning. Returns the real paths of the reports it holds that could be read.
    """

    if llvm.is_derived_data(path):
        return _read_derived_data(path, read, files)
    reached: list[Path] = []
    for file in _files_in(path):
        real = file.resolve()
        if real not in read:
            found = _format(file)
            if found is None:
                continue
            label, reader = found
            try:
                read[real] = reader(file.read_text(encoding="utf-8", errors="replace"), file, files, root)
            except (ET.ParseError, OSError, ValueError) as exc:
                read[real] = f"{file}: unreadable {label} report ({exc})"
                if file != path:
                    print(f"dreck: {read[real]}; skipped.", file=sys.stderr)
        if isinstance(read[real], str) and file == path:
            raise ReportError(f"dreck: --coverage-report {read[real]}.")
        if not isinstance(read[real], str):
            reached.append(real)
    return reached


@dataclass
class Coverage:
    """Every given report combined, and each given path with its own reports."""

    reports: Reports
    given: list[tuple[str, Reports]]


def load(paths: list[str], files: list[Path], root: Path) -> Coverage:
    """The reports at the given paths, a relative one read inside the current directory,
    for the selected `files`.

    Methods reported under one class add up, whichever reports hold them;
    LLVM counts add up line by line, whatever the order of the paths;
    Cobertura lines merge, a line covered when any report covered it;
    the last LCOV record of a file wins, and LLVM counts, keyed by absolute
    path, replace an LCOV record keyed by that same path; a Cobertura record,
    keyed by its path relative to `root`, the folder dreck runs in, replaces either
    keyed by that same path. A file reached
    twice is read once. Only the selected files are kept from
    derived data and llvm-cov exports.
    """

    read: dict[Path, Reports | str] = {}
    reached: list[tuple[str, list[Path]]] = []
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            raise ReportError(f"dreck: --coverage-report {raw}: no such file or folder.")
        found = _read_path(path, read, files, root)
        if not found:
            raise ReportError(f"dreck: --coverage-report {raw}: holds no coverage report dreck reads ({_KNOWN}).")
        reached.append((raw, found))
    sources = source_parts([display_path(file, root) for file in files])
    combined = Reports(sources=sources)
    for report in read.values():
        if isinstance(report, Reports):
            combined.add(report)
    given = []
    for raw, found in reached:
        own = Reports(sources=sources)
        for real in found:
            own.add(read[real])
        given.append((raw, own))
    return Coverage(combined, given)
