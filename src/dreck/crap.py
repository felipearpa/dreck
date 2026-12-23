# Adapted from crapper's src/crapper/crap.py (0BSD), with the coverage rule of its src/crapper/analyze.py.
"""The CRAP formula, its rounding, the coverage rule, and the report order."""

from pathlib import Path

from dreck.coverage import Coverage, Reports
from dreck.discover import spec_of
from dreck.model import Function, Score
from dreck.scan import UnchangedFiles
from dreck.spec import LanguageSpec


def crap_of(complexity: int, coverage: float | None) -> float | None:
    """CRAP = CC² × (1 − coverage)³ + CC.

    `coverage` is a percentage from 0 to 100. Missing coverage yields
    None, which the report shows as `-`.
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


def score_of(function: Function, coverage: float | None) -> Score:
    coverage = _rounded(coverage)
    return Score(
        name=function.name,
        complexity=function.complexity,
        coverage=coverage,
        crap=_rounded(crap_of(function.complexity, coverage)),
        path=function.path,
        start_line=function.start_line,
        end_line=function.end_line,
    )


def _spec(function: Function) -> LanguageSpec:
    return spec_of(Path(function.path))


def _covered(
    reports: Reports, functions: list[Function], unchanged: UnchangedFiles | None, among: set[LanguageSpec]
) -> set[LanguageSpec]:
    """The languages of `among` the reports cover, asked of `functions` first,
    then of the unchanged files' functions until each language is answered."""

    covered = {_spec(function) for function in functions if _spec(function).lookup.holds(reports, function)}
    needed = among - covered
    if unchanged is not None and needed:
        asked = unchanged.functions(lambda spec, path: spec in needed and spec.lookup.may_hold(reports, path))
        for function in asked:
            if _spec(function) in needed and _spec(function).lookup.holds(reports, function):
                needed.discard(_spec(function))
                if not needed:
                    break
    return among - needed


def scored(
    functions: list[Function], coverage: Coverage | None, unchanged: UnchangedFiles | None = None
) -> tuple[list[Score], list[LanguageSpec]]:
    """Each function's score, and the languages of `functions` no given report covers.

    Without reports, coverage is not measured. With reports, a language is
    covered once they hold one of its functions' files or classes, among
    `functions` and the `unchanged` files of a narrowed run, so a narrowed run
    scores as a full run does; a function of it they leave out then scores
    0%, so it sorts with the other scores instead of sinking among the
    unscored. The functions of a language they do not cover are unscored.
    """

    if coverage is None:
        return [score_of(function, None) for function in functions], []
    languages = {_spec(function) for function in functions}
    covered = _covered(coverage.reports, functions, unchanged, languages)
    scores = []
    for function in functions:
        percent = None
        if _spec(function) in covered:
            percent = _spec(function).lookup.percent(coverage.reports, function)
            percent = 0.0 if percent is None else percent
        scores.append(score_of(function, percent))
    missed = sorted(languages - covered, key=lambda found: found.name)
    return scores, missed


def _holds_any(reports: Reports, functions: list[Function], unchanged: UnchangedFiles | None) -> bool:
    def held(function: Function) -> bool:
        return _spec(function).lookup.holds(reports, function)

    if any(held(function) for function in functions):
        return True
    if unchanged is None:
        return False
    return any(held(function) for function in unchanged.functions(lambda spec, path: spec.lookup.may_hold(reports, path)))


def unmatched(functions: list[Function], coverage: Coverage, unchanged: UnchangedFiles | None = None) -> list[str]:
    """The given report paths that hold none of `functions`, nor of the `unchanged` files' functions,
    when the run has a function at all."""

    missing = [path for path, reports in coverage.given if not _holds_any(reports, functions, unchanged)]
    if not missing or functions:
        return missing
    has_function = unchanged is not None and next(unchanged.functions(lambda _spec, _path: True), None) is not None
    return missing if has_function else []


def worst_first(scores: list[Score]) -> list[Score]:
    """Worst CRAP first; the unscored follow, most complex first; ties by path, then line."""

    def key(score: Score) -> tuple:
        if score.crap is None:
            return (1, -score.complexity, score.path, score.start_line)
        return (0, -score.crap, score.path, score.start_line)

    return sorted(scores, key=key)
