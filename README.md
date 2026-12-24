# dreck

dreck scores the functions of a project with the CRAP metric and prints them worst first, each with its location, so the function behind a high CRAP can be opened without searching for it. It reads F# (`.fs`, `.fsx`), JavaScript and TypeScript (`.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.mts`, `.cts`), Kotlin (`.kt`) and Swift (`.swift`); `dreck --help` lists the languages it knows.

CRAP is `CC² × (1 − coverage)³ + CC`, where `CC` is the function's cyclomatic complexity (one more than the number of decisions in it) and `coverage` the share of it its tests run. A high CRAP means complex and under-tested. Coverage comes from reports your own test run wrote, passed with `--coverage-report`; without one, dreck prints each function's complexity, with `-` for coverage and CRAP.

dreck starts no test run and writes no file.

## Install

dreck lives at `https://github.com/felipearpa/dreck`. To put the `dreck` command on your `PATH`:

```bash
uv tool install git+https://github.com/felipearpa/dreck
```

`uv tool upgrade dreck` brings a later version. Then run `dreck` where this README shows `uv run dreck`.

To work on dreck itself, from a clone:

```bash
uv sync
```

Either way, the first run in each language downloads that language's parser, so it needs network. JavaScript, TypeScript and `.tsx` files each have a parser of their own.

## Usage

```bash
uv run dreck [path-or-fragment ...]
```

Prints one line per function. `uv run dreck tests/fixtures/kotlin` prints:

```
crap -  cc 4  cov -  tests/fixtures/kotlin/Orders.kt:10-14  label
crap -  cc 3  cov -  tests/fixtures/kotlin/Orders.kt:4-8  total
crap -  cc 1  cov -  tests/fixtures/kotlin/Orders.kt:17-19  describe
```

Each line carries a label beside each number, so a line still reads on its own when the output is cut by `head`, filtered by `grep` or quoted alone:

- `crap`: the CRAP with one decimal, or `-` when the function is unscored: no coverage report covers its language, or it is a [property that holds a function](#properties-that-hold-a-function) and the reports do not tell whether that function ran (see [Coverage reports](#coverage-reports)).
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
- `--coverage-report <path>`: read coverage from this report file, or from every report in this folder; may be repeated. See [Coverage reports](#coverage-reports). `uv run dreck tests/fixtures/kotlin --coverage-report tests/fixtures/kotlin/kover.xml` prints:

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

  With either option, the reports are asked about every file the paths, fragments and skips select, as in a run without it, and only the changed files' functions are printed. So a function prints the numbers a run without the option gives it: a changed function the reports leave out scores 0%, or prints `-` when it is a [property that holds a function](#properties-that-hold-a-function) and they do not tell whether that function ran, once they hold one of its language's files or classes among the selected files, changed or not, and a report path two selected files could claim is refused as in a full run.

With either option, git is asked where the files are: in each folder named as an argument, or a named file's folder, or the current directory when no path is named. A run inside one folder of a larger repository therefore scores only that folder's changed files: a change elsewhere in the repository is not scored, nor a changed file the skips leave out, such as a test file, unless it is named as an argument. A path in another repository reads that repository's changes. An unchanged file is read only when needed to tell whether a report covers its language, and its parse errors are not named. On a clean tree nothing is changed: dreck prints `No source files to analyze.` before reading any report and exits 0, even when a `--coverage-report` path does not exist.

Exit codes:

- `0`: the run finished, also when nothing was selected.
- `1`: a bad option, which prints the reason and the help on standard error; `--changed` or `--changed-functions` outside a git repository, or git failing otherwise, which prints `dreck: --changed needs git status: <git's reason>` (or `dreck: --changed-functions needs git: …`) and no report; or, with a file to score, a `--coverage-report` path that does not exist, holds no report dreck reads, names a report that cannot be parsed, or is Xcode derived data that cannot be converted, which prints the reason on standard error and no report.

### Coverage reports

dreck starts no test run and finds no report on its own: it reads the reports passed with `--coverage-report`, a file or a folder, relative to the current directory. Pass the reports your test run left after the edits being scored; dreck cannot tell a stale report, and a function whose lines moved since is scored on what the report says.

| Language | Report to pass | How a function is found in it |
|---|---|---|
| F# | the Cobertura reports `dotnet test --collect:"Code Coverage;Format=cobertura"` writes, one per test project (a folder holding them all can be passed) | by its file and line range: the share of the conditions on its lines that happened when the report gives `condition-coverage` there, otherwise the share of its lines that ran. A file the reports list with no line in the function's range scores 0%. A value that holds a function is scored by the methods compiled for that function: see [F# values](#f-values). |
| JavaScript and TypeScript | an LCOV report (`lcov.info`) | by its file and line range. A function the report lists as never called scores 0%. Otherwise, the share of the outcomes of the branches on its lines that happened (an `if` has two, entered and skipped), leaving out each branch the report gives a single outcome, such as a default value, unless it is an `if` without an `else`; when no branch is left, the share of its lines that ran. A function in a listed file with nothing recorded on its lines scores 100% when it is empty and was called, and 0% otherwise. A constant or field that holds a function is scored by the code of that function: see [JavaScript and TypeScript values](#javascript-and-typescript-values). |
| Kotlin | Kover's XML report (`build/reports/kover/report.xml`), or a JaCoCo XML report | by its JVM class (`pkg.Outer$Inner`, or `pkg.FileKt` and `@file:JvmName` for a top-level function) and its name; the instructions of every method the function compiles into add up: its own, a value-class mangling (`name-<hash>`) and its lambdas, default-argument bridges and `internal` suffixes (`name$…`). Kover writes no line numbers, so overloads share one percentage. A property is found by its lambdas: see [Kotlin properties](#kotlin-properties). |
| Swift | Xcode derived data: the folder `xcodebuild test -enableCodeCoverage YES -derivedDataPath <folder>` leaves, or the folder right above it; or the export `swift test --enable-code-coverage` writes (`swift test --show-codecov-path` names it); or an LCOV file | by its file and line range: the share of the outcomes of the branches on its lines that happened when the report has LCOV branch records there, otherwise the share of its executable lines that ran. A file the reports list with no executable line in the function's range scores 0%. A property whose value holds a closure is scored by the lines of its closures: see [Swift properties](#swift-properties). |

For Jest, pass the `lcov.info` that `jest --coverage` writes in its `coverageDirectory`: by default, `coverage/` inside the folder Jest's `rootDir` names. Jest names each file relative to the folder it ran in, so run Jest and dreck in the package's own folder. In a repository with several packages, run them once per package, each time with that package's report: from the repository's root, files with the same path in two packages, such as `src/main.ts`, cannot be told apart. The `coverage/` folder can be passed instead of the file: the other reports Jest writes there by default change no score. If `cobertura` was added to Jest's reporters, pass the file: a Cobertura report in the folder wins over it, and some functions would score differently, since Jest's leaves out some branches, adds some lines and does not say which branches have a single outcome. With `coverageProvider: 'v8'` its branches do not tell what they are, and it lists only the functions with a name: a constant or field that is just a function, `const next = (n) => n + 1`, scores by its calls and its lines, as in the LCOV report, and one that holds a function, `memo((n) => n + 1)`, prints `-` unless the code that creates it never ran.

Jest records a default value (`now = new Date()`) as a branch with a single outcome, which happens only when a call leaves the argument out. For JavaScript and TypeScript, dreck does not count such branches, so a function whose every call passed the argument is not marked down; the cost is that a default value no test uses does not show in the coverage. For the other languages they count.

For an Angular project whose `test` target in `angular.json` uses the `@angular/build:karma` builder, add `{ type: 'lcovonly' }` to the `reporters` of `coverageReporter` in its `karma.conf.js`: the file Angular generates (`ng generate config karma`) asks only for an HTML report and a summary, neither of which dreck reads. `ng test --code-coverage --watch=false` then writes `lcov.info` in the folder that `dir` and `subdir` of `coverageReporter` name, `coverage/<project>/` in the generated file. Karma names each file relative to the folder `ng test` ran in, so run dreck there.

In a Karma report an `if` without an `else` is also a branch with a single outcome: how often it was entered, not how often it was skipped. dreck finds these `if`s in the source and counts each as two outcomes, as Jest does. The `if` counts as skipped when its line ran more often than it was entered, so a function whose only branch is an `if` that was always skipped, or always entered, scores 50%. Whether it was skipped is worked out, not recorded, and can be wrong:

- When the condition throws, the `if` looks skipped.
- When other code on the line runs more often, the `if` looks skipped too: a field on one line, `discard = () => { if (!this.saving()) this.emit(); }`, reads 100% even when the `if` was entered on every call, because creating the field also runs the line.
- When another branch of one outcome starts on the line of such an `if` (a default value, a `switch` with one label, or an `if` with one of the Istanbul comments below), the two cannot be told apart, and none of the function's branches of one outcome count.
- When the report has no branch with two outcomes in the file and counts every line of it up to the last one it records, as in a short file with a statement on each line but those of a closing `}` at its end, dreck takes the file for one V8 measured (below), and an `if` in it does not count.

An `if` right after an Istanbul comment that leaves an outcome out, `/* istanbul ignore else */` or `/* istanbul ignore if */`, has a single outcome because its author asked for it, with Jest too. dreck does not count it. Two cases go wrong:

- When the comment follows a function's `{` on the same line, TypeScript drops it as it compiles, so Istanbul never sees it; dreck still does, and leaves the `if` out of a Karma report.
- When `/* istanbul ignore next */` leaves a ternary, an `&&` or a `switch` one outcome on the line of an `if` without an `else`, that outcome can be taken for the `if`, with Jest too, and count as two.

The calls an LCOV report, or Jest's Cobertura one, lists for each function correct two readings in JavaScript and TypeScript:

- A function that was never called scores 0%, even when its first line ran without a call, as that of an exported `function` does when the file loads.
- An empty function that was called, such as `ngOnInit() {}`, scores 100%, though the report holds no line for it. One with a default value still scores 0% when nothing else is recorded for it.

Calls are matched by line. So when functions share a line and one of them was called, one that was not is still scored by its branches or lines, and can read above 0%; an empty one that was called reads 0%. When the report's list of functions and its list of calls do not line up, dreck ignores the calls of that file.

Jest with `coverageProvider: 'v8'` lists only the functions with a name, but its report holds a branch for each one that ran. A block of code that ran has a branch too, so a `function` never called is scored by its lines when it shares one with a loop outside it.

Node's own test runner (`node --test --experimental-test-coverage --test-reporter=lcov`) measures with V8: every branch in its report has a single outcome, and is a function that ran or a block of code, not an outcome of an `if`. An `if` can have no branch at all, as when it was always entered and the code after it ran too. So dreck scores a function that was called by its lines, and one whose only `if` was never skipped can read 100%. It tells such a report by its branches of one outcome and its count of lines, which takes in every line of the file; Jest's with `coverageProvider: 'v8'` is told the same way. The runner marks a line as not run only when the whole line belongs to code that never ran, so an `if (x) return 1;` on one line counts as run once its condition is checked. A function that was never called scores 0% here too, unless it shares a line with one that was (of `export const pair = () => 1, twin = () => 2;` with only `pair` called, both read 100%).

A report is told by its content, not its name:

- XML whose root is `coverage` is a Cobertura report. Each file it names is kept under its path relative to the current directory (a relative path in the report is kept as written); a file outside the current directory, such as the F# core library's sources, and a Windows path with a drive are left out.
- XML whose root is `report` is a JaCoCo or Kover report.
- Text with an `SF:` record is LCOV.
- JSON whose `type` is `llvm.coverage.json.export` is an llvm-cov export, as `swift test --enable-code-coverage` writes; it is read without `xcrun`.
- A folder holding `Build/ProfileData/<device>/*.profdata`, or one folder above such a folder, is Xcode derived data. It is not searched for other reports (its package checkouts hold report-like fixtures): each profile is converted in memory with `xcrun llvm-cov export` against the test bundles and apps built beside it in `Build/Products`, with `xcrun lipo` choosing each binary's architecture. This needs macOS with Xcode; it starts no test run and writes no file.

In a folder, files that are no report are skipped quietly. Methods of one class add up across reports, and a file reached twice, as a folder and by name, is read once. The line counts of derived data and exports, and the calls of each function they list, add up, whatever the order the paths are given in, so a line is covered when any of them covered it; only the selected files are kept from them. Cobertura reports merge line by line: a line is covered when any report covered it, and its conditions keep the highest counts any report gives, whatever the order the reports are read in. Of two LCOV records of one file, the last read wins. Counts from derived data or an export are kept under each file's absolute path, so they replace only an LCOV record written under that same absolute path; an LCOV record that names the file otherwise stays beside them, and one that names it as dreck prints it, relative to the current directory, is found before them. A Cobertura record, kept under the file's path relative to the current directory, replaces an LCOV record written under that same path, so for one file Cobertura wins over LCOV.

A report path is matched to a source file by path, not by name alone: an exact path wins (as written, absolute, or without a leading `src/`); otherwise a report path that ends with the source's path wins, the one with the fewest extra folders, and two equally close match nothing; otherwise a report path that is a shorter tail of the source's path matches when no other source file ends with it. A report path never goes to a shorter source path when a longer source file matches it better, so `b/main.swift` does not take the record of `a/b/main.swift`.

Which functions get a number:

- Once a report holds one of a language's classes or files, every function of that language gets coverage and CRAP: a function the reports leave out scores 0%, so it sorts with the other scores instead of sinking among the unscored. The exception is a [property that holds a function](#properties-that-hold-a-function) when they do not tell whether that function ran: it prints `-`.
- A language none of whose classes or files is in a given report prints `-`, with one hint on standard error naming the reports to pass for it.
- Without `--coverage-report`, every function prints `-` and no hint is printed: that is the ordinary complexity-only run.

#### Properties that hold a function

One rule holds in every language for a property, field, constant or value that holds a function: its coverage is that of the function in it, not that of loading the file or creating the object. The reports differ, so what each language can read does too:

- F#: the methods the compiler makes for the functions in the value, as [F# values](#f-values) says.
- JavaScript and TypeScript: the calls, the branches and the lines of its functions, as [JavaScript and TypeScript values](#javascript-and-typescript-values) says.
- Kotlin: the methods of its lambdas, as [Kotlin properties](#kotlin-properties) says.
- Swift: the calls and the lines of its closures, as [Swift properties](#swift-properties) says.

Where the reports cannot tell whether the function ran, the property, field, constant or value prints `-`.

In F#, JavaScript and TypeScript, a function without a branch counts too: when one function of a value has a branch that counts and another has none, the one without counts as one more outcome, covered by the share of its lines that ran: with Jest, a constant whose `list: (n) => (n ? 1 : 2)` went both ways and whose `edit: (x) => { save(x); }`, on the next line, was never called reads 2 of 3, 66.7%. The cost is that many small tested functions raise the number of a value that also holds an untested complicated one.

#### F# values

The compiler makes a method for each lambda and each `let` function in a value, and for each member of an object expression, in a class named after the line the function opens on (`names@12`). A value that is just a lambda, also in parentheses or with a type annotation, is a method itself unless it is `mutable`, whatever name the compiler gives it (`op_PlusDot` for `(+.)`). The methods made for a function and for what is inside it, such as a nested lambda or each step of an `async` or a `task`, count together, as one function. Each member of an object expression is a function of its own, unless the object is inside one; one the report leaves out, such as a member with `ExcludeFromCodeCoverage`, does not count. A value's coverage is that of its functions, added up, each method with its own lines: the share of their conditions that happened when they have any, a function without one counting [as above](#properties-that-hold-a-function), otherwise the share of their lines that ran. The lines that only create the value do not count: `let next = hold (fun x -> x + 1)` reads 0% when its lambda never ran, though its line ran when the file was loaded.

The value prints `-` when code in it ran and the report does not tell whether that was the function's:

- the compiler put the lambda's code into the code around it, as with `Option.map (fun x -> x + 1) found`, or compiled none, as in a quotation;
- the function shares a line of its code with a `lazy`, a computation expression (`async`, `seq` or any other) or a list or array with a `yield!` of its own, that is not inside a function of the value, whether around it (`async { return hold (fun x -> x + 1) }`) or beside it (`catch (async { return 1 }) (fun e -> 0)`): the compiler names the methods of both alike. A function whose code is all on other lines keeps its number;
- the report is Coverlet's (`--collect "XPlat Code Coverage"`), which gives a line the hits of all the code on it. Only the lines between the one where a function opens and the one where it closes are its own, so a function without such a line prints `-` once the value is created, unless it has conditions and none happened, which scores 0%, or the value is itself the method, which nothing creates. The Microsoft collector (`--collect "Code Coverage;Format=cobertura"`) counts each method apart, so prefer it. dreck takes a Cobertura report with a `sources` element for one like Coverlet's, since the Microsoft collector writes none;
- the report lists no methods, as an LCOV file.

It also prints `-` when the reports cover F# and leave out its whole file.

Four numbers can still mislead:

- functions of a value that share lines count as one when the lines of one are all among the other's: with `pick (fun x -> x) (fun y ->`, and the second's code on the next line, a branch that went both ways in one gives 100%, though the other never ran;
- when a value holds several functions and the compiler put one into the code around it, the Microsoft collector's report does not show it, and the value scores by the others;
- in Coverlet's report, the line a function closes on reads as covered once another of its lines ran, also when it is a `with` handler that was never reached;
- two values on one line, joined by `;;`, share the methods of both.

#### JavaScript and TypeScript values

The coverage of a constant or field that holds a function is that of the outermost functions in its value, the methods of an object or a class in it included, each with all it holds. It is worked out as for any function, by the outcomes of their branches, a function without one counting [as above](#properties-that-hold-a-function), or by their lines when none has a branch that counts. In one never called, no line ran and no outcome happened.

The functions add up, each with its own lines, so the line of `}, (a, b) => {`, where one closes and the next opens, counts in both when the report has it. The line a function opens on also creates it, so it ran when the report lists a call of a function there; it counts when the report has that line, or when the function has no other, as an empty one.

What only creates the value does not count: in `const next = memo((n) => n + 1)` the line runs when the file loads, and `next` reads 0% until its function is called. Nor does any branch on the line where one of the creating code starts, the function's own included: `ready ? (n) => (n ? 1 : 2) : null` reads 100% once the function was called, whichever way it went.

The value prints `-` when the report does not tell whether one of its functions was called, unless the code that creates it never ran, which scores 0%:

- it is an LCOV file that lists no functions, or whose lists of functions and calls do not line up, and it has no line strictly between the function's first and last. When it has one, those lines tell: the function was called if any of them ran;
- it lists fewer functions on a line than open there, as Node's runner does with the last field of a class no test creates, and Istanbul with a function under `/* istanbul ignore next */`;
- it is a report of Jest with `coverageProvider: 'v8'`, which leaves out a function without a name, such as the one in `memo((n) => n + 1)`. The branch it holds for each function that ran tells instead. But when the function opens on the first line of the file, or on the second when the first is empty, the only branch there may be the file's, and when the creating code has a branch of its own around that line, as in `memo(this.flag ? () => 1 : () => 2)`, the branch may be that one's.

In a file the reports leave out, the value scores 0%, as any function: Jest, Karma and Node's runner leave out only the files no test loaded, unless they are told to.

Three numbers can still mislead:

- with an LCOV file that lists no functions, a function that ran reads 0% when all the lines between its first and last belong to functions inside it that did not, as in a factory;
- functions that open on one line cannot be told apart, so each has that line covered when any of them was called, in this value or beside it, and a branch there counts for both;
- with `coverageProvider: 'v8'`, a function without a name that opens on the line of a loop outside it, `for (…) { … } const next = memo(() => 1)`, reads as called once the loop ran.

#### Kotlin properties

A property that holds a function is found by the methods of the lambdas in its value: `name$lambda$…`, or `name_delegate$lambda$…` when it is delegated. When the report has none, or cannot tell running a lambda from creating it, nothing says whether the property ran, so it prints `-`, not 0%. That happens when:

- the compiler puts the lambda's code in the constructor or the file's initializer, as with `let`, `run` or `map`, or in a class of its own, as with an anonymous object, a `suspend` lambda or, before Kotlin 2.0, most lambdas;
- the report is Kover's, which counts each line for one method only, and the lambda has code on the line it opens on, as in `val double = hold { it * 2 }` or `val names by lazy { … }`. When the line counts for the getter or the constructor, a one-line lambda has no method in the report. When it counts for the lambda, "covered" may only mean that the property was created, though one never covered scores 0%. JaCoCo's report tells these apart;
- the property is in the `companion object` of a class, whose lambdas go to that class, or its name is in backticks;
- a function of its class has the same name, unless the property is delegated.

Under Kover, two shapes can still read as covered though their lambda never ran: a lambda inside an inlined one (`run {`, then `hold { 1 } }` on the next line), and one with code on its closing line and more of the value after it (`sequence.map {`, then `it * 2 }.take(3)`).

When the lambdas of two declarations get the same names in the compiled class, dreck cannot tell them apart, and one can show the other's coverage: a property of a class and one of the same name in its companion object, for example.

#### Swift properties

LLVM's reports list each closure as a function of its own, with its calls. So a property whose value holds a closure is scored by the lines of its closures alone: the line a closure opens on ran when the closure was called, its other lines ran as the report counts them, and none did in a closure never called. The closures add up, each with its own lines, so a line two of them share, as in `} onError: { … }`, counts once for each. The lines that only create the value do not count. A `willSet` or `didSet` beside such a value counts as a closure does; a property with one of these and no closure in its value is scored by its lines, as any function.

The property prints `-` when the reports cover Swift and do not list every one of its closures and observers, as when:

- the report lists no functions: a Cobertura report, or one `llvm-cov export` wrote with `-skip-functions`. When the counts of several reports of derived data or exports add up and one of them lists no functions for a file, the file's properties that hold a closure print `-` too, since the others cannot tell what ran there;
- a macro takes the closure or rewrites the property: `#Predicate<Int> { $0 > 1 }`, `@Entry`, `@TaskLocal`, an observer in an `@Observable` class, or `@State private var` with an SDK where `State` is a macro, as in macOS 27's;
- one declaration holds several properties with closures of one type: the compiler lists only the first;
- the property was not compiled, as under an `#if` for another system;
- the reports leave out its whole file, as LLVM does with a file of `@Entry` properties alone.

Lines can still mislead:

- closures that open on one line cannot be told apart, so each has its opening line covered when any of them was called. The other closure can be anywhere on the line: in the same property (`pick({ 1 }, { 2 })` reads 100% with only the first called), in another property, in a function beside it, in an argument, or nested in the first. It can also hide that the report leaves one out;
- a branch on one line reads as covered whichever way it went, as in any Swift function: `{ ready ? 1 : 2 }` reads 100% once called;
- a ternary, `&&` or `||` after a closure's closing brace, on the same line, makes that line read as covered when the closure was called, even if it returned before it;
- an observer on the line of a property with no closure in its value, `var count = 1 { didSet { … } }`, reads 100% once the property is created.

### Reading the report from an agent

A project whose agents run dreck can paste this paragraph into its `AGENTS.md`:

> dreck prints one line per function, worst first: `crap <crap>  cc <complexity>  cov <coverage>  <file>:<start>-<end>  <name>`. `-` for `crap` and `cov` means the function is unscored: no coverage report was given, none covers its language (a hint on standard error says so), or it is a property that holds a function and the report does not tell whether that function ran; those lines follow the scored ones, most complex first. `cov 0.0%` means the reports cover the function's language but not the function. The file is relative to the folder dreck ran in, not to the repository root. Cite a function by its location, not by its name: two functions can share a name. `No source files to analyze.` means nothing was selected; with `--changed-functions`, that the working tree holds no uncommitted change in the folder. dreck writes no file.

### What is skipped

Folders `.git`, `.hg`, `.svn`, `.idea` and `.vscode` are never scanned.

For F#, `.fs` and `.fsx` files are read (not `.fsi` signatures), and these are skipped at any depth below the scanned folder: .NET build output in `bin` and `obj` folders; test code in folders named `test` or `tests`, or whose name ends in `.Test` or `.Tests` (`Demo.Tests/`). A file or folder named as an argument is scored even so: `dreck Demo/test` scores test code. The scanned folder's own name never causes a skip, so a project checked out in a folder called `test` or `bin` is scanned.

For JavaScript and TypeScript, these are skipped at any depth below the scanned folder: dependencies and tool output in `node_modules`, `dist`, `coverage`, `.angular`, `build`, `out` and `vendor` folders; test code in folders named `test`, `tests`, `__tests__` or `__mocks__`; test files, whose name ends in `.spec` or `.test` before the extension (`orders.spec.ts`); and declaration files (`.d.ts`, `.d.mts`, `.d.cts`), which hold no code. A folder named as an argument is scored even so: `dreck api/test` scores test code; inside it, test files and declaration files are still skipped unless they are named themselves. The scanned folder's own name never causes a skip. A Node package's scripts in a `bin` folder are not scanned either, as the last paragraph of this section says; name the folder to score them.

For Swift, these are skipped at any depth below the scanned folder: tool output and checkouts in `.build`, `DerivedData`, `Pods` and `Carthage` folders; any folder or file whose name ends in `Tests` or `Tests.swift` (`Tests/`, `AppTests/`, `AppUITests/`, `BoardTests.swift`); and the package manifest, `Package.swift`. A file or folder named as an argument is scored even so: `dreck AppTests` scores test code, and a named `Package.swift` is scored. The scanned folder's own name never causes a skip.

For Kotlin, only `.kt` files are read (not `.kts` scripts), and these are skipped: `build` folders above `src/` (a package folder called `build` inside `src/` is scored); `.gradle` folders at any depth below the scanned folder; any source set under `src/` whose name contains "test" (`test`, `androidTest`, `commonTest`, `testFixtures`); files ending in `Test.kt`, `Tests.kt` or `Spec.kt`. Scoring `src` still skips its test source sets, but a test file or test folder named as an argument (`src/test`) is scored; inside a named folder, files ending in `Test.kt`, `Tests.kt` or `Spec.kt` are still skipped unless they are named themselves. The scanned folder's own name never causes a skip: a project checked out in a folder called `build` is scanned. Run dreck from the module or project root, not from inside a source set: scanning `src/main` directly, a package folder called `build` is taken for build output and skipped.

A folder below the scanned folder that holds no project source of any language is never entered, whichever language names it: `.build`, `DerivedData`, `Pods` and `Carthage` (Swift), `.gradle` (Kotlin), `bin` and `obj` (F#), `node_modules` and `.angular` (JavaScript and TypeScript). This holds for every language's files: a Kotlin or F# file inside a SwiftPM checkout in `.build` is not scored, and a source folder of any language that has one of these names, such as a package folder called `bin` or `obj`, is left out with everything in it. Any other folder is left out of the walk only when every language skips it; a file inside it is still skipped by its own language's rules.

### Standard error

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

## What F# counts

A function is a `let` function at module or type level, a member, an active pattern (named by its pattern text, `|Even|Odd|`), or a value at module or type level that is a lambda (`fun …` or `function …`) or an object expression, or contains one at any depth, named after it: `let handler = fun …`, `let names = List.map (fun x -> …)`, `let routes = [ "/", (fun ctx -> …) ]`. Its complexity counts every decision in the value, those of an object expression's members included. A function, lambda or object expression inside another function stays part of it.

In a block that no function contains, such as a `do`, `if`, `match`, `try`, `for` or `while` of a module or a type, a `let` function (`let check x = …`) is scored. A value declared there is a local variable and is not, even when it is a lambda (`let check = fun x -> …`), but the `let` functions and the members of an object expression inside that value are, each on its own line.

These are not scored either: a value that contains no lambda or object expression, such as `List.map id` or a composition of named functions; a value that takes its parts by name (`let a, b = …`); and a `member val`. Nor is a `let` with arguments whose name starts with a capital letter: `let Some y = opt` takes a union case apart, and `let Validate x = …` is read the same way. Without arguments, such a name is scored like any other: `let Handler = fun x -> x`. When a value or `let` is left out for any of these reasons, the `let` functions and the members of an object expression inside it are scored, each on its own line.

Its complexity is 1, plus one for each `if`, `elif`, `for` (also `for … ->`), `while`, `when` guard on an arm, `&&` and `||`; one for each arm of a `match`, `match!` or `function` that has two or more, the catch-all `_` included; and one for each handler of `try … with`. A `match` with a single arm, such as `match wrapped with | Wrapper v -> v`, unwraps a value and adds nothing, though a `when` guard on that arm still adds one. Arms on one line count as arms on their own lines do. An `if … else` adds one for the `if` and nothing for the `else`, so a `match` with two arms adds 2 where the same choice written as `if … else` adds 1. `let!` and combinators such as `Option.map` add nothing.

## What JavaScript and TypeScript count

A function is a `function` declaration with a name, generators included; a method with a body in a class, also a constructor, a getter, a setter or a static method; or a class field, or a `const`, `let` or `var` at the top of the file or of a `namespace`, whose value is a function or contains one at any depth, named after it: `const double = (n) => n * 2`, `total = computed(() => …)`, `const routes = [{ canActivate: [() => …] }]`. A method's name is printed without its class, and a constructor prints as `constructor`. Everything inside a function stays part of it: a callback, a nested function, a method of an object literal, a class. So a field or constant is one function whatever its value holds, and its complexity counts every decision in it. A function inside a class does not count for this: when the value is a class or only holds one (`const Box = class { … }`, `mixin(class { … })`), the methods and fields of the class are read as those of any class, not the constant or field around it. When the value also holds a function outside the class (`mixin(() => …, class { … })`), all of it is one function, the class included. A decorator on a field is part of the field, but a function in the decorator alone does not make the field a function: `@Input({ transform: (v) => v ?? 0 }) value = 0` is not scored. In JavaScript a decorator above a method is part of the method, so its lines and decisions, those of a function passed to it included, count in the method; in TypeScript they do not.

Not scored are overload signatures, abstract methods and interface members, which have no body; a field or constant whose value contains no function, or one that takes its value apart (`const { a, b } = …`); a constant inside a block such as an `if` at the top of the file; and a function bound to no name of its own: one passed to a decorator or to a call at the top of the file (an Express route's handler), an anonymous `export default function () { … }`, or one assigned to `module.exports` or `exports.x`.

Its complexity is 1, plus one for each `if`, `for`, `for … in`, `for … of`, `while`, `do … while`, `catch`, ternary `? :`, `&&`, `||`, `??` and optional chaining `?.` (`a?.b`, `a?.[0]`, `a?.()`), also inside JSX; and one for each `case` label of a `switch`, `default` included (`case 1: case 2:` counts twice). `&&=`, `||=`, `??=` and conditional types (`T extends U ? A : B`) add nothing. An `if … else` adds one for the `if` and nothing for the `else`, so a `switch` with one case and a `default` adds 2 where the same choice written as `if … else` adds 1.

## What Kotlin counts

A function is a `fun` with a body, block or expression, that is not inside another function, a lambda or an anonymous object; a local function, lambda or anonymous object stays part of the function around it. A property at the top of a file or in a class or object is a function too, named after it, when its initializer or delegate is a lambda, an anonymous function (`fun(x) = …`) or an anonymous object (`object : … { … }`), or contains one at any depth: `val handler = { … }`, `val appModule = module { single { … } }`, `val names by lazy { … }`, `val total = MutableStateFlow(items?.map { … })`. All its value holds is part of it, and its complexity counts every decision in the declaration.

Not scored are constructors, `init` blocks, property accessors and abstract functions; a property whose value contains no function, also when its getter or an annotation does; one that takes its value apart (`val (a, b) = …`), and a constructor parameter, whatever its default value. In an `init` block, a secondary constructor or an accessor, a `val` is a local variable and is not scored, even when it is a lambda, but a named `fun` there is, on its own line. So is one inside the value of a property that is not scored.

Its complexity is 1, plus one for each `if`, `for`, `while`, `do … while`, `catch`, `&&`, `||`, `?:` and `?.`, and one for each `when` arm, `else` included. An `if … else` adds one for the `if` and nothing for the `else`, so a `when` with one arm and an `else` adds 2 where the same choice written as `if … else` adds 1.

## What Swift counts

A function is a `func`, an `init`, a `deinit` or a `subscript` with a body, or a property with a body: a computed property (its getter and setter are one function), a property with `willSet` or `didSet`, or a property whose value is a closure or contains one at any depth: `lazy var cache = { … }()`, `let labels = items.map { $0.label }`, `let queue = Queue(jobs: [Job(run: { … })])`. The complexity of such a property counts every decision in its declaration. A closure in an attribute alone does not make the property a function: `@Wrapper(transform: { … }) var x = 0` is not scored. Neither is a property that takes its value apart (`let (a, b) = …`), nor one inside a block at the top of a file, such as an `if` or a `for`, which is a local variable. When one declaration holds several properties (`let a = 1, b = { … }`), it is one function, named after the first that has a closure or a body. The name printed is the function's or the property's, or `init`, `deinit` or `subscript`. A function, closure or type inside another function stays part of it. Protocol requirements, which have no body, are not scored.

Its complexity is 1, plus one for each `if`, `guard`, `for`, `while`, `repeat … while`, `catch`, `&&`, `||`, `??`, ternary `? :` and optional chaining `?.`; one for each `switch` case, `default` included (`case .a, .b:` counts once); one for each comma between the conditions of an `if`, `guard` or `while`; and one for each `where` on a `for`, a `case` or a `catch`. `try?`, `as?` and `init?` add nothing. An `if … else` adds one for the `if` and nothing for the `else`, so a `switch` with one case and a `default` adds 2 where the same choice written as `if … else` adds 1.

## Adding a language

A language is one file, `src/dreck/languages/<language>.py`, exposing `SPEC`, a `LanguageSpec` (`src/dreck/spec.py`), and its tests. No list names the languages: dreck finds every module in that folder, so the new file is all it takes for `dreck --help` to list the language and for its files to be scored. The spec answers:

- `name`: the language as the help and the hints print it (`F#`).
- `extensions`: the file extensions it reads (`.fs`, `.fsx`).
- `skips`: whether a file or folder below the scanned folder is left out (test code, build output, dependencies). It gets the path starting with the scanned folder's own name, which is context only, never a reason to skip.
- `prunes` (optional): folders that hold no project source of any language, such as the language's build output or dependency checkouts. The walk enters none of them below the scanned folder, for every language, so name only folders no language keeps code in.
- `functions`: the functions of one file, given its text and its path as the report prints it, each with its name, complexity and lines (and, for `by_file_lines_and_blocks`, its `blocks`: the first and last line of each closure and observer of a property whose value holds a closure, the first being the line of its brace; for `by_file_lines_and_methods`, the same of each function in a value, with the first line of its code, and with `shared_lines`, the lines with other code the compiler names alike, and `is_just_a_lambda`, true for a value with nothing around its lambda; for `BY_FILE_OUTCOMES_AND_CALLS`, the first and last line of each outermost function in a value, and `is_just_a_lambda`; and, only for `BY_JVM_CLASS`, its `jvm_class`, and `named_by_lambdas`, true for a function a report can name only by the lambdas in it, which prints `-` instead of 0% when the report names none of them, and, only beside that one, `shares_creation_line`, true when one of those lambdas has code on the line that creates it, which makes it print `-` when only a report without method lines, as Kover's, says it is covered; and, only for `BY_FILE_OUTCOMES_AND_CALLS`, its `landmarks`: a `Landmarks` with `plain_ifs`, the lines where each `if` without an `else` starts, except one whose author asked to leave an outcome out; `single_outcomes`, those of that one and of each other branch any report gives a single outcome, such as a default value; `file_start`, the line where a V8 report puts the branch of the file itself, 1 unless given; and `creation_branches`, the first and last line of each branch of a value outside its `blocks`; when a line is in both `plain_ifs` and `single_outcomes`, as when a default value starts on the line of an `if`, and the report gives a branch there a single outcome, no branch of a single outcome counts in the function), and whether the grammar could not fully parse the file. `src/dreck/treesitter.py` parses with the language pack's grammar and counts complexity from a decision test.
- `reports`: in words, the reports to pass for the language, for its hint.
- `lookup`: how its functions are found in the reports: `BY_FILE_LINES` for a report by file and line, `BY_FILE_OUTCOMES_AND_CALLS` for the same, leaving out the branches an LCOV report gives a single outcome except each `if` without an `else`, and scoring 0% a function the report lists with no call, and one with `blocks` by the code in them, or `-` when the report does not tell whether they were called, `by_file_lines_and_blocks(is_block)` for the same as `BY_FILE_LINES`, but scoring a function with `blocks` by the lines inside them, or `-` when the report does not list every one, where `is_block` tells from a name in the report whether it is a block's, `by_file_lines_and_methods(origins)` for a function with `blocks` scored by the methods a Cobertura report lists for them, or `-` when they do not tell whether it ran, where `origins` tells from a method's class and name the line of the function it was made for and whether it is the value itself, `BY_JVM_CLASS` for one by JVM class and method (`src/dreck/coverage.py`). When the reports cannot tell whether a function ran, a lookup answers `CANNOT_TELL` and the function prints `-`; `None`, for one the reports leave out, prints 0%. `coverage.py` tells the formats apart, merges the reports and matches their files to the sources; how an LCOV record is read, and how a function is scored from what only LCOV tells, is in `src/dreck/lcov.py`, how one is scored from its methods in a Cobertura report is in `src/dreck/methods.py`, and llvm-cov's counts are read in `src/dreck/llvm.py`. A report format dreck does not read yet is added to `coverage.py`, or read in a module of its own that `coverage.py` calls, named after the format, not the language.

The engine, `src/dreck/*.py`, names no language: `tests/test_engine.py` fails when an engine module names one, its module or one of its extensions below its first-line origin comment. `tests/test_scoring.py` runs once for each language dreck finds, to check that a function scores the same with `--changed` as in a full run, so a new language also adds a project to its `PROJECTS`: a few files, a report of them and a report of another project. The README's sections on what is skipped, what each language counts and its reports change in the same change.

## Credits

dreck is cut from [crapper](https://github.com/felipearpa/crapper), a fork of [unclebob/crapper](https://github.com/unclebob/crapper) by Robert C. Martin, released under the 0BSD licence: the CRAP formula and its rounding (`crap.py`), the coverage rule (`scoring.py`), the report format detection, the Cobertura, JaCoCo and Kover readers, the matching of report paths to source files and the lookups by JVM class and by file and line range (`coverage.py`, `lines.py`), the LCOV reader (`lcov.py`), the conversion of Xcode derived data and the reading of llvm-cov exports (`llvm.py`), the data types (`model.py`), the `complexity` helper (`treesitter.py`) and the F#, JavaScript and TypeScript, Kotlin and Swift readers (`languages/fsharp.py`, `languages/typescript.py`, `languages/kotlin.py`, `languages/swift.py`) are copied or adapted from it, and the F#, JavaScript and TypeScript skip rules are written from its rules. Its shape comes from [doppel](https://github.com/felipearpa/doppel): the language specs and their discovery (`spec.py`, `discover.py`), the tree-sitter helpers (`treesitter.py`), the reading of files and the printing of paths (`scan.py`, `paths.py`), the command line (`cli.py`), what git reports as changed (`changed.py`) and the Kotlin and Swift skip rules are copied or adapted from it. doppel took its folder walk, tree-sitter helpers, file reading, command line and git code from [dryer](https://github.com/unclebob/dryer) by Robert C. Martin, also under the 0BSD licence, so those files descend from dryer too. Each copied file names the file it came from, and dryer's beside doppel's where doppel took it from dryer.
