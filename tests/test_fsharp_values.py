"""A value holding a function, from compiled code and its reports to the printed coverage.

`tests/fixtures/fsharp_values` holds `Values.fs`, compiled in a project of its own, and what
two tools report of one test project, `microsoft.xml` and `coverlet.xml`:

    dotnet test --collect "Code Coverage;Format=cobertura"
    dotnet test --collect "XPlat Code Coverage"

with only the methods of `Values.fs` kept, under that name, and this test:

    let run f = f 1 |> ignore
    let force work = Async.RunSynchronously work
    List.iter run [ lineRan; lineIfRan; threeRan; threeIfRan; firstOfTwoRan[0]; sameLineFirstRan[0]; nestedOuterRan; nestedThreeOuterRan ]
    List.iter run [ directRan; directArmsRan; force asyncAroundThreeRan; localRan; ``odd name``; Box().Fields[1]; Box.Statics[1] ]
    objectFirstRan.ToString("", null) |> ignore
    Seq.length seqAroundNever |> ignore
    force asyncLineAroundNever |> ignore
    force asyncAroundNever |> ignore
    force asyncAroundThreeNever |> ignore
    force (asyncInside 1) |> ignore
    lazyAroundNever.Force() |> ignore
    force inlinedInAsync |> ignore
    Box().Direct |> ignore
    List.iter run [ directNestedRan; fst asyncBesideRan; inlinedBesideRan ]
    lastArmRan 5 |> ignore
    Seq.length seqAroundRan |> ignore
    force asyncLoopAroundNever
    force (snd asyncBesideRan) |> ignore
    List.iter run [ asyncBeforeThreeRan; renamedRan; (+.) 1; typedRan; changingRan ]
    genericNever<int> |> ignore
    genericRan [ 1 ] |> ignore
    genericThreeNever<int> |> ignore
    (|Small|_|) 1 |> ignore
    List.iter run [ force noteAfterRan; noteAfterArrowRan; noteBeforeRan; noteLastRan; get_direct; set_direct; yieldBeforeThreeRan[0] ]
    List.iter run [ listRan[0]; (force listInAsyncRan)[0]; (force arrayInAsyncRan)[0]; (force recordInAsyncRan).Go; force functionInAsyncRan ]
    force functionInAsyncNever |> ignore
    List.iter run [ yieldInsideRan[0]; yieldInFunctionRan[0]; ``get_odd name`` ]
    for value in [ besideNever; besideThrew; besideCaught; besideRan ] do
        run value[0]
        value[0] 2 |> ignore
    for value in [ besideEmptyNever; besideEmptyRan ] do
        value[0] 1
        value[0] 2
    try besideThrew[1] 1 |> ignore with _ -> ()
    besideCaught[1] 2 |> ignore
    besideRan[1] 2 |> ignore
    besideEmptyRan[1] 1
    run nestedIfRan
    for steps in [ asyncStepsRan; asyncStepsFunction ] do
        force (steps 5) |> ignore
    for steps in [ taskStepsRan; taskStepsFunction ] do
        (steps 5).Result |> ignore
    for store in [ storeLoadRan; storeInFunctionRan 1 ] do
        run store.Load
        store.Load 2 |> ignore
    run storeLoadNever.Save
    run storeLoadNever.Drop
    force (stepsWorkRan.Work 5) |> ignore
"""

import re
from pathlib import Path

import pytest

from dreck.cli import run
from dreck.languages.fsharp import SPEC
from dreck.model import Function
from helpers import commit_all, coverages, functions, write

SAMPLE = Path(__file__).parent / "fixtures" / "fsharp_values"

# Value: its coverage in the Microsoft collector's report, and in Coverlet's.
EXPECTED = {
    "lineNever": ("0.0%", "-"),
    "lineRan": ("100.0%", "-"),
    "lineIfNever": ("0.0%", "0.0%"),
    "lineIfRan": ("50.0%", "-"),
    "threeNever": ("0.0%", "0.0%"),
    "threeRan": ("100.0%", "100.0%"),
    "threeIfNever": ("0.0%", "0.0%"),
    "threeIfRan": ("50.0%", "50.0%"),
    "firstOfTwoRan": ("40.0%", "40.0%"),
    "sameLineFirstRan": ("50.0%", "-"),
    "nestedNever": ("0.0%", "0.0%"),
    "nestedOuterRan": ("50.0%", "-"),
    "nestedThreeOuterRan": ("60.0%", "60.0%"),
    "directNever": ("0.0%", "0.0%"),
    "directRan": ("100.0%", "100.0%"),
    "directArmsRan": ("50.0%", "50.0%"),
    "directNestedRan": ("50.0%", "50.0%"),
    "``odd name``": ("100.0%", "100.0%"),
    "lastArmRan": ("33.3%", "33.3%"),
    "objectNever": ("0.0%", "0.0%"),
    "objectFirstRan": ("50.0%", "50.0%"),
    "seqAroundNever": ("0.0%", "0.0%"),
    "seqAroundRan": ("-", "-"),
    "asyncLineNotRun": ("0.0%", "-"),
    "asyncLineAroundNever": ("-", "-"),
    "asyncAroundNever": ("-", "-"),
    "asyncAroundThreeNever": ("0.0%", "0.0%"),
    "asyncAroundThreeRan": ("100.0%", "100.0%"),
    "asyncLoopAroundNever": ("0.0%", "-"),
    "asyncBesideRan": ("-", "-"),
    "asyncInside": ("100.0%", "100.0%"),
    "lazyAroundNever": ("-", "-"),
    "inlinedNever": ("-", "-"),
    "inlinedBesideRan": ("100.0%", "-"),
    "inlinedInAsync": ("-", "-"),
    "quoted": ("-", "-"),
    "creationIfNever": ("0.0%", "0.0%"),
    "localRan": ("100.0%", "-"),
    "asyncBeforeNever": ("-", "-"),
    "lazyAfterNever": ("-", "-"),
    "seqBeforeNever": ("-", "-"),
    "asyncBeforeThreeNever": ("0.0%", "0.0%"),
    "asyncBeforeThreeRan": ("100.0%", "100.0%"),
    "lazyClosingNever": ("-", "-"),
    "genericNever": ("0.0%", "-"),
    "genericRan": ("100.0%", "-"),
    "genericThreeNever": ("0.0%", "-"),
    "renamedRan": ("100.0%", "100.0%"),
    "renamedNever": ("0.0%", "0.0%"),
    "(+.)": ("100.0%", "100.0%"),
    "(|Small|_|)": ("50.0%", "50.0%"),
    "typedRan": ("100.0%", "100.0%"),
    "castNever": ("0.0%", "-"),
    "changingNever": ("0.0%", "0.0%"),
    "changingRan": ("100.0%", "-"),
    "noteAfterRan": ("100.0%", "100.0%"),
    "noteAfterArrowNever": ("0.0%", "0.0%"),
    "noteAfterArrowRan": ("100.0%", "100.0%"),
    "noteBeforeRan": ("100.0%", "100.0%"),
    "noteLastNever": ("0.0%", "0.0%"),
    "noteLastRan": ("100.0%", "-"),
    "get_direct": ("100.0%", "100.0%"),
    "set_direct": ("100.0%", "100.0%"),
    "get_heldNever": ("0.0%", "-"),
    "yieldBeforeNever": ("-", "-"),
    "yieldInArrayNever": ("-", "-"),
    "yieldBeforeThreeRan": ("100.0%", "100.0%"),
    "listRan": ("100.0%", "-"),
    "listInAsyncRan": ("100.0%", "100.0%"),
    "arrayInAsyncRan": ("100.0%", "100.0%"),
    "recordInAsyncRan": ("100.0%", "100.0%"),
    "functionInAsyncNever": ("0.0%", "0.0%"),
    "functionInAsyncRan": ("100.0%", "100.0%"),
    "yieldInsideNever": ("0.0%", "-"),
    "yieldInsideRan": ("100.0%", "-"),
    "yieldInFunctionNever": ("0.0%", "-"),
    "yieldInFunctionRan": ("100.0%", "-"),
    "yieldAroundNever": ("0.0%", "-"),
    "``get_odd name``": ("100.0%", "100.0%"),
    "fieldNever": ("0.0%", "-"),
    "fieldRan": ("100.0%", "-"),
    "fieldThreeNever": ("0.0%", "-"),
    "fieldDirectRan": ("100.0%", "100.0%"),
    "staticNever": ("0.0%", "-"),
    "staticRan": ("100.0%", "-"),
    # A function without a branch beside one that went both ways: 2 outcomes, and one more by the share of its lines.
    "besideNever": ("66.7%", "66.7%"),
    # It threw on the first of its three lines. The Microsoft collector counts the lines of a block together.
    "besideThrew": ("100.0%", "88.9%"),
    # The three lines of its handler never ran.
    "besideCaught": ("80.0%", "86.7%"),
    "besideRan": ("100.0%", "100.0%"),
    "besideEmptyNever": ("66.7%", "66.7%"),
    "besideEmptyRan": ("100.0%", "-"),
    # One function, whatever number of methods the compiler makes for it: it has the coverage of the ordinary one
    # beside it, `…Function`. Coverlet counts the compiler's own branches in a `task`.
    "nestedIfRan": ("50.0%", "50.0%"),
    "asyncStepsRan": ("50.0%", "50.0%"),
    "taskStepsRan": ("50.0%", "36.8%"),
    # Each member of an object expression is a function: one went both ways, and the two others never ran; or the reverse.
    "storeLoadRan": ("50.0%", "50.0%"),
    "storeLoadNever": ("50.0%", "50.0%"),
    # A member that ran an `if` one way, with its `async`, beside one with a lambda and one of another interface, which never ran.
    "stepsWorkRan": ("25.0%", "25.0%"),
    # The object is part of the function that makes it.
    "storeInFunctionRan": ("100.0%", "100.0%"),
}
FUNCTIONS = {"one": "100.0%", "hold": "100.0%", "pick": "100.0%", "keep": "100.0%", "asyncOf": "100.0%", "taskOf": "100.0%", "wrap": "100.0%", "asyncStepsFunction": "50.0%", "besideAsync": "100.0%", "besideLazy": "100.0%", "Fields": "100.0%", "Direct": "100.0%", "Statics": "50.0%"}


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    for name in ("Values.fs", "microsoft.xml", "coverlet.xml"):
        write(tmp_path, name, (SAMPLE / name).read_text(encoding="utf-8"))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def printed(capsys, *args: str) -> dict[str, str]:
    assert run(["Values.fs", *args]) == 0
    return coverages(capsys.readouterr().out)


@pytest.mark.parametrize(("tool", "index"), [("microsoft", 0), ("coverlet", 1)])
def test_given_a_report_when_scoring_a_value_then_only_the_functions_in_it_count(project, capsys, tool, index):
    found = printed(capsys, "--coverage-report", f"{tool}.xml")

    assert found == {name: told[index] for name, told in EXPECTED.items()} | FUNCTIONS | {"taskStepsFunction": found["taskStepsRan"]}


@pytest.mark.parametrize("tool", ["microsoft", "coverlet"])
@pytest.mark.parametrize("option", ["--changed", "--changed-functions"])
def test_given_a_changed_file_when_scoring_only_changes_then_each_value_scores_as_in_a_full_run(project, capsys, tool, option):
    commit_all(project)
    full = printed(capsys, "--coverage-report", f"{tool}.xml")
    write(project, "Values.fs", re.sub(r"(?m)^( *(static )?let .*[^=\n])$", r"\1 ", (project / "Values.fs").read_text(encoding="utf-8")))

    narrowed = printed(capsys, "--coverage-report", f"{tool}.xml", option)

    assert "lineNever" in narrowed and "fieldRan" in narrowed
    assert narrowed.items() <= full.items()


def test_given_reports_of_both_tools_when_scoring_then_the_one_that_tells_decides_and_the_highest_if_both_do(project, capsys):
    coverlet = (project / "coverlet.xml").read_text(encoding="utf-8")
    write(project, "coverlet.xml", coverlet.replace('<line number="16" hits="0"', '<line number="16" hits="1"'))

    found = printed(capsys, "--coverage-report", "microsoft.xml", "--coverage-report", "coverlet.xml")

    told = {name: max(both, key=lambda share: -1 if share == "-" else float(share[:-1])) for name, both in EXPECTED.items()}
    assert found == told | FUNCTIONS | {"taskStepsFunction": "36.8%", "threeNever": "100.0%"}


@pytest.mark.parametrize("order", [("first.xml", "microsoft.xml"), ("microsoft.xml", "first.xml")])
def test_given_two_test_projects_when_scoring_then_a_function_either_ran_counts(project, capsys, order):
    report = (project / "microsoft.xml").read_text(encoding="utf-8")
    never = '<class name="Demo.Values.lineNever@9" filename="Values.fs">'
    before, after = report.split(never)
    write(project, "first.xml", before + never + after.replace('hits="0"', 'hits="1"', 1))

    found = printed(capsys, *(arg for name in order for arg in ("--coverage-report", name)))

    assert (found["lineNever"], found["lineIfNever"], found["lineRan"]) == ("100.0%", "0.0%", "100.0%")


def test_given_a_member_the_report_leaves_out_when_scoring_then_the_others_decide(project, capsys):
    # As one with `ExcludeFromCodeCoverage` is.
    report = (project / "microsoft.xml").read_text(encoding="utf-8")
    of_store = report.index("Demo.Values.storeLoadRan@")
    before, after = report[:of_store], report[of_store:]
    write(project, "left-out.xml", before + re.sub(r'(?s)<method [^>]*name="[^"]*Drop".*?</method>', "", after, count=1))

    assert printed(capsys, "--coverage-report", "left-out.xml")["storeLoadRan"] == "66.7%"


def test_given_a_lambda_that_closes_on_the_line_of_an_object_when_scoring_then_it_is_not_taken_for_its_member(project, capsys):
    source = "let both =\n    pair (fun a ->\n        if a then 1\n        else 2) { new IDisposable with member _.Dispose() = () }\n"
    write(project, "Values.fs", f"module Demo.Values\n\n{source}")
    line = '<line number="{}" hits="{}" branch="{}" condition-coverage="100% (2/2)" />'
    made = {
        "Demo.Values.both@4": ("Invoke", [(5, 1, True), (6, 1, False)]),
        "Demo.Values.both@6-1": ("System.IDisposable.Dispose", [(6, 0, False)]),
    }
    listed = "".join(
        f'<class name="{owner}" filename="Values.fs"><methods><method name="{name}" signature="()"><lines>'
        f'{"".join(line.format(*each) for each in lines)}</lines></method></methods></class>'
        for owner, (name, lines) in made.items()
    )
    write(project, "one.xml", f"<coverage><packages><package><classes>{listed}</classes></package></packages></coverage>")

    # The lambda went both ways, 2 outcomes, and the member, one more, never ran.
    assert printed(capsys, "--coverage-report", "one.xml") == {"both": "66.7%"}


def test_given_functions_only_in_code_the_grammar_cannot_parse_when_scoring_then_the_value_counts_by_its_lines(project, capsys):
    source = """module Demo.Values

let numbers =
    seq {
        yield one ()
        if one () > 5 then
#if DEBUG
            yield! List.map (fun x -> x + 1) [ 1 ] }
#else
            () }
#endif
"""
    write(project, "Values.fs", source)
    lines = "".join(f'<line number="{number}" hits="{hits}" branch="False" />' for number, hits in {5: 1, 6: 1, 8: 0, 10: 0}.items())
    method = f'<method name="GenerateNext" signature="()"><lines>{lines}</lines></method>'
    listed = f'<class name="Demo.Values.numbers@5" filename="Values.fs"><methods>{method}</methods></class>'
    write(project, "one.xml", f"<coverage><packages><package><classes>{listed}</classes></package></packages></coverage>")

    assert printed(capsys, "--coverage-report", "one.xml") == {"numbers": "50.0%"}


def test_given_a_file_the_report_leaves_out_when_scoring_then_only_its_values_print_a_dash(project, capsys):
    write(project, "Other.fs", "module Other\n\nlet next = List.map (fun x -> x + 1)\nlet plain x = x + 1\n")

    assert run([".", "--coverage-report", "microsoft.xml"]) == 0

    found = coverages(capsys.readouterr().out)
    assert (found["next"], found["plain"]) == ("-", "0.0%")


def test_given_a_file_never_loaded_when_scoring_then_a_function_compiled_into_the_creation_scores_zero(project, capsys):
    report = (project / "microsoft.xml").read_text(encoding="utf-8")
    write(project, "unloaded.xml", re.sub(r'hits="\d+"', 'hits="0"', report))

    found = printed(capsys, "--coverage-report", "unloaded.xml")

    assert (found["inlinedNever"], found["lineRan"], found["asyncAroundNever"]) == ("0.0%", "0.0%", "0.0%")


def test_given_an_optimized_build_when_a_local_function_is_a_method_of_the_module_then_it_counts(project, capsys):
    write(project, "Values.fs", "module Demo.Values\n\nlet total =\n    let rec go n = if n = 0 then 0 else go (n - 1)\n    hold (fun x -> go x)\n")
    method = '<method name="{}" signature="(int)"><lines><line number="{}" hits="{}" branch="False" /></lines></method>'
    classes = {"Demo.Values": ("go@4", 4, 1), "Demo.Values.total@5": ("Invoke", 5, 0), "$Demo.Values": (".cctor", 5, 1)}
    listed = "".join(
        f'<class name="{name}" filename="Values.fs"><methods>{method.format(*made)}</methods></class>'
        for name, made in classes.items()
    )
    write(project, "release.xml", f"<coverage><packages><package><classes>{listed}</classes></package></packages></coverage>")

    assert printed(capsys, "--coverage-report", "release.xml") == {"total": "50.0%"}


@pytest.mark.parametrize("value", ["hold (fun x -> x + 1)", "fun x -> x + 1"])
def test_given_a_file_of_one_line_when_its_value_was_only_created_then_neither_that_nor_reading_it_counts(project, capsys, value):
    write(project, "Values.fs", f"module Demo.Values\nlet mutable next = {value}\n")
    method = '<method name="{}" signature="()"><lines><line number="2" hits="{}" branch="False" /></lines></method>'
    classes = {
        "Demo.Values": method.format("get_next", 1) + method.format("set_next", 1),
        "Demo.Values.next@2": method.format("Invoke", 0),
        "$Demo.Values": method.format(".cctor", 1),
    }
    listed = "".join(f'<class name="{name}" filename="Values.fs"><methods>{made}</methods></class>' for name, made in classes.items())
    write(project, "one.xml", f"<coverage><packages><package><classes>{listed}</classes></package></packages></coverage>")

    assert printed(capsys, "--coverage-report", "one.xml") == {"next": "0.0%"}


def read(value: str) -> Function:
    (found,) = functions(SPEC, f"module Demo\n\n{value}\n", "Demo.fs")
    return found


@pytest.mark.parametrize(
    ("value", "blocks"),
    [
        ("let v = fun a -> fun b -> a + b", [(3, 3, 3)]),
        ("let v = hold (fun a ->\n    hold (fun b -> a + b))", [(3, 4, 4), (4, 4, 4)]),
        ("let v =\n    let step x = x\n    let size = 2\n    hold (fun a -> step a)", [(4, 4, 4), (6, 6, 6)]),
        ("let v =\n    { new IDisposable with\n        member _.Dispose() = () }", [(4, 5, 5)]),
        ("let v =\n    let step x =\n        x\n    hold step |> run (fun a -> a)", [(4, 5, 5), (6, 6, 6)]),
        ("let v =\n    let step x =\n        if x then 1\n        else 2\n        // note\n    hold (fun a -> a)", [(4, 6, 5), (8, 8, 8)]),
        ("let v = hold (fun a -> // note\n    a\n    // note\n    )", [(3, 4, 4)]),
        ("let v = hold (fun a -> (* note *) a\n    + 1 (* note\n    *))", [(3, 4, 3)]),
    ],
)
def test_given_a_value_when_reading_then_its_blocks_are_the_functions_in_it(value, blocks):
    assert [tuple(block) for block in read(value).held.blocks] == blocks


@pytest.mark.parametrize("let", ["let v a : int = hold (fun b -> b)", "let v a = hold (fun b -> b)"])
def test_given_a_let_with_arguments_when_reading_then_it_holds_none(let):
    assert read(let).held is None


OBJECT = "{ new A with\n        member _.Go x =\n            x // note\n      interface B with\n        member _.Dispose() = () }"


@pytest.mark.parametrize(
    ("value", "members"),
    [
        (f"let v =\n    {OBJECT}", [(5, 6), (8, 8)]),
        (f"let v =\n    hold {OBJECT}", [(5, 6), (8, 8)]),
        (f"let v = fun a ->\n    {OBJECT}", []),
        ("let v =\n    { new A with\n        member _.Go() =\n            { new B with\n                member _.Go() = () } }", [(5, 7)]),
        ("let v = fun a -> a", []),
    ],
)
def test_given_a_value_when_reading_then_its_members_are_those_of_the_objects_in_no_function(value, members):
    assert [(member.start, member.end) for member in read(value).held.members] == members


@pytest.mark.parametrize(
    ("value", "lines"),
    [
        ("let v = hold (fun a ->\n    a)", set()),
        ("let v =\n    router {\n        get (fun a ->\n            a)\n    }", {4, 5}),
        ("let v = run (async {\n    return 1\n}) (fun a -> a)", {3, 4}),
        ("let v = lazy (\n    hold (fun a -> a))", {3, 4}),
        ("let v =\n    async {\n        return\n            fun a -> a\n    }", {4, 5, 6}),
        ("let v = fun a ->\n    async { return (fun b -> b) }", set()),
        ("let v = lazy (fun a ->\n    a) // note", {3}),
        ("let v = lazy (fun a ->\n    a) (* note *)", {3}),
        ("let v =\n    lazy (\n        /// note\n        fun a -> a)", {4, 6}),
        ("let v = lazy { Go = fun a ->\n    a }", {3}),
        ("let v = lazy {| Go = fun a ->\n    a |}", {3}),
        ("let v = lazy [| fun a ->\n    a |]", {3}),
        ("let v = lazy [ (fun a ->\n            a)\n            , 1 ]", {3, 5}),
        ("let v =\n    lazy\n        [ hold (fun a ->\n            a)\n          hold (fun a ->\n            a) ]", {4, 5, 7}),
        ("let v = pick [ yield! items ] (fun a ->\n    a)", {3}),
        ("let v = pick [| for i in items do yield! i |] (fun a ->\n    a)", {3}),
        ("let v = pick [ yield 1; 2 ] (fun a -> a)", set()),
        ("let v = [ fun a -> [ yield! a ] ]", set()),
        ("let v =\n    [ let step x = [ yield! x ]\n      fun a -> step a ]", set()),
        ("let v = [ yield (fun a -> [ yield! a ])\n          yield! items ]", {3, 4}),
    ],
)
def test_given_a_value_when_reading_then_its_shared_lines_hold_code_compiled_apart_from_any_function(value, lines):
    assert read(value).held.shared_lines == lines


@pytest.mark.parametrize(
    ("value", "just_a_lambda"),
    [
        ("fun a -> a", True),
        ("function 1 -> 2 | a -> a", True),
        ("((fun a -> a): int -> int)", True),
        ("begin fun a -> a end", True),
        ("( (* note *) fun a -> a)", True),
        ("( // note\n    fun a -> a)", True),
        ("(fun a -> a) :> obj", False),
        ("hold (fun a -> a)", False),
        ("(one (); fun a -> a)", False),
        ("let size = 2 in fun a -> a", False),
        ("{ new IDisposable with member _.Dispose() = () }", False),
    ],
)
def test_given_a_value_when_reading_then_it_is_just_a_lambda_only_when_nothing_is_around_it(value, just_a_lambda):
    assert read(f"let v = {value}").held.is_just_a_lambda is just_a_lambda
