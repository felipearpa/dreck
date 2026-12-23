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

Node names are those of the tree-sitter-typescript and tree-sitter-javascript
grammars shipped in tree-sitter-language-pack 1.25.2. A decorator above a
method lies outside the method in TypeScript and inside it in JavaScript, where
its lines and decisions count in the method. One above a field lies inside the
field in both, so it counts in the field.
"""

import re
from pathlib import PurePosixPath

from dreck.coverage import BY_FILE_LINES_WITHOUT_SINGLE_PATHS
from dreck.model import Function
from dreck.spec import LanguageSpec
from dreck.treesitter import complexity, end_line, node_text, nodes_of_type, parse, start_line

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
_FIELDS = {"public_field_definition", "field_definition"}
_NAMESPACES = {"internal_module", "module"}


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
    return value is not None and any(nodes_of_type(value, "method_definition", *_FUNCTION_VALUES, outside={"class"}))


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


def _functions(source: str, path: str) -> tuple[list[Function], bool]:
    data, tree = parse(source, _GRAMMARS[PurePosixPath(path).suffix])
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
    # Istanbul gives a default value one path, untaken when every call passes the argument;
    # Node's test runner gives every branch one.
    lookup=BY_FILE_LINES_WITHOUT_SINGLE_PATHS,
    # The other skipped folders are left out: another language may keep code under those names.
    prunes=_DEPENDENCIES,
)
