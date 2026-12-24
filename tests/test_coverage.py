# Ported from crapper's tests/test_coverage.py (its Kover cases) and tests/test_cli.py (its --coverage-report cases).
import pytest

from dreck.cli import run
from helpers import commit_all, scores, write


def kover(classes: dict[str, list[tuple[str, int, int]]]) -> str:
    """A Kover XML report: `classes` maps `pkg/Class` to (method, missed, covered) rows, no lines."""

    body = "".join(
        f'<class name="{name}" sourcefilename="Board.kt">'
        + "".join(
            f'<method name="{method}" desc="()V">'
            f'<counter type="INSTRUCTION" missed="{missed}" covered="{covered}"/>'
            f'<counter type="LINE" missed="9" covered="9"/></method>'
            for method, missed, covered in methods
        )
        + "</class>"
        for name, methods in classes.items()
    )
    return f'<?xml version="1.0" ?><report name="Kover"><package name="demo">{body}</package></report>'


BOARD = """\
package demo

fun place(x: Int): Int {
    return x
}

class Board {
    fun tick(): Int {
        return 1
    }

    fun show(a: Int) {
    }

    fun show(a: String) {
    }

    fun clear() {
    }

    class Cell {
        fun mark(on: Boolean) {
            if (on) println("x")
        }
    }
}
"""


@pytest.fixture
def board(tmp_path, monkeypatch):
    write(tmp_path, "app/src/main/kotlin/demo/Board.kt", BOARD)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_given_methods_named_after_a_function_when_scoring_then_their_counts_add_up(board, capsys):
    write(
        board,
        "build/reports/kover/report.xml",
        kover(
            {
                "demo/BoardKt": [("place", 1, 3)],
                "demo/Board": [
                    ("tick-Xk2a9", 4, 0),
                    ("tick$lambda$0", 0, 2),
                    ("tick$default", 0, 2),
                    ("ticker", 0, 100),
                    ("show", 1, 1),
                    ("show", 0, 2),
                ],
                "demo/Board$Cell": [("mark", 1, 1)],
            }
        ),
    )

    assert run(["--coverage-report", "build/reports/kover/report.xml"]) == 0

    captured = capsys.readouterr()
    assert scores(captured.out) == {
        ("place", 3): ("75.0%", "1.0"),
        ("tick", 8): ("50.0%", "1.1"),
        ("show", 12): ("75.0%", "1.0"),
        ("show", 15): ("75.0%", "1.0"),
        ("clear", 18): ("0.0%", "2.0"),
        ("mark", 22): ("50.0%", "2.5"),
    }
    assert len(captured.err.splitlines()) == 1


def test_given_a_class_absent_from_the_report_when_scoring_then_its_function_scores_zero(board, capsys):
    # The file's top-level class is in the report, so Kotlin is covered and its functions are scored.
    write(
        board,
        "report.xml",
        kover({"demo/BoardKt": [("helper", 0, 5)], "demo/Other": [("place", 0, 5), ("tick", 0, 5)]}),
    )

    assert run(["--coverage-report", "report.xml"]) == 0

    captured = capsys.readouterr()
    assert {coverage for coverage, _crap in scores(captured.out).values()} == {"0.0%"}
    assert len(captured.err.splitlines()) == 1


PROPERTIES = """\
package demo

val state = hold {
    1
}
val stateFlow = hold {
    1
}
val lazily by lazy {
    1
}
val runner = object : Runnable { override fun run() {} }
val same = hold {
    1
}
fun same() = hold { 1 }
val sameLazily by lazy {
    1
}
fun sameLazily() = 1
val mangled = hold {
    1
}
fun mangled(id: Id) = hold { id }
val suffixed = hold {
    1
}
internal fun suffixed() = hold { 1 }

object Registry {
    val entries = hold {
        1
    }
    fun lookup() = 1
}

class Board {
    companion object {
        val shared = hold {
            1
        }
    }
}
"""


def test_given_properties_when_scoring_then_only_the_methods_of_their_lambdas_count(tmp_path, monkeypatch, capsys):
    # The names the Kotlin compiler gives: the lambda of a companion object's property goes to the class around it.
    # No property's lambda has code on the line it opens on, so the names alone decide.
    write(tmp_path, "Board.kt", PROPERTIES)
    report = {
        "demo/BoardKt": [
            ("getState", 0, 100),
            ("getState$annotations", 0, 100),
            ("state$lambda$0", 1, 1),
            ("state$lambda$1", 1, 0),
            ("state$lambda$0$inner", 1, 0),
            ("stateFlow$lambda$0", 0, 3),
            ("lazily_delegate$lambda$0", 3, 1),
            ("same", 0, 2),
            ("same$lambda$0", 0, 2),
            ("sameLazily", 0, 2),
            ("sameLazily_delegate$lambda$0", 1, 0),
            ("mangled-Xk2a9", 0, 1),
            ("mangled$lambda$0", 0, 1),
            ("suffixed$main", 0, 1),
            ("suffixed$lambda$0", 0, 1),
        ],
        "demo/BoardKt$runner$1": [("run", 0, 9)],
        "demo/Registry": [("entries$lambda$0", 0, 1)],
        "demo/Board": [("shared$lambda$0", 0, 1)],
        "demo/Board$Companion": [("getShared", 0, 1)],
    }
    write(tmp_path, "report.xml", kover(report))
    monkeypatch.chdir(tmp_path)

    assert run(["--coverage-report", "report.xml"]) == 0

    captured = capsys.readouterr()
    assert {place: coverage for place, (coverage, _crap) in scores(captured.out).items()} == {
        ("state", 3): "25.0%",
        ("stateFlow", 6): "100.0%",
        ("lazily", 9): "25.0%",
        ("runner", 12): "-",
        # Nothing tells a lambda of the property from one of the function that shares its name.
        ("same", 13): "-",
        ("same", 16): "100.0%",
        ("sameLazily", 17): "0.0%",
        ("sameLazily", 20): "100.0%",
        ("mangled", 21): "-",
        ("mangled", 24): "100.0%",
        ("suffixed", 25): "-",
        ("suffixed", 28): "100.0%",
        ("entries", 31): "100.0%",
        ("lookup", 34): "0.0%",
        ("shared", 39): "-",
    }
    assert len(captured.err.splitlines()) == 1


def test_given_a_lambda_on_the_line_that_creates_it_when_scoring_then_a_covered_line_without_a_method_line_tells_nothing(
    tmp_path, monkeypatch, capsys
):
    write(tmp_path, "Board.kt", """\
package demo

@Suppress("unused")
private val one = hold { 1 }
private val several = hold {
    1
}
private fun named() = hold { 1 }
private val both = listOf(
    hold { 1 },
    hold {
        1
    },
)
private val lazily by lazy { 1 }
""")
    monkeypatch.chdir(tmp_path)

    def report(name: str, missed: int, covered: int, line: str = "") -> str:
        methods = ("one$lambda$0", "several$lambda$0", "named$lambda$0", "lazily_delegate$lambda$0")
        text = kover({"demo/BoardKt": [(method, missed, covered) for method in methods]})
        write(tmp_path, name, text.replace("<method ", f"<method {line} "))
        return name

    def coverages(*reports: str) -> list[str]:
        assert run([arg for name in reports for arg in ("--coverage-report", name)]) == 0
        found = {name: coverage for (name, _line), (coverage, _crap) in scores(capsys.readouterr().out).items()}
        return [found["one"], found["several"], found["named"], found["lazily"]]

    # A lambda Kover says is not covered does not make up for one it says is, even when only a part of it is.
    apart = [("both$lambda$0", 0, 1), ("both$lambda$1", 1, 0), ("one$lambda$0", 2, 1), ("lazily_delegate$lambda$0", 2, 1)]
    write(tmp_path, "apart.xml", kover({"demo/BoardKt": apart}))
    assert run(["--coverage-report", "apart.xml"]) == 0
    found = {name: coverage for (name, _line), (coverage, _crap) in scores(capsys.readouterr().out).items()}
    assert (found["both"], found["one"], found["lazily"]) == ("-", "-", "-")

    created, unloaded = report("created.xml", 0, 1), report("unloaded.xml", 1, 0)
    ran, not_run = report("ran.xml", 0, 4, 'line="4"'), report("not_run.xml", 4, 0, 'line="4"')
    assert coverages(created) == ["-", "100.0%", "100.0%", "-"]
    assert coverages(unloaded) == ["0.0%", "0.0%", "0.0%", "0.0%"]
    assert coverages(ran) == ["100.0%", "100.0%", "100.0%", "100.0%"]
    assert coverages(not_run) == ["0.0%", "0.0%", "0.0%", "0.0%"]
    # The report that gives the method's line decides alone.
    assert coverages(created, not_run) == ["0.0%", "20.0%", "20.0%", "0.0%"]
    assert coverages(created, ran) == ["100.0%", "100.0%", "100.0%", "100.0%"]
    assert coverages(unloaded, ran) == ["80.0%", "80.0%", "80.0%", "80.0%"]


def test_given_a_property_no_method_names_when_scoring_then_only_its_own_score_differs_from_that_of_any_function(
    tmp_path, monkeypatch, capsys
):
    write(tmp_path, "Theme.kt", "package demo\n\nval local = holder { 1 }\n")
    write(tmp_path, "Board.kt", "package demo\n\nfun open() = 1\n")
    write(tmp_path, "theme.xml", kover({"demo/ThemeKt": [("getLocal", 0, 1)]}))
    write(tmp_path, "other.xml", kover({"other/Thing": [("tick", 0, 1)]}))
    monkeypatch.chdir(tmp_path)
    commit_all(tmp_path)
    write(tmp_path, "Theme.kt", "package demo\n\nval local = holder { 2 }\n")

    def printed(report: str, *arguments: str) -> tuple[dict, list[str]]:
        assert run([*arguments, "--coverage-report", report]) == 0
        captured = capsys.readouterr()
        coverages = {name: coverage for (name, _line), (coverage, _crap) in scores(captured.out).items()}
        return coverages, [line.split(";")[0] for line in captured.err.splitlines()[:-1]]

    warnings = [
        "dreck: --coverage-report other.xml: matches none of the files being scored",
        "dreck: Kotlin: coverage and CRAP show -",
    ]
    # The report holds the property's class alone, which is enough to cover Kotlin.
    assert printed("theme.xml") == ({"local": "-", "open": "0.0%"}, [])
    assert printed("other.xml") == ({"local": "-", "open": "-"}, warnings)
    for narrowed in ("--changed", "--changed-functions", "Theme.kt"):
        assert printed("theme.xml", narrowed) == ({"local": "-"}, [])
        assert printed("other.xml", narrowed) == ({"local": "-"}, warnings)
    write(tmp_path, "Theme.kt", "package demo\n\nval local = holder { 1 }\n")
    write(tmp_path, "Board.kt", "package demo\n\nfun open() = 2\n")
    for narrowed in ("--changed", "--changed-functions"):
        assert printed("theme.xml", narrowed) == ({"open": "0.0%"}, [])


def test_given_reports_by_path_when_scoring_then_they_add_up_and_each_file_is_read_once(board, capsys):
    write(board, "reports/top.xml", kover({"demo/BoardKt": [("place", 0, 4)]}))
    write(board, "reports/app/kover.data", kover({"demo/Board": [("tick", 1, 1)]}))
    write(board, "reports/notes.txt", "not a report\n")
    write(board, "feature/report.xml", kover({"demo/Board": [("clear", 3, 1)]}))

    assert run(["--coverage-report", "reports", "--coverage-report", "reports/top.xml", "--coverage-report", str(board / "feature")]) == 0

    found = scores(capsys.readouterr().out)
    assert found[("place", 3)][0] == "100.0%"
    assert found[("tick", 8)][0] == "50.0%"
    assert found[("clear", 18)][0] == "25.0%"


def test_given_a_jacoco_report_with_a_doctype_when_scoring_then_it_is_read(board, capsys):
    write(
        board,
        "jacoco.xml",
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<!DOCTYPE report PUBLIC "-//JACOCO//DTD Report 1.1//EN" "report.dtd">'
        '<report name="demo"><package name="demo"><class name="demo/Board">'
        '<method name="tick" desc="()I" line="8">'
        '<counter type="INSTRUCTION" missed="0" covered="4"/></method>'
        "</class></package></report>",
    )

    assert run(["--coverage-report", "jacoco.xml"]) == 0

    assert scores(capsys.readouterr().out)[("tick", 8)] == ("100.0%", "1.0")


@pytest.mark.parametrize("given", ["missing", "empty", "notes.txt"])
def test_given_a_report_path_missing_or_without_report_when_running_then_the_run_stops(board, capsys, given):
    (board / "empty").mkdir()
    write(board, "empty/notes.txt", "not a report\n")
    write(board, "notes.txt", "not a report\n")

    assert run(["--coverage-report", given]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(f"dreck: --coverage-report {given}: ")
    assert len(captured.err.splitlines()) == 1


def test_given_a_damaged_report_when_running_then_named_it_stops_and_in_a_folder_it_is_skipped(board, capsys):
    damaged = '<?xml version="1.0"?><!DOCTYPE report><report name="demo"><pack'
    write(board, "reports/half.xml", damaged)
    write(board, "reports/good.xml", kover({"demo/Board": [("tick", 0, 2)]}))
    write(board, "broken/half.xml", damaged)

    assert run(["--coverage-report", "reports/half.xml"]) == 1
    alone = capsys.readouterr()
    assert run(["--coverage-report", "reports", "--coverage-report", "reports/half.xml"]) == 1
    folder_then_file = capsys.readouterr()
    assert run(["--coverage-report", "broken"]) == 1
    only_damaged = capsys.readouterr()
    assert run(["--coverage-report", "reports"]) == 0
    in_folder = capsys.readouterr()

    assert alone.out == folder_then_file.out == only_damaged.out == ""
    assert alone.err.startswith("dreck: --coverage-report reports/half.xml: unreadable JaCoCo or Kover report (")
    assert "skipped" not in alone.err
    assert "dreck: --coverage-report reports/half.xml: unreadable JaCoCo or Kover report (" in folder_then_file.err
    assert only_damaged.err.splitlines()[-1].startswith("dreck: --coverage-report broken: holds no coverage report")
    assert in_folder.err.startswith("dreck: reports/half.xml: unreadable JaCoCo or Kover report (")
    assert in_folder.err.splitlines()[0].endswith("; skipped.")
    assert scores(in_folder.out)[("tick", 8)][0] == "100.0%"
    assert "Traceback" not in alone.err + folder_then_file.err + only_damaged.err + in_folder.err


def test_given_a_missing_report_and_no_file_when_running_then_the_report_is_not_read(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)

    assert run(["--coverage-report", "missing"]) == 0

    assert capsys.readouterr().out == "No source files to analyze.\n"


def test_given_a_language_no_report_covers_when_running_then_it_prints_dashes_and_one_hint(board, stand_in, capsys):
    write(board, "lines/One.si", "first\nsecond\n")
    write(board, "lines/Two.sin", "third\n")
    write(board, "report.xml", kover({"demo/Board": [("tick", 0, 2)]}))

    assert run(["--coverage-report", "report.xml"]) == 0

    captured = capsys.readouterr()
    found = scores(captured.out)
    assert found[("tick", 8)] == ("100.0%", "1.0")
    assert found[("clear", 18)] == ("0.0%", "2.0")
    assert found[("first", 1)] == found[("second", 2)] == found[("third", 1)] == ("-", "-")
    err = captured.err.splitlines()
    assert err[:-1] == [
        "dreck: Standin: coverage and CRAP show -; no coverage report given matches its files. "
        "Pass --coverage-report <a stand-in report>."
    ]


def test_given_no_report_when_running_then_no_hint_is_printed(board, stand_in, capsys):
    write(board, "lines/One.si", "first\n")

    assert run([]) == 0

    captured = capsys.readouterr()
    assert {score for score in scores(captured.out).values()} == {("-", "-")}
    assert len(captured.err.splitlines()) == 1
    assert captured.err.startswith("dreck: 2 files scanned")


def test_given_a_report_matching_no_function_when_running_then_a_warning_names_it(board, capsys):
    write(board, "other.xml", kover({"other/Thing": [("tick", 0, 2)]}))
    write(board, "report.xml", kover({"demo/Board": [("tick", 0, 2)]}))

    assert run(["--coverage-report", "other.xml", "--coverage-report", "report.xml"]) == 0

    captured = capsys.readouterr()
    assert scores(captured.out)[("tick", 8)][0] == "100.0%"
    assert captured.err.splitlines()[:-1] == [
        "dreck: --coverage-report other.xml: matches none of the files being scored; "
        "was it made in another checkout or for another project?"
    ]

    assert run(["--coverage-report", "other.xml"]) == 0

    captured = capsys.readouterr()
    assert {score for score in scores(captured.out).values()} == {("-", "-")}
    assert captured.err.splitlines()[:-1] == [
        "dreck: --coverage-report other.xml: matches none of the files being scored; "
        "was it made in another checkout or for another project?",
        "dreck: Kotlin: coverage and CRAP show -; no coverage report given matches its files. "
        "Pass --coverage-report <Kover's XML report>.",
    ]


def test_given_a_changed_file_missing_from_the_report_when_running_with_changed_functions_then_it_scores_0_and_nothing_warns(
    board, capsys
):
    write(board, "report.xml", kover({"demo/Board": [("tick", 0, 2)]}))
    commit_all(board)
    write(board, "app/src/main/kotlin/demo/Other.kt", "package demo\n\nclass Other {\n    fun tick() {\n    }\n}\n")

    assert run(["--changed-functions", "--coverage-report", "report.xml"]) == 0

    captured = capsys.readouterr()
    assert scores(captured.out) == {("tick", 4): ("0.0%", "2.0")}
    assert len(captured.err.splitlines()) == 1


def test_given_files_without_functions_when_running_with_a_report_then_nothing_warns(tmp_path, capsys, monkeypatch):
    write(tmp_path, "Empty.kt", "package demo\n")
    write(tmp_path, "other.xml", kover({"other/Thing": [("tick", 0, 2)]}))
    monkeypatch.chdir(tmp_path)

    assert run(["--coverage-report", "other.xml"]) == 0

    assert len(capsys.readouterr().err.splitlines()) == 1


def test_given_no_path_after_coverage_report_when_running_then_it_exits_1(capsys):
    assert run(["--coverage-report"]) == 1

    assert capsys.readouterr().err.startswith("--coverage-report needs a path\n\nUsage: dreck")
