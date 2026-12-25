# Reader adapted from crapper's src/crapper/languages/swift.py (0BSD), without its module and type chain; skip rules adapted from doppel's src/doppel/languages/swift.py, with crapper's package manifest.
"""Everything dreck knows about Swift.

Decision points are `if`, `guard`, `for`, `while`, `repeat ... while`, each
`switch` case (`default` too), each `catch`, each `&&`, `||`, `??`, ternary
`? :`, and optional chaining `?.`, each comma between the conditions of an
`if`, `guard`, or `while`, and a `where` clause on a `for`, `case`, or
`catch`. A `case .a, .b:` counts once; `try?`, `as?`, and `init?` add nothing.
One `?` token serves all of those, and `,` also separates parameters and
patterns, so each is told apart by its parent node.

Functions are `func` declarations, an operator's too, initializers (`init`), `deinit`, and
`subscript` with a body, and properties with a body: computed properties
(getter and setter are one function), `willSet`/`didSet` observers, and a
property whose initializer contains a closure at any depth. A closure in an
attribute is not in the initializer. A property in a block of statements is a
local variable, not a function. Functions nested in another function and closures stay in the
enclosing function.

A property whose initializer contains a closure is a value: its closures and
observers are its held functions, and it is scored by their lines. The compiler lists each as a function of its own, on
the line of its brace: a closure's mangled name ends in `fU_`, `fU0_` and so on
(an autoclosure's, which is an argument and no closure of the source, in
`fu_`), an observer's in `vw` or `vW`, and in `Z` after that when it is static.

Node names are those of the alex-pinkus/tree-sitter-swift grammar shipped in
tree-sitter-language-pack 1.25.2.
"""

import re
from pathlib import PurePosixPath

from dreck.coverage import by_file_lines_and_held_functions
from dreck.model import Function, Held, Span
from dreck.spec import LanguageSpec
from dreck.treesitter import child_of_type, complexity, end_line, node_text, nodes_of_type, outermost, parse, start_line

# The grammar rejects the empty tuple as an argument, `.success(())`.
_EMPTY_TUPLE_ARGUMENT = "(())"
_EMPTY_TUPLE_PLACEHOLDER = "(0 )"
# An initializer's signature, up to its opening parenthesis. A call such as
# `self.init(` or `.init(` is not one.
_INIT_SIGNATURE = re.compile(r"(?<![.\w])init[?!]?\s*(?:<[^<>{}()]*>\s*)?\(")
_INIT_EFFECTS = re.compile(r"\s*(?:(?:async|rethrows|throws(?:\s*\([^()]*\))?)\s*)*")
# A `where` clause up to the body's brace, crossing no other declaration.
_INIT_WHERE = re.compile(
    r"where\b(?:(?!\b(?:func|var|let|init|subscript|typealias|associatedtype|case)\b)[^{};])*(?=\{)"
)

_BRANCHES = {
    "if_statement",
    "guard_statement",
    "for_statement",
    "while_statement",
    "repeat_while_statement",
    "switch_entry",
    "catch_block",
}
_CONDITION_LISTS = {"if_statement", "guard_statement", "while_statement"}
_OPERATORS = {
    "&&": "conjunction_expression",
    "||": "disjunction_expression",
    "??": "nil_coalescing_expression",
}
_QUESTION_PARENTS = {"ternary_expression", "navigation_expression", "call_expression"}
_WHERE_PARENTS = {"for_statement", "catch_block"}
_PROPERTY_BODIES = {"computed_property", "willset_didset_block"}
# How the mangled name of a closure or an observer ends.
_HELD_NAME = re.compile(r"(?:fU\d*_|v[wW]Z?)$")


def _blank(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


def _string_end(source: str, start: int, hashes: int) -> int:
    """The index after the string literal whose opening quote is at `start`.

    A raw string, opened with `hashes` `#`s, has no escapes and ends at a quote
    followed by as many `#`s. A single-line string also ends at a newline, so
    an unmatched quote cannot run on.
    """

    quote = '"""' if source.startswith('"""', start) else '"'
    closing = quote + "#" * hashes
    index = start + len(quote)
    while index < len(source):
        if source[index] == "\\" and not hashes:
            index += 2
        elif source.startswith(closing, index):
            return index + len(closing)
        elif source[index] == "\n" and quote == '"':
            return index
        else:
            index += 1
    return index


def _skipped(source: str, index: int) -> int | None:
    """The index after the comment or string literal starting at `index`, if one does."""

    if source.startswith("//", index):
        end = source.find("\n", index)
        return len(source) if end < 0 else end
    if source.startswith("/*", index):
        end = source.find("*/", index + 2)
        return len(source) if end < 0 else end + 2
    quote = index
    while quote < len(source) and source[quote] == "#":
        quote += 1
    if quote < len(source) and source[quote] == '"':
        return _string_end(source, quote, quote - index)
    return None


def _close_paren(source: str, start: int) -> int:
    """The index after the parenthesis that closes the one before `start`,
    skipping comments and string literals such as a default argument's."""

    depth = 1
    index = start
    while index < len(source) and depth:
        skipped = _skipped(source, index)
        if skipped is not None:
            index = skipped
            continue
        if source[index] == "(":
            depth += 1
        elif source[index] == ")":
            depth -= 1
        index += 1
    return index


def _without_init_where_clauses(source: str) -> str:
    """Blank each initializer's `where` clause, keeping every byte and line."""

    pieces: list[str] = []
    done = 0
    for found in _INIT_SIGNATURE.finditer(source):
        if found.start() < done:
            continue
        after = _close_paren(source, found.end())
        effects = _INIT_EFFECTS.match(source, after)
        where = _INIT_WHERE.match(source, effects.end())
        if where is None:
            continue
        pieces.append(source[done : where.start()])
        pieces.append(_blank(where.group(0)))
        done = where.end()
    pieces.append(source[done:])
    return "".join(pieces)


def _prepared(source: str) -> str:
    """Work around two constructs the grammar rejects."""

    source = source.replace(_EMPTY_TUPLE_ARGUMENT, _EMPTY_TUPLE_PLACEHOLDER)
    return _without_init_where_clauses(source)


def _parent_type(node) -> str | None:
    return node.parent.type if node.parent is not None else None


def _is_decision(node) -> bool:
    kind = node.type
    if kind in _BRANCHES:
        return True
    parent = _parent_type(node)
    if kind in _OPERATORS:
        return parent == _OPERATORS[kind]
    if kind == "?":
        return parent in _QUESTION_PARENTS
    if kind == ",":
        return parent in _CONDITION_LISTS
    if kind == "where_clause":
        return parent in _WHERE_PARENTS
    if kind == "where_keyword":
        return parent == "switch_entry"
    return False


def _is_misread(node) -> bool:
    """Whether the grammar failed to parse what holds `node`."""

    while node is not None and node.type != "ERROR":
        node = node.parent
    return node is not None


def _is_local(node) -> bool:
    """A closure, or a property in a block, such as an `if` at the top of a file."""

    if node.type != "property_declaration" or _parent_type(node) != "statements":
        return node.type == "lambda_literal"
    # In a class it misreads, the grammar can put a property in a block that is not there. Only a computed one is
    # kept: one holding a closure can't be told from a local closure in a function the grammar misreads.
    return child_of_type(node, *_PROPERTY_BODIES) is None or not _is_misread(node)


def _property_name(data: bytes, node) -> str | None:
    """The name of the first property in the declaration with a body or a closure in its initializer."""

    ident = None
    for index, child in enumerate(node.children):
        if child.type == "pattern":
            ident = child_of_type(child, "simple_identifier")
            continue
        is_initializer = node.field_name_for_child(index) == "value"
        has_body = child.type in _PROPERTY_BODIES or (is_initializer and any(nodes_of_type(child, "lambda_literal")))
        if has_body and ident is not None:
            return node_text(data, ident)
    return None


def _held(node) -> Held | None:
    """The held functions of a property: each closure in its initializer, and each observer beside one.

    A closure inside another is part of its code. None when the property holds no closure.
    """

    if node.type != "property_declaration":
        return None
    initializers = (child for index, child in enumerate(node.children) if node.field_name_for_child(index) == "value")
    closures = [closure for initializer in initializers for closure in outermost(initializer, "lambda_literal")]
    if not closures:
        return None
    observers = nodes_of_type(node, "willset_clause", "didset_clause", outside={"lambda_literal"})
    # An observer's brace can be on the line after its name.
    held = [(closure, closure) for closure in closures] + [(child_of_type(it, "{") or it, it) for it in observers]
    return Held(tuple(sorted(Span(start_line(opening), end_line(function)) for opening, function in held)))


def _function_name(data: bytes, node) -> str | None:
    kind = node.type
    if kind == "function_declaration":
        # An operator's name is a token of its own or a `custom_operator`, not an identifier.
        ident = node.child_by_field_name("name")
        if ident is None or child_of_type(node, "function_body") is None:
            return None
        return node_text(data, ident)
    if kind == "init_declaration":
        return "init" if child_of_type(node, "function_body") is not None else None
    if kind == "deinit_declaration":
        return "deinit" if child_of_type(node, "function_body") is not None else None
    if kind == "subscript_declaration":
        return "subscript" if child_of_type(node, "computed_property") is not None else None
    if kind == "property_declaration":
        return _property_name(data, node)
    return None


def _functions(source: str, path: str) -> tuple[list[Function], bool]:
    data, tree = parse(_prepared(source), "swift")
    found: list[Function] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if _is_local(node):
            continue
        name = _function_name(data, node)
        if name is not None:
            found.append(
                Function(
                    name=name,
                    complexity=complexity(node, _is_decision),
                    start_line=start_line(node),
                    end_line=end_line(node),
                    path=path,
                    held=_held(node),
                )
            )
            continue
        stack.extend(reversed(node.children))
    return found, tree.root_node.has_error


# SwiftPM, Xcode, CocoaPods and Carthage output and checkouts.
_TOOL_FOLDERS = frozenset({".build", "DerivedData", "Pods", "Carthage"})


def _skips(path: PurePosixPath) -> bool:
    """Tool output, test folders and files, and the package manifest, at any depth.

    The first part is the walked folder's name: context only.
    """

    below = path.parts[1:]
    if below and below[-1] == "Package.swift":
        return True
    return bool(_TOOL_FOLDERS.intersection(below)) or any(
        part.endswith(("Tests", "Tests.swift")) for part in below
    )


SPEC = LanguageSpec(
    name="Swift",
    extensions=frozenset({".swift"}),
    skips=_skips,
    functions=_functions,
    reports="Xcode derived data or a swift test export",
    lookup=by_file_lines_and_held_functions(lambda name: _HELD_NAME.search(name) is not None),
    prunes=_TOOL_FOLDERS,
)
