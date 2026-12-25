# Score a narrowed run as a full run does

`--changed` and `--changed-functions` print a part of a full run, but whether a function the reports leave out scores 0% or is unscored depends on whether they cover its language, which the changed files alone may not answer. A narrowed run asks the reports about every selected file, changed or not, so each function it prints has the numbers a full run gives it: a changed function no test reaches is exactly what the options are for, and it must not sink among the unscored.

## Considered options

- Ask about the changed files alone. A changed function in a file no test loads prints `-`, or 0%, depending on which other files changed with it.
- Print `-` for every function the reports leave out, in both runs. It is consistent, and it puts the untested functions out of sight at the end of the list.
- Decide by the folder a report covers. Narrowing the run shrinks the folder too, so the two runs still disagree.

## Consequences

- An unchanged file is read only when the changed ones leave a question about the reports open, and none of its functions is printed.
- `src/dreck/scoring.py` alone holds the rule, and `tests/test_scoring.py` checks it for every language.
