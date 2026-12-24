"""A value holding functions, from its source and the reports of four tools to the printed coverage.

`tests/fixtures/typescript_values` holds `Values.ts`, `calls.js`, which is what the one test does with
the exports of that file, `m`, and what each tool reported of it, with its path cut to `Values.ts`:

- `jest.info`: `jest --coverage` with ts-jest, which measures with Istanbul
- `jest-cobertura.xml`: the same run, by Jest's `cobertura` reporter
- `jest-v8-cobertura.xml`: the same run as `jest-v8.info`, by the same reporter
- `dense-cobertura.xml`: `Dense.ts`, whose every line has a statement, measured as `jest-cobertura.xml`
- `karma.info`: `ng test --code-coverage` with Angular's Karma builder
- `jest-v8.info`: as the first, with `coverageProvider: 'v8'`
- `node.info`: `node --test --experimental-test-coverage --test-reporter=lcov`
"""

import re
from pathlib import Path

import pytest

from dreck.cli import run
from dreck.languages.typescript import SPEC
from dreck.model import Function
from helpers import commit_all, functions, scores, write

SAMPLE = Path(__file__).parent / "fixtures" / "typescript_values"
TOOLS = ("jest", "karma", "jest-v8", "node")

# Value: its coverage in the report of each tool. No test called the functions of one named `…Never`.
EXPECTED = {
    "lineNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "lineRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "threeNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "threeRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "lineIfNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "lineIfRan": ("50.0%", "50.0%", "100.0%", "100.0%"),
    "threeIfNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "threeIfRan": ("50.0%", "50.0%", "75.0%", "75.0%"),
    "shortOfTwoRan": ("25.0%", "25.0%", "16.7%", "16.7%"),
    "longOfTwoRan": ("75.0%", "75.0%", "83.3%", "83.3%"),
    "sameLineNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "sameLineFirstRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "nestedNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "nestedOuterRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "objectNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "objectOneRan": ("50.0%", "50.0%", "25.0%", "25.0%"),
    "objectTwoRan": ("50.0%", "50.0%", "75.0%", "75.0%"),
    "classNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "classFunctionRan": ("50.0%", "50.0%", "25.0%", "25.0%"),
    "classMethodRan": ("50.0%", "50.0%", "75.0%", "75.0%"),
    "emptyNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "emptyRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "emptyRanBesideNever": ("25.0%", "25.0%", "16.7%", "16.7%"),
    "emptyNeverBesideRan": ("75.0%", "75.0%", "83.3%", "83.3%"),
    "directNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "directRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "directThreeNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "directThreeRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "belowNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "belowRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "functionNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "functionRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "defaultNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "defaultRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "creationIfNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "creationIfRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "creationIfThreeRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "creationAndNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "chainFirstRan": ("75.0%", "75.0%", "57.1%", "57.1%"),
    "closeOpenNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "closeOpenFirstRan": ("66.7%", "66.7%", "50.0%", "50.0%"),
    "closeOpenSecondRan": ("33.3%", "33.3%", "50.0%", "50.0%"),
    "afterNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "afterRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "loopNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "loopRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "bodyBelowNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "bodyBelowRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "innerLineNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "innerLineOuterRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "named": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "namedRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "calledAtOnce": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "fieldLineNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "fieldLineRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "fieldThreeNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "fieldThreeRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "fieldShortOfTwoRan": ("25.0%", "25.0%", "16.7%", "16.7%"),
    "fieldObjectTwoRan": ("50.0%", "50.0%", "75.0%", "75.0%"),
    "fieldClassMethodRan": ("50.0%", "50.0%", "75.0%", "75.0%"),
    "fieldEmptyRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "fieldDirectNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "fieldDirectThreeRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "fieldBelowRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "fieldCreationIfRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "fieldAfterRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "staticLineNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "staticLineRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "staticThreeNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "staticThreeRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "staticShortOfTwoRan": ("25.0%", "25.0%", "16.7%", "16.7%"),
    "staticObjectTwoRan": ("50.0%", "50.0%", "75.0%", "75.0%"),
    "staticClassMethodRan": ("50.0%", "50.0%", "75.0%", "75.0%"),
    "staticEmptyRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "staticDirectNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "staticDirectThreeRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "staticBelowRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "staticCreationIfRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "staticAfterRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "first": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "pickNever": ("0.0%", "0.0%", "-", "0.0%"),
    "holdNever": ("0.0%", "0.0%", "-", "0.0%"),
    "holdRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "apartNever": ("0.0%", "0.0%", "-", "0.0%"),
    "beforeNever": ("0.0%", "0.0%", "-", "0.0%"),
    "unbornLineNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "unbornThreeNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "unbornThreeIfNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "unbornEmptyNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "unbornDirectThreeNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "twoNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "middleRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "middleNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "laterNever": ("0.0%", "0.0%", "0.0%", "-"),
    "pair": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "twin": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "ownBranchRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "loweredRan": ("100.0%", "100.0%", "-", "100.0%"),
    "loweredNever": ("0.0%", "0.0%", "0.0%", "0.0%"),
    "genericRan": ("100.0%", "100.0%", "100.0%", "-"),
    "asyncRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "getterRan": ("50.0%", "50.0%", "50.0%", "50.0%"),
    "castRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "configRan": ("50.0%", "50.0%", "75.0%", "75.0%"),
    "inlinePort": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "halfRan": ("66.7%", "66.7%", "20.0%", "20.0%"),
    "classFieldsRan": ("33.3%", "33.3%", "33.3%", "33.3%"),
    "multiParams": ("100.0%", "100.0%", "100.0%", "100.0%"),
    "plainIfLine": ("50.0%", "50.0%", "100.0%", "100.0%"),
    # A function without a branch beside one that went both ways: 2 outcomes, and one more by the share of its lines.
    "besideNever": ("66.7%", "66.7%", "16.7%", "16.7%"),
    # It threw on the first of its three lines. V8 counts the lines of a block together.
    "besideThrew": ("77.8%", "77.8%", "100.0%", "100.0%"),
    # Beside one never called.
    "besideRan": ("33.3%", "33.3%", "83.3%", "83.3%"),
    "besideEmptyNever": ("66.7%", "66.7%", "50.0%", "50.0%"),
    "besideEmptyRan": ("100.0%", "100.0%", "100.0%", "100.0%"),
    # Its branch has one outcome, or is on the line of one of the creation.
    "besideDefaultNever": ("66.7%", "66.7%", "25.0%", "25.0%"),
    "besideCreationNever": ("66.7%", "66.7%", "50.0%", "50.0%"),
    # It closes on the line where the one with the branch opens.
    "besideCloseOpenNever": ("66.7%", "66.7%", "25.0%", "25.0%"),
}
FUNCTIONS = {"hold": "100.0%"}
# The Cobertura report of the same run as `jest.info`, where a value scores apart: it lists the line of every
# function, and does not tell the single outcome of a default value.
COBERTURA = {
    "shortOfTwoRan": "20.0%",
    "longOfTwoRan": "80.0%",
    "objectOneRan": "33.3%",
    "objectTwoRan": "66.7%",
    "classFunctionRan": "33.3%",
    "classMethodRan": "66.7%",
    "emptyRanBesideNever": "20.0%",
    "emptyNeverBesideRan": "80.0%",
    "defaultRan": "0.0%",
    "chainFirstRan": "50.0%",
    "closeOpenFirstRan": "40.0%",
    "closeOpenSecondRan": "40.0%",
    "fieldShortOfTwoRan": "20.0%",
    "fieldObjectTwoRan": "66.7%",
    "fieldClassMethodRan": "66.7%",
    "staticShortOfTwoRan": "20.0%",
    "staticObjectTwoRan": "66.7%",
    "staticClassMethodRan": "66.7%",
    "besideThrew": "83.3%",
}


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    for name in ("Values.ts", "jest-cobertura.xml", "jest-v8-cobertura.xml", *(f"{tool}.info" for tool in TOOLS)):
        write(tmp_path, name, (SAMPLE / name).read_text(encoding="utf-8"))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def printed(capsys, *args: str) -> dict[str, str]:
    assert run(list(args)) == 0
    return {name: coverage for (name, _line), (coverage, _crap) in scores(capsys.readouterr().out).items()}


@pytest.mark.parametrize(("index", "tool"), [*enumerate(TOOLS)])
def test_given_a_report_when_scoring_a_value_then_only_the_functions_in_it_count(project, capsys, index, tool):
    found = printed(capsys, "--coverage-report", f"{tool}.info")

    assert found == {name: told[index] for name, told in EXPECTED.items()} | FUNCTIONS


def test_given_jests_cobertura_report_when_scoring_a_value_then_its_calls_tell_which_functions_ran(project, capsys):
    found = printed(capsys, "--coverage-report", "jest-cobertura.xml")

    assert found == {name: told[0] for name, told in EXPECTED.items()} | COBERTURA | FUNCTIONS


@pytest.mark.parametrize("tool", TOOLS)
@pytest.mark.parametrize("option", ["--changed", "--changed-functions"])
def test_given_a_changed_file_when_scoring_only_changes_then_each_value_scores_as_in_a_full_run(project, capsys, tool, option):
    commit_all(project)
    full = printed(capsys, "--coverage-report", f"{tool}.info")
    source = (project / "Values.ts").read_text(encoding="utf-8")
    write(project, "Values.ts", re.sub(r"(?m)^((?:export const|  \w+ =|  static \w+ =).*)$", r"\1 ", source))

    narrowed = printed(capsys, "--coverage-report", f"{tool}.info", option)

    assert {"lineNever", "fieldLineRan", "staticLineRan"} <= set(narrowed)
    assert narrowed.items() <= full.items()


LONG = "const long = hold((n) => {\n  if (n) return 1;\n  return 2;\n});\n"


@pytest.mark.parametrize(
    ("counts", "expected"),
    [
        pytest.param({1: 1, 2: 1, 3: 0, 4: 1}, "75.0%", id="a line between its first and last ran"),
        pytest.param({1: 1, 2: 0, 3: 0, 4: 1}, "0.0%", id="none of those listed ran"),
        pytest.param({1: 1, 4: 1}, "-", id="none is listed"),
        pytest.param({1: 0}, "0.0%", id="none is listed, and it was never created"),
        pytest.param({6: 1}, "-", id="none of its lines is listed"),
    ],
)
@pytest.mark.parametrize(
    "functions_listed",
    [
        pytest.param(None, id="Cobertura"),
        pytest.param("", id="no functions"),
        pytest.param("FNF:1\nFNH:1\n", id="a count of functions alone, as Bun writes"),
        pytest.param("FN:1,a\nFN:9,b\nFNDA:1,b\nFNDA:0,a\nFNF:2\n", id="counts in another order"),
    ],
)
def test_given_a_report_that_lists_no_calls_when_running_then_the_lines_inside_a_function_tell_whether_it_was_called(
    tmp_path, capsys, monkeypatch, functions_listed, counts, expected
):
    write(tmp_path, "a.js", LONG + "\nfunction hold(f) { return f; }\n")
    if functions_listed is None:
        lines = "".join(f'<line number="{line}" hits="{hits}"/>' for line, hits in counts.items())
        report = f'<coverage><class filename="a.js"><lines>{lines}</lines></class></coverage>'
    else:
        lines = "".join(f"DA:{line},{hits}\n" for line, hits in counts.items())
        report = f"SF:a.js\n{functions_listed}{lines}LF:{len(counts)}\nend_of_record\n"
    write(tmp_path, "report", report)
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "report")["long"] == expected


def test_given_a_report_that_lists_functions_when_none_is_on_the_line_of_a_value_then_it_prints_a_dash(tmp_path, capsys, monkeypatch):
    write(tmp_path, "a.js", LONG)
    write(tmp_path, "lcov.info", "SF:a.js\nFN:9,b\nFNDA:1,b\nFNF:1\nDA:1,1\nDA:2,1\nDA:9,1\nLF:3\nend_of_record\n")
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "lcov.info") == {"long": "-"}


@pytest.mark.parametrize(("hits", "expected"), [(1, "75.0%"), (0, "-")])
def test_given_two_functions_on_a_line_when_the_report_lists_no_calls_then_the_longer_one_tells_for_both(
    tmp_path, capsys, monkeypatch, hits, expected
):
    write(tmp_path, "a.js", "const pair = hold(() => 1, (n) => {\n  return n;\n});\n")
    write(tmp_path, "lcov.info", f"SF:a.js\nDA:1,1\nDA:2,{hits}\nDA:3,0\nLF:3\nend_of_record\n")
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "lcov.info") == {"pair": expected}


def test_given_two_functions_on_a_line_when_the_report_lists_one_never_called_then_the_value_prints_a_dash(tmp_path, capsys, monkeypatch):
    write(tmp_path, "a.js", "const pair = hold([() => 1, () => 2]);\n\nhold(1);\n")
    write(tmp_path, "lcov.info", "SF:a.js\nFN:1,a\nFNF:1\nFNDA:0,a\nDA:1,1\nDA:3,1\nLF:2\nend_of_record\n")
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "lcov.info") == {"pair": "-"}


def cobertura(lines: dict[int, str], methods: list[tuple[str, int, int]]) -> str:
    """As Istanbul writes it: each method with its calls, on the line it opens on."""

    listed = "".join(f'<method name="{name}" hits="{hits}"><lines><line number="{line}" hits="{hits}"/></lines></method>' for name, line, hits in methods)
    counts = "".join(f'<line number="{number}" {rest}/>' for number, rest in lines.items())
    return f'<coverage><class filename="a.js"><methods>{listed}</methods><lines>{counts}</lines></class></coverage>'


INNER = "const long = hold((n) => {\n  const inner = () => 1;\n  return n;\n});\n"
DIRECT = "const long = (n) => {\n  const inner = () => 1;\n  return n;\n};\n"
BRANCH = 'hits="1" branch="true" condition-coverage="{}"'


@pytest.mark.parametrize(
    ("source", "methods", "branches", "expected"),
    [
        pytest.param(INNER, [], {1: "100% (1/1)"}, "-", id="lists no function, as none has a name"),
        pytest.param(INNER, [("inner", 1, 0)], {1: "100% (1/1)"}, "-", id="lists another on the line, never called"),
        pytest.param(DIRECT, [("long", 1, 1)], {1: "100% (1/1)", 2: "0% (0/1)"}, "100.0%", id="a function itself, which has a name"),
        pytest.param(DIRECT, [("long", 1, 0)], {}, "0.0%", id="a function itself, which has a name, never called"),
        pytest.param(INNER, [("inner", 1, 1)], {1: "100% (2/2)"}, "-", id="the one inside ran"),
    ],
)
def test_given_a_cobertura_report_of_v8_counts_when_running_then_only_a_function_itself_scores_and_by_its_lines(
    tmp_path, capsys, monkeypatch, source, methods, branches, expected
):
    # V8 counts every line of the file, and its branches are blocks of code.
    lines = {number: BRANCH.format(branches[number]) if number in branches else 'hits="1"' for number in range(1, 6)}
    write(tmp_path, "a.js", source + "hold(1);\n")
    write(tmp_path, "cobertura.xml", cobertura(lines | {5: BRANCH.format("100% (1/1)")}, methods))
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "cobertura.xml")["long"] == expected


def test_given_v8_reports_of_one_run_when_scoring_then_a_function_itself_reads_the_same_in_cobertura_and_in_lcov(project, capsys):
    source = (project / "Values.ts").read_text(encoding="utf-8")
    themselves = {found.name for found in SPEC.functions(source, "Values.ts")[0] if found.is_just_a_lambda}
    lcov = printed(capsys, "--coverage-report", "jest-v8.info")
    # Only the calls of V8's functions with a name are in a report, so the others print - once created.
    expected = {name: share for name, share in lcov.items() if name in themselves}

    found = printed(capsys, "--coverage-report", "jest-v8-cobertura.xml")

    assert {name: found[name] for name in expected} == expected
    assert {"0.0%", "100.0%"} <= set(expected.values()) and "-" not in expected.values()
    assert (found["lineRan"], found["lineNever"]) == ("-", "-")


def test_given_istanbuls_cobertura_report_when_every_line_has_a_statement_then_it_is_not_taken_for_one_of_v8(tmp_path, capsys, monkeypatch):
    for name in ("Dense.ts", "dense-cobertura.xml"):
        write(tmp_path, name, (SAMPLE / name).read_text(encoding="utf-8"))
    monkeypatch.chdir(tmp_path)

    found = printed(capsys, "--coverage-report", "dense-cobertura.xml")

    assert found == {"pick": "50.0%", "same": "50.0%", "both": "100.0%", "never": "0.0%", "pair": "100.0%"}


def test_given_two_cobertura_reports_when_running_then_a_function_either_called_ran(tmp_path, capsys, monkeypatch):
    write(tmp_path, "a.js", "const pair = hold([\n  () => 1,\n  () => 2,\n]);\n\nhold(1);\n")
    for name, calls in {"first.xml": (1, 0), "second.xml": (0, 0)}.items():
        lines = {number: f'hits="{hits}"' for number, hits in zip((1, 2, 3, 6), (1, *calls, 1))}
        write(tmp_path, name, cobertura(lines, [("a", 2, calls[0]), ("b", 3, calls[1])]))
    monkeypatch.chdir(tmp_path)

    for order in (("first.xml", "second.xml"), ("second.xml", "first.xml")):
        assert printed(capsys, *(arg for name in order for arg in ("--coverage-report", name))) == {"pair": "50.0%"}


def test_given_a_file_the_report_leaves_out_when_running_then_its_values_score_zero(project, capsys):
    write(project, "other.ts", "export const next = hold((n) => n + 1);\n")

    assert printed(capsys, ".", "--coverage-report", "jest.info")["next"] == "0.0%"


# As Jest wrote it with `coverageProvider: 'v8'` for a file of one value: the file may have a branch on its first line.
FROZEN = "const one = Object.freeze((n) => n + 1);\n"


@pytest.mark.parametrize(
    ("source", "report", "expected"),
    [
        pytest.param(FROZEN, "FNF:0\nFNH:0\nDA:1,1\nLF:1\nLH:1\nBRF:0\nBRH:0\n", "0.0%", id="compiled, never called"),
        pytest.param(FROZEN, "FNF:0\nFNH:0\nDA:1,1\nLF:1\nLH:1\nBRDA:1,0,0,1\n", "-", id="its branch or the file's"),
        pytest.param(FROZEN, "FNF:0\nFNH:0\nDA:1,1\nLF:1\nLH:1\nBRDA:1,0,0,1\nBRDA:1,1,0,1\n", "100.0%", id="both"),
        pytest.param("\n" + FROZEN, "FNF:0\nFNH:0\nDA:1,1\nDA:2,1\nLF:2\nLH:2\nBRDA:2,0,0,1\n", "-", id="below an empty line"),
        pytest.param(
            "const one = (n) => n + 1;\n",
            "FN:1,one\nFNF:1\nFNH:0\nFNDA:0,one\nDA:1,1\nLF:1\nLH:1\nBRDA:1,0,0,1\n",
            "0.0%",
            id="a function itself, which has a name",
        ),
        pytest.param(
            "const one = Object.freeze((n) => { const inner = () => n; return inner; });\n",
            "FN:1,inner\nFNF:1\nFNH:0\nFNDA:0,inner\nDA:1,1\nLF:1\nLH:1\nBRDA:1,0,0,1\nBRDA:1,1,0,1\n",
            "100.0%",
            id="only the one in it has a name",
        ),
    ],
)
def test_given_a_converted_v8_report_when_a_value_opens_on_the_first_line_then_the_files_branch_is_not_taken_for_a_call(
    tmp_path, capsys, monkeypatch, source, report, expected
):
    write(tmp_path, "a.js", source)
    write(tmp_path, "lcov.info", f"SF:a.js\n{report}end_of_record\n")
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "lcov.info") == {"one": expected}


def test_given_a_plain_if_in_a_function_never_called_when_another_was_then_being_skipped_did_not_happen(
    tmp_path, capsys, monkeypatch
):
    write(tmp_path, "a.js", "const pair = hold([\n  (n) => { if (n) hold(n); },\n  (n) => { if (n) hold(n); },\n]);\n\nhold(1);\n")
    # As Karma writes it when the lines of both ran: an `if` without an `else` has one outcome.
    calls = "FN:2,(anonymous_1)\nFN:3,(anonymous_2)\nFNF:2\nFNDA:2,(anonymous_1)\nFNDA:0,(anonymous_2)\n"
    write(tmp_path, "lcov.info", f"SF:a.js\n{calls}DA:1,1\nDA:2,2\nDA:3,1\nDA:6,1\nLF:4\nBRDA:2,0,0,1\nBRDA:3,1,0,0\nend_of_record\n")
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "lcov.info") == {"pair": "50.0%"}


def read(value: str, path: str) -> Function:
    (found,) = functions(SPEC, f"{value}\n", path)
    return found


@pytest.mark.parametrize("path", ["a.ts", "a.tsx", "a.js"])
@pytest.mark.parametrize(
    ("value", "blocks", "creation", "just_a_function"),
    [
        ("const v = (n) => {\n  return () => n;\n};", [(1, 3)], (), True),
        ("const v =\n  async function* () {};", [(2, 2)], (), True),
        ("const v = hold([() => 1,\n  function () {}, { go() {\n  } }]);", [(1, 1), (2, 2), (2, 3)], (), False),
        ("const v = hold(() => 1, class {\n  walk() {}\n  run = () => 2;\n});", [(1, 1), (2, 2), (3, 3)], (), False),
        ("const v = a\n  ? (n) => (n ? 1 : 2)\n  : hold(b && c?.d, () => 1);", [(2, 2), (3, 3)], ((1, 3), (3, 3), (3, 3)), False),
        ("const v = hold(a?.() ?? (() => 1));", [(1, 1)], ((1, 1), (1, 1)), False),
    ],
)
def test_given_a_value_when_reading_then_it_carries_its_outermost_functions_and_the_branches_outside_them(
    value, blocks, creation, just_a_function, path
):
    found = read(value, path)
    assert [(block.start, block.end) for block in found.blocks] == blocks
    assert found.landmarks.creation_branches == creation
    assert found.is_just_a_lambda is just_a_function


def test_given_a_function_or_a_method_when_reading_then_it_has_no_blocks():
    source = "function plain(a) {\n  return a ? () => 1 : 2;\n}\nclass Box {\n  walk() { return () => 1; }\n}\n"
    assert [(found.name, found.blocks, found.landmarks.creation_branches) for found in functions(SPEC, source, "a.ts")] == [
        ("plain", (), ()),
        ("walk", (), ()),
    ]
