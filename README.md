# dreck

**Find the functions most in need of tests or refactoring.**

dreck ranks the functions in your project by CRAP, a score that combines complexity (`cc`) and test coverage (`cov`). The worst come first, each with its exact location:

```
crap 8.7  cc 4  cov 33.3%  src/Orders.ts:10-16  label
crap 3.1  cc 3  cov 75.0%  src/Orders.ts:4-8  total
crap 2.0  cc 1  cov 0.0%  src/Orders.ts:19-19  describe
crap 1.0  cc 1  cov 100.0%  src/Orders.ts:2-2  constructor
```

Start at the top: those are the first candidates for a test or a refactoring.

Works with F#, JavaScript, TypeScript, Kotlin and Swift.

## Why CRAP?

Complexity alone flags code that is well tested. Coverage alone treats a getter like a 12-branch parser. CRAP (Change Risk Anti-Patterns) combines them, so the risky code stands out:

| A function with complexity 12 | CRAP |
|---|---|
| never tested | **156** |
| half covered | **30** |
| fully covered | **12** |

## Why dreck?

- **Made for the change in front of you.** `--changed-functions` scores only what you touched since the last commit.
- **Fast to act on.** One line per function, with its file and lines. No dashboard, no server, no account.
- **One list for a mixed codebase.** All the languages dreck reads land in the same ranking, so you see the worst function of the whole project first.
- **Honest about coverage.** Loading a file runs the line that creates a callback, so a constant like `const save = debounce(() => …)` can look covered when nothing ever called it. dreck looks at whether the callback itself ran, and prints `-` when the report can't tell.
- **Read-only.** It reads your code and the coverage reports you already have. It never runs your tests or writes to your project.
- **Friendly to coding agents.** Plain text that `grep`, `head` and an AI agent read as easily as you do, with [a paragraph to paste into your `AGENTS.md`](docs/usage.md#reading-the-report-from-an-agent).

## Get started

Install it with [uv](https://docs.astral.sh/uv/):

```bash
uv tool install git+https://github.com/felipearpa/dreck
```

From your project's folder, see your most complex functions right away. Test code, build output and dependencies are left out, and `crap` and `cov` show `-` until you add a report:

```bash
dreck
```

Run your tests with coverage, then pass the report to get CRAP scores:

```bash
dreck --coverage-report coverage/lcov.info
```

In a git repository, check only the functions you just changed:

```bash
dreck --changed-functions --coverage-report coverage/lcov.info
```

The first run in each language downloads its parser, so it needs network.

## Which report do I pass?

| Language | Coverage report |
|---|---|
| F# | Cobertura, from `dotnet test --collect:"Code Coverage;Format=cobertura"` |
| JavaScript, TypeScript | LCOV (`lcov.info`), from Jest, Karma or Node's test runner |
| Kotlin | Kover or JaCoCo XML |
| Swift | Xcode's derived data folder (macOS with Xcode), the export of `swift test --enable-code-coverage`, or LCOV |

Pass a file or a whole folder, and repeat `--coverage-report` for each one you have.

## Learn more

- [Usage](docs/usage.md): every option, the output, exit codes, warnings, and which files are skipped
- [Coverage reports](docs/coverage.md): how each report is read, and what it can't tell
- [What counts as a function](docs/functions.md): the rules for each language
- [Working on dreck](docs/contributing.md): set it up, or add a language

## Credits

dreck builds on [crapper](https://github.com/unclebob/crapper) and [dryer](https://github.com/unclebob/dryer) by Robert C. Martin, through [a fork of crapper](https://github.com/felipearpa/crapper) and [doppel](https://github.com/felipearpa/doppel). [The details](docs/contributing.md#where-the-code-comes-from) say what came from where.

## License

[0BSD](LICENSE): use it, copy it, change it and share it with no conditions. The felipearpa mark below is [not part of it](assets/README.md).

<p align="center">
  <a href="https://github.com/felipearpa">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/felipearpa-horizontal-white.svg">
      <img src="assets/felipearpa-horizontal.svg" alt="felipearpa" width="160">
    </picture>
  </a>
</p>
