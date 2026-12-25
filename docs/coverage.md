# Coverage reports

dreck starts no test run and finds no report on its own: it reads the reports passed with `--coverage-report`, a file or a folder, relative to the current directory. Pass the reports your test run left after the edits being scored; dreck cannot tell a stale report, and a function whose lines moved since is scored on what the report says.

| Language | Report to pass | How a function is found in it |
|---|---|---|
| F# | the Cobertura reports `dotnet test --collect:"Code Coverage;Format=cobertura"` writes, one per test project (a folder holding them all can be passed) | by its file and line range: the share of the conditions on its lines that happened when the report gives `condition-coverage` there, otherwise the share of its lines that ran. A file the reports list with no line in the function's range scores 0%. A value is scored by the methods compiled for its held functions: see [F# values](#f-values). |
| JavaScript and TypeScript | an LCOV report (`lcov.info`), as Jest, Karma and Node's runner write: see [JavaScript and TypeScript reports](#javascript-and-typescript-reports) | by its file and line range. A function the report lists as never called scores 0%. Otherwise, the share of the outcomes of the branches on its lines that happened (an `if` has two, entered and skipped), leaving out each branch the report gives a single outcome, such as a default value, unless it is an `if` without an `else`; when no branch is left, the share of its lines that ran. A function in a listed file with nothing recorded on its lines scores 100% when it is empty and was called, and 0% otherwise. A value is scored by the code of its held functions: see [JavaScript and TypeScript values](#javascript-and-typescript-values). |
| Kotlin | Kover's XML report (`build/reports/kover/report.xml`), or a JaCoCo XML report | by its JVM class (`pkg.Outer$Inner`, or `pkg.FileKt` and `@file:JvmName` for a top-level function) and its name; the instructions of every method the function compiles into add up: its own, a value-class mangling (`name-<hash>`) and its lambdas, default-argument bridges and `internal` suffixes (`name$…`). Kover writes no line numbers, so overloads share one percentage. A name in backticks, of a package or a class too, is looked up as the compiler writes it. Kover cuts a method's name at a `(`: there `near(two)` is scored by its lambdas and local functions alone, 0% without any, and its method counts for a `near` beside it. A value is found by its lambdas: see [Kotlin values](#kotlin-values). |
| Swift | Xcode derived data: the folder `xcodebuild test -enableCodeCoverage YES -derivedDataPath <folder>` leaves, or the folder right above it; or the export `swift test --enable-code-coverage` writes (`swift test --show-codecov-path` names it); or an LCOV file | by its file and line range: the share of the outcomes of the branches on its lines that happened when the report has LCOV branch records there, otherwise the share of its executable lines that ran. A file the reports list with no executable line in the function's range scores 0%. A value is scored by the lines of its closures, `willSet` and `didSet`: see [Swift values](#swift-values). |

A report is told by its content, not its name:

- XML whose root is `coverage` is a Cobertura report. Each file it names is kept under its path relative to the current directory (a relative path in the report is kept as written); a file outside the current directory, such as the F# core library's sources, and a Windows path with a drive are left out.
- XML whose root is `report` is a JaCoCo or Kover report.
- Text with an `SF:` record is LCOV.
- JSON whose `type` is `llvm.coverage.json.export` is an llvm-cov export, as `swift test --enable-code-coverage` writes; it is read without `xcrun`.
- A folder holding `Build/ProfileData/<device>/*.profdata`, or one folder above such a folder, is Xcode derived data. It is not searched for other reports (its package checkouts hold report-like fixtures): each profile is converted in memory with `xcrun llvm-cov export` against the test bundles and apps built beside it in `Build/Products`, with `xcrun lipo` choosing each binary's architecture. This needs macOS with Xcode; it starts no test run and writes no file.

In a folder, files that are no report are skipped quietly. Methods of one class add up across reports, and a file reached twice, as a folder and by name, is read once. The line counts of derived data and exports, and the calls of each function they list, add up, whatever the order the paths are given in, so a line is covered when any of them covered it; only the selected files are kept from them. Cobertura reports merge line by line: a line is covered when any report covered it, and its conditions keep the highest counts any report gives, whatever the order the reports are read in. Of two LCOV records of one file, the last read wins. Counts from derived data or an export are kept under each file's absolute path, so they replace only an LCOV record written under that same absolute path; an LCOV record that names the file otherwise stays beside them, and one that names it as dreck prints it, relative to the current directory, is found before them. A Cobertura record, kept under the file's path relative to the current directory, replaces an LCOV record written under that same path, so for one file Cobertura wins over LCOV.

A report path is matched to a source file by path, not by name alone: an exact path wins (as written, absolute, or without a leading `src/`); otherwise a report path that ends with the source's path wins, the one with the fewest extra folders, and two equally close match nothing; otherwise a report path that is a shorter tail of the source's path matches when no other source file ends with it. A report path never goes to a shorter source path when a longer source file matches it better, so `b/main.swift` does not take the record of `a/b/main.swift`.

Which functions get a number:

- Once a report holds one of a language's classes or files, every function of that language gets coverage and CRAP: a function the reports leave out scores 0%, so it sorts with the other scores instead of sinking among the unscored. The exception is a [value](#values) when they do not tell whether its held functions ran: it prints `-`.
- A language none of whose classes or files is in a given report prints `-`, with one hint on standard error naming the reports to pass for it.
- Without `--coverage-report`, every function prints `-` and no hint is printed: that is the ordinary complexity-only run.

## Values

A property, field, constant or F# `let` without arguments that holds a function is a *value*. Its *held functions* are the lambdas, closures, local functions and methods in it and, in Swift, its `willSet` and `didSet`; a function inside a held function is part of it. A property with only an observer is no value.

One rule holds in every language: the coverage of a value is that of its held functions, not that of loading the file or creating the object. The reports differ, so what each language can read does too:

- F#: the methods the compiler makes for them, as [F# values](#f-values) says.
- JavaScript and TypeScript: their calls, branches and lines, as [JavaScript and TypeScript values](#javascript-and-typescript-values) says.
- Kotlin: the methods of the lambdas, as [Kotlin values](#kotlin-values) says.
- Swift: the calls and the lines of the closures, `willSet` and `didSet`, as [Swift values](#swift-values) says.

Where the reports cannot tell whether a held function ran, the value prints `-`.

In F#, JavaScript and TypeScript, a held function without a branch counts too: when one of a value has a branch that counts and another has none, the one without counts as one more outcome, covered by the share of its lines that ran: with Jest, a constant whose `list: (n) => (n ? 1 : 2)` went both ways and whose `edit: (x) => { save(x); }`, on the next line, was never called reads 2 of 3, 66.7%. The cost is that many small tested functions raise the number of a value that also holds an untested complicated one.

## F# values

A value here is a `let` without arguments, of a module or a type, that holds a lambda or an object expression. The compiler makes a method for each lambda and each `let` function in it, and for each member of an object expression, in a class named after the line the function opens on (`names@12`). A value set to just a lambda, also in parentheses or with a type annotation, is a method itself unless it is `mutable`, whatever name the compiler gives it (`op_PlusDot` for `(+.)`). The methods made for a function and for what is inside it, such as a nested lambda or each step of an `async` or a `task`, count together, as one held function. Each member of an object expression is a held function of its own, unless the object is inside one; one the report leaves out, such as a member with `ExcludeFromCodeCoverage`, does not count. A value's coverage is that of its held functions, added up, each method with its own lines: the share of their conditions that happened when they have any, a held function without one counting [as above](#values), otherwise the share of their lines that ran. The lines that only create the value do not count: `let next = hold (fun x -> x + 1)` reads 0% when its lambda never ran, though its line ran when the file was loaded.

The value prints `-` when code in it ran and the report does not tell whether that was a held function's:

- the compiler put the lambda's code into the code around it, as with `Option.map (fun x -> x + 1) found`, or compiled none, as in a quotation;
- the held function shares a line of its code with a `lazy`, a computation expression (`async`, `seq` or any other) or a list or array with a `yield!` of its own, that is not inside a held function, whether around it (`async { return hold (fun x -> x + 1) }`) or beside it (`catch (async { return 1 }) (fun e -> 0)`): the compiler names the methods of both alike. A function whose code is all on other lines keeps its number;
- the report is Coverlet's (`--collect "XPlat Code Coverage"`), which gives a line the hits of all the code on it. Only the lines between the one where a function opens and the one where it closes are its own, so a function without such a line prints `-` once the value is created, unless it has conditions and none happened, which scores 0%, or the value is itself the method, which nothing creates. It lists the lines of a function inside a class's `let`, unless `static`, or inside a generic value under the code that creates it, so once created that value prints `-` however long the function is. The Microsoft collector (`--collect "Code Coverage;Format=cobertura"`) counts each method apart, so prefer it. dreck takes a Cobertura report with a `sources` element for one like Coverlet's, since the Microsoft collector writes none;
- the report lists no methods, as an LCOV file.

It also prints `-` when the reports cover F# and leave out its whole file.

Four numbers can still mislead:

- held functions of a value that share lines count as one when the lines of one are all among the other's: with `pick (fun x -> x) (fun y ->`, and the second's code on the next line, a branch that went both ways in one gives 100%, though the other never ran;
- when there are several held functions and the compiler put one into the code around it, the Microsoft collector's report does not show it, and the value scores by the others;
- in Coverlet's report, the line a function closes on reads as covered once another of its lines ran, also when it is a `with` handler that was never reached;
- two values on one line, joined by `;;`, share the methods of both.

## JavaScript and TypeScript reports

For Jest, pass the `lcov.info` that `jest --coverage` writes in its `coverageDirectory`: by default, `coverage/` inside the folder Jest's `rootDir` names. Jest names each file relative to the folder it ran in, so run Jest and dreck in the package's own folder. In a repository with several packages, run them once per package, each time with that package's report: from the repository's root, files with the same path in two packages, such as `src/main.ts`, cannot be told apart. The `coverage/` folder can be passed instead of the file: the other reports Jest writes there by default change no score. If `cobertura` was added to Jest's reporters, pass the file: a Cobertura report in the folder wins over it, and some functions would score differently, since Jest's leaves out some branches, adds some lines and does not say which branches have a single outcome. With `coverageProvider: 'v8'` its branches do not tell what they are, and it lists only the functions with a name: a value set to just a function, `const next = (n) => n + 1`, scores by its calls and its lines, as in the LCOV report, and any other, such as `memo((n) => n + 1)`, prints `-` unless the code that creates it never ran.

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

## JavaScript and TypeScript values

A value here is a constant or a field. Its held functions are the outermost ones in what it is set to, the methods of an object or a class in it included, each with all it holds, and its coverage is theirs. It is worked out as for any function, by the outcomes of their branches, a held function without one counting [as above](#values), or by their lines when none has a branch that counts. In one never called, no line ran and no outcome happened.

The held functions add up, each with its own lines, so the line of `}, (a, b) => {`, where one closes and the next opens, counts in both when the report has it. The line a function opens on also creates it, so it ran when the report lists a call of a function there; it counts when the report has that line, or when the function has no other, as an empty one.

What only creates the value does not count: in `const next = memo((n) => n + 1)` the line runs when the file loads, and `next` reads 0% until its function is called. Nor does any branch on the line where one of the creating code starts, the function's own included: `ready ? (n) => (n ? 1 : 2) : null` reads 100% once the function was called, whichever way it went.

The value prints `-` when the report does not tell whether one of its held functions was called, unless the code that creates it never ran, which scores 0%:

- it is an LCOV file that lists no functions, or whose lists of functions and calls do not line up, and it has no line strictly between the function's first and last. When it has one, those lines tell: the function was called if any of them ran;
- it lists fewer functions on a line than open there, as Node's runner does with the last field of a class no test creates, and Istanbul with a function under `/* istanbul ignore next */`;
- it is a report of Jest with `coverageProvider: 'v8'`, which leaves out a function without a name, such as the one in `memo((n) => n + 1)`. The branch it holds for each function that ran tells instead. But when the function opens on the first line of the file, or on the second when the first is empty, the only branch there may be the file's, and when the creating code has a branch of its own around that line, as in `memo(this.flag ? () => 1 : () => 2)`, the branch may be that one's.

In a file the reports leave out, the value scores 0%, as any function: Jest, Karma and Node's runner leave out only the files no test loaded, unless they are told to.

Three numbers can still mislead:

- with an LCOV file that lists no functions, a held function that ran reads 0% when all the lines between its first and last belong to functions inside it that did not, as in a factory;
- functions that open on one line cannot be told apart, so each has that line covered when any of them was called, in this value or beside it, and a branch there counts for both;
- with `coverageProvider: 'v8'`, a function without a name that opens on the line of a loop outside it, `for (…) { … } const next = memo(() => 1)`, reads as called once the loop ran.

## Kotlin values

A value here is a property, found by the methods of the lambdas in its initializer or delegate, an anonymous function among them: `name$lambda$…`, or `name_delegate$lambda$…` when it is delegated. When the report has none, or cannot tell running a lambda from creating it, nothing says whether they ran, so the value prints `-`, not 0%. That happens when:

- the compiler puts the lambda's code in the constructor or the file's initializer, as with `let`, `run` or `map`, or in a class of its own, as with an anonymous object, a `suspend` lambda or, before Kotlin 2.0, most lambdas;
- the report is Kover's, which counts each line for one method only, and the lambda has code on the line it opens on, as in `val double = hold { it * 2 }` or `val names by lazy { … }`. When the line counts for the getter or the constructor, a one-line lambda has no method in the report. When it counts for the lambda, "covered" may only mean that the property was created, though one never covered scores 0%. JaCoCo's report tells these apart;
- the property is in the `companion object` of a class, whose lambdas go to that class;
- a function of its class has the same name, unless the property is delegated.

Under Kover, two shapes can still read as covered though their lambda never ran: a lambda inside an inlined one (`run {`, then `hold { 1 } }` on the next line), and one with code on its closing line and more of the initializer after it (`sequence.map {`, then `it * 2 }.take(3)`).

When the methods made for two declarations get the same names in the compiled class, dreck cannot tell them apart, and one can show the other's coverage: a property of a class and one of the same name in its companion object, for example, or `` `my name` `` and `my_name` in one class when either holds a lambda or a local function, or `my_name` has a default argument. A function `my` also counts the method of a `` `my-name` `` beside it, which looks like a value-class form of its own (`my-<hash>`).

## Swift values

A value here is a property whose initializer contains a closure. LLVM's reports list each closure as a function of its own, with its calls. So a value is scored by the lines of its closures, `willSet` and `didSet` alone: the line a closure opens on ran when the closure was called, its other lines ran as the report counts them, and none did in a closure never called. The closures add up, each with its own lines, so a line two of them share, as in `} onError: { … }`, counts once for each. The lines that only create the value do not count. A `willSet` or `didSet` of such a property is a held function too, and counts as a closure does; a property with one of these and no closure in its initializer is no value: it is scored by its lines, as any function.

The value prints `-` when the reports cover Swift and do not list every one of its closures and observers, as when:

- the report lists no functions: a Cobertura report, or one `llvm-cov export` wrote with `-skip-functions`. When the counts of several reports of derived data or exports add up and one of them lists no functions for a file, the file's values print `-` too, since the others cannot tell what ran there;
- a macro takes the closure or rewrites the property: `#Predicate<Int> { $0 > 1 }`, `@Entry`, `@TaskLocal`, an observer in an `@Observable` class, or `@State private var` with an SDK where `State` is a macro, as in macOS 27's;
- one declaration holds several properties with closures of one type: the compiler lists only the first;
- the property was not compiled, as under an `#if` for another system;
- the reports leave out its whole file, as LLVM does with a file of `@Entry` properties alone.

Lines can still mislead:

- closures that open on one line cannot be told apart, so each has its opening line covered when any of them was called. The other closure can be anywhere on the line: in the same property (`pick({ 1 }, { 2 })` reads 100% with only the first called), in another property, in a function beside it, in an argument, or nested in the first. It can also hide that the report leaves one out;
- a branch on one line reads as covered whichever way it went, as in any Swift function: `{ ready ? 1 : 2 }` reads 100% once called;
- a ternary, `&&` or `||` after a closure's closing brace, on the same line, makes that line read as covered when the closure was called, even if it returned before it;
- an observer on the line of a property with no closure in its initializer, `var count = 1 { didSet { … } }`, reads 100% once the property is created.
