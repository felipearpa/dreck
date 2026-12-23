# Ported from crapper's tests/test_typescript.py, without its namespace assertions and its route entries.
from pathlib import Path

import pytest

from dreck.cli import run
from dreck.discover import source_files
from dreck.languages.typescript import SPEC
from helpers import functions, scores, write

TS = "src/demo/box.ts"
JS = "src/demo/box.js"
BOTH = pytest.mark.parametrize("path", [TS, JS])


def scored(source, path=TS):
    return [(fn.name, fn.complexity) for fn in functions(SPEC, source, path)]


def entries(source, path=TS):
    return [name for name, _complexity in scored(source, path)]


def complexity_of(body, path=TS):
    ((_name, complexity),) = scored(f"function choose(a, b, c) {{\n{body}\n}}\n", path)
    return complexity


def test_given_a_function_a_method_and_an_arrow_when_reading_then_each_is_an_entry_with_its_decisions():
    source = """
export function choose(x: number): number {
  if (x > 0 && x < 10) return 1;
  for (let i = 0; i < x; i++) {
    if (i === 2) return i;
  }
  try {
    return x;
  } catch (e) {
    return 0;
  }
  return x > 0 ? 1 : 0;
}

export class Box {
  open(flag?: boolean): number {
    return flag ? 1 : 0;
  }
}

const arrow = (n: number) => (n > 0 ? n : 0);

function outer() {
  function inner(n: number) {
    if (n) return 1;
    return 0;
  }
  return inner(1);
}
"""
    assert scored(source) == [("choose", 7), ("open", 2), ("arrow", 2), ("outer", 2)]


@BOTH
def test_given_class_members_when_reading_then_each_method_with_a_body_is_an_entry(path):
    source = """
export class Box {
  constructor() {}
  get size() { return 1 }
  set size(value) {}
  static make() {}
  async *each() {}
  #hidden() {}
}

const Named = class {
  close() {}
};

export default class {
  open() {}
}
"""
    assert entries(source, path) == [
        "constructor", "size", "size", "make", "each", "#hidden", "close", "open",
    ]  # fmt: skip


def test_given_functions_and_methods_without_a_body_when_reading_then_none_is_an_entry():
    source = """
function pick(a: number): void;
function pick(a: string): void;
function pick(a: unknown) {}

declare function outside(): void;

interface Drawable {
  draw(): void;
}

abstract class Shape {
  abstract area(): number;
  scale(by: number): void;
  scale(by: unknown) {}
}
"""
    assert [(fn.name, fn.start_line) for fn in functions(SPEC, source, TS)] == [("pick", 4), ("scale", 15)]


@BOTH
def test_given_top_level_constants_when_reading_then_those_that_are_a_function_are_entries(path):
    source = """
const first = () => 1, second = function () {}, size = 3;
let third = async (n) => n;
export var fourth = function* () {};
function* fifth() {}
const { sixth, seventh } = () => 1;
"""
    assert entries(source, path) == ["first", "second", "third", "fourth", "fifth"]


@BOTH
def test_given_a_constant_in_a_top_level_block_when_reading_then_it_is_not_an_entry(path):
    source = """
if (ready) {
  const local = () => 1;
  function hoisted() {}
}
class Box {
  static {
    const local = () => 1;
  }
}
"""
    assert entries(source, path) == ["hoisted"]


def test_given_a_namespace_when_reading_then_its_functions_and_constants_are_entries():
    source = """
namespace Demo {
  export function open() {}
  export const close = () => 1;
}
"""
    assert entries(source) == ["open", "close"]


@BOTH
def test_given_functions_inside_a_function_when_reading_then_they_count_in_the_one_around_them(path):
    source = """
function outer(a) {
  const kept = [1].map((n) => (n ? 1 : 0));
  const local = () => a || 1;
  const table = { pick(n) { if (n) return 1; } };
  class Local {
    run() { return a && 1; }
  }
  return kept;
}
"""
    assert scored(source, path) == [("outer", 5)]


@BOTH
def test_given_express_handlers_when_reading_then_they_stay_in_their_holder_or_are_unscored(path):
    source = """
export function mount(app) {
  const extra = [1].map((n) => (n ? 1 : 0));
  app.get("/users", (req, res) => {
    if (req.query.q) return 1;
    return 0;
  });
  app.post("/users", function (req, res) {
    return req.body ?? {};
  });
  return extra;
}
app.get("/health", async (req, res) => res.send(req.query.ok ?? "no"));
"""
    assert scored(source, path) == [("mount", 4)]


@BOTH
def test_given_functions_bound_to_no_name_when_reading_then_what_they_hold_is_not_an_entry(path):
    source = """
(function () {
  function hidden() {}
  const local = () => 1;
  class Local { run() {} }
})();
export default function () {}
module.exports = () => { function hidden() {} };
exports.table = { pick() { function hidden() {} } };
"""
    assert entries(source, path) == []


def test_given_a_file_the_grammar_cannot_parse_when_reading_then_it_is_scored_as_parsed():
    found, has_error = SPEC.functions("const kept = () => 1;\n}}} ) class {{{ ((\n", TS)
    assert ([fn.name for fn in found], has_error) == (["kept"], True)


def test_when_reading_then_entries_carry_their_lines_and_path():
    source = "@Component({})\nclass Box {\n  @Input()\n  open() {\n    return 1;\n  }\n}\n\nconst close = () => {\n};\n"
    found = [(fn.name, fn.start_line, fn.end_line, fn.path) for fn in functions(SPEC, source, TS)]
    assert found == [("open", 4, 6, TS), ("close", 9, 10, TS)]


@BOTH
@pytest.mark.parametrize(
    ("body", "added"),
    [
        ("return a;", 0),
        ("if (a) {} else {}", 1),
        ("if (a) {} else if (b) {}", 2),
        ("for (let i = 0; i < a; i++) {}", 1),
        ("for (const x of a) {}", 1),
        ("for (const x in a) {}", 1),
        ("while (a) {}", 1),
        ("do {} while (a);", 1),
        ("try {} catch {} finally {}", 1),
        ("return a ? b : c;", 1),
        ("return a && b;", 1),
        ("return a || b;", 1),
        ("return a ?? b;", 1),
        ("return a?.b;", 1),
        ("return a?.[0];", 1),
        ("return a?.();", 1),
        ("return a?.b?.();", 2),
        ("switch (a) { case 1: b(); break; case 2: b(); break; case 3: b(); break; default: c(); }", 4),
        ("switch (a) { case 1: case 2: b(); }", 2),
        ("a ??= b; a ||= b; a &&= b;", 0),
        ('return "a ?? b?.c";', 0),
    ],
)
def test_when_scoring_then_each_decision_adds_one(body, added, path):
    assert complexity_of(body, path) == 1 + added


@pytest.mark.parametrize("path", [TS, JS, "view.tsx"])
def test_given_nullish_and_optional_chains_when_scoring_then_each_link_adds_one(path):
    assert complexity_of("return a ?? b?.c ?? c?.() ?? c?.[0];", path) == 7


def test_given_a_conditional_type_when_scoring_then_it_adds_nothing():
    assert scored("function choose<T>(a: T) {\n  type Kind = T extends string ? 1 : 2;\n}\n") == [("choose", 1)]


@pytest.mark.parametrize("path", ["src/ui/view.tsx", "src/ui/view.jsx"])
def test_given_logic_inside_jsx_when_scoring_then_it_counts(path):
    source = """
export function View({ ok, ready }) {
  return <p title={ok ? "a" : "b"}>{ok && ready && <b>on</b>} a or b</p>;
}
"""
    assert SPEC.functions(source, path)[1] is False
    assert scored(source, path) == [("View", 4)]


@pytest.mark.parametrize("path", ["view.tsx", "view.jsx"])
def test_given_an_operator_in_jsx_text_when_scoring_then_it_adds_nothing(path):
    assert scored("const View = () => <p>a && b</p>;\n", path) == [("View", 1)]


@pytest.mark.parametrize(
    ("extension", "source"),
    [
        *((extension, "const f = <T>(a: unknown) => <T>a;\n") for extension in ("ts", "mts", "cts")),
        ("tsx", "const f = (a: string) => <b>{a}</b>;\n"),
        *((extension, "const f = (a) => <b>{a}</b>;\n") for extension in ("js", "jsx", "mjs", "cjs")),
    ],
)
def test_given_each_extension_when_reading_then_its_grammar_parses_it(extension, source):
    assert f".{extension}" in SPEC.extensions
    found, has_error = SPEC.functions(source, f"f.{extension}")
    assert ([fn.name for fn in found], has_error) == (["f"], False)


KEPT = [
    "docs/guide.js",
    "e2e/flow.ts",
    "src/contest.ts",
    "src/spec/rules.ts",
    "src/test.ts",
    "src/testing/fake.ts",
    "src/user.http-spec.ts",
    "tool.cjs",
    "tool.mjs",
    "view.jsx",
    "view.tsx",
    "worker.cts",
    "worker.mts",
]
SKIPPED_FOLDERS = [
    "node_modules", "dist", "coverage", ".angular", "build", "out", "vendor",
    "test", "tests", "__tests__", "__mocks__",
]  # fmt: skip
SKIPPED_FILES = [
    "types.d.ts",
    "types.d.mts",
    "types.d.cts",
    *(f"box.{kind}.{ext}" for kind in ("spec", "test") for ext in ("ts", "tsx", "mts", "cts", "js", "jsx", "mjs", "cjs")),
]


def walked(folder: Path) -> list[str]:
    return [path.relative_to(folder.resolve()).as_posix() for path in source_files(folder)]


def test_when_walking_then_dependencies_output_declarations_and_tests_are_skipped(tmp_path):
    skipped = [f"{base}{folder}/a.ts" for folder in SKIPPED_FOLDERS for base in ("", "src/")]
    for name in [*KEPT, *skipped, *SKIPPED_FILES, *(f"src/{name}" for name in SKIPPED_FILES)]:
        write(tmp_path, name, "")

    assert walked(tmp_path) == KEPT


@pytest.mark.parametrize("name", SKIPPED_FOLDERS)
def test_given_a_skipped_folder_named_when_walking_then_its_files_are_kept_but_not_its_test_files(tmp_path, name):
    for file in ("helper.ts", "box.spec.ts", "types.d.ts", "node_modules/dep/index.js"):
        write(tmp_path, f"{name}/{file}", "")

    assert walked(tmp_path / name) == ["helper.ts"]
    assert source_files(tmp_path / name / "box.spec.ts") == [(tmp_path / name / "box.spec.ts").resolve()]


def test_given_a_named_test_folder_when_running_then_its_functions_are_scored(tmp_path, capsys, monkeypatch):
    write(tmp_path, "src/app.ts", "export function app() {}\n")
    write(tmp_path, "test/helper.ts", "export function helper() {}\n")
    monkeypatch.chdir(tmp_path)

    assert run([]) == 0
    assert list(scores(capsys.readouterr().out)) == [("app", 1)]
    assert run(["test"]) == 0
    assert list(scores(capsys.readouterr().out)) == [("helper", 1)]


def test_given_another_languages_source_when_walking_then_only_dependency_folders_are_pruned_for_it(tmp_path):
    for folder in ("node_modules", ".angular", "vendor", "out"):
        write(tmp_path, f"{folder}/Lib.swift", "")

    assert walked(tmp_path) == ["out/Lib.swift", "vendor/Lib.swift"]


def test_given_an_lcov_report_when_running_then_each_function_gets_its_coverage(capsys, monkeypatch):
    monkeypatch.chdir(Path(__file__).parent / "fixtures" / "typescript")

    assert run(["--coverage-report", "lcov.info"]) == 0

    captured = capsys.readouterr()
    assert scores(captured.out) == {
        ("label", 10): ("33.3%", "8.7"),
        ("total", 4): ("75.0%", "3.1"),
        ("describe", 19): ("0.0%", "2.0"),
        ("constructor", 2): ("100.0%", "1.0"),
    }
    assert len(captured.err.splitlines()) == 1


def test_given_a_report_of_another_project_when_running_then_the_hint_names_the_report_to_pass(tmp_path, capsys, monkeypatch):
    write(tmp_path, "app.ts", "export function app() {}\n")
    write(tmp_path, "lcov.info", "SF:other.ts\nDA:1,1\nend_of_record\n")
    monkeypatch.chdir(tmp_path)

    assert run(["--coverage-report", "lcov.info"]) == 0

    assert (
        "dreck: JavaScript and TypeScript: coverage and CRAP show -; no coverage report given matches its files. "
        "Pass --coverage-report <an LCOV report (lcov.info)>.\n"
    ) in capsys.readouterr().err
