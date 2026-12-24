"""A property holding a closure, from compiled code and its reports to the printed coverage.

`tests/fixtures/swift_closures` holds `Box.swift` and its two reports, the output of:

    swiftc -profile-generate -profile-coverage-mapping -module-name Demo Box.swift main.swift -o app
    ./app; llvm-profdata merge -sparse default.profraw -o c.profdata
    llvm-cov export -format=lcov -instr-profile c.profdata app Box.swift
    llvm-cov export -instr-profile c.profdata app Box.swift

with the folder they name replaced by `/sample`, and this `main.swift`:

    let box = Box()
    _ = box.lineRan() + box.blockRan() + box.halfRan() + box.lazyRan + box.oneOfTwo[0]() + box.sameLine[0]()
    _ = box.filter(); Box.watched = { 2 }; _ = box.predicate; _ = box.lazyNever; _ = Box.shared; _ = box.kept; _ = box.observed() + box.second()
"""

import json
import re
import subprocess
from pathlib import Path

import pytest

from dreck.cli import run
from dreck.lcov import read_lcov
from dreck.llvm import read_derived_data, read_export
from helpers import commit_all, scores, write

SAMPLE = Path(__file__).parent / "fixtures" / "swift_closures"
KINDS = ["derived data", "export", "lcov"]


@pytest.fixture
def box(tmp_path, monkeypatch) -> Path:
    write(tmp_path, "Box.swift", (SAMPLE / "Box.swift").read_text(encoding="utf-8"))
    monkeypatch.chdir(tmp_path)
    return (tmp_path / "Box.swift").resolve()


def sample(name: str, box: Path) -> str:
    return (SAMPLE / name).read_text(encoding="utf-8").replace("/sample/Box.swift", str(box))


def report(kind: str, box: Path, monkeypatch, without_functions: bool = False) -> str:
    """The path of the sample's report of one kind; `llvm-cov` is faked, printing the LCOV as it does for derived data."""

    lcov = sample("lcov.info", box)
    export = sample("export.json", box)
    if without_functions:
        lcov = re.sub(r"(?m)^FN.*\n", "", lcov)
        export = re.sub(r'"functions":\[.*\](?=,"totals")', '"functions":[]', export)
    if kind == "lcov":
        write(box.parent, "lcov.info", lcov)
        return "lcov.info"
    if kind == "export":
        write(box.parent, "export.json", export)
        return "export.json"
    write(box.parent, "Data/Build/ProfileData/DEVICE/Coverage.profdata", "profile")
    write(box.parent, "Data/Build/Products/Debug/BoxTests.xctest/BoxTests", "binary")
    ran = subprocess.run

    def xcrun(command, **kwargs):
        if command[0] != "xcrun":
            return ran(command, **kwargs)
        listed = "" if "-skip-functions" in command else lcov
        text = "arm64" if command[1] == "lipo" else listed or re.sub(r"(?m)^FN.*\n", "", lcov)
        return subprocess.CompletedProcess(command, 0, stdout=text, stderr="")

    monkeypatch.setattr("dreck.llvm.shutil.which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr("dreck.llvm.subprocess.run", xcrun)
    return "Data"


def coverages(out: str) -> dict[str, str]:
    return {name: coverage for (name, _line), (coverage, _crap) in scores(out).items()}


def printed(capsys, *args: str) -> dict[str, str]:
    assert run(list(args)) == 0
    return coverages(capsys.readouterr().out)


def test_given_one_compiled_sample_when_reading_its_three_kinds_of_report_then_lines_and_calls_are_the_same(box, monkeypatch):
    lcov = read_lcov(sample("lcov.info", box))[str(box)]
    export = read_export(sample("export.json", box), [box])[str(box)]
    derived = read_derived_data(Path(report("derived data", box, monkeypatch)), [box])[str(box)]

    calls = {(call.name, call.line): call.count for call in lcov.calls}
    assert len(calls) == 45
    assert calls["Box.swift:$s4Demo3BoxC8oneOfTwoSaySiycGvpfiSiycfU_", 33] == 1
    assert calls["Box.swift:$s4Demo3BoxC8oneOfTwoSaySiycGvpfiSiycfU0_", 34] == 0
    assert export.calls == derived.calls == calls
    assert export == derived == lcov.hits


@pytest.mark.parametrize("kind", KINDS)
def test_given_a_property_holding_a_closure_when_scoring_then_only_the_closures_lines_count(kind, box, monkeypatch, capsys):
    found = printed(capsys, "--coverage-report", report(kind, box, monkeypatch))

    assert found == {
        "hold": "100.0%",
        "check": "100.0%",
        "pick": "100.0%",
        "one": "100.0%",
        "yes": "100.0%",
        "lineRan": "100.0%",
        "lineNever": "0.0%",
        "blockRan": "100.0%",
        "blockNever": "0.0%",
        "halfRan": "83.3%",
        "lazyRan": "100.0%",
        "lazyNever": "0.0%",
        "shared": "0.0%",
        "kept": "0.0%",
        # The two autoclosures on the line ran; the closure did not.
        "autoclosure": "0.0%",
        # Line 33 of 33 to 36: the lines that create the value do not count.
        "oneOfTwo": "25.0%",
        # Known: the line of two closures is covered when either was called.
        "sameLine": "100.0%",
        # Line 39 of 39 to 42: the closure ran and the observer did not. Lines 45 to 47 of 44 to 47, the other way round.
        "observed": "25.0%",
        "watched": "75.0%",
        # A macro turns its closure into other code, so the report lists none; inside another closure it is code like any other.
        "predicate": "-",
        "filter": "100.0%",
        # The compiler lists one closure for a declaration of several properties, so nothing tells whether `third` ran.
        "second": "-",
        # Not compiled, so the report lists no closure for it.
        "elsewhere": "-",
        "computed": "0.0%",
    }


@pytest.mark.parametrize("kind", KINDS)
def test_given_a_report_that_lists_no_functions_when_scoring_then_a_property_holding_a_closure_is_unscored(
    kind, box, monkeypatch, capsys
):
    path = report(kind, box, monkeypatch, without_functions=True)

    found = printed(capsys, "--coverage-report", path)

    assert (found["lineRan"], found["blockNever"], found["elsewhere"]) == ("-", "-", "-")
    assert (found["one"], found["computed"]) == ("100.0%", "0.0%")


@pytest.mark.parametrize(
    ("source", "rows", "expected"),
    [
        # Of a `static let` or a global, the second closure's line is left out of the report too.
        ("let board = { 1 },\n    other = { 2 }\n", "FN:1,$sfU_\nFNDA:1,$sfU_\nDA:1,1\n", "-"),
        # A closure given to a macro in a `static let` or a global: neither the closure nor its line is in the report.
        ("func a() {}\nlet board = #Predicate<Int> { $0 > 1 }\n", "FN:1,$s1ayyF\nFNDA:1,$s1ayyF\nDA:1,1\n", "-"),
        ("enum A {\n  static let board = #Predicate<Int> { $0 > 1 }\n}\n", "FN:9,$s1ayyF\nFNDA:1,$s1ayyF\nDA:9,1\n", "-"),
        # The observer left out opens on the closure's line, which the report does list.
        ("class A {\n  var board = { 1 } { didSet { a() } }\n}\n", "FN:2,$sfU_\nFNDA:1,$sfU_\nDA:2,1\n", "-"),
        ("class A {\n  var board = { 1 } { didSet { a() } }\n}\n", "FN:2,$sfU_\nFN:2,$svW\nFNDA:1,$sfU_\nFNDA:0,$svW\nDA:2,1\n", "100.0%"),
        # One closure listed twice is still one.
        ("let board = pick({ 1 }, { 2 })\n", "FN:1,$sfU_\nFN:1,$sfU_\nFNDA:1,$sfU_\nFNDA:1,$sfU_\nDA:1,1\n", "-"),
        # Its calls add up, whichever comes last.
        ("let board = { 1 }\n", "FN:1,$sfU_\nFN:1,$sfU_\nFNDA:1,$sfU_\nFNDA:0,$sfU_\nDA:1,1\n", "100.0%"),
        # In a class whose properties a macro rewrites, as `@Observable`, the observer is left out.
        ("class A {\n  var board = { 1 } {\n    didSet { a() }\n  }\n}\n", "FN:2,$sfU_\nFNDA:1,$sfU_\nDA:2,1\n", "-"),
        (
            "class A {\n  var board = { 1 } {\n    didSet\n    { a() }\n  }\n}\n",
            "FN:2,$sfU_\nFN:4,$svW\nFNDA:1,$sfU_\nFNDA:0,$svW\nDA:2,1\nDA:4,0\n",
            "50.0%",
        ),
        # A closure in an attribute is not in the value.
        (
            "class A {\n  @Kept(by: { 3 })\n  var board = { 1 }\n}\n",
            "FN:2,$sfU_\nFN:3,$sfU_\nFNDA:0,$sfU_\nFNDA:1,$sfU_\nDA:2,1\nDA:3,1\n",
            "100.0%",
        ),
    ],
)
def test_given_a_report_that_lists_some_of_a_propertys_code_when_scoring_then_it_must_list_all_of_it(
    source, rows, expected, tmp_path, monkeypatch, capsys
):
    write(tmp_path, "Board.swift", source)
    write(tmp_path, "lcov.info", f"SF:Board.swift\n{rows}end_of_record\n")
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "lcov.info")["board"] == expected


@pytest.mark.parametrize(
    ("source", "opens", "calls", "lines", "expected"),
    [
        # Three lines of the first closure and one of the second, which share line 3.
        ("let board = pick {\n    1\n} onError: { 2 }\n", (1, 3), (1, 0), {1: 1, 2: 1, 3: 1}, "75.0%"),
        ("let board = pick {\n    1\n} onError: { 2 }\n", (1, 3), (0, 1), {1: 1, 2: 0, 3: 1}, "25.0%"),
        ("let board = pick({\n    1\n}, onError: { 2 })\n", (1, 3), (1, 0), {1: 1, 2: 1, 3: 1}, "75.0%"),
        ("let board = pick {\n    1\n} onError: {\n    2\n}\n", (1, 3), (1, 0), {1: 1, 2: 1, 3: 1, 4: 0, 5: 0}, "50.0%"),
        # Two that open on one line cannot be told apart, and still count one by one.
        ("let board = pick({ 1 }, {\n    2\n})\n", (1, 1), (1, 0), {1: 1, 2: 0, 3: 0}, "50.0%"),
        ("let board = pick({ 1 }, { 2 }, {\n    3\n})\n", (1, 1, 1), (1, 0, 0), {1: 1, 2: 0, 3: 0}, "60.0%"),
    ],
)
def test_given_closures_that_share_a_line_when_one_ran_then_each_counts_its_own_lines(
    source, opens, calls, lines, expected, tmp_path, monkeypatch, capsys
):
    names = ("$sfU_", "$sfU0_", "$sfU1_")
    rows = [f"FN:{line},{name}" for line, name in zip(opens, names)]
    rows += [f"FNDA:{count},{name}" for count, name in zip(calls, names)]
    rows += [f"DA:{line},{hits}" for line, hits in lines.items()]
    write(tmp_path, "Board.swift", source)
    write(tmp_path, "lcov.info", "\n".join(["SF:Board.swift", *rows, "end_of_record", ""]))
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "lcov.info") == {"board": expected}


def test_given_a_file_the_report_leaves_out_when_scoring_then_only_a_property_holding_a_closure_is_unscored(
    tmp_path, monkeypatch, capsys
):
    # LLVM leaves out a file that holds nothing but a macro's closures.
    write(tmp_path, "Keys.swift", "extension Values {\n  @Entry var entry = { 1 }\n}\n")
    write(tmp_path, "Held.swift", "let held = { 1 }\n")
    write(tmp_path, "Plain.swift", "func plain() {}\n")
    write(tmp_path, "lcov.info", "SF:Held.swift\nFN:1,$sfU_\nFNDA:1,$sfU_\nDA:1,1\nend_of_record\n")
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "lcov.info") == {"held": "100.0%", "plain": "0.0%", "entry": "-"}


def test_given_an_export_whose_function_names_two_files_when_scoring_then_it_counts_in_the_file_of_its_first_region(
    tmp_path, monkeypatch, capsys
):
    write(tmp_path, "Ran.swift", "let ran = { 1 }\n")
    write(tmp_path, "Never.swift", "let never = { 1 }\n")
    ran, never = (str((tmp_path / name).resolve()) for name in ("Ran.swift", "Never.swift"))

    def function(name: str, count: int, filenames: list[str], file: int) -> dict:
        return {"name": name, "count": count, "filenames": filenames, "regions": [[1, 11, 1, 16, count, file, 0, 0]]}

    unit = {
        "files": [{"filename": name, "segments": [[1, 11, 1, True, True, False], [1, 16, 0, False, False, False]]} for name in (ran, never)],
        "functions": [function("$s3ranfU_", 3, [never, ran], 1), function("$s5neverfU_", 0, [never], 0)],
    }
    write(tmp_path, "export.json", json.dumps({"data": [unit], "type": "llvm.coverage.json.export"}))
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "export.json") == {"ran": "100.0%", "never": "0.0%"}


BOARD = "let board = pick(1, {\n    2\n})\n"
RAN, NEVER, UNLISTED = ("FNDA:3,", "DA:2,3\n"), ("FNDA:0,", "DA:2,0\n"), (None, "DA:2,3\n")


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [(RAN, NEVER, "100.0%"), (NEVER, RAN, "100.0%"), (NEVER, NEVER, "0.0%"), (NEVER, UNLISTED, "-"), (UNLISTED, NEVER, "-")],
)
def test_given_a_file_in_two_profiles_when_scoring_then_calls_add_up_and_both_must_list_functions(
    first, second, expected, tmp_path, monkeypatch, capsys
):
    write(tmp_path, "Board.swift", BOARD)
    texts = {}
    for device, (calls, line) in (("A", first), ("B", second)):
        profile = f"Data/Build/ProfileData/{device}/Coverage.profdata"
        write(tmp_path, profile, "profile")
        listed = f"FN:1,$s5boardfU_\n{calls}$s5boardfU_\n" if calls else ""
        texts[profile] = f"SF:{(tmp_path / 'Board.swift').resolve()}\n{listed}DA:1,1\n{line}end_of_record\n"
    write(tmp_path, "Data/Build/Products/Debug/BoardTests.xctest/BoardTests", "binary")

    def xcrun(command, **_kwargs):
        text = "arm64" if command[1] == "lipo" else texts[command[command.index("-instr-profile") + 1]]
        return subprocess.CompletedProcess(command, 0, stdout=text, stderr="")

    monkeypatch.setattr("dreck.llvm.shutil.which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr("dreck.llvm.subprocess.run", xcrun)
    monkeypatch.chdir(tmp_path)

    assert printed(capsys, "--coverage-report", "Data") == {"board": expected}


@pytest.mark.parametrize("without_functions", [False, True])
def test_given_a_changed_file_when_scoring_it_alone_then_each_property_scores_as_in_a_full_run(
    without_functions, box, monkeypatch, capsys
):
    write(box.parent, "Other.swift", "let other = { 1 }\n")
    commit_all(box.parent)
    path = report("lcov", box, monkeypatch, without_functions)
    for name in ("Other.swift", "Box.swift"):
        write(box.parent, name, (box.parent / name).read_text(encoding="utf-8") + "// changed\n")
        full = printed(capsys, "--coverage-report", path)
        narrowed = printed(capsys, "--changed", "--coverage-report", path)

        assert full["other"] == "-"
        assert narrowed and narrowed.items() <= full.items()
        assert ("lineRan" in narrowed, "other" in narrowed) == (name == "Box.swift", True)
