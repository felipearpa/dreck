# dreck

dreck scores the functions of a project by how complex and how untested they are, so the riskiest code is found first.

## Language

**Function**:
Named code with a body of its own that gets one line in the output. A property, field or constant whose value holds code to run is a function too; code inside a function belongs to that function.
_Avoid_: Entry, unit, method (as the general word)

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
Said of a function that has a complexity but no coverage or CRAP, because no coverage report covers its language or, for a property that holds a function, because the report does not tell whether it ran. It is still printed, with `-` for both. A function with 0% coverage is scored.
_Avoid_: Unmeasured, untested, uncovered
