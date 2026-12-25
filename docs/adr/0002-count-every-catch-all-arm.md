# Count the catch-all arm of every multi-way branch

Languages write the same choice as a `switch`, a `when` or a `match`, and the readers dreck started from disagreed on whether its catch-all arm, `default`, `else` or `_`, adds to the complexity: a branch of four arms cost 4 in one language and 3 in another. In every language each arm adds one, the catch-all included; in JavaScript and TypeScript each `case` label is an arm. Every arm has the same weight, so writing the last case as a catch-all does not lower the complexity. The one exception is an F# `match` with a single arm, which takes a union apart and chooses nothing: it adds nothing.

## Considered options

- Leave the catch-all out in every language. The languages would agree too, but writing the last case as a catch-all would lower the complexity.
- Count an F# `match` as its arms minus one, on the reasoning that a match covers its type. The same choice would cost one less in F# than elsewhere.
- Count every arm with no exception. A `match` with a single arm would add one though it adds no path.

## Consequences

- The cost, accepted: a branch of one case and a catch-all adds 2, where the same choice written as `if … else` adds 1.
- For the same function, a tool that leaves the catch-all out gives a lower complexity.
