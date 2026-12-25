# Adapted from crapper's src/crapper/coverage.py (0BSD): its Cobertura reader.
"""Read a Cobertura report, and merge what several give for one file."""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path, PureWindowsPath

from dreck.lines import Call, Lines, Method
from dreck.outcomes import Record, Tool, add_call
from dreck.report_paths import normalize_path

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


def merge_record(into: Record, record: Record) -> None:
    """Add what another report gives for the same file: lines and branches merge, and calls add up."""

    _merge(into, record)
    for method, lines in record.methods.items():
        _merge(into.methods.setdefault(method, Lines()), lines)
    calls = Counter({(name, line): count for name, line, count in into.calls})
    for name, line, count in record.calls:
        calls[name, line] += count
    into.calls = [Call(name, line, count) for (name, line), count in calls.items()]
    if record.tool is Tool.UNSPLIT_V8:
        into.tool = record.tool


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


def _read(text: str, root: Path) -> tuple[dict[str, Record], bool]:
    """Files keyed by their path relative to `root`, classes that name one file
    merged, and whether a branch line that ran has no `condition-coverage`.

    Only the Microsoft collector counts the lines of each method apart, and
    only its reports leave `sources` out, which the format asks for.

    A solution-wide `dotnet test` merges its test projects' reports and drops
    that attribute on lines more than one project reached.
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


def read_cobertura(text: str, path: Path, root: Path) -> dict[str, Record]:
    """Each file of the report at `path`, by its path relative to `root`, with a warning when it lacks what its scores need."""

    found, lacking = _read(text, root.resolve())
    if lacking:
        print(
            f"dreck: {path}: Cobertura report with branch lines that ran and carry no condition-coverage, "
            "as a solution-wide dotnet test leaves when it merges its test projects' reports; "
            "their functions may score wrongly. Run dotnet test with "
            "VSTEST_DISABLE_ARTIFACTS_POSTPROCESSING=1 to keep one report per test project.",
            file=sys.stderr,
        )
    return found
