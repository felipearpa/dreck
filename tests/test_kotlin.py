# Ported from crapper's tests/test_kotlin.py, without its namespace assertions, and doppel's tests/test_kotlin.py (the walk).
from pathlib import Path

import pytest

from dreck.cli import run
from dreck.discover import source_files
from dreck.languages.kotlin import SPEC
from dreck.model import Lambdas
from helpers import complexity_in, coverages, functions, scores, write


PATH = "src/main/kotlin/demo/Board.kt"


def read(source, path=PATH):
    return functions(SPEC, source, path)


def names_of(source, path=PATH):
    return [(fn.name, fn.jvm.class_name) for fn in read(source, path)]


def complexity_of(body, name="choose"):
    return complexity_in(SPEC, f"package demo\n\n{body}", "Demo.kt", name)


def test_when_reading_then_top_level_type_and_companion_functions_are_found():
    source = """
package com.demo.app

fun place(x: Int): Int = x + 1

fun String.shout(): String {
    return uppercase()
}

class Board {
    fun open() {}

    class Cell {
        fun mark() {}
    }

    object Rules {
        fun check() {}
    }

    companion object {
        fun create(): Board = Board()
    }
}

class Widget {
    companion object Factory {
        fun make() {}
    }
}

object Registry {
    fun lookup() {}
}
"""
    assert names_of(source) == [
        ("place", "com.demo.app.BoardKt"),
        ("shout", "com.demo.app.BoardKt"),
        ("open", "com.demo.app.Board"),
        ("mark", "com.demo.app.Board$Cell"),
        ("check", "com.demo.app.Board$Rules"),
        ("create", "com.demo.app.Board$Companion"),
        ("make", "com.demo.app.Widget$Factory"),
        ("lookup", "com.demo.app.Registry"),
    ]


def test_given_a_file_jvm_name_or_lower_case_stem_when_reading_then_they_name_the_top_level_class():
    named = '@file:JvmName("Utilities")\npackage demo\n\nfun run() = 1\n'
    assert names_of(named) == [("run", "demo.Utilities")]
    lower = "package demo\n\nfun run() = 1\n"
    assert names_of(lower, "src/main/kotlin/demo/featureFromLayout.kt") == [
        ("run", "demo.FeatureFromLayoutKt")
    ]


# As kotlinc 2.4.0 names them.
@pytest.mark.parametrize(
    "file, facade",
    [
        ("Platform.android.kt", "Platform_androidKt"),
        ("my-file.kt", "My_fileKt"),
        ("with space.kt", "With_spaceKt"),
        ("a$b.kt", "A_bKt"),
        ("2nd.kt", "_2ndKt"),
        ("²x.kt", "_xKt"),
        ("-dash.kt", "_dashKt"),
        ("élan.kt", "ÉlanKt"),
    ],
)
def test_given_a_file_name_that_is_no_identifier_when_reading_then_the_class_is_named_as_the_compiler_does(file, facade):
    assert names_of("package demo\n\nfun run() = 1\n", file) == [("run", f"demo.{facade}")]


def test_given_no_package_when_reading_then_the_class_is_the_file_stem():
    source = "fun run() = 1\n\nclass Board {\n    fun open() {}\n}\n"
    assert names_of(source, "scripts/tools.kt") == [
        ("run", "ToolsKt"),
        ("open", "Board"),
    ]


def test_given_an_enum_value_with_a_body_when_reading_then_it_adds_a_type_level():
    source = """
package demo

enum class Shape {
    CIRCLE { override fun area() = 3.14 },
    SQUARE { override fun area(): Double { return 1.0 } },
    PLAIN;

    open fun area(): Double = 0.0
}
"""
    assert names_of(source) == [
        ("area", "demo.Shape$CIRCLE"),
        ("area", "demo.Shape$SQUARE"),
        ("area", "demo.Shape"),
    ]


def test_when_reading_then_only_outer_functions_with_a_body_are_found():
    source = """
package demo

abstract class Shape(val size: Int) {
    constructor() : this(1)

    init {
        println(size)
    }

    val area: Int
        get() = size * size

    abstract fun draw()

    fun render() {
        fun local() {}
        val handler = { x: Int -> x }
        val runner = object : Runnable {
            override fun run() {}
        }
        listOf(1).forEach(fun(item) { println(item) })
    }
}

interface Drawable {
    fun paint()
}
"""
    assert names_of(source) == [("render", "demo.Shape")]


def test_given_an_init_block_a_constructor_and_accessors_when_reading_then_their_functions_are_found_and_their_local_properties_are_not():
    source = """
package demo

class Board(val onTap: () -> Unit = {}) {
    init {
        val handler = { 1 }
        fun started() = 1
        class Step {
            val run = { 1 }
        }
        hold { fun inLambda() = 1 }
        call(object : Runnable { override fun run() {} })
    }

    constructor(size: Int) : this({ }) {
        val handler = { size }
        fun resized() = 1
    }

    var size: Int = 1
        get() {
            val read = { field }
            fun checked() = 1
            return read()
        }
        set(value) {
            val write = { value }
            fun stored() = 1
            field = write()
        }

    val area get() = run { val side = { size }; side() }
}
"""
    assert names_of(source) == [
        ("started", "demo.Board"),
        ("run", "demo.Board$Step"),
        ("resized", "demo.Board"),
        ("checked", "demo.Board"),
        ("stored", "demo.Board"),
    ]


def test_given_properties_when_reading_then_the_values_are_found_beside_the_other_functions():
    source = """
package demo

val routes = module {
    single { if (it) 1 else 2 }
}
val size = 3
val (left, right) = pair { 1 }
fun place() = 1

class Board(val onTap: () -> Unit = {}) : Base({ 1 }) {
    @Suppress("unused")
    private val state = Flow(size?.let { it } ?: 0)
    val cells by lazy { 1 }
    val runner = object : Runnable {
        override fun run() { if (true) println("x") }
    }
    val double = fun(x: Int) = x * 2
    var tapped = listOf(listOf(1).map { it })
        private set
    @Check({ 1 }) val checked = 1
    val first = if (size > 1) { fun one() = 1
        one() } else 2
    val second = if (size > 1) { fun held() = 1
        run { held() } } else 2
    fun open() {}

    companion object {
        val shared = { 1 }
        fun create() {}
    }
}

object Registry {
    val entries = { 1 }
    fun lookup() {}
}

enum class Shape {
    CIRCLE {
        val radius = { 1 }
        override fun area() = 3.14
    };

    val sides = { 1 }
}

val joined = hold {
    1
} @Synchronized get() {
    fun within() = if (field == 1) 1 else 2
    return within()
}
val apart = hold { 1 }
    get() {
        fun beside() = if (field == 1) 1 else 2
        return beside()
    }
"""
    found = [(fn.name, fn.jvm.class_name, fn.complexity, fn.start_line, fn.end_line, fn.jvm.lambdas is not None) for fn in read(source)]
    assert found == [
        ("routes", "demo.BoardKt", 2, 4, 6, True),
        ("place", "demo.BoardKt", 1, 9, 9, False),
        ("state", "demo.Board", 3, 12, 13, True),
        ("cells", "demo.Board", 1, 14, 14, True),
        ("runner", "demo.Board", 2, 15, 17, True),
        ("double", "demo.Board", 1, 18, 18, True),
        ("tapped", "demo.Board", 1, 19, 19, True),
        ("one", "demo.Board", 1, 22, 22, False),
        ("second", "demo.Board", 2, 24, 25, True),
        ("open", "demo.Board", 1, 26, 26, False),
        ("shared", "demo.Board$Companion", 1, 29, 29, True),
        ("create", "demo.Board$Companion", 1, 30, 30, False),
        ("entries", "demo.Registry", 1, 35, 35, True),
        ("lookup", "demo.Registry", 1, 36, 36, False),
        ("radius", "demo.Shape$CIRCLE", 1, 41, 41, True),
        ("area", "demo.Shape$CIRCLE", 1, 42, 42, False),
        ("sides", "demo.Shape", 1, 45, 45, True),
        # An annotated accessor that starts where the initializer ends is part of the property; one on a line of its own is not.
        ("joined", "demo.BoardKt", 2, 48, 53, True),
        ("apart", "demo.BoardKt", 1, 54, 54, True),
        ("beside", "demo.BoardKt", 2, 56, 56, False),
    ]


@pytest.mark.parametrize(
    ("initializer", "shares"),
    [
        ("= hold { 1 }", True),
        ("=\n    hold { 1 }", True),
        ("= listOf(\n    hold {\n        1\n    },\n    hold { 2 },\n)", True),
        ("= listOf(\n    hold { 2 },\n    hold {\n        1\n    },\n)", True),
        ("= hold { 1\n}", True),
        ("= hold { call(\n    1,\n) }", True),
        ("= object : Base(hold { 1 }) { }", True),
        ("= pair(object : Base() {\n    fun f() = hold { 1 }\n}, hold {\n    1\n})", False),
        ("= hold {\n    1\n} @Synchronized get() = hold { field }", False),
        ("= hold { }", True),
        ("= fun() = 1", True),
        ("= hold {\n    1\n}", False),
        ("= hold { x -> // why\n    x\n}", False),
        ("= hold {\n}", False),
        ("= fun(): Int {\n    return 1\n}", False),
        ("= module {\n    single { 1 }\n}", False),
        ("by lazy { 1 }", True),
        ("by lazy {\n    1\n}", False),
        ("by delegate(\n    hold { 1 }\n)", True),
        ("by sequence()\n    .map { 1 }\n    .asDelegate()", True),
    ],
)
def test_given_a_value_when_reading_then_it_says_whether_a_held_function_has_code_on_the_line_that_creates_it(initializer, shares):
    (found,) = read(f"package demo\n\nval held {initializer}\n")
    assert found.jvm.lambdas is (Lambdas.ON_CREATION_LINE if shares else Lambdas.APART)


def test_given_a_property_that_lacks_its_name_when_reading_then_it_is_left_out():
    assert names_of("package demo\n\nval = { 1 }\nfun run() = 1\n") == [("run", "demo.BoardKt")]


def test_when_reading_then_functions_carry_their_lines_and_path():
    source = "package demo\n\nfun run(): Int {\n    return 1\n}\n"
    (found,) = read(source, "app/Board.kt")
    assert (found.start_line, found.end_line, found.path) == (3, 5, "app/Board.kt")


def test_given_no_decision_when_scoring_then_complexity_is_one():
    assert complexity_of("fun choose() = 1\n") == 1


def test_given_each_decision_kind_when_scoring_then_each_adds_one():
    body = """
fun choose(a: Int?, items: List<Int>): Int {
    if (a == null) return 0
    for (item in items) {}
    while (false) {}
    do {} while (false)
    try {
        println(a)
    } catch (e: IllegalStateException) {
    }
    val b = a > 1 && a < 5
    val c = a > 9 || a < 0
    val d = items.firstOrNull() ?: 0
    val e = items.firstOrNull()?.plus(1)
    return d
}
"""
    assert complexity_of(body) == 10


def test_given_when_arms_when_scoring_then_each_adds_one_and_so_does_else():
    arms = "    1 -> 10\n    2, 3 -> 20\n    in 4..9 -> 30\n"
    without_else = f"fun choose(x: Int) {{\n    when (x) {{\n{arms}    }}\n}}\n"
    with_else = f"fun choose(x: Int): Int = when (x) {{\n{arms}    else -> 0\n}}\n"
    assert complexity_of(without_else) == 4
    assert complexity_of(with_else) == 5


def test_given_nested_decisions_when_scoring_then_they_count_in_the_outer_function():
    body = """
fun choose(items: List<Int>): Int {
    fun pick(x: Int) = if (x > 1) x else 0
    val kept = items.filter { it > 0 && it < 9 }
    val runner = object : Runnable {
        override fun run() {
            if (kept.isEmpty()) println("none")
        }
    }
    return kept.size
}
"""
    assert complexity_of(body) == 4


def test_given_an_annotated_function_type_when_reading_then_nothing_after_it_is_lost():
    source = """
package demo

@Composable
fun Frame(content: @Composable () -> Unit, slot: @Composable (() -> Unit)? = null) {
    if (slot != null) slot()
    content()
}

@Preview
@Composable
private fun FramePreview() {
    Frame {}
}
"""
    found, has_error = SPEC.functions(source, "Frame.kt")
    assert [(fn.name, fn.start_line, fn.complexity) for fn in found] == [
        ("Frame", 4, 2),
        ("FramePreview", 10, 1),
    ]
    assert not has_error


def test_given_a_broken_file_when_reading_then_it_says_so_and_keeps_what_it_read():
    found, has_error = SPEC.functions("fun run() {\n    return 1\n}\n\nfun broken( {\n", "Broken.kt")
    assert has_error
    assert "run" in [fn.name for fn in found]


def test_when_walking_then_build_output_tests_and_scripts_are_skipped(tmp_path, monkeypatch):
    for name in [
        "src/main/kotlin/Keep.kt",
        "src/main/kotlin/com/acme/build/Builder.kt",
        "src/commonMain/kotlin/KeepToo.kt",
        "feature/src/androidMain/kotlin/Contest.kt",
        "build/generated/Generated.kt",
        "app/build/tmp/Stub.kt",
        ".gradle/cache/Cached.kt",
        ".git/objects/Tracked.kt",
        "src/commonTest/kotlin/Shared.kt",
        "src/test/kotlin/Unit.kt",
        "feature/src/androidTest/kotlin/Device.kt",
        "feature/src/testFixtures/kotlin/Fake.kt",
        "feature/testutils/Helper.kt",
        "checkout/build/src/main/kotlin/Keep.kt",
        "src/main/kotlin/FooTest.kt",
        "src/main/kotlin/FooTests.kt",
        "src/main/kotlin/FooSpec.kt",
        "build.gradle.kts",
    ]:
        write(tmp_path, name, "")

    def walked(folder: Path) -> list[str]:
        return [path.relative_to(tmp_path.resolve()).as_posix() for path in source_files(folder)]

    assert walked(tmp_path) == [
        "feature/src/androidMain/kotlin/Contest.kt",
        "feature/testutils/Helper.kt",
        "src/commonMain/kotlin/KeepToo.kt",
        "src/main/kotlin/Keep.kt",
        "src/main/kotlin/com/acme/build/Builder.kt",
    ]
    # A package folder called `build` under `src` is code; `app/build` beside a module's `src` is not.
    src_kept = [
        "src/commonMain/kotlin/KeepToo.kt",
        "src/main/kotlin/Keep.kt",
        "src/main/kotlin/com/acme/build/Builder.kt",
    ]
    assert walked(tmp_path / "src") == src_kept
    assert walked(tmp_path / "feature" / "src") == ["feature/src/androidMain/kotlin/Contest.kt"]
    # The walked folder's name is a possible `src` parent, never a reason to skip.
    assert walked(tmp_path / "feature") == [
        "feature/src/androidMain/kotlin/Contest.kt",
        "feature/testutils/Helper.kt",
    ]
    # A project called `build`, walked from inside or named, is scanned however it is spelled.
    checkout = ["checkout/build/src/main/kotlin/Keep.kt"]
    assert walked(tmp_path / "checkout" / "build") == checkout
    assert walked(tmp_path / "checkout" / "build" / "src" / "main") == checkout
    monkeypatch.chdir(tmp_path / "src")
    assert walked(Path(".")) == walked(Path.cwd()) == src_kept
    monkeypatch.chdir(tmp_path / "checkout" / "build")
    assert walked(Path(".")) == walked(Path.cwd()) == checkout


# `tests/fixtures/kotlin_backticks` holds `Names.kt`, `Escaped.kt` and `Platform.android.kt`, compiled with kotlinc 2.4.0, and what two
# tools report of one run of this `main`, with only their instruction counts kept:
#
#     val box = Box()
#     box.`with a space`(3) + box.`in`(1) + box.`two ways`(1) + box.`has a default`() + box.`takes an id`(Id(1))
#     box.`holds a lambda`(listOf(1)); box.`lambda never run`(); box.`holds a fun`(1); box.one_name(1)
#     box.`held ran`(); box.`lazy ran`; box.`shares a name`()()
#     top(1); val tick = `Class Tick`(); tick.member(1); tick.`area m²`(1); tick.`size m²`(); `Class Tick`.shared(1)
#     `Class Tick`.`Object Tick`.nested(1); `Class Tick`.`Object Tick`.held(); `Kind Tick`.`first one`.weigh(1)
#     fetch2(); fetched()
@pytest.mark.parametrize(
    "report, partly, overloaded, lambda_never_run",
    [("jacoco.xml", "71.4%", "57.1%", "25.0%"), ("kover.xml", "66.7%", "50.0%", "50.0%")],
)
def test_given_a_name_in_backticks_when_scoring_then_its_methods_are_found_and_it_prints_as_written(
    report, partly, overloaded, lambda_never_run, monkeypatch, capsys
):
    monkeypatch.chdir(Path(__file__).parent / "fixtures" / "kotlin_backticks")

    assert run(["Names.kt", "--coverage-report", report]) == 0

    assert {place: coverage for place, (coverage, _crap) in scores(capsys.readouterr().out).items()} == {
        ("`at the top`", 3): partly,
        ("`never at the top`", 10): "0.0%",
        ("hold", 14): "100.0%",
        ("`with a space`", 20): partly,
        ("`in`", 27): "100.0%",
        ("`is`", 31): "0.0%",
        ("`two ways`", 35): overloaded,
        ("`two ways`", 39): overloaded,
        ("`holds a lambda`", 43): "100.0%",
        ("`lambda never run`", 50): lambda_never_run,
        ("`has a default`", 56): "100.0%",
        ("`takes an id`", 60): "100.0%",
        ("`holds a fun`", 64): "100.0%",
        ("`one name`", 71): "0.0%",
        ("one_name", 75): "100.0%",
        ("`never called`", 79): "0.0%",
        ("`held ran`", 83): "100.0%",
        ("`held never ran`", 86): "0.0%",
        ("`lazy ran`", 89): "100.0%",
        # The value's lambda and the function's are named alike.
        ("`shares a name`", 92): "-",
        ("`shares a name`", 96): "66.7%",
    }


# JaCoCo counts all the instructions of `area m²`, 4 of 8, and Kover its lines, 1 of 2.
@pytest.mark.parametrize("report", ["jacoco.xml", "kover.xml"])
def test_given_a_package_and_types_in_backticks_when_scoring_then_their_functions_are_found(report, monkeypatch, capsys):
    monkeypatch.chdir(Path(__file__).parent / "fixtures" / "kotlin_backticks")

    assert run(["Escaped.kt", "--coverage-report", report]) == 0

    assert coverages(capsys.readouterr().out) == {
        "top": "100.0%",
        "neverTop": "0.0%",
        "member": "100.0%",
        "`area m²`": "50.0%",
        "`size m²`": "100.0%",
        "shared": "100.0%",
        "nested": "100.0%",
        "held": "100.0%",
        "weigh": "100.0%",
    }


# The lambda of `fetch2` never ran: JaCoCo counts 3 of its 5 instructions, and Kover 1 of its 2 lines.
@pytest.mark.parametrize("report, fetch2", [("jacoco.xml", "60.0%"), ("kover.xml", "50.0%")])
def test_given_a_file_name_with_a_dot_when_scoring_then_its_functions_are_found(report, fetch2, monkeypatch, capsys):
    monkeypatch.chdir(Path(__file__).parent / "fixtures" / "kotlin_backticks")

    assert run(["Platform.android.kt", "--coverage-report", report]) == 0

    assert coverages(capsys.readouterr().out) == {"fetch2": fetch2, "neverFetched": "0.0%", "fetched": "100.0%"}
