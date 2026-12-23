"""The text report: one labelled line per function."""

from dreck.model import Score


def _line(score: Score) -> str:
    crap = "-" if score.crap is None else f"{score.crap:.1f}"
    coverage = "-" if score.coverage is None else f"{score.coverage:.1f}%"
    # The name comes last: some languages allow spaces in it.
    return (
        f"crap {crap}  cc {score.complexity}  cov {coverage}  "
        f"{score.path}:{score.start_line}-{score.end_line}  {score.name}"
    )


def render(scores: list[Score]) -> str:
    return "".join(f"{_line(score)}\n" for score in scores)
