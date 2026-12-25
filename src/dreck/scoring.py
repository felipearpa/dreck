# Adapted from crapper's src/crapper/analyze.py (0BSD): its coverage rule.
"""Score the functions of some of the selected files, with the coverage a run over all of them gives.

Without `--changed` or `--changed-functions` the files scored are all those
selected. With either, they are the changed ones, and the rest, the unchanged
files, still take part in every decision about the reports: which file a report
path names, whether a report covers a language, and whether it belongs to this
project. So a function scores the same in both runs.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from dreck.coverage import Coverage, Reports, Untold, load
from dreck.crap import score_of
from dreck.discover import spec_of
from dreck.model import Function, Score
from dreck.paths import display_path
from dreck.scan import read_files
from dreck.spec import LanguageSpec


@dataclass(frozen=True)
class Scoring:
    """What a run found: each function's score, and what to warn about.

    `broken` are the files with parse errors and `unreadable` those left out,
    among the files scored. `unmatched` are the given report paths that hold no
    function of the selected files, in the order given, and `uncovered` the
    languages of the scored functions that no given report covers, by name;
    their functions are unscored.
    """

    scores: list[Score]
    broken: list[str]
    unreadable: list[str]
    unmatched: list[str]
    uncovered: list[LanguageSpec]


class _UnchangedFiles:
    """The selected files that are not scored, each read only the first time a
    question about the reports needs its functions.

    None of their functions prints, so their parse errors and read failures
    are not reported.
    """

    def __init__(self, files: list[Path], root: Path):
        self._files = files
        self._root = root
        self._read: dict[Path, list[Function]] = {}

    def functions(self, wanted: Callable[[LanguageSpec, str], bool]) -> Iterator[Function]:
        """The functions of each file whose language and printed path `wanted` accepts."""

        for path in self._files:
            spec = spec_of(path)
            if spec is None or not wanted(spec, display_path(path, self._root)):
                continue
            if path not in self._read:
                self._read[path], _broken, _unreadable = read_files([path], self._root)
            yield from self._read[path]


def _spec(function: Function) -> LanguageSpec:
    return spec_of(Path(function.path))


def _holds_file_or_class(reports: Reports, function: Function) -> bool:
    return _spec(function).lookup.holds(reports, function)


def _uncovered(reports: Reports, functions: list[Function], unchanged: _UnchangedFiles) -> set[LanguageSpec]:
    """The languages of `functions` the reports do not cover, asked of `functions` first,
    then of the unchanged files' functions until each language is answered."""

    needed = {_spec(function) for function in functions}
    needed -= {_spec(function) for function in functions if _holds_file_or_class(reports, function)}
    if needed:
        asked = unchanged.functions(lambda spec, path: spec in needed and spec.lookup.may_hold(reports, path))
        for function in asked:
            if _spec(function) in needed and _holds_file_or_class(reports, function):
                needed.discard(_spec(function))
                if not needed:
                    break
    return needed


def _percent(reports: Reports, function: Function, uncovered: set[LanguageSpec]) -> float | None:
    """0% for a function the reports leave out, so it sorts with the other scores
    instead of sinking among the unscored; None when they do not cover its language,
    or cannot tell whether the function ran."""

    if _spec(function) in uncovered:
        return None
    percent = _spec(function).lookup.percent(reports, function)
    if percent is Untold.CANNOT_TELL:
        return None
    return 0.0 if percent is None else percent


def _holds_any(reports: Reports, functions: list[Function], unchanged: _UnchangedFiles) -> bool:
    if any(_holds_file_or_class(reports, function) for function in functions):
        return True
    asked = unchanged.functions(lambda spec, path: spec.lookup.may_hold(reports, path))
    return any(_holds_file_or_class(reports, function) for function in asked)


def _unmatched(coverage: Coverage, functions: list[Function], unchanged: _UnchangedFiles) -> list[str]:
    """The given report paths that hold no function of the selected files, when those have a function at all."""

    missing = [path for path, reports in coverage.given if not _holds_any(reports, functions, unchanged)]
    if not missing or functions:
        return missing
    has_function = next(unchanged.functions(lambda _spec, _path: True), None) is not None
    return missing if has_function else []


def score_files(files: list[Path], *, selected: list[Path], reports: list[str], root: Path) -> Scoring:
    """Score the functions of `files`, some or all of `selected`, with the coverage in the `reports` paths.

    Without reports, coverage is not measured and every function is unscored.
    Raises ReportError when a given report cannot be used.
    """

    coverage = load(reports, selected, root) if reports else None
    functions, broken, unreadable = read_files(files, root)
    if coverage is None:
        scores, unmatched, uncovered = [score_of(function, None) for function in functions], [], set()
    else:
        scored = set(files)
        unchanged = _UnchangedFiles([path for path in selected if path not in scored], root)
        uncovered = _uncovered(coverage.reports, functions, unchanged)
        scores = [score_of(function, _percent(coverage.reports, function, uncovered)) for function in functions]
        unmatched = _unmatched(coverage, functions, unchanged)
    return Scoring(
        scores=scores,
        broken=broken,
        unreadable=unreadable,
        unmatched=unmatched,
        uncovered=sorted(uncovered, key=lambda spec: spec.name),
    )
