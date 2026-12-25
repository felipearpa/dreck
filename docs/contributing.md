# Working on dreck

From a clone:

```bash
uv sync
uv run pytest
```

`AGENTS.md` holds the rules of the repository, `GLOSSARY.md` its words, and [adr](adr) why dreck scores as it does.

## Adding a language

A language is one file, `src/dreck/languages/<language>.py`, exposing `SPEC`, a `LanguageSpec` (`src/dreck/spec.py`), and its tests. No list names the languages: dreck finds every module in that folder, so the new file is all it takes for `dreck --help` to list the language and for its files to be scored. The spec answers:

- `name`: the language as the help and the hints print it (`F#`).
- `extensions`: the file extensions it reads (`.fs`, `.fsx`).
- `skips`: whether a file or folder below the scanned folder is left out (test code, build output, dependencies). It gets the path starting with the scanned folder's own name, which is context only, never a reason to skip.
- `prunes` (optional): folders that hold no project source of any language, such as the language's build output or dependency checkouts. The walk enters none of them below the scanned folder, for every language, so name only folders no language keeps code in.
- `functions`: the functions of one file, given its text and its path as the report prints it, each a `Function` (`src/dreck/model.py` says what every field means), and whether the grammar could not fully parse the file. `src/dreck/treesitter.py` parses with the language pack's grammar and counts complexity from a decision test.
- `reports`: in words, the reports to pass for the language, for its hint.
- `lookup`: how its functions are found in the reports (`src/dreck/coverage.py`), and which optional fields of `Function` that reads:
  - `BY_FILE_LINES`: by file and line. It reads none.
  - `BY_FILE_OUTCOMES_AND_CALLS`: the same, for reports that may give a branch a single outcome and list each function's calls. It reads `landmarks`, and `held`: `spans`, `is_just_a_lambda` and `creation_branches`.
  - `by_file_lines_and_held_functions(is_held)`: as `BY_FILE_LINES`, but a value is scored by the lines of its held functions. It reads `held`: `spans`. `is_held` tells from a name in the report whether it is one of them.
  - `by_file_lines_and_methods(origins)`: the same, by the methods a Cobertura report lists for them. It reads `held`: `spans`, with the `code` of each, `object_members` and `shared_lines`. `origins` tells from a method the line of the function it was made for, and whether it is the value itself, for which F#'s reads `is_just_a_lambda`.
  - `BY_JVM_CLASS`: by JVM class and method. It reads `jvm`.

When the reports cannot tell whether a function ran, a lookup answers `CANNOT_TELL` and the function prints `-`; `None`, for one the reports leave out, prints 0%. `coverage.py` tells the formats apart, combines the reports and offers the lookups. Beside it, `lcov.py`, `cobertura.py` and `jacoco.py` each read one format, `llvm.py` reads two (Xcode derived data and llvm-cov exports), `report_paths.py` matches the files a report names to the sources, and `lines.py`, `outcomes.py`, `methods.py` and, for JVM classes, `jacoco.py` work out a function's coverage. A report format dreck does not read yet is read in a module of its own that `coverage.py` calls, named after the format, not the language.

The engine, `src/dreck/*.py`, names no language: `tests/test_engine.py` fails when an engine module names one, its module or one of its extensions below its first-line origin comment. `tests/test_scoring.py` runs once for each language dreck finds, to check that a function scores the same with `--changed` as in a full run, so a new language also adds a project to its `PROJECTS`: a few files, a report of them and a report of another project. The pages on [what is skipped](usage.md#what-is-skipped), [what each language counts](functions.md) and [its reports](coverage.md), and the README's table of reports, change in the same change.

## Where the code comes from

dreck is cut from [crapper](https://github.com/felipearpa/crapper), a fork of [unclebob/crapper](https://github.com/unclebob/crapper) by Robert C. Martin, released under the 0BSD licence: the CRAP formula and its rounding (`crap.py`), the coverage rule (`scoring.py`), the report format detection and the lookup by file and line range (`coverage.py`, `lines.py`), the Cobertura reader (`cobertura.py`), the JaCoCo and Kover reader and the lookup by JVM class (`jacoco.py`), the matching of report paths to source files (`report_paths.py`), the LCOV reader (`lcov.py`), the conversion of Xcode derived data and the reading of llvm-cov exports (`llvm.py`), the data types (`model.py`), the `complexity` helper (`treesitter.py`) and the F#, JavaScript and TypeScript, Kotlin and Swift readers (`languages/fsharp.py`, `languages/typescript.py`, `languages/kotlin.py`, `languages/swift.py`) are copied or adapted from it, and the F#, JavaScript and TypeScript skip rules are written from its rules. Its shape comes from [doppel](https://github.com/felipearpa/doppel): the language specs and their discovery (`spec.py`, `discover.py`), the tree-sitter helpers (`treesitter.py`), the reading of files and the printing of paths (`scan.py`, `paths.py`), the command line (`cli.py`), what git reports as changed (`changed.py`) and the Kotlin and Swift skip rules are copied or adapted from it. doppel took its folder walk, tree-sitter helpers, file reading, command line and git code from [dryer](https://github.com/unclebob/dryer) by Robert C. Martin, also under the 0BSD licence, so those files descend from dryer too. Each copied file names the file it came from, and dryer's beside doppel's where doppel took it from dryer.
