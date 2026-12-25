# Take a value's coverage from its held functions, not from the code that creates it

A property, field, constant or `let` without arguments that holds a function has a declaration line that runs when its file loads or its object is created, so a line count calls it covered although nothing ever called the function. In every language, the coverage of a value is that of its held functions alone, and it prints `-` when the report cannot tell whether they ran, because a false 100% hides the untested code dreck exists to find. The words are defined in [the glossary](../../GLOSSARY.md).

## Considered options

- Count every line of the declaration, as for any function. A value whose function never ran reads above 0%, the more so the more lines its creation takes.
- Keep that number and name the limit in the documentation. The false 100% would still hide the untested function.
- Print 0% when no held function ran and count every line otherwise. The creation then counts as soon as one of several ran.
- Print 0% where the report cannot tell. That is false for tested code, and sorts it with the untested.
- Print `-` in every language, since some reports cannot tell. Others give each held function counts of its own, so they can.

## Consequences

- Only a value's coverage comes from its held functions: its complexity counts the whole declaration, so `flag && other ? memo((n) => n + 1) : null` has a complexity of 3.
- What tells whether a held function ran differs by report, so each language has a lookup of its own: calls, lines, or the methods a compiler makes.
- A value whose function did run can lose a true number under a report that cannot tell it from creation, as Kover does with a lambda on one line.
- Shapes that still mislead are named in [the page on coverage reports](../coverage.md), not guessed at.
