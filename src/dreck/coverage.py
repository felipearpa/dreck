# Adapted from crapper's src/crapper/coverage.py (0BSD): its format detection, its Cobertura and JaCoCo readers, its report-path matching, and its lookups by JVM class and by file and line range.
"""Read the coverage reports given by path, and find a function in them.

A report is told by its content, not its name. A language spec names the
`Lookup` that finds its functions in the reports.
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import Enum, auto
from functools import cached_property
from pathlib import Path, PureWindowsPath
from typing import NamedTuple
from urllib.parse import unquote

from dreck import llvm
from dreck.lcov import Record, Tool, add_call, outcomes_percent, read_lcov, value_percent
from dreck.lines import Call, Lines, Method, blocks_percent, percent
from dreck.methods import Origins, methods_percent
from dreck.model import Function, Jvm, Lambdas
from dreck.paths import display_path


class ReportError(Exception):
    """A given report path that does not exist, holds no report, names a damaged one,
    or is Xcode derived data that cannot be converted."""


class JvmMethod(NamedTuple):
    """One JVM method's instruction counts. `has_line` says whether the report gives its first
    line, as JaCoCo's does. Kover's does not, and credits each line to one method alone."""

    name: str
    missed: int
    covered: int
    has_line: bool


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
            into = self.cobertura.setdefault(path, Record())
            _merge(into, record)
            for method, lines in record.methods.items():
                _merge(into.methods.setdefault(method, Lines()), lines)
            calls = Counter({(name, line): count for name, line, count in into.calls})
            for name, line, count in record.calls:
                calls[name, line] += count
            into.calls = [Call(name, line, count) for (name, line), count in calls.items()]
            if record.tool is Tool.UNSPLIT_V8:
                into.tool = record.tool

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
            self._keys[path] = _select_key(list(self.files), path, self.sources) if self.files else None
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


def _of_function(jvm: Jvm, methods: list[str]) -> set[str]:
    starts = (f"{jvm.name}-", f"{jvm.name}$", f"{jvm.inner_name}$")
    return {method for method in methods if method == jvm.name or method.startswith(starts)}


def _of_lambdas(jvm: Jvm, methods: list[str]) -> set[str]:
    """The methods of the lambdas in a property's value, `name$lambda$<n>`, or
    `name_delegate$lambda$<n>` when it is delegated.

    Beside a function of the same name, whose lambdas are named alike, the
    first cannot be told to be the property's.
    """

    values = {method for method in methods if method.startswith(f"{jvm.inner_name}$lambda$")}
    delegates = {method for method in methods if method.startswith(f"{jvm.inner_name}_delegate$lambda$")}
    return delegates if _of_function(jvm, methods) - values else values | delegates


def _telling(methods: list[JvmMethod]) -> list[JvmMethod]:
    """The methods that tell whether a lambda sharing its creation line ran.

    One without a line of its own reads as covered once the lambda is
    created, run or not; one not covered at all was not even created.
    """

    if any(method.covered and not method.has_line for method in methods):
        return [method for method in methods if method.has_line]
    return methods


def _jvm_percent(reports: Reports, function: Function) -> float | Untold | None:
    """Sum the methods one function compiles into.

    `name-<hash>` is a value-class mangling; `name$<anything>` is a lambda, an
    `internal` module suffix, `$suspendImpl`, or a default-argument bridge.
    Kover writes no line numbers, so overloads share one percentage.
    """

    methods = reports.jvm_methods.get(function.jvm.class_name, [])
    lambdas = function.jvm.lambdas
    named = _of_lambdas if lambdas else _of_function
    names = named(function.jvm, [method.name for method in methods])
    found = [method for method in methods if method.name in names]
    if lambdas is Lambdas.ON_CREATION_LINE:
        found = _telling(found)
    if not found:
        return Untold.CANNOT_TELL if lambdas else None
    covered = sum(method.covered for method in found)
    return percent(covered, covered + sum(method.missed for method in found))


BY_JVM_CLASS = Lookup(
    holds=lambda reports, function: function.jvm.class_name in reports.jvm_methods,
    percent=_jvm_percent,
    may_hold=lambda reports, _path: bool(reports.jvm_methods),
)


def normalize_path(path: str) -> str:
    text = unquote(path).replace("\\", "/")
    if text.startswith("file:"):
        text = text[5:]
    while text.startswith("./"):
        text = text[2:]
    while "//" in text:
        text = text.replace("//", "/")
    return text


def _segments(path: str) -> list[str]:
    return [part for part in normalize_path(path).split("/") if part]


def _candidates(path: str) -> list[str]:
    """The ways a report may spell a source file: as given, absolute, and each without `src/`."""

    relative = normalize_path(path)
    absolute = normalize_path(str(Path(path).resolve())) if path else relative
    found: list[str] = []
    for value in (relative, absolute, re.sub(r"^src/", "", relative), re.sub(r"/src/", "/", absolute)):
        if value and value not in found:
            found.append(value)
    return found


def source_parts(paths: list[str]) -> list[tuple[str, ...]]:
    """Each spelling of each selected file, split into folders, once."""

    found: dict[tuple[str, ...], None] = {}
    for path in paths:
        for candidate in _candidates(path):
            parts = tuple(_segments(candidate))
            if parts:
                found.setdefault(parts)
    return list(found)


def _ends_with(parts: list[str], suffix: list[str] | tuple[str, ...]) -> bool:
    return len(suffix) <= len(parts) and parts[len(parts) - len(suffix) :] == list(suffix)


def _longer_source_owns(key: list[str], length: int, sources: list[tuple[str, ...]]) -> bool:
    return any(len(other) > length and _ends_with(key, other) for other in sources)


def _another_source_ends_with(key: list[str], sources: list[tuple[str, ...]], own: set[tuple[str, ...]]) -> bool:
    return any(other not in own and len(other) >= len(key) and _ends_with(list(other), key) for other in sources)


def _forward(keys: list[tuple[str, str]], spellings: list[list[str]], sources: list[tuple[str, ...]]) -> list[str]:
    """Keys that are a spelling plus a prefix, fewest extra folders first."""

    found: list[tuple[int, str]] = []
    for parts in spellings:
        for key, normal in keys:
            key_parts = _segments(normal)
            if _ends_with(key_parts, parts) and not _longer_source_owns(key_parts, len(parts), sources):
                found.append((len(key_parts) - len(parts), key))
    if not found:
        return []
    fewest = min(extra for extra, _key in found)
    return list(dict.fromkeys(key for extra, key in found if extra == fewest))


def _reverse(keys: list[tuple[str, str]], spellings: list[list[str]], sources: list[tuple[str, ...]]) -> str | None:
    """The one key that is a shorter tail of a spelling, and of no other source."""

    own = {tuple(parts) for parts in spellings}
    found: list[str] = []
    for parts in spellings:
        for key, normal in keys:
            key_parts = _segments(normal)
            if not key_parts or len(key_parts) >= len(parts) or not _ends_with(parts, key_parts):
                continue
            if not _another_source_ends_with(key_parts, sources, own):
                found.append(key)
    unique = list(dict.fromkeys(found))
    return unique[0] if len(unique) == 1 else None


def _select_key(keys: list[str], path: str, sources: list[tuple[str, ...]]) -> str | None:
    """The report key for one source file.

    An exact path wins. A report path may be the source path plus a prefix
    (`proj/src/a` for `src/a`), the fewest extra folders winning and a tie
    matching nothing. It is not a match when another source file is a longer
    suffix of that key, so `b/main` does not take `a/b/main`. Failing both,
    a key that is a shorter tail of the path matches when no other source
    ends with it.
    """

    normals = [(key, normalize_path(key)) for key in keys]
    candidates = _candidates(path)
    for candidate in candidates:
        for key, normal in normals:
            if normal == candidate:
                return key
    spellings = [parts for parts in (_segments(candidate) for candidate in candidates) if parts]
    forward = _forward(normals, spellings, sources)
    if forward:
        return forward[0] if len(forward) == 1 else None
    return _reverse(normals, spellings, sources)


def _lines_percent(reports: Reports, function: Function) -> float | None:
    record = reports.record(function.path)
    return None if record is None else record.percent(function)


def _outcomes_percent(reports: Reports, function: Function) -> float | Untold | None:
    record = reports.record(function.path)
    if record is None:
        return None
    if function.held is None:
        return outcomes_percent(record, function)
    told = value_percent(record, function)
    return Untold.CANNOT_TELL if told is None else told


BY_FILE_LINES = Lookup(
    holds=lambda reports, function: reports.record(function.path) is not None,
    percent=_lines_percent,
    may_hold=lambda reports, path: reports.record(path) is not None,
)
# For a language whose LCOV writers may give a branch one outcome only, and list each function's calls. A value that
# holds functions is scored by the code in them. One in a file the reports leave out scores 0%: such a file was never loaded.
BY_FILE_OUTCOMES_AND_CALLS = replace(BY_FILE_LINES, percent=_outcomes_percent)


def _unless_held(share: Callable[[Lines, Function], float | None]) -> Lookup:
    """As BY_FILE_LINES, but `share` scores a value that holds functions. When it
    answers None, or the reports leave out the function's file, they cannot tell whether it ran."""

    def found(reports: Reports, function: Function) -> float | Untold | None:
        if function.held is None:
            return _lines_percent(reports, function)
        record = reports.record(function.path)
        told = None if record is None else share(record, function)
        return Untold.CANNOT_TELL if told is None else told

    return replace(BY_FILE_LINES, percent=found)


def by_file_lines_and_blocks(is_block: Callable[[str], bool]) -> Lookup:
    """As BY_FILE_LINES, but a value that holds functions is scored by the lines inside its blocks.

    `is_block` tells, by the name a report gives a function, whether it is such a block.
    """

    return _unless_held(lambda record, function: blocks_percent(record, function.held, is_block))


def by_file_lines_and_methods(origins: Origins) -> Lookup:
    """As BY_FILE_LINES, but a value that holds functions is scored by the methods a compiler made for them.

    `origins` tells where a listed method comes from.
    """

    return _unless_held(lambda record, function: methods_percent(record, function, origins))


_DOCTYPE = re.compile(r"<!DOCTYPE[^>]*>", re.IGNORECASE)


def _counter(method) -> tuple[int, int] | None:
    for child in method:
        if child.tag == "counter" and child.get("type") == "INSTRUCTION":
            return int(child.get("missed") or "0"), int(child.get("covered") or "0")
    return None


def read_jacoco(text: str) -> Reports:
    """JaCoCo's XML, and Kover's, which has its shape without line numbers."""

    reports = Reports()
    for class_node in ET.fromstring(_DOCTYPE.sub("", text)).iter("class"):
        name = class_node.get("name", "").replace("/", ".")
        for method in class_node:
            counts = _counter(method) if method.tag == "method" else None
            if counts is not None:
                reports.jvm_methods.setdefault(name, []).append(JvmMethod(method.get("name", ""), *counts, method.get("line") is not None))
    return reports


_CONDITIONS = re.compile(r"\((\d+)/(\d+)\)")


def _cobertura_key(filename: str, root: Path) -> str | None:
    """Report path relative to `root`, so every report spells one file alike.

    An absolute path outside the project, such as a framework library's
    build paths, is dropped, and so is a Windows path with a drive. A
    relative path is kept as written.
    """

    if PureWindowsPath(filename).drive:
        return None
    path = Path(normalize_path(filename))
    if not path.is_absolute():
        return path.as_posix()
    for candidate in (path, path.resolve()):
        try:
            return candidate.relative_to(root).as_posix()
        except ValueError:
            continue
    return None


def _condition_coverage(line) -> tuple[int, int] | None:
    if line.get("branch", "").lower() != "true":
        return None
    found = _CONDITIONS.search(line.get("condition-coverage") or "")
    if found is None:
        return None
    return int(found.group(1)), int(found.group(2))


def _merge_line(record: Lines, number: int, covered: int, branch: tuple[int, int] | None) -> None:
    """A line is covered when any report covered it; its branches keep the best counts."""

    record[number] = (max(record.get(number, (0, 1))[0], covered), 1)
    if branch is None:
        return
    current = record.branches.get(number, (0, 0))
    record.branches[number] = (max(current[0], branch[0]), max(current[1], branch[1]))


def _merge(into: Lines, lines: Lines) -> None:
    for number, (covered, _total) in lines.items():
        _merge_line(into, number, covered, lines.branches.get(number))


def _read_line(line) -> tuple[int, int, tuple[int, int] | None]:
    """A line's number, whether it ran, as 1 or 0, and its conditions."""

    return int(line.get("number") or "0"), 1 if int(line.get("hits") or "0") > 0 else 0, _condition_coverage(line)


def _read_methods(class_node, record: Record, own_counts: bool) -> None:
    """The lines of each method, or its calls when the report gives them, with its first line, as Istanbul's does."""

    for node in class_node.iterfind("methods/method"):
        opening, hits = node.find("lines/line"), node.get("hits")
        if opening is not None and hits is not None:
            add_call(record, node.get("name", ""), int(opening.get("number") or "0"), int(hits))
            continue
        method = Method(class_node.get("name", ""), node.get("name", ""), node.get("signature", ""), own_counts)
        for line in node.iter("line"):
            _merge_line(record.methods.setdefault(method, Lines()), *_read_line(line))


def read_cobertura(text: str, root: Path) -> tuple[dict[str, Record], bool]:
    """Files keyed by their path relative to `root`, classes that name one file
    merged, and whether a branch line that ran has no `condition-coverage`.

    Only the Microsoft collector counts the lines of each method apart, and
    only its reports leave `sources` out, which the format asks for.

    A solution-wide `dotnet test` merges its test projects' reports and drops
    that value on lines more than one project reached.
    """

    found: dict[str, Record] = {}
    lacking = False
    tree = ET.fromstring(text.lstrip("\ufeff"))
    own_counts = tree.find("sources") is None
    for class_node in tree.iter("class"):
        key = _cobertura_key(class_node.get("filename", ""), root)
        if key is None:
            continue
        record = found.setdefault(key, Record())
        for line in class_node.iter("line"):
            number, covered, branch = _read_line(line)
            if branch is None and covered and line.get("branch", "").lower() == "true":
                lacking = True
            _merge_line(record, number, covered, branch)
        _read_methods(class_node, record, own_counts)
    for record in found.values():
        # V8 counts every line of a file, as Istanbul does when each has a statement, but lists no function without a name.
        lists_unnamed = any(call.name.startswith("(anonymous_") for call in record.calls)
        if record.branches and len(record) >= max(record) and not lists_unnamed:
            record.tool = Tool.UNSPLIT_V8
    return found, lacking


def _cobertura(text: str, path: Path, root: Path) -> Reports:
    found, lacking = read_cobertura(text, root.resolve())
    if lacking:
        print(
            f"dreck: {path}: Cobertura report with branch lines that ran and carry no condition-coverage, "
            "as a solution-wide dotnet test leaves when it merges its test projects' reports; "
            "their functions may score wrongly. Run dotnet test with "
            "VSTEST_DISABLE_ARTIFACTS_POSTPROCESSING=1 to keep one report per test project.",
            file=sys.stderr,
        )
    return Reports(cobertura=found)


_XML_PROLOG = re.compile(r"\s*(?:<\?.*?\?>|<!--.*?-->|<!DOCTYPE[^>]*>|\s)*<([\w.:-]+)", re.DOTALL)
_LCOV_SOURCE = re.compile(r"^\s*SF:", re.MULTILINE)
_EXPORT = re.compile(r'"type"\s*:\s*"llvm\.coverage\.json\.export"')
_EXPORT_HEAD = re.compile(r'\s*\{\s*"data"\s*:\s*\[\s*\{\s*"files"\s*:\s*\[')
_HEAD_BYTES = 4096
# Each reader takes a report's text, its path, the selected files, and the folder dreck runs in.
Reader = Callable[[str, Path, list[Path], Path], Reports]
# Each format: its name in messages and its reader.
_FORMATS: dict[str, tuple[str, Reader]] = {
    "cobertura": ("Cobertura", lambda text, path, _files, root: _cobertura(text, path, root)),
    "jacoco": ("JaCoCo or Kover", lambda text, _path, _files, _root: read_jacoco(text)),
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
            head = handle.read(_HEAD_BYTES).lstrip("﻿")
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
