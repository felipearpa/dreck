# Ported from crapper's tests/test_coverage.py and tests/test_edges.py: their LCOV, branch and report-path matching cases, the Go ones read as LCOV.
import pytest

from dreck.cli import run
from dreck.coverage import BY_FILE_LINES, Reports
from dreck.languages import fsharp, swift, typescript
from dreck.lcov import read_lcov
from dreck.model import Function, Landmarks
from dreck.report_paths import normalize_path, source_parts
from helpers import scores, write


def function(path="Sources/Demo/Board.swift", start_line=3, end_line=5, **more):
    return Function(
        name="choose",
        complexity=2,
        start_line=start_line,
        end_line=end_line,
        path=path,
        **more,
    )


def lcov(*records: tuple[str, str]) -> str:
    return "".join(f"SF:{path}\n{body}end_of_record\n" for path, body in records)


def percent(text: str, scored: Function, sources: list[str] | None = None, lookup=BY_FILE_LINES) -> float | None:
    reports = Reports(lcov=read_lcov(text), sources=source_parts(sources or []))
    return lookup.percent(reports, scored)


def test_given_line_hits_when_scoring_then_the_functions_lines_count_and_a_missing_file_gives_nothing():
    text = lcov(("Sources/Demo/Board.swift", "DA:3,1\nDA:4,0\nDA:9,3\n"))
    assert percent(text, function(start_line=3, end_line=5)) == 50.0
    assert percent(text, function(path="Sources/Demo/Missing.swift")) is None
    assert percent(text, function(start_line=6, end_line=8)) == 0.0


def test_given_branch_records_when_scoring_then_they_win_over_line_hits():
    text = lcov(("Sources/Demo/Board.swift", "DA:2,1\nDA:3,1\nBRDA:3,0,0,1\nBRDA:3,0,1,-\n"))
    parsed = read_lcov(text)["Sources/Demo/Board.swift"]
    assert parsed[2] == (1, 1)
    assert parsed.branches[3] == (1, 2)
    assert percent(text, function(start_line=2, end_line=3)) == 50.0


def test_given_a_branchless_span_when_scoring_then_line_coverage_is_kept():
    text = lcov(("Sources/Demo/Board.swift", "DA:2,1\nDA:3,0\nBRDA:8,0,0,1\nBRDA:8,0,1,0\n"))
    assert percent(text, function(start_line=2, end_line=3)) == 50.0


def test_given_a_record_without_end_when_reading_lcov_then_the_file_is_kept():
    parsed = read_lcov("SF:a.swift\nDA:1,1\nSF:b.swift\nDA:2,0\n")
    assert parsed["a.swift"][1] == (1, 1)
    assert parsed["b.swift"][2] == (0, 1)


def test_when_normalizing_a_path_then_url_and_dot_prefixes_are_stripped():
    assert normalize_path("file:./src//demo/core.swift") == "src/demo/core.swift"
    assert normalize_path("%2E%2Fsrc%2Fcore.swift") == "src/core.swift"


def test_given_report_paths_with_prefixes_when_matching_then_the_closest_wins_and_a_tie_matches_nothing():
    specific = lcov(("other/proj/src/a.swift", "DA:1,0\n"), ("proj/src/a.swift", "DA:1,1\n"))
    assert percent(specific, function(path="src/a.swift", start_line=1, end_line=2)) == 100.0
    tied = lcov(("proj/a.swift", "DA:1,1\n"), ("other/a.swift", "DA:1,0\n"))
    assert percent(tied, function(path="a.swift", start_line=1, end_line=2)) is None
    assert percent(specific, function(path="/", start_line=1, end_line=2)) is None


def test_given_an_exact_key_and_a_suffix_when_matching_then_the_exact_key_wins():
    text = lcov(("a/b/main.swift", "DA:1,1\n"), ("b/main.swift", "DA:1,0\n"))
    assert percent(text, function(path="b/main.swift", start_line=1, end_line=2)) == 0.0
    assert percent(text, function(path="a/b/main.swift", start_line=1, end_line=2)) == 100.0


def test_given_a_shorter_and_a_longer_source_when_matching_then_the_shorter_takes_nothing():
    text = lcov(("a/b/main.swift", "DA:1,1\n"))
    sources = ["b/main.swift", "a/b/main.swift"]
    assert percent(text, function(path="b/main.swift", start_line=1, end_line=2), sources) is None
    assert percent(text, function(path="a/b/main.swift", start_line=1, end_line=2), sources) == 100.0


def test_given_a_short_report_key_when_matching_then_it_matches_only_a_lone_longer_source():
    text = lcov(("board.swift", "DA:4,1\n"))
    scored = function(path="cmd/board.swift", start_line=4, end_line=6)
    assert percent(text, scored, ["cmd/board.swift"]) == 100.0
    assert percent(text, scored, ["cmd/board.swift", "other/board.swift"]) is None
    assert percent(text, function(path="other/board.swift"), ["cmd/board.swift", "other/board.swift"]) is None


def test_given_a_report_keyed_by_a_longer_path_when_matching_then_it_is_found():
    text = lcov(("proj/src/demo/core.swift", "DA:3,1\nDA:4,0\n"))
    assert percent(text, function(path="src/demo/core.swift", start_line=3, end_line=4)) == 50.0


BOARD = "func place(_ x: Int) -> Int {\n    return x\n}\n"


def test_given_an_lcov_file_of_any_name_when_running_then_it_is_read_and_a_short_path_takes_nothing(
    tmp_path, capsys, monkeypatch
):
    write(tmp_path, "b/main.swift", BOARD)
    write(tmp_path, "a/b/main.swift", BOARD)
    write(tmp_path, "reports/any-name.data", lcov(("a/b/main.swift", "DA:1,1\nDA:2,1\nDA:3,1\n")))
    monkeypatch.chdir(tmp_path)

    assert run(["a", "b", "--coverage-report", "reports"]) == 0

    assert capsys.readouterr().out.splitlines() == [
        "crap 2.0  cc 1  cov 0.0%  b/main.swift:1-3  place",
        "crap 1.0  cc 1  cov 100.0%  a/b/main.swift:1-3  place",
    ]


@pytest.mark.parametrize("files", [1, 2])
def test_given_two_records_of_a_file_when_running_then_the_last_read_wins(files, tmp_path, capsys, monkeypatch):
    write(tmp_path, "main.swift", BOARD)
    first, last = "DA:1,1\nDA:2,1\n", "DA:2,0\nDA:3,1\n"
    records = [lcov(("main.swift", first)), lcov(("main.swift", last))]
    args = []
    for number, text in enumerate(records if files == 2 else ["".join(records)]):
        write(tmp_path, f"{number}.info", text)
        args += ["--coverage-report", f"{number}.info"]
    monkeypatch.chdir(tmp_path)

    assert run(args) == 0

    # The first alone gives 100%, and the two added up 66.7% or more.
    assert scores(capsys.readouterr().out)[("place", 1)][0] == "50.0%"


@pytest.mark.parametrize("folder", [".", "src"])
def test_given_a_jest_report_when_running_in_the_package_or_its_src_then_each_record_reaches_its_file(
    folder, tmp_path, capsys, monkeypatch
):
    write(tmp_path, "src/orders/service.ts", "export function order() {\n  return 1;\n}\n")
    write(tmp_path, "src/users/service.ts", "export function user() {\n  return 1;\n}\n")
    # Jest's lcov reporter names a file relative to the folder Jest ran in, whatever its `rootDir`.
    write(
        tmp_path,
        "coverage/lcov.info",
        "TN:\nSF:src/orders/service.ts\nFN:1,order\nFNF:1\nFNH:1\nFNDA:1,order\nDA:2,1\n"
        "LF:1\nLH:1\nBRF:0\nBRH:0\nend_of_record\n"
        "TN:\nSF:src/users/service.ts\nFN:1,user\nFNF:1\nFNH:0\nFNDA:0,user\nDA:2,0\n"
        "LF:1\nLH:0\nBRF:0\nBRH:0\nend_of_record\n",
    )
    monkeypatch.chdir(tmp_path / folder)

    assert run(["--coverage-report", str(tmp_path / "coverage" / "lcov.info")]) == 0

    captured = capsys.readouterr()
    assert scores(captured.out) == {("user", 1): ("0.0%", "2.0"), ("order", 1): ("100.0%", "1.0")}
    assert "matches none of the files" not in captured.err


def test_given_a_karma_report_when_running_in_the_app_then_each_record_reaches_its_file_and_its_fields(
    tmp_path, capsys, monkeypatch
):
    component = "export class ListComponent {\n  readonly total = computed(() => {\n    return this.items().length;\n  });\n}\n"
    write(tmp_path, "src/app/orders/list.component.ts", component)
    write(tmp_path, "src/app/users/list.component.ts", component)
    # karma-coverage names a file relative to the folder `ng test` ran in, not to `src` or the report's folder.
    write(
        tmp_path,
        "coverage/app/lcov.info",
        "TN:\nSF:src/app/orders/list.component.ts\nFN:2,(anonymous_1)\nFNF:1\nFNH:1\nFNDA:4,(anonymous_1)\n"
        "DA:2,3\nDA:3,4\nLF:2\nLH:2\nBRF:0\nBRH:0\nend_of_record\n"
        "TN:\nSF:src/app/users/list.component.ts\nFN:2,(anonymous_1)\nFNF:1\nFNH:0\nFNDA:0,(anonymous_1)\n"
        "DA:2,0\nDA:3,0\nLF:2\nLH:0\nBRF:0\nBRH:0\nend_of_record\n",
    )
    monkeypatch.chdir(tmp_path)

    assert run(["--coverage-report", "coverage/app/lcov.info"]) == 0

    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        "crap 2.0  cc 1  cov 0.0%  src/app/users/list.component.ts:2-4  total",
        "crap 1.0  cc 1  cov 100.0%  src/app/orders/list.component.ts:2-4  total",
    ]
    assert "matches none of the files" not in captured.err


# As Jest reports a function on lines 3-5: a default value is a branch with one outcome, an `if` one with two.
RAN = "DA:3,1\nDA:4,1\nDA:5,1\n"
UNUSED_DEFAULT = "BRDA:3,0,0,0\n"
HALF_TAKEN_IF = "BRDA:4,1,0,1\nBRDA:4,1,1,0\n"


@pytest.mark.parametrize(
    ("body", "javascript", "others"),
    [
        pytest.param(RAN + UNUSED_DEFAULT, 100.0, 0.0, id="alone on lines that all ran"),
        pytest.param("DA:3,1\nDA:4,0\n" + "BRDA:3,0,0,1\n", 50.0, 100.0, id="taken, on lines that half ran"),
        pytest.param(RAN + UNUSED_DEFAULT + HALF_TAKEN_IF, 50.0, 100 / 3, id="beside an if"),
        pytest.param(RAN + "BRDA:3,0,0,1\n" + HALF_TAKEN_IF, 50.0, 200 / 3, id="taken, beside an if"),
        pytest.param(RAN + UNUSED_DEFAULT + "BRDA:3,1,0,1\nBRDA:3,1,1,0\n", 50.0, 100 / 3, id="on the line of an if"),
        pytest.param(RAN + "BRDA:3,0,0,1\nBRDA:4,0,0,0\n", 100.0, 50.0, id="two of one number on two lines"),
        pytest.param(RAN + HALF_TAKEN_IF, 50.0, 50.0, id="none"),
    ],
)
def test_given_a_branch_with_one_outcome_when_scoring_then_only_javascript_and_typescript_leave_it_out(body, javascript, others):
    text = lcov(("src/board", body))
    scored = function(path="src/board")
    assert percent(text, scored, lookup=typescript.SPEC.lookup) == javascript
    assert percent(text, scored, lookup=swift.SPEC.lookup) == others
    assert percent(text, scored, lookup=fsharp.SPEC.lookup) == others


def javascript_percent(body: str, start_line=3, end_line=5, **landmarks) -> float | None:
    """The coverage of the function on lines 3-5 of a file whose LCOV record holds `body`."""

    scored = function(path="src/board", start_line=start_line, end_line=end_line, landmarks=Landmarks(**landmarks))
    return percent(lcov(("src/board", body)), scored, lookup=typescript.SPEC.lookup)


# As Karma reports a plain `if` on line 4: one outcome, the times it was entered; the line's hits are the times it was reached.
@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param("DA:4,3\nDA:5,1\nBRDA:4,0,0,1\n", 100.0, id="entered and skipped"),
        pytest.param("DA:4,3\nDA:5,3\nBRDA:4,0,0,3\n", 50.0, id="only entered"),
        pytest.param("DA:4,3\nDA:5,0\nBRDA:4,0,0,0\n", 50.0, id="only skipped"),
        pytest.param("DA:3,1\nDA:4,0\nDA:5,0\nBRDA:4,0,0,0\n", 0.0, id="never reached"),
        pytest.param("DA:4,3\nBRDA:4,0,0,3\nBRDA:5,1,0,1\nBRDA:5,1,1,1\n", 75.0, id="beside a ternary"),
        pytest.param("DA:4,3\nBRDA:4,0,0,1\nBRDA:4,0,1,2\n", 100.0, id="with both outcomes, as Jest reports it"),
    ],
)
def test_given_a_plain_if_with_one_outcome_when_scoring_then_it_counts_as_two(body, expected):
    assert javascript_percent(body, plain_ifs=(4,)) == expected


def test_given_two_plain_ifs_on_a_line_when_scoring_then_each_counts_as_two():
    assert javascript_percent("DA:4,3\nBRDA:4,0,0,3\nBRDA:4,1,0,1\n", plain_ifs=(4, 4)) == 75.0


def test_given_a_default_value_beside_a_plain_if_when_scoring_then_it_is_left_out_unless_both_start_on_one_line():
    body = "DA:4,3\nDA:5,1\nBRDA:3,0,0,0\nBRDA:4,1,0,1\n"
    assert javascript_percent(body, plain_ifs=(4,), single_outcomes=(3,)) == 100.0
    # Both counted as plain `if`s would give 75%, and both left as they are 100%.
    one_line = "DA:4,3\nDA:5,0\nBRDA:4,0,0,3\nBRDA:4,1,0,1\n"
    assert javascript_percent(one_line, plain_ifs=(4,), single_outcomes=(4,)) == 50.0
    assert javascript_percent("DA:4,3\nDA:5,3\nBRDA:4,0,0,3\n", plain_ifs=(4,), single_outcomes=(4,)) == 100.0


def test_given_a_branch_of_one_outcome_the_source_does_not_tell_when_it_is_on_the_line_of_a_plain_if_then_neither_counts():
    # `if (a) n = /* istanbul ignore next */ b ? 1 : 2;` leaves the ternary one outcome too.
    assert javascript_percent("DA:4,3\nDA:5,0\nBRDA:4,0,0,1\nBRDA:4,1,0,1\n", plain_ifs=(4,)) == 50.0


def test_given_a_plain_if_the_report_lacks_when_scoring_then_the_functions_lines_decide():
    assert javascript_percent("DA:4,3\nDA:5,3\nBRDA:5,1,0,0\n", plain_ifs=(4, 5)) == 100.0


# As Node v26 reported each of these functions, called once: a branch for each function that ran, none for an `if` always
# entered with nothing after it, and an LF that counts every line of the file.
@pytest.mark.parametrize(
    ("source", "branches", "missed", "coverage"),
    [
        ("function f(a) {\n  if (a) {\n    return 1;\n  }\n  return 2;\n}\n", ["2,0"], (3, 4), "66.7%"),
        ("const f = (a) => { if (a) a.x = 1; };\n", [], (), "100.0%"),
        ("const f = (a) => { if (a) {\n    a.x = 1;\n  }\n  return a;\n};\n", [], (), "100.0%"),
        ("function f(a, b = 1) {\n  if (a) return b;\n  return 2;\n}\n", ["2,0"], (), "100.0%"),
        ("function f(a, b = 1, c = 2) {\n  if (a) return b;\n  return c;\n}\n", ["2,0"], (), "100.0%"),
        ("function f(xs, k = 1) {\n  xs.forEach((x) => { if (x) x.y = k; });\n}\n", ["2,1"], (), "100.0%"),
    ],
    ids=["only skipped", "one line", "on the first line", "a default", "two defaults", "a default and a callback"],
)
def test_given_a_report_of_nodes_runner_when_running_then_its_ifs_leave_the_lines_to_decide(
    source, branches, missed, coverage, tmp_path, capsys, monkeypatch
):
    write(tmp_path, "a.js", f"let n = 0;\n{source}")
    rows = ["1,1", "2,1", *(f"{int(line) + 1},{runs}" for line, runs in (branch.split(",") for branch in branches))]
    size = source.count("\n") + 1
    write(
        tmp_path,
        "lcov.info",
        "TN:\nSF:a.js\nFN:2,f\nFNDA:1,f\nFNF:1\nFNH:1\n"
        + "".join(f"BRDA:{line},{number},0,{runs}\n" for number, (line, runs) in enumerate(row.split(",") for row in rows))
        + "".join(f"DA:{line},{0 if line - 1 in missed else 1}\n" for line in range(1, size + 1))
        + f"LH:{size - len(missed)}\nLF:{size}\nend_of_record\n",
    )
    monkeypatch.chdir(tmp_path)

    assert run(["--coverage-report", "lcov.info"]) == 0

    ((printed, _crap),) = scores(capsys.readouterr().out).values()
    assert printed == coverage


@pytest.mark.parametrize("hint", ["if", "else"])
def test_given_an_istanbul_hint_when_running_then_the_outcome_it_leaves_out_does_not_count(hint, tmp_path, capsys, monkeypatch):
    source = f"let n = 0;\n\nfunction f(a) {{\n  /* istanbul ignore {hint} */\n  if (a) {{\n    n += 1;\n  }}\n}}\n"
    write(tmp_path, "a.js", source)
    # Istanbul writes only the outcome it keeps; here it happened on the only call.
    ran = 1 if hint == "else" else 0
    write(
        tmp_path,
        "lcov.info",
        f"SF:a.js\nFN:3,f\nFNDA:1,f\nDA:1,1\nDA:5,1\nDA:6,{ran}\nLF:3\nBRDA:5,0,0,1\nend_of_record\n",
    )
    monkeypatch.chdir(tmp_path)

    assert run(["--coverage-report", "lcov.info"]) == 0

    # Its lines decide, as when no branch is left.
    assert scores(capsys.readouterr().out)[("f", 3)][0] == ("100.0%" if hint == "else" else "50.0%")


@pytest.mark.parametrize(
    "line",
    [
        "/* istanbul ignore else */ if (a) if (b) n++;",
        "/* istanbul ignore else */ if (a) { if (b) n++; } else n--;",
        "if (a) switch (b) { case 1: n++; }",
    ],
)
def test_given_another_branch_of_one_outcome_on_the_line_of_an_if_when_running_then_it_is_not_taken_for_the_if(
    line, tmp_path, capsys, monkeypatch
):
    write(tmp_path, "a.js", f"let n = 0;\n\nfunction f(a, b) {{\n  {line}\n}}\n")
    # As Istanbul reports two calls, one entering the plain `if` and one skipping it: it has two outcomes, the other branch one.
    write(
        tmp_path,
        "lcov.info",
        "SF:a.js\nFN:3,f\nFNDA:2,f\nDA:1,1\nDA:4,2\nLF:2\nBRDA:4,0,0,1\nBRDA:4,1,0,1\nBRDA:4,1,1,1\nend_of_record\n",
    )
    monkeypatch.chdir(tmp_path)

    assert run(["--coverage-report", "lcov.info"]) == 0

    assert scores(capsys.readouterr().out)[("f", 3)][0] == "100.0%"


def test_given_a_report_that_does_not_count_every_line_when_scoring_then_a_one_line_function_is_not_taken_for_nodes():
    # Karma's record of `bump = (a) => { if (a) n++; }`, created and called once, with an empty line after it.
    body = "DA:3,1\nDA:5,1\nLF:2\nBRDA:3,0,0,1\n"
    assert javascript_percent(body, plain_ifs=(3,)) == 50.0


def test_given_a_branch_with_two_outcomes_when_scoring_then_a_file_with_a_statement_on_each_line_is_not_taken_for_nodes():
    every_line = "DA:1,1\nDA:2,1\nDA:3,1\nLF:3\nBRDA:3,0,0,1\n"
    assert javascript_percent(every_line, plain_ifs=(3,)) == 100.0
    assert javascript_percent(every_line + "BRDA:1,1,0,1\nBRDA:1,1,1,0\n", plain_ifs=(3,)) == 50.0


def calls(*listed: tuple[int, str, int]) -> str:
    """The functions an LCOV record lists, as (first line, name, calls): each line, then each count."""

    return "".join(f"FN:{line},{name}\n" for line, name, _calls in listed) + "".join(
        f"FNDA:{calls},{name}\n" for _line, name, calls in listed
    )


ONE_LINE_RAN = "DA:3,1\nDA:4,0\n"


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param(calls((3, "run", 0)) + ONE_LINE_RAN, 0.0, id="never called"),
        pytest.param(calls((3, "run", 2)) + ONE_LINE_RAN, 50.0, id="called"),
        pytest.param(calls((9, "run", 0)) + ONE_LINE_RAN, 50.0, id="none listed on its lines"),
        pytest.param(calls((1, "run", 4), (3, "run", 0)) + ONE_LINE_RAN, 0.0, id="never called, its namesake was"),
        pytest.param(calls((1, "run", 0), (3, "run", 4)) + ONE_LINE_RAN, 50.0, id="called, its namesake was not"),
        pytest.param(calls((3, "a", 0), (3, "b", 0)) + ONE_LINE_RAN, 0.0, id="none of two on a line called"),
        pytest.param(calls((3, "a", 1), (3, "b", 0)) + ONE_LINE_RAN, 50.0, id="one of two on a line called"),
        pytest.param(calls((3, "a", 0)) + "BRDA:4,0,0,0\nBRDA:4,0,1,1\n", 0.0, id="never called, with a branch"),
        pytest.param(calls((3, "run", 1)), 100.0, id="empty and called"),
        pytest.param(calls((3, "run", 1)) + "BRDA:3,0,0,0\n", 0.0, id="called, nothing recorded but an unused default"),
        pytest.param(calls((3, "run", 0)), 0.0, id="empty and never called"),
        pytest.param(calls((3, "a", 1), (3, "b", 1)), 0.0, id="empty, two on a line called"),
        pytest.param("FN:3,run\nFN:9,other\nFNDA:0,run\n" + ONE_LINE_RAN, 50.0, id="a count missing"),
        pytest.param("FN:3,a\nFN:9,b\nFNDA:0,b\nFNDA:0,a\n" + ONE_LINE_RAN, 50.0, id="counts in another order"),
    ],
)
def test_given_the_calls_of_each_function_when_scoring_then_they_tell_what_never_ran_and_what_is_empty(body, expected):
    assert javascript_percent(body) == expected


def test_given_the_calls_of_each_function_when_scoring_another_language_then_they_change_nothing():
    text = lcov(("src/board", calls((3, "run", 0)) + ONE_LINE_RAN))
    empty = lcov(("src/board", calls((3, "run", 1))))
    for spec in (swift.SPEC, fsharp.SPEC):
        assert percent(text, function(path="src/board"), lookup=spec.lookup) == 50.0
        assert percent(empty, function(path="src/board"), lookup=spec.lookup) == 0.0


# As Jest wrote it with `coverageProvider: 'v8'` for a file whose lines 3-5 are `const card = memo((a) => {`,
# `  const inner = () => 1;` and `  return a; });`: only functions with a name are listed, each that ran has a branch,
# and so does the file, on line 1, or on line 2 when line 1 is empty.
V8_LINES = "DA:1,1\nDA:2,1\nDA:3,1\nDA:4,1\nDA:5,0\nLF:5\n"
V8_FILE = "BRDA:1,0,0,1\n"
INNER = calls((4, "inner", 0))
FIRST = calls((1, "f", 0))


@pytest.mark.parametrize(
    ("body", "lines", "expected"),
    [
        pytest.param(INNER + V8_LINES + V8_FILE + "BRDA:3,1,0,2\n", {}, 200 / 3, id="the arrow around it ran"),
        pytest.param(INNER + V8_LINES + V8_FILE, {}, 0.0, id="the arrow around it never ran"),
        pytest.param(INNER + V8_LINES + V8_FILE + "BRDA:4,1,0,0\n", {}, 0.0, id="a branch that never ran"),
        pytest.param(INNER + V8_LINES + "BRDA:3,0,0,2\n", {}, 200 / 3, id="ran, in a file with no branch of its own"),
        pytest.param(FIRST + V8_LINES + V8_FILE, {"start_line": 1, "end_line": 1}, 0.0, id="never ran, on line 1"),
        pytest.param(
            FIRST + V8_LINES + V8_FILE + "BRDA:1,1,0,1\n", {"start_line": 1, "end_line": 1}, 100.0, id="ran, on line 1"
        ),
        pytest.param(
            calls((2, "f", 0)) + V8_LINES + "BRDA:2,0,0,1\n",
            {"start_line": 2, "end_line": 5, "file_start": 2},
            0.0,
            id="never ran, after an empty line 1",
        ),
        pytest.param(
            INNER + V8_LINES + "BRDA:2,0,0,1\n", {"start_line": 2, "end_line": 4}, 100.0, id="ran, on line 2 after code"
        ),
        # docs/coverage.md names it: the block of a loop on the line looks like a function that ran.
        pytest.param(calls((3, "f", 0)) + V8_LINES + V8_FILE + "BRDA:3,1,0,2\n", {"end_line": 3}, 100.0, id="beside a loop"),
        # Node's runner lists every function, and gives its branches before its lines.
        pytest.param(calls((3, "f", 0)) + V8_FILE + "BRDA:3,1,0,2\n" + V8_LINES, {"end_line": 3}, 0.0, id="Node, beside a loop"),
        pytest.param(calls((3, "f", 0)) + "BRDA:3,0,0,1\n" + V8_LINES, {}, 0.0, id="Node, where the file's branch is"),
        pytest.param(
            calls((3, "f", 0), (3, "f", 0)) + V8_FILE + "BRDA:3,1,0,1\nBRDA:3,2,0,2\n" + V8_LINES,
            {"end_line": 3},
            0.0,
            id="Node, a field with a ternary",
        ),
    ],
)
def test_given_a_v8_report_when_no_listed_function_was_called_then_a_branch_tells_one_it_leaves_out_ran(body, lines, expected):
    assert javascript_percent(body, **lines) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param(
            calls((3, "<instance_members_initializer>", 1), (3, "first", 0)) + "BRDA:3,0,0,1\nDA:3,1\nDA:4,0\nDA:5,1\nLF:5\n",
            0.0,
            id="a first field never called",
        ),
        pytest.param(
            calls((3, "<static_initializer>", 1), (3, "make", 0)) + "BRDA:3,0,0,1\nDA:3,1\nLF:5\n",
            0.0,
            id="a first static field never called",
        ),
        # V8 does not list the functions in the fields of a class no test creates.
        pytest.param(
            calls((3, "<instance_members_initializer>", 0)) + "BRDA:3,0,0,0\nDA:3,1\nLF:5\n", 0.0, id="fields never set"
        ),
        pytest.param(
            calls((3, "<static_initializer>", 0)) + "BRDA:3,0,0,0\nDA:3,1\nLF:5\n", 0.0, id="static fields never set"
        ),
        pytest.param(
            calls((3, "<instance_members_initializer>", 2), (3, "first", 1))
            + "BRDA:3,0,0,2\nBRDA:3,1,0,1\nDA:3,1\nDA:4,0\nDA:5,1\nLF:5\n",
            200 / 3,
            id="a first field called",
        ),
    ],
)
def test_given_a_node_report_when_scoring_the_first_field_of_a_class_then_setting_the_fields_is_not_a_call_of_it(body, expected):
    assert javascript_percent(body) == pytest.approx(expected)


def test_given_a_report_of_istanbul_when_no_listed_function_was_called_then_an_outcome_that_happened_changes_nothing():
    # `const pick = ready ? () => 1 : () => 2` ran as the file loaded, and neither function was called.
    body = calls((3, "(anonymous_0)", 0), (3, "(anonymous_1)", 0)) + "DA:3,1\nLF:1\nBRDA:3,0,0,1\nBRDA:3,0,1,0\n"
    assert javascript_percent(body) == 0.0
