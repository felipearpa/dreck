# Reader adapted from crapper's src/crapper/languages/fsharp.py (0BSD), without its namespace; skip rules written from crapper's src/crapper/discover.py.
"""Everything dreck knows about F#.

Decision points are `if`, `elif`, `for` (also its short form, `for ... ->`),
`while`, each arm of a `match`, `match!`, or `function` that has two or more,
each handler of `try ... with` (arms and handlers alike on one line or
several; on one line a later arm is found by its `->`, so an or-pattern adds
nothing), each `when` guard on an arm, and each `&&` / `||`. A one-arm match
only takes a union apart and adds nothing.
Combinator calls such as `Option.map` and computation-expression binds such as
`let!` add nothing.

Functions are module- and type-level `let` functions, members, active patterns
(named by their pattern text, `|Even|Odd|`), and values: module- and type-level
`let`s without arguments whose body contains a lambda (`fun ...` or
`function ...`) or an object expression at any depth, with the complexity of all
they hold. A function, lambda, or object expression inside another function
stays in that function. Any other `let` without arguments, such as a partial
application or a composition of named functions, is not a function. In a block
that no function contains, such as a `do` or an `if` of a module, a `let`
function is still one and a `let` without arguments is a local variable, even
when it is a lambda. A `let` with arguments whose name
starts with a capital letter is read as a union case pattern, not a function.
A value's coverage is that of the methods the compiler makes for its held
functions, not of the code that creates it. Those are the outermost functions in
it, a `let` function included, and each member of an object expression in none.
A `let` that is not a function, there or in a module, leaves the named
functions and the object expressions' members in it with no function around
them, so each is a function itself.

Node names are those of the F# grammar shipped in tree-sitter-language-pack
1.25.2.
"""

import re
from collections.abc import Iterator
from pathlib import PurePosixPath

from dreck.coverage import by_file_lines_and_methods
from dreck.methods import Method, Origin
from dreck.model import Function, Held, Span
from dreck.spec import LanguageSpec
from dreck.treesitter import child_of_type, complexity, end_line, node_text, nodes_of_type, outermost, parse, start_line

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
_LAMBDAS_AND_OBJECTS = ("fun_expression", "function_expression", "object_expression")
_WRAPPERS = {"paren_expression", "begin_end_expression", "typecast_expression"}
# What can end a line of code without running anything there. The grammar adds a `;` between lines of a list.
_CLOSERS = {")", "}", "]", "|]", "|}", ";"}
_MODULES = {"file", "namespace", "named_module", "module_defn"}
# What the grammar can put between a module and its `let`: a `use`, which holds what follows it, an `#if`,
# and, after a line it cannot parse, an error or an expression that takes the next lines for arguments.
_BETWEEN = {
    "declaration_expression", "preproc_if", "preproc_else",
    "ERROR", "application_expression", "tuple_expression",
}  # fmt: skip
_NAME_NODES = ("identifier", "active_pattern", "op_identifier")
# `(*)` is an operator. The loop gives nothing back, so a block comment ends at its first `*)`.
_COMMENT_AFTER_EQUALS = re.compile(rb"(=(?:[ \t]|\(\*(?!\)).*?\*\))*+)(//[^\r\n]*)", re.DOTALL)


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
    # with two or more arms adds one per arm; with one it only takes
    # a union apart and adds nothing. Only its first arm can be that one, and it is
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


def _name_pattern(left):
    pattern = child_of_type(left, "identifier_pattern", "attribute_pattern")
    if pattern is not None and pattern.type == "attribute_pattern":
        return child_of_type(pattern, "identifier_pattern")
    return pattern


def _function_name(data: bytes, left) -> str | None:
    """The name of a `let` that takes arguments, or None for any other."""

    if left.type == "value_declaration_left":
        # The grammar reads some functions with a return type, `let f x : T =`,
        # as one without arguments, whose pattern is the name followed by them.
        pattern = _name_pattern(left)
        takes_arguments = pattern is not None and pattern.named_child_count > 1
        return _named_function(data, pattern.named_children[0]) if takes_arguments else None
    name = child_of_type(left, *_NAME_NODES)
    if name is None:
        return None
    if name.type == "identifier":
        return _named_function(data, name)
    return _pattern_name(data, name)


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
    """The name of a value, or None for any other `let`."""

    pattern = _name_pattern(left) if left.type == "value_declaration_left" else None
    if pattern is None or pattern.named_child_count > 1:
        return None
    if _is_local(left.parent) or not any(nodes_of_type(body, *_LAMBDAS_AND_OBJECTS)):
        return None
    return node_text(data, pattern)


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


def _code(nodes) -> list:
    """The nodes that are code: a comment or a compiler directive can be among the children of any other."""

    return [node for node in nodes if not node.is_extra]


def _code_end(node) -> int:
    """The last line of a node's code: a comment below it can be in the node."""

    while code := _code(node.children):
        node = code[-1]
    return end_line(node)


def _code_line(node) -> int:
    """The first line of what a lambda or an object expression runs."""

    if node.type == "fun_expression":
        # What it runs is last, after the arrow.
        code = next(reversed(_code(node.children)), None)
    elif node.type == "object_expression":
        code = next(nodes_of_type(node, "member_defn"), None)
    else:
        code = None
    return start_line(code or node)


def _own_functions(data: bytes, node) -> Iterator[Span]:
    """What `node` itself is or declares in a value: a lambda, an object expression, or `let` functions."""

    if node.type in _LAMBDAS_AND_OBJECTS:
        # `fun a -> fun b -> …` compiles to one method.
        if node.parent.type != "fun_expression":
            yield Span(start_line(node), _code_end(node), _code_line(node))
    elif node.type == "function_or_value_defn":
        for start, left, body in _bindings(node):
            if _function_name(data, left) is not None:
                yield Span(start_line(start), _code_end(body), start_line(body))


def _is_compiled_apart(node) -> bool:
    """Whether the compiler makes methods, named as a lambda's are, for code that is not in a lambda."""

    if node.type in {"list_expression", "array_expression"}:
        # One with a `yield!` can be a sequence, made by a class of its own. One in a function or a `let` is of a list there.
        within = nodes_of_type(node, "prefixed_expression", outside=(*_LAMBDAS_AND_OBJECTS, "function_or_value_defn"))
        return any(child_of_type(it, "yield!") for it in within)
    return node.type == "ce_expression" or (node.type == "prefixed_expression" and child_of_type(node, "lazy") is not None)


def _held(data: bytes, body) -> Held | None:
    """What a value with this body holds: the functions in it,
    at any depth; the members of each object expression that is in none of them; and
    the lines with code that is compiled apart and in none of them. The line a
    function opens on, in such code, is one: that code creates it there. None when
    its only functions are in code the grammar cannot parse."""

    spans: list[Span] = []
    members: list[Span] = []
    shared: set[int] = set()
    stack = [(body, False, False)]
    while stack:
        node, inside, apart = stack.pop()
        own = list(_own_functions(data, node))
        spans.extend(own)
        if node.type == "object_expression" and not inside:
            members.extend(Span(start_line(it), _code_end(it)) for it in outermost(node, "member_defn"))
        apart = not inside and (apart or _is_compiled_apart(node))
        if apart and (own or (not node.children and node.type not in _CLOSERS)):
            shared.add(start_line(node))
        inside = inside or bool(own)
        stack.extend((child, inside, apart) for child in reversed(_code(node.children)))
    if not spans:
        return None
    return Held(tuple(spans), _is_just_a_lambda(body), object_members=tuple(members), shared_lines=frozenset(shared))


def _is_just_a_lambda(body) -> bool:
    """Whether a `let` is set to a lambda, also in parentheses or with its type. The compiler makes a method of it, as of a `let` function."""

    while body.type in _WRAPPERS and child_of_type(body, ":>", ":?>") is None and (code := _code(body.named_children)):
        body = code[0]
    return body.type in {"fun_expression", "function_expression"}


def _member_name(data: bytes, defn) -> str | None:
    name = child_of_type(defn, "property_or_ident")
    if name is None:
        return None
    ident = name.child_by_field_name("method") or child_of_type(name, *_NAME_NODES)
    if ident is None:
        return None
    return node_text(data, ident) if ident.type == "identifier" else _pattern_name(data, ident)


class _Reader:
    def __init__(self, data: bytes, path: str):
        self.data = data
        self.path = path
        self.is_decision = _decision_test(data)
        self.found: list[Function] = []

    def add(self, name: str, first, last, body, held: Held | None = None) -> None:
        self.found.append(
            Function(
                name=name,
                complexity=complexity(body, self.is_decision),
                start_line=start_line(first),
                end_line=end_line(last),
                path=self.path,
                held=held,
            )
        )

    def read_let(self, defn) -> list:
        unread = []
        for start, left, body in _bindings(defn):
            function = _function_name(self.data, left)
            value = _value_name(self.data, left, body)
            if function is not None:
                self.add(function, start, body, body)
            elif value is not None:
                self.add(value, start, body, body, _held(self.data, body))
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


def _parsed(source: str):
    """The source and its tree, read without each line comment after an `=`.

    The grammar ends a type at a comment after its `=`, and misreads its
    members. Blanked, the comment leaves every other byte in its place.
    """

    data, tree = parse(source, "fsharp")

    def blank(found) -> bytes:
        node = tree.root_node.descendant_for_byte_range(found.start(), found.start() + 1)
        # An `=` in a string is text.
        return found[1] + b" " * len(found[2]) if node.type == "=" else found[0]

    blanked = _COMMENT_AFTER_EQUALS.sub(blank, data)
    return (data, tree) if blanked == data else parse(blanked.decode("utf-8"), "fsharp")


def _functions(source: str, path: str) -> tuple[list[Function], bool]:
    data, tree = _parsed(source)
    reader = _Reader(data, path)
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        stack.extend(reversed(reader.read(node)))
    return reader.found, tree.root_node.has_error


# The compiler names what it makes for a function in a value after the function's line: a class
# (`names@12`, `names@12-1`), or a method of the module for some `let` functions of an optimized build.
_MADE_AT = re.compile(r"@(\d+)(?:-\d+)?(?![\w@-])")
# Methods that create a value or read it: constructors and property accessors.
_NOT_CODE = re.compile(r"^\.c?ctor$|^[gs]et_")


def _origin(function: Function, method: Method) -> Origin | None:
    """The line a method was made for a function in the value on. A value set
    to just a lambda is a method, under a name that can differ from the source's:
    `op_PlusDot` for `(+.)`, or what `CompiledName` says. One named as an
    accessor is told from a property's by the value having that very name."""

    made = _MADE_AT.findall(method.owner) or _MADE_AT.findall(method.name)
    if made:
        return Origin(int(made[-1]), is_value=False)
    if function.held.is_just_a_lambda and (method.name == function.name.strip("`") or not _NOT_CODE.search(method.name)):
        return Origin(function.held.spans[0].start, is_value=True)
    return None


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
    lookup=by_file_lines_and_methods(_origin),
    prunes=_BUILD,
)
