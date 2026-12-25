"""The promise of a narrowed run: a function scores as in a run over every selected file."""

from pathlib import Path

import pytest

from dreck.discover import source_files, specs
from dreck.scoring import Scoring, score_files
from helpers import write

KOTLIN = "package {}\n\nfun {}(a: Int): Int {{\n    if (a > 0) return a\n    return -a\n}}\n"
SWIFT = "func {}(_ a: Int) -> Int {{\n    if a > 0 {{ return a }}\n    return -a\n}}\n"
FSHARP = "module {}\n\nlet {} a =\n    if a > 0 then a\n    else -a\n"
TYPESCRIPT = "function {}(a: number, b = 1) {{\n  if (a > 0) return a;\n  return b;\n}}\n"

# For each language: files of one function each, a report its lookup reads, one of another project in
# the same format, and each file's coverage.
# The report holds `tested`, half run, and leaves `untested` out. For a language found by file, it
# names `Twin` by a path too short to tell the two files of that name apart, so it holds neither.
PROJECTS = {
    "Kotlin": (
        {
            "Tested.kt": KOTLIN.format("a", "tested"),
            "Untested.kt": KOTLIN.format("a", "untested"),
            "a/Twin.kt": KOTLIN.format("a", "twin"),
            "b/Twin.kt": KOTLIN.format("b", "twin"),
        },
        "<report><package>"
        '<class name="a/TestedKt"><method name="tested"><counter type="INSTRUCTION" missed="5" covered="5"/></method></class>'
        '<class name="b/TwinKt"><method name="twin"><counter type="INSTRUCTION" missed="0" covered="5"/></method></class>'
        "</package></report>",
        '<report><package><class name="elsewhere/TestedKt"><method name="tested">'
        '<counter type="INSTRUCTION" missed="0" covered="5"/></method></class></package></report>',
        {"Tested.kt": 50.0, "Untested.kt": 0.0, "a/Twin.kt": 0.0, "b/Twin.kt": 100.0},
    ),
    "Swift": (
        {
            "Tested.swift": SWIFT.format("tested"),
            "Untested.swift": SWIFT.format("untested"),
            "a/Twin.swift": SWIFT.format("twin"),
            "b/Twin.swift": SWIFT.format("twin"),
        },
        "SF:Tested.swift\nDA:2,1\nDA:3,0\nend_of_record\nSF:Twin.swift\nDA:2,1\nend_of_record\n",
        "SF:Elsewhere.swift\nDA:2,1\nend_of_record\n",
        {"Tested.swift": 50.0, "Untested.swift": 0.0, "a/Twin.swift": 0.0, "b/Twin.swift": 0.0},
    ),
    "F#": (
        {
            "Tested.fs": FSHARP.format("Tested", "tested"),
            "Untested.fs": FSHARP.format("Untested", "untested"),
            "a/Twin.fs": FSHARP.format("A", "twin"),
            "b/Twin.fs": FSHARP.format("B", "twin"),
        },
        '<coverage><class filename="Tested.fs"><line number="4" hits="1"/><line number="5" hits="0"/></class>'
        '<class filename="Twin.fs"><line number="4" hits="1"/></class></coverage>',
        '<coverage><class filename="Elsewhere.fs"><line number="4" hits="1"/></class></coverage>',
        {"Tested.fs": 50.0, "Untested.fs": 0.0, "a/Twin.fs": 0.0, "b/Twin.fs": 0.0},
    ),
    "JavaScript and TypeScript": (
        {
            "Tested.ts": TYPESCRIPT.format("tested"),
            "Untested.ts": TYPESCRIPT.format("untested"),
            "a/Twin.ts": TYPESCRIPT.format("twin"),
            "b/Twin.ts": TYPESCRIPT.format("twin"),
        },
        # The default value on line 1 never ran and is left out; the `if` on line 2 was only entered.
        "SF:Tested.ts\nFN:1,tested\nFNDA:3,tested\nDA:2,3\nDA:3,0\nBRDA:1,0,0,0\nBRDA:2,1,0,3\nend_of_record\n"
        "SF:Twin.ts\nFN:1,twin\nFNDA:1,twin\nDA:2,1\nend_of_record\n",
        "SF:Elsewhere.ts\nFN:1,tested\nFNDA:1,tested\nDA:2,1\nend_of_record\n",
        {"Tested.ts": 50.0, "Untested.ts": 0.0, "a/Twin.ts": 0.0, "b/Twin.ts": 0.0},
    ),
}


LANGUAGES = [spec.name for spec in specs()]


def project(root: Path, language: str) -> tuple[str, str, dict[str, float]]:
    """Writes a language's files and its two reports; returns the names of its own
    report and of the other project's, and each file's coverage."""

    if language not in PROJECTS:
        pytest.fail(
            f"{language} has no project in PROJECTS of tests/test_scoring.py: add its files `Tested`, `Untested`, `a/Twin` "
            "and `b/Twin`, a report of them, a report of another project in the same format, and each file's coverage"
        )
    sources, report, elsewhere, expected = PROJECTS[language]
    for name, source in sources.items():
        write(root, name, source)
    write(root, f"{language} report", report)
    write(root, f"{language} elsewhere", elsewhere)
    return f"{language} report", f"{language} elsewhere", expected


def scoring(reports: list[str], changed: list[str] | None = None) -> Scoring:
    """The scoring of the `changed` files among all those here, or of all of them."""

    selected = source_files(Path.cwd())
    files = selected if changed is None else [Path.cwd() / name for name in changed]
    return score_files(files, selected=selected, reports=reports, root=Path.cwd())


@pytest.mark.parametrize("language", LANGUAGES)
def test_given_any_one_file_changed_when_scoring_it_then_its_function_scores_as_in_a_full_run(language, tmp_path, monkeypatch):
    report, elsewhere, expected = project(tmp_path, language)
    monkeypatch.chdir(tmp_path)

    full = scoring([report, elsewhere])
    narrowed = {name: scoring([report, elsewhere], [name]) for name in expected}

    assert {score.path: score.coverage for score in full.scores} == expected
    assert {name: found.scores for name, found in narrowed.items()} == {score.path: [score] for score in full.scores}
    assert all((found.unmatched, found.uncovered) == ([elsewhere], []) for found in [full, *narrowed.values()])


@pytest.mark.parametrize("language", LANGUAGES)
def test_given_only_a_report_of_another_project_when_scoring_a_changed_file_then_it_is_unscored_as_in_a_full_run(language, tmp_path, monkeypatch):
    _report, elsewhere, expected = project(tmp_path, language)
    monkeypatch.chdir(tmp_path)

    full = scoring([elsewhere])
    narrowed = {name: scoring([elsewhere], [name]) for name in expected}

    assert [score.coverage for score in full.scores] == [None] * len(expected)
    assert {name: found.scores for name, found in narrowed.items()} == {score.path: [score] for score in full.scores}
    for found in [full, *narrowed.values()]:
        assert (found.unmatched, [spec.name for spec in found.uncovered]) == ([elsewhere], [language])


def untested_of(expected: dict[str, float]) -> str:
    return next(name for name in expected if name.startswith("Untested"))


def test_given_a_file_the_reports_leave_out_changed_in_every_language_when_scoring_then_each_language_is_judged_on_its_own(tmp_path, monkeypatch):
    # Neither list is in the order of the names, so the order of what comes back is seen to be decided.
    projects = [project(tmp_path, language) for language in reversed(LANGUAGES)]
    reports = [report for report, _elsewhere, _expected in projects]
    elsewheres = [elsewhere for _report, elsewhere, _expected in projects]
    changed = [untested_of(expected) for _report, _elsewhere, expected in projects]
    monkeypatch.chdir(tmp_path)

    covered = scoring([*reports, *elsewheres], changed)
    uncovered = scoring(elsewheres, changed)

    assert {score.path: score.coverage for score in covered.scores} == dict.fromkeys(changed, 0.0)
    assert (covered.unmatched, covered.uncovered) == (elsewheres, [])
    assert {score.path: score.coverage for score in uncovered.scores} == dict.fromkeys(changed)
    assert (uncovered.unmatched, [spec.name for spec in uncovered.uncovered]) == (elsewheres, LANGUAGES)


@pytest.mark.parametrize("language", LANGUAGES)
def test_given_the_report_of_one_language_alone_when_scoring_a_changed_file_of_each_then_the_others_stay_unscored(language, tmp_path, monkeypatch):
    projects = {name: project(tmp_path, name) for name in LANGUAGES}
    changed = {name: untested_of(expected) for name, (_report, _elsewhere, expected) in projects.items()}
    monkeypatch.chdir(tmp_path)

    found = scoring([projects[language][0]], list(changed.values()))

    assert {score.path: score.coverage for score in found.scores} == {
        file: 0.0 if name == language else None for name, file in changed.items()
    }
    assert (found.unmatched, [spec.name for spec in found.uncovered]) == ([], [name for name in LANGUAGES if name != language])
