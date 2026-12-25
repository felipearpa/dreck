# Adapted from crapper's src/crapper/crap.py (0BSD).
"""The CRAP formula, its rounding, and the report order."""

from dreck.model import Function, Score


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


def worst_first(scores: list[Score]) -> list[Score]:
    """Worst CRAP first; the unscored follow, most complex first; ties by path, then line."""

    def key(score: Score) -> tuple:
        if score.crap is None:
            return (1, -score.complexity, score.path, score.start_line)
        return (0, -score.crap, score.path, score.start_line)

    return sorted(scores, key=key)
