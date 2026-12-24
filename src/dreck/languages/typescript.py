# Reader adapted from crapper's src/crapper/languages/typescript.py (0BSD), without its module namespace and route entries; skip rules adapted from crapper's src/crapper/discover.py (0BSD).
"""Everything dreck knows about JavaScript and TypeScript.

Decision points are `if`, `for` (also `for ... in` and `for ... of`), `while`,
`do ... while`, `catch`, the ternary `? :`, each `switch` case label (`default`
too), and each `&&`, `||`, `??`, and optional chaining `?.`. The assignment
forms `&&=`, `||=`, and `??=` add nothing.

Functions are `function` declarations, methods of a class, and fields of a
class and constants or variables at the top of the file, or of a namespace,
whose value contains a function at any depth, outside any class in the value.
The methods and fields of such a class are functions themselves, unless the
value also contains a function outside it. Everything inside a function, bound
to a name or not, stays part of it.

A constant or field whose value contains a function is scored by the outermost
functions in the value, the methods of a class or an object in it included: a
report lists each on the line it opens on, which the code that creates it
also runs.

Node names are those of the tree-sitter-typescript and tree-sitter-javascript
grammars shipped in tree-sitter-language-pack 1.25.2. A decorator above a
method lies outside the method in TypeScript and inside it in JavaScript, where
its lines and decisions count in the method. One above a field lies inside the
field in both, so it counts in the field.
"""

import re
from pathlib import PurePosixPath

from dreck.coverage import BY_FILE_OUTCOMES_AND_CALLS
from dreck.model import Block, Function, Held, Landmarks
from dreck.spec import LanguageSpec
from dreck.treesitter import complexity, end_line, node_text, nodes_of_type, outermost, parse, start_line

_GRAMMARS = {
    ".ts": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
}
_DECISIONS = {
    "if_statement",
    "for_statement",
    "for_in_statement",
    "while_statement",
    "do_statement",
    "catch_clause",
    "ternary_expression",
    "switch_case",
    "switch_default",
    "optional_chain",
}
_OPERATORS = {"&&", "||", "??"}
_DECLARATIONS = {"function_declaration", "generator_function_declaration"}
_FUNCTION_VALUES = {"arrow_function", "function_expression", "generator_function"}
_FUNCTIONS = _DECLARATIONS | _FUNCTION_VALUES | {"method_definition"}
# What a constant or field that holds a function is scored by.
_BLOCKS = _FUNCTION_VALUES | {"method_definition"}
_FIELDS = {"public_field_definition", "field_definition"}
_NAMESPACES = {"internal_module", "module"}
# A parameter's default value is its `value` in TypeScript; anywhere else, and in JavaScript, it is a pattern.
_PARAMETERS = {"required_parameter", "optional_parameter"}
_DEFAULTS = {"assignment_pattern", "object_assignment_pattern"}
# As Istanbul reads it: `/* istanbul ignore else */`, a reason allowed after it.
_HINT = re.compile(r"/[/*]\s*istanbul\s+ignore\s+(?:if|else|next)(?!\w)")


def _is_decision(node) -> bool:
    # The TSX grammar cannot parse `&&` or `||` in JSX text and leaves the token in an error node.
    if node.type in _OPERATORS:
        return node.parent.type == "binary_expression"
    # `a?.b` and `a?.[0]` hold `?.` in an `optional_chain`. `a?.()` does too in
    # JavaScript, but is a bare `?.` in TypeScript.
    if node.type == "?.":
        return node.parent.type != "optional_chain"
    return node.type in _DECISIONS


def _is_top_level(declaration) -> bool:
    """At the top of the file or of a namespace, exported or not."""

    holder = declaration.parent
    if holder.type == "export_statement":
        holder = holder.parent
    return holder.parent is None or holder.parent.type in _NAMESPACES


def _holds_function(binding) -> bool:
    """Whether the value of a constant or field contains a function outside any class.

    A class in the value keeps its methods and fields as functions of their own,
    so a callback added to one method does not fold the others into the constant.
    """

    value = binding.child_by_field_name("value")
    return value is not None and any(nodes_of_type(value, *_BLOCKS, outside={"class"}))


def _is_function_constant(declarator) -> bool:
    return (
        declarator.child_by_field_name("name").type == "identifier"
        and _is_top_level(declarator.parent)
        and _holds_function(declarator)
    )


def _is_function(node) -> bool:
    if node.type == "method_definition":
        return node.parent.type == "class_body"
    if node.type == "variable_declarator":
        return _is_function_constant(node)
    if node.type in _FIELDS:
        return _holds_function(node)
    return node.type in _DECLARATIONS


def _name(node):
    # A field's name is its `property` in JavaScript.
    return node.child_by_field_name("name") or node.child_by_field_name("property")


def _has_hint(data: bytes, node) -> bool:
    """Whether a comment right before `node` tells Istanbul to leave out one outcome of it, or all of it."""

    before = node.prev_sibling
    while before is not None and before.type == "comment":
        if _HINT.match(node_text(data, before)):
            return True
        before = before.prev_sibling
    return False


def _plain_ifs(data: bytes, node) -> tuple[int, ...]:
    """The line of each `if` without an `else`, an `else if` included, but for one with an Istanbul hint."""

    ifs = (found for found in nodes_of_type(node, "if_statement") if found.child_by_field_name("alternative") is None)
    return tuple(start_line(found) for found in ifs if not _has_hint(data, found))


def _has_single_outcome(data: bytes, node) -> bool:
    """Whether Istanbul gives `node` one outcome in any report: a default value, a `switch` of one label, a hinted `if`."""

    if node.type in _PARAMETERS:
        return node.child_by_field_name("value") is not None
    if node.type == "switch_statement":
        labels = node.child_by_field_name("body").children
        return sum(label.type in {"switch_case", "switch_default"} for label in labels) == 1
    return node.type in _DEFAULTS or _has_hint(data, node)


def _single_outcomes(data: bytes, node) -> tuple[int, ...]:
    found = nodes_of_type(node, *_DEFAULTS, *_PARAMETERS, "switch_statement", "if_statement")
    return tuple(start_line(each) for each in found if _has_single_outcome(data, each))


def _blocks(value) -> tuple[Block, ...]:
    """The lines of each outermost function in the value of a constant or field, the methods of a class or an object in it included."""

    return tuple(Block(start_line(block), end_line(block)) for block in outermost(value, *_BLOCKS))


def _creation_branches(node) -> tuple[tuple[int, int], ...]:
    """The first and last line of each branch of a constant or field outside the functions in it."""

    found = nodes_of_type(node, *_DECISIONS, *_OPERATORS, "?.", outside=_BLOCKS)
    # An operator is a token of its expression.
    branches = (each.parent if each.type in _OPERATORS | {"?.", "optional_chain"} else each for each in found if _is_decision(each))
    return tuple((start_line(branch), end_line(branch)) for branch in branches)


def _held(node) -> Held | None:
    """The functions in the value of a constant or a field; None for any other function, which has no value."""

    value = node.child_by_field_name("value")
    if value is None:
        return None
    return Held(_blocks(value), value.type in _FUNCTION_VALUES, creation_branches=_creation_branches(node))


def _functions(source: str, path: str) -> tuple[list[Function], bool]:
    data, tree = parse(source, _GRAMMARS[PurePosixPath(path).suffix])
    # v8-to-istanbul skips an empty first line, and no other.
    file_start = 2 if source.startswith("\n") else 1
    found: list[Function] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if _is_function(node):
            found.append(
                Function(
                    name=node_text(data, _name(node)),
                    complexity=complexity(node, _is_decision),
                    start_line=start_line(node),
                    end_line=end_line(node),
                    path=path,
                    landmarks=Landmarks(_plain_ifs(data, node), _single_outcomes(data, node), file_start),
                    held=_held(node),
                )
            )
            continue
        if node.type in _FUNCTIONS:
            continue
        stack.extend(reversed(node.children))
    return found, tree.root_node.has_error


_DEPENDENCIES = frozenset({"node_modules", ".angular"})
_SKIPPED_FOLDERS = _DEPENDENCIES | {
    "dist", "coverage", "build", "out", "vendor",
    "test", "tests", "__tests__", "__mocks__",
}  # fmt: skip
_SKIPPED_FILE = re.compile(r"\.(?:d\.[cm]?ts|(?:spec|test)\.(?:[cm]?[jt]s|[jt]sx))$")


def _skips(path: PurePosixPath) -> bool:
    """Dependencies, build output, test code and declaration files, at any depth.

    The first part is the walked folder's name: context only.
    """

    below = path.parts[1:]
    return bool(_SKIPPED_FOLDERS.intersection(below)) or bool(below and _SKIPPED_FILE.search(below[-1]))


SPEC = LanguageSpec(
    name="JavaScript and TypeScript",
    extensions=frozenset(_GRAMMARS),
    skips=_skips,
    functions=_functions,
    reports="an LCOV report (lcov.info)",
    # Istanbul gives a default value one outcome, which never happens when every call passes the argument, and,
    # mapped back by Karma, an `if` without an `else` one; Node's test runner gives every branch one.
    lookup=BY_FILE_OUTCOMES_AND_CALLS,
    # The other skipped folders are left out: another language may keep code under those names.
    prunes=_DEPENDENCIES,
)
