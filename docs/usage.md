# Usage

What every option, line and message of dreck means. The [README](../README.md) has the short version.

dreck reads F# (`.fs`, `.fsx`), JavaScript and TypeScript (`.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.mts`, `.cts`), Kotlin (`.kt`) and Swift (`.swift`); `dreck --help` lists the languages it knows. The first run in each language downloads that language's parser, so it needs network. JavaScript, TypeScript and `.tsx` files each have a parser of their own.

CRAP is `CC² × (1 − coverage)³ + CC`, where `CC` is the function's cyclomatic complexity (one more than the number of decisions in it) and `coverage` the share of it its tests run.

The examples run from a clone of this repository, so they start with `uv run`; with dreck installed, run `dreck` instead. `uv tool upgrade dreck` brings a later version.

## Run it

```bash
uv run dreck [path-or-fragment ...]
```

Prints one line per function. `uv run dreck tests/fixtures/kotlin` prints:

```
crap -  cc 4  cov -  tests/fixtures/kotlin/Orders.kt:10-14  label
crap -  cc 3  cov -  tests/fixtures/kotlin/Orders.kt:4-8  total
crap -  cc 1  cov -  tests/fixtures/kotlin/Orders.kt:17-19  describe
```

A property, field, constant or F# `let` without arguments that holds a function, called a [value](coverage.md#values), gets one line too, and the functions in it get none of their own.

Each line carries a label beside each number, so a line still reads on its own when the output is cut by `head`, filtered by `grep` or quoted alone:

- `crap`: the CRAP with one decimal, or `-` when the function is unscored: no coverage report covers its language, or it is a [value](coverage.md#values) and the reports do not tell whether its held functions ran (see [Coverage reports](coverage.md)).
- `cc`: the cyclomatic complexity.
- `cov`: the coverage with one decimal and `%`, or `-` when the function is unscored.
- the location, `file:start-end`: the file relative to the current directory (absolute when it lies outside it), and the function's first and last lines.
- the name, last because some languages allow spaces in it: the function's own, without its class or package. Two functions can share a name (overloads, or `equals` in two classes), so a function is identified by its location.

Scored functions come first, worst CRAP first; unscored ones follow, most complex first. Equal lines are ordered by path, then by first line. When no file is selected, dreck prints `No source files to analyze.`

With no argument, the current directory is scored. An argument that names an existing file or folder is scored instead. Any other argument is a fragment: only files whose path, as the report prints it, contains it are scored, so a fragment naming a folder above the current directory matches nothing. A path that does not exist is read as a fragment too: a misspelled path usually matches nothing, and dreck prints `No source files to analyze.` and still exits 0.

Examples, run from this repository:

```bash
uv run dreck                                   # score the current directory
uv run dreck tests/fixtures/kotlin             # score one folder
uv run dreck tests/fixtures/kotlin/Orders.kt   # score one file
uv run dreck tests Orders                      # score tests, only paths containing "Orders"
uv run dreck tests/fixtures/kotlin --coverage-report tests/fixtures/kotlin/kover.xml
uv run dreck tests/fixtures/swift --coverage-report tests/fixtures/swift/lcov.info
uv run dreck tests/fixtures/fsharp --coverage-report tests/fixtures/fsharp/coverage.cobertura.xml
uv run dreck tests/fixtures/typescript --coverage-report tests/fixtures/typescript/lcov.info
uv run dreck --changed                         # score the files changed since the last commit
uv run dreck --changed-functions               # score the functions changed since the last commit
uv run dreck --changed-functions tests/fixtures/kotlin --coverage-report tests/fixtures/kotlin/kover.xml
uv run dreck --help
```

`uv run dreck tests Orders` prints the functions of every language together:

```
crap -  cc 4  cov -  tests/fixtures/fsharp/Orders.fs:7-11  label
crap -  cc 4  cov -  tests/fixtures/kotlin/Orders.kt:10-14  label
crap -  cc 4  cov -  tests/fixtures/swift/Orders.swift:10-16  label
crap -  cc 4  cov -  tests/fixtures/typescript/Orders.ts:10-16  label
crap -  cc 3  cov -  tests/fixtures/kotlin/Orders.kt:4-8  total
crap -  cc 3  cov -  tests/fixtures/swift/Orders.swift:4-8  total
crap -  cc 3  cov -  tests/fixtures/typescript/Orders.ts:4-8  total
crap -  cc 2  cov -  tests/fixtures/fsharp/Orders.fs:3-5  total
crap -  cc 1  cov -  tests/fixtures/fsharp/Orders.fs:13-13  describe
crap -  cc 1  cov -  tests/fixtures/kotlin/Orders.kt:17-19  describe
crap -  cc 1  cov -  tests/fixtures/swift/Orders.swift:19-21  describe
crap -  cc 1  cov -  tests/fixtures/typescript/Orders.ts:2-2  constructor
crap -  cc 1  cov -  tests/fixtures/typescript/Orders.ts:19-19  describe
```

Options:

- `-h`, `--help`: print the help, with each language and its file extensions, and exit 0.
- `--coverage-report <path>`: read coverage from this report file, or from every report in this folder; may be repeated. See [Coverage reports](coverage.md). `uv run dreck tests/fixtures/kotlin --coverage-report tests/fixtures/kotlin/kover.xml` prints:

  ```
  crap 6.0  cc 4  cov 50.0%  tests/fixtures/kotlin/Orders.kt:10-14  label
  crap 3.1  cc 3  cov 75.0%  tests/fixtures/kotlin/Orders.kt:4-8  total
  crap 2.0  cc 1  cov 0.0%  tests/fixtures/kotlin/Orders.kt:17-19  describe
  ```

  and `uv run dreck tests/fixtures/swift --coverage-report tests/fixtures/swift/lcov.info` prints:

  ```
  crap 4.6  cc 4  cov 66.7%  tests/fixtures/swift/Orders.swift:10-16  label
  crap 4.1  cc 3  cov 50.0%  tests/fixtures/swift/Orders.swift:4-8  total
  crap 2.0  cc 1  cov 0.0%  tests/fixtures/swift/Orders.swift:19-21  describe
  ```

  and `uv run dreck tests/fixtures/fsharp --coverage-report tests/fixtures/fsharp/coverage.cobertura.xml` prints:

  ```
  crap 4.6  cc 4  cov 66.7%  tests/fixtures/fsharp/Orders.fs:7-11  label
  crap 2.5  cc 2  cov 50.0%  tests/fixtures/fsharp/Orders.fs:3-5  total
  crap 2.0  cc 1  cov 0.0%  tests/fixtures/fsharp/Orders.fs:13-13  describe
  ```

  and `uv run dreck tests/fixtures/typescript --coverage-report tests/fixtures/typescript/lcov.info` prints:

  ```
  crap 8.7  cc 4  cov 33.3%  tests/fixtures/typescript/Orders.ts:10-16  label
  crap 3.1  cc 3  cov 75.0%  tests/fixtures/typescript/Orders.ts:4-8  total
  crap 2.0  cc 1  cov 0.0%  tests/fixtures/typescript/Orders.ts:19-19  describe
  crap 1.0  cc 1  cov 100.0%  tests/fixtures/typescript/Orders.ts:2-2  constructor
  ```

- `--changed`: score only the files git reports as added, modified or untracked, among the files the paths, fragments and skips select. A deleted file is left out, and a renamed one is its new name.
- `--changed-functions`: score only the functions holding a line changed since the last commit (`git diff HEAD`, staged or not), and every function of an untracked file, among the files the paths, fragments and skips select. A deletion counts as a change to the line above it. Before the repository's first commit, every function of a changed file is scored. It implies `--changed`.

  With either option, the reports are asked about every file the paths, fragments and skips select, as in a run without it, and only the changed files' functions are printed. So a function prints the numbers a run without the option gives it: a changed function the reports leave out scores 0%, or prints `-` when it is a [value](coverage.md#values) and they do not tell whether its held functions ran, once they hold one of its language's files or classes among the selected files, changed or not, and a report path two selected files could claim is refused as in a full run.

With either option, git is asked where the files are: in each folder named as an argument, or a named file's folder, or the current directory when no path is named. A run inside one folder of a larger repository therefore scores only that folder's changed files: a change elsewhere in the repository is not scored, nor a changed file the skips leave out, such as a test file, unless it is named as an argument. A path in another repository reads that repository's changes. An unchanged file is read only when needed to tell whether a report covers its language, and its parse errors are not named. On a clean tree nothing is changed: dreck prints `No source files to analyze.` before reading any report and exits 0, even when a `--coverage-report` path does not exist.

Exit codes:

- `0`: the run finished, also when nothing was selected.
- `1`: a bad option, which prints the reason and the help on standard error; `--changed` or `--changed-functions` outside a git repository, or git failing otherwise, which prints `dreck: --changed needs git status: <git's reason>` (or `dreck: --changed-functions needs git: …`) and no report; or, with a file to score, a `--coverage-report` path that does not exist, holds no report dreck reads, names a report that cannot be parsed, or is Xcode derived data that cannot be converted, which prints the reason on standard error and no report.

## Reading the report from an agent

A project whose agents run dreck can paste this paragraph into its `AGENTS.md`:

> dreck prints one line per function, worst first: `crap <crap>  cc <complexity>  cov <coverage>  <file>:<start>-<end>  <name>`. `-` for `crap` and `cov` means the function is unscored: no coverage report was given, none covers its language (a hint on standard error says so), or it is a value (a property, field, constant or `let` without arguments that holds a function) and the report does not tell whether its held functions ran; those lines follow the scored ones, most complex first. `cov 0.0%` means the function never ran, or the reports cover its language but not the function. The file is relative to the folder dreck ran in, not to the repository root. Cite a function by its location, not by its name: two functions can share a name. `No source files to analyze.` means nothing was selected; with `--changed-functions`, that the working tree holds no uncommitted change in the folder. dreck writes no file.

## What is skipped

Folders `.git`, `.hg`, `.svn`, `.idea` and `.vscode` are never scanned.

The rest depends on the language, and is skipped at any depth below the scanned folder. A file or folder named as an argument is scored even so: `dreck Demo/test` scores test code; inside a named folder the same rules hold, so a test file there is still skipped unless it is named itself. The scanned folder's own name never causes a skip: a project checked out in a folder called `test`, `bin` or `build` is scanned.

- F#: .NET build output in `bin` and `obj` folders; test code in folders named `test` or `tests`, or whose name ends in `.Test` or `.Tests` (`Demo.Tests/`). `.fsi` signatures are not read.
- JavaScript and TypeScript: dependencies and tool output in `node_modules`, `dist`, `coverage`, `.angular`, `build`, `out` and `vendor` folders; test code in folders named `test`, `tests`, `__tests__` or `__mocks__`; test files, whose name ends in `.spec` or `.test` before the extension (`orders.spec.ts`); and declaration files (`.d.ts`, `.d.mts`, `.d.cts`), which hold no code.
- Swift: tool output and checkouts in `.build`, `DerivedData`, `Pods` and `Carthage` folders; any folder or file whose name ends in `Tests` or `Tests.swift` (`Tests/`, `AppTests/`, `AppUITests/`, `BoardTests.swift`); and the package manifest, `Package.swift`.
- Kotlin: `.gradle` folders; `build` folders above `src/` (a package folder called `build` inside `src/` is scored); any source set under `src/` whose name contains "test" (`test`, `androidTest`, `commonTest`, `testFixtures`); files ending in `Test.kt`, `Tests.kt` or `Spec.kt`. `.kts` scripts are not read. Run dreck from the module or project root, not from inside a source set: scanning `src/main` directly, a package folder called `build` is taken for build output and skipped.

A folder below the scanned folder that holds no project source of any language is never entered, whichever language names it: `.build`, `DerivedData`, `Pods` and `Carthage` (Swift), `.gradle` (Kotlin), `bin` and `obj` (F#), `node_modules` and `.angular` (JavaScript and TypeScript). This holds for every language's files: a Kotlin or F# file inside a SwiftPM checkout in `.build` is not scored, and a source folder of any language that has one of these names, such as a package folder called `obj` or a Node package's `bin`, is left out with everything in it unless it is named. Any other folder is left out of the walk only when every language skips it; a file inside it is still skipped by its own language's rules.

## Standard error

Apart from the reason and help printed for a bad option, every line dreck prints on standard error starts with `dreck:`.

A `--coverage-report` path that does not exist, holds no report dreck reads, or names a report that cannot be parsed stops the run with exit 1 and only its reason, for instance:

```
dreck: --coverage-report build/reports/kover/report.xml: no such file or folder.
```

When no file is selected, as with `--changed` or `--changed-functions` on a clean tree, dreck prints `No source files to analyze.` before reading any report, so a report path that does not exist is not an error then.

Xcode derived data that cannot be converted stops the run the same way, naming the profile and why: `xcrun` is not installed, as on Linux; no test bundle or app was built beside the profile; or `llvm-cov` failed, with its own message:

```
dreck: --coverage-report target/DerivedData: cannot convert Xcode derived data: xcrun is not installed, so the Xcode coverage profiles … cannot be read.
```

These warnings may be printed; the report is printed in full either way:

- `dreck: <file>: unreadable <format> report (<reason>); skipped.`: a damaged report inside a given folder, where `<format>` is `Cobertura`, `JaCoCo or Kover`, `LCOV` or `llvm-cov JSON export`; the folder's other reports are read.
- `dreck: <file>: Cobertura report with branch lines that ran and carry no condition-coverage, …`, once per report: the report marks a line as a branch that ran but gives no condition counts, as a solution-wide `dotnet test` leaves when it merges its test projects' reports, so the functions on those lines may score wrongly. Running `dotnet test` with `VSTEST_DISABLE_ARTIFACTS_POSTPROCESSING=1` keeps one report per test project.
- `dreck: lipo could not read the architecture of <binaries>; llvm-cov gets no -arch.`: derived data is still converted, without naming an architecture.
- `dreck: --coverage-report <path>: matches none of the files being scored; was it made in another checkout or for another project?`: no report at that path holds one of the functions of the selected files. With `--changed` or `--changed-functions` the question is asked about every selected file, not only the changed ones, so a change to files the report does not hold prints no warning: their functions score 0% when the report holds another file or class of their language.
- `dreck: Kotlin: coverage and CRAP show -; no coverage report given matches its files. Pass --coverage-report <Kover's XML report>.`, for JavaScript and TypeScript `… Pass --coverage-report <an LCOV report (lcov.info)>.`, for Swift `… Pass --coverage-report <Xcode derived data or a swift test export>.`, or for F# `… Pass --coverage-report <the Cobertura reports of dotnet test>.`: one hint per language none of whose classes or files is in a given report.

Each file the grammar cannot fully parse is named in a warning (`dreck: <file> has parse errors; scored as parsed`); the functions it could read are still scored. A source file dreck cannot open, for lack of permission for instance, is named on standard error (`dreck: <file> cannot be read; skipped`) and left out. Each run ends with one summary line, whose count of files scanned leaves out the files that could not be read, and whose count of functions is the lines printed (with `--changed-functions`, the functions holding a changed line):

```
dreck: 468 files scanned, 1251 functions, 0 files with parse errors, 0.40s
```
