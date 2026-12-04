# Adapted from crapper's src/crapper/crap.py (0BSD), with the coverage rule of its src/crapper/analyze.py.
"""The CRAP formula, its rounding, the coverage rule, and the report order."""

from pathlib import Path

from dreck.coverage import Coverage, Reports
from dreck.discover import spec_of
from dreck.model import Entry, Function
from dreck.scan import Unscored
from dreck.spec import LanguageSpec


def crap_score(complexity: int, coverage: float | None) -> float | None:
    """CRAP = CC² × (1 − coverage)³ + CC.

    `coverage` is a percentage from 0 to 100. Missing coverage yields no
    score, which the report shows as `-`.
    """

    if coverage is None:
        return None
    cc = float(complexity)
    uncovered = 1.0 - (float(coverage) / 100.0)
    return (cc * cc * uncovered * uncovered * uncovered) + cc


def _rounded(value: float | None) -> float | None:
    if value is None:
        return None
    return round(float(value), 4)


def entry_of(function: Function, coverage: float | None) -> Entry:
    coverage = _rounded(coverage)
    return Entry(
        name=function.name,
        complexity=function.complexity,
        coverage=coverage,
        crap=_rounded(crap_score(function.complexity, coverage)),
        path=function.path,
        start_line=function.start_line,
        end_line=function.end_line,
    )


def _spec(function: Function) -> LanguageSpec:
    return spec_of(Path(function.path))


def _covered(
    reports: Reports, functions: list[Function], unscored: Unscored | None, among: set[LanguageSpec]
) -> set[LanguageSpec]:
    """The languages of `among` the reports cover, asked of `functions` first,
    then of the unscored files' functions until each language is answered."""

    covered = {_spec(function) for function in functions if _spec(function).lookup.holds(reports, function)}
    needed = among - covered
    if unscored is not None and needed:
        asked = unscored.functions(lambda spec, path: spec in needed and spec.lookup.may_hold(reports, path))
        for function in asked:
            if _spec(function) in needed and _spec(function).lookup.holds(reports, function):
                needed.discard(_spec(function))
                if not needed:
                    break
    return among - needed


def scored(
    functions: list[Function], coverage: Coverage | None, unscored: Unscored | None = None
) -> tuple[list[Entry], list[LanguageSpec]]:
    """Each function's entry, and the languages of `functions` no given report covers.

    Without reports, coverage is not measured. With reports, a language is
    covered once they hold one of its functions' files or classes, among
    `functions` and the `unscored` files of a narrowed run, so a narrowed run
    scores as a full run does; a function of it they leave out then scores
    0%, so it sorts with the other scores instead of sinking among the
    unmeasured. A language they do not cover is not measured.
    """

    if coverage is None:
        return [entry_of(function, None) for function in functions], []
    languages = {_spec(function) for function in functions}
    covered = _covered(coverage.reports, functions, unscored, languages)
    entries = []
    for function in functions:
        percent = None
        if _spec(function) in covered:
            percent = _spec(function).lookup.percent(coverage.reports, function)
            percent = 0.0 if percent is None else percent
        entries.append(entry_of(function, percent))
    missed = sorted(languages - covered, key=lambda found: found.name)
    return entries, missed


def _holds_any(reports: Reports, functions: list[Function], unscored: Unscored | None) -> bool:
    def held(function: Function) -> bool:
        return _spec(function).lookup.holds(reports, function)

    if any(held(function) for function in functions):
        return True
    if unscored is None:
        return False
    return any(held(function) for function in unscored.functions(lambda spec, path: spec.lookup.may_hold(reports, path)))


def unmatched(functions: list[Function], coverage: Coverage, unscored: Unscored | None = None) -> list[str]:
    """The given report paths that hold none of `functions`, nor of the `unscored` files' functions,
    when the run has a function at all."""

    missing = [path for path, reports in coverage.given if not _holds_any(reports, functions, unscored)]
    if not missing or functions:
        return missing
    has_function = unscored is not None and next(unscored.functions(lambda _spec, _path: True), None) is not None
    return missing if has_function else []


def worst_first(entries: list[Entry]) -> list[Entry]:
    """Worst CRAP first; unscored rows follow, most complex first; ties by path, then line."""

    def key(entry: Entry) -> tuple:
        if entry.crap is None:
            return (1, -entry.complexity, entry.path, entry.start_line)
        return (0, -entry.crap, entry.path, entry.start_line)

    return sorted(entries, key=key)
