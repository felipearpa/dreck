# dreck

dreck scores the functions of a project by how complex and how untested they are, so the riskiest code is found first.

## Language

**Function**:
Named code with a body of its own, or a value, that gets one line in the output. Code inside a function belongs to that function.
_Avoid_: Entry, unit, method (as the general word)

**Value**:
A property, field, constant or F# `let` without arguments that holds one or more functions and gets one line in the output. Its coverage comes from its held functions alone, not from the code that creates it.
_Avoid_: Binding, value (for what stands on the right of the `=`, which is its initializer or what it is set to)

**Held function**:
A lambda, closure, local function or method in a value, or an observer of a property that is a value, that counts towards the value's coverage but gets no line of its own. A function inside a held function is part of it. An observer alone makes no property a value.
_Avoid_: Block, inner function

**Outcome**:
One of the ways a branch can go, such as an `if` being entered or skipped. A report counts how often each one happened.
_Avoid_: Path, side, arm

**Score**:
What dreck concludes about one function: its complexity, coverage and CRAP together. The CRAP number alone is called CRAP.
_Avoid_: Entry, row, result

**Unchanged files**:
The files selected for a `--changed` run that git does not report as changed. dreck never prints their functions, but may read them to tell whether a coverage report covers a language.
_Avoid_: Unscored files, context files

**Unscored**:
Said of a function that has a complexity but no coverage or CRAP, because no coverage report covers its language or, for a value, because the report does not tell whether its held functions ran. It is still printed, with `-` for both. A function with 0% coverage is scored.
_Avoid_: Unmeasured, untested, uncovered
