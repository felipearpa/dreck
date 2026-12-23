# Reader adapted from crapper's src/crapper/languages/fsharp.py (0BSD), without its namespace; skip rules written from crapper's src/crapper/discover.py.
"""Everything dreck knows about F#.

Decision points are `if`, `elif`, `for` (also its short form, `for ... ->`),
`while`, each arm of a `match`, `match!`, or `function` that has two or more,
each handler of `try ... with` (arms and handlers alike on one line or
several; on one line a later arm is found by its `->`, so an or-pattern adds
nothing), each `when` guard on an arm, and each `&&` / `||`. A one-arm match
unwraps a value and adds nothing.
Combinator calls such as `Option.map` and computation-expression binds such as
`let!` add nothing.

Functions are module- and type-level `let` functions, members, active patterns
(named by their pattern text, `|Even|Odd|`), and module- and type-level values
whose body contains a lambda (`fun ...` or `function ...`) or an object
expression at any depth, with the complexity of all they hold. A function,
lambda, or object expression inside another function stays in that function.
Other values, such as a partial application or a composition of named
functions, are not functions. In a block that no function contains, such as a
`do` or an `if` of a module, a `let` function is still one and a value is a
local variable, even when it is a lambda. A `let` with arguments whose name
starts with a capital letter is read as a union case pattern, not a function.
A `let` that is not a function, there or in a module, leaves the named
functions and the object expressions' members in it with no function around
them, so each is a function itself.

Node names are those of the F# grammar shipped in tree-sitter-language-pack
1.25.2.
"""

from pathlib import PurePosixPath

from dreck.coverage import BY_FILE_LINES
from dreck.model import Function
from dreck.spec import LanguageSpec
from dreck.treesitter import child_of_type, complexity, end_line, node_text, nodes_of_type, parse, start_line

_DECISIONS = {
    "if_expression",
    "elif_expression",
    "for_expression",
    "short_comp_expression",
    "while_expression",
}
_LOGIC = {"&&", "||"}
_MATCHES = {"match_expression", "function_expression"}
# An object expression's members carry logic as a lambda does.
_FUNCTION_VALUES = ("fun_expression", "function_expression", "object_expression")
_MODULES = {"file", "namespace", "named_module", "module_defn"}
# What the grammar can put between a module and its `let`: a `use`, which holds what follows it, an `#if`,
# and, after a line it cannot parse, an error or an expression that takes the next lines for arguments.
_BETWEEN = {
    "declaration_expression", "preproc_if", "preproc_else",
    "ERROR", "application_expression", "tuple_expression",
}  # fmt: skip
_NAME_NODES = ("identifier", "active_pattern", "op_identifier")


def _is_guard(data: bytes, node) -> bool:
    if node.type == "when":
        return node.parent is not None and node.parent.type == "rule"
    # On one line, the grammar reads arms after the first as infix
    # expressions, so their `when` arrives as an identifier. `when` is a
    # keyword and cannot name anything else.
    return node.type == "identifier" and node_text(data, node) == "when"


def _is_one_line_arm(data: bytes, node) -> bool:
    # The grammar reads a later arm on one line as an infix in the first arm's
    # body. Its `|` may join an or-pattern, but its `->` is one per arm and no
    # F# operator; a lambda's or a type's arrow is never an infix_op.
    return node.type == "infix_op" and node_text(data, node) == "->"


def _holds_one_line_arm(data: bytes, rule) -> bool:
    # A nested match or handler keeps its arms in its own `rules`, so the
    # search stops there.
    stack = list(rule.children)
    while stack:
        node = stack.pop()
        if _is_one_line_arm(data, node):
            return True
        if node.type != "rules":
            stack.extend(node.children)
    return False


def _is_counted_arm(data: bytes, node) -> bool:
    # A handler always adds one: the body can finish without one. A match
    # with two or more arms adds one per arm; with one it only unwraps a
    # value and adds nothing. Only its first arm can be that one, and it is
    # alone when no other `rule` follows it and no later arm shares its line.
    if node.type != "rule":
        return False
    rules = node.parent
    owner = rules.parent if rules is not None else None
    if owner is None or owner.type not in _MATCHES:
        return True
    arms = [child for child in rules.children if child.type == "rule"]
    return arms[0] != node or len(arms) > 1 or _holds_one_line_arm(data, node)


def _is_logic(data: bytes, node) -> bool:
    if node.type != "infix_expression":
        return False
    op = child_of_type(node, "infix_op")
    return op is not None and node_text(data, op) in _LOGIC


def _decision_test(data: bytes):
    def is_decision(node) -> bool:
        return (
            node.type in _DECISIONS
            or _is_counted_arm(data, node)
            or _is_one_line_arm(data, node)
            or _is_guard(data, node)
            or _is_logic(data, node)
        )

    return is_decision


def _pattern_name(data: bytes, node) -> str:
    text = "".join(node_text(data, node).split())
    if text.startswith("(") and text.endswith(")"):
        return text[1:-1]
    return text


def _named_function(data: bytes, name) -> str | None:
    """The name of a `let` with arguments, or None for a union case pattern.

    The grammar reads `let Some y = opt` as a function named `Some`. F# names
    `let` functions in camelCase, so an uppercase name is a union case.
    """

    text = node_text(data, name)
    return None if text.split(".")[-1][:1].isupper() else text


def _function_name(data: bytes, left) -> str | None:
    name = child_of_type(left, *_NAME_NODES)
    if name is None:
        return None
    if name.type == "identifier":
        return _named_function(data, name)
    return _pattern_name(data, name)


def _name_pattern(left):
    pattern = child_of_type(left, "identifier_pattern", "attribute_pattern")
    if pattern is not None and pattern.type == "attribute_pattern":
        return child_of_type(pattern, "identifier_pattern")
    return pattern


def _is_local(defn) -> bool:
    """Whether a `let` that no function contains is in a block, such as a `do` or an `if`, not in a module or a type."""

    holder = defn.parent
    if holder.type != "declaration_expression":
        return False
    while holder is not None and holder.type in _BETWEEN:
        holder = holder.parent
    # The root is an ERROR in some files the grammar cannot parse.
    return holder is not None and holder.type not in _MODULES


def _value_name(data: bytes, left, body) -> str | None:
    pattern = _name_pattern(left)
    if pattern is None:
        return None
    # The grammar reads some functions with a return type, `let f x : T =`,
    # as a value whose pattern is the name followed by its arguments.
    if pattern.named_child_count > 1:
        return _named_function(data, pattern.named_children[0])
    if _is_local(left.parent) or not any(nodes_of_type(body, *_FUNCTION_VALUES)):
        return None
    return node_text(data, pattern)


def _binding_name(data: bytes, left, body) -> str | None:
    if left.type == "function_declaration_left":
        return _function_name(data, left)
    return _value_name(data, left, body)


def _bindings(defn):
    """(start node, left, body) for each binding of `let` / `let rec ... and`."""

    start = defn
    left = None
    for index, child in enumerate(defn.children):
        if child.type == "and":
            start = child
        elif child.type in {"function_declaration_left", "value_declaration_left"}:
            left = child
        elif left is not None and defn.field_name_for_child(index) == "body":
            yield start, left, child
            left = None


def _member_name(data: bytes, defn) -> str | None:
    name = child_of_type(defn, "property_or_ident")
    if name is None:
        return None
    ident = name.child_by_field_name("method") or child_of_type(name, "identifier")
    return node_text(data, ident) if ident is not None else None


class _Reader:
    def __init__(self, data: bytes, path: str):
        self.data = data
        self.path = path
        self.is_decision = _decision_test(data)
        self.found: list[Function] = []

    def add(self, name: str, first, last, body) -> None:
        self.found.append(
            Function(
                name=name,
                complexity=complexity(body, self.is_decision),
                start_line=start_line(first),
                end_line=end_line(last),
                path=self.path,
            )
        )

    def read_let(self, defn) -> list:
        unread = []
        for start, left, body in _bindings(defn):
            name = _binding_name(self.data, left, body)
            if name is not None:
                self.add(name, start, body, body)
            else:
                unread.append(body)
        return unread

    def read_member(self, defn) -> None:
        name = _member_name(self.data, defn)
        if name is None:
            return
        owner = defn.parent if defn.parent is not None else defn
        self.add(name, owner, defn, defn)

    def read(self, node) -> list:
        """Add the functions `node` declares, and return the nodes in it that no function contains."""

        if node.type == "function_or_value_defn":
            return self.read_let(node)
        if node.type == "method_or_prop_defn":
            self.read_member(node)
            return []
        return node.children


def _functions(source: str, path: str) -> tuple[list[Function], bool]:
    data, tree = parse(source, "fsharp")
    reader = _Reader(data, path)
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        stack.extend(reversed(reader.read(node)))
    return reader.found, tree.root_node.has_error


# .NET build output, and test projects and folders.
_BUILD = frozenset({"bin", "obj"})
_TESTS = frozenset({"test", "tests"})
_TEST_ENDINGS = (".Test", ".Tests")


def _skips(path: PurePosixPath) -> bool:
    """Build output and test code, at any depth.

    The first part is the walked folder's name: context only.
    """

    return any(part in _BUILD or part in _TESTS or part.endswith(_TEST_ENDINGS) for part in path.parts[1:])


SPEC = LanguageSpec(
    name="F#",
    extensions=frozenset({".fs", ".fsx"}),
    skips=_skips,
    functions=_functions,
    reports="the Cobertura reports of dotnet test",
    lookup=BY_FILE_LINES,
    prunes=_BUILD,
)
