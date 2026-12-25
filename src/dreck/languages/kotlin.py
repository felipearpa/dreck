# Reader adapted from crapper's src/crapper/languages/kotlin.py (0BSD); skip rules copied from doppel's src/doppel/languages/kotlin.py.
"""Everything dreck knows about Kotlin.

Decision points are `if`, `for`, `while`, `do ... while`, each `when` arm
(`else` too), each `catch`, and each `&&`, `||`, `?:`, and `?.`.

Functions are those with a body that are not inside another function, a
lambda, or an anonymous object; those stay in the enclosing function. A
property of a file, class, or object is one too, a value, when its initializer
or delegate contains a lambda, an anonymous function, or an anonymous object at
any depth; its complexity is that of the whole declaration. An annotation or an
accessor is in neither. Constructors, `init` blocks, property accessors, and
abstract functions are not read. In the block of one, a named function is
still a function, and a `val` is a local variable, even when it is a lambda.
The grammar reads an annotated accessor on the line where the initializer ends as
part of the property, with the named functions in it.
The JVM class (`pkg.Outer$Inner`, `pkg.Enum$VALUE`, or `pkg.FileKt` and
`@file:JvmName` for top-level functions) is kept for coverage lookup, with the
names the compiler gives a function's methods.

Node names are those of the fwcd/tree-sitter-kotlin grammar shipped in
tree-sitter-language-pack 1.25.2.
"""

import re
from pathlib import PurePosixPath
from string import digits

from dreck.coverage import BY_JVM_CLASS
from dreck.model import Function, Jvm, Lambdas
from dreck.spec import LanguageSpec
from dreck.treesitter import child_of_type, complexity, end_line, node_text, nodes_of_type, parse, start_line

_JVM_NAME = re.compile(r'(?m)^\s*@file:JvmName\("([^"]+)"\)')
# `@Composable () -> Unit`: an annotation without arguments, a space, then a
# parenthesis. The grammar reads the parenthesis as the annotation's arguments
# and loses the rest of the file.
_TYPE_ANNOTATION = re.compile(r"@[A-Za-z_][\w.]*(?=[ \t]+\()", re.ASCII)
_TYPES = {"class_declaration", "object_declaration", "companion_object", "enum_entry"}
_LAMBDAS = {"lambda_literal", "anonymous_function"}
_NESTING = _LAMBDAS | {"object_literal"}
# What holds the properties; one in any other place is a local variable, or in code the grammar failed to parse.
_MEMBERS = {"source_file", "class_body", "enum_class_body"}
_NOT_INITIALIZER = {"annotation", "getter", "setter"}
_DECISIONS = {
    "if_expression",
    "for_statement",
    "while_statement",
    "do_while_statement",
    "when_entry",
    "catch_block",
    "&&",
    "||",
    "?:",
    "?.",
}


def _blank_annotations(source: str) -> str:
    """Every byte and line stays in place, so line numbers still match the file."""

    return _TYPE_ANNOTATION.sub(lambda found: " " * len(found.group(0)), source)


def _is_decision(node) -> bool:
    return node.type in _DECISIONS


def _compiled(name: str) -> str:
    """A name, or a package's, as the compiler writes it: without the backticks the source may."""

    return name.replace("`", "")


def _type_name(data: bytes, node) -> str | None:
    if node.type == "enum_entry":
        if child_of_type(node, "class_body") is None:
            return None
        return node_text(data, child_of_type(node, "simple_identifier"))
    ident = child_of_type(node, "type_identifier")
    if ident is not None:
        return node_text(data, ident)
    return "Companion" if node.type == "companion_object" else None


def _type_chain(data: bytes, node) -> list[str]:
    names: list[str] = []
    current = node.parent
    while current is not None:
        if current.type in _TYPES:
            name = _type_name(data, current)
            if name:
                names.append(_compiled(name))
        current = current.parent
    names.reverse()
    return names


def _function_ident(node):
    if child_of_type(node, "function_body") is None:
        return None
    return child_of_type(node, "simple_identifier")


def _identifier(name: str) -> str:
    """A name as the compiler writes it in one it makes: each character but a letter or a digit from 0 to 9 is a `_`."""

    return "".join(each if each.isalpha() or each in digits else "_" for each in name)


def _compiled_names(name: str) -> tuple[str, str]:
    """The name of a function's method, and the one its lambdas and local functions start with: `my_name$lambda$0`."""

    compiled = _compiled(name)
    return compiled, _identifier(compiled)


def _property_ident(node):
    """None for a property that declares several names, `val (a, b) = ...`, and one that holds no function."""

    variable = child_of_type(node, "variable_declaration")
    if variable is None or node.parent.type not in _MEMBERS:
        return None
    if not any(nodes_of_type(node, *_NESTING, outside=_NOT_INITIALIZER)):
        return None
    ident = child_of_type(variable, "simple_identifier")
    # In code it cannot parse, the grammar can give a property an empty name.
    return None if ident is None or ident.start_byte == ident.end_byte else ident


def _starts_on_opening_line(function) -> bool:
    """Whether a lambda or an anonymous function has code on the line it opens on; an empty one has its closing brace."""

    body = child_of_type(function, "function_body") or function
    code = child_of_type(body, "statements") or body.children[-1]
    return start_line(code) == start_line(function)


def _lambdas(node) -> Lambdas:
    """Where the held functions of a property have their code: whether creating the property runs a line with some of it.

    A function inside another is created when that one runs, and one in an
    anonymous object's body when a member of the object does, or as part of
    the object's own class; those in the object's arguments count.
    """

    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in _LAMBDAS:
            if _starts_on_opening_line(current):
                return Lambdas.ON_CREATION_LINE
        elif current.type not in _NOT_INITIALIZER | {"class_body"}:
            stack.extend(current.children)
    return Lambdas.APART


# How the name of each kind of function is found; None when the node is not one.
_IDENTS = {"function_declaration": _function_ident, "property_declaration": _property_ident}


def _package(data: bytes, root) -> str | None:
    header = child_of_type(root, "package_header")
    ident = child_of_type(header, "identifier") if header is not None else None
    return _compiled(node_text(data, ident)) if ident is not None else None


def _facade(source: str, path: str) -> str:
    """The JVM class that holds a file's top-level functions."""

    found = _JVM_NAME.search(source)
    if found:
        return found.group(1)
    stem = _identifier(PurePosixPath(path).stem)
    if stem[0] in digits:
        stem = f"_{stem}"
    return stem[0].upper() + stem[1:] + "Kt"


class _Reader:
    def __init__(self, data: bytes, source: str, path: str, package: str | None):
        self.data = data
        self.path = path
        self.package = package
        self.facade = _facade(source, path)
        self.found: list[Function] = []

    def _jvm_class(self, chain: list[str]) -> str:
        return ".".join(part for part in (self.package, "$".join(chain or [self.facade])) if part)

    def read(self, node) -> bool:
        """Whether `node` is a function, which it then adds to those found."""

        find = _IDENTS.get(node.type)
        ident = find(node) if find is not None else None
        if ident is None:
            return False
        name = node_text(self.data, ident)
        lambdas = _lambdas(node) if node.type == "property_declaration" else None
        self.found.append(
            Function(
                name=name,
                complexity=complexity(node, _is_decision),
                start_line=start_line(node),
                end_line=end_line(node),
                path=self.path,
                jvm=Jvm(self._jvm_class(_type_chain(self.data, node)), *_compiled_names(name), lambdas),
            )
        )
        return True


def _functions(source: str, path: str) -> tuple[list[Function], bool]:
    data, tree = parse(_blank_annotations(source), "kotlin")
    reader = _Reader(data, source, path, _package(data, tree.root_node))
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if reader.read(node) or node.type in _NESTING or node.type == "function_declaration":
            continue
        stack.extend(reversed(node.children))
    return reader.found, tree.root_node.has_error


_BUILD = frozenset({"build", ".gradle"})
_TEST_ENDINGS = ("Test.kt", "Tests.kt", "Spec.kt")


def _skips(path: PurePosixPath) -> bool:
    """Build output, test source sets and test files.

    A test source set is a folder right under `src` whose name contains
    "test": `test`, `androidTest`, `commonTest`, `testFixtures`.
    """

    parts = path.parts
    below = parts[1:]
    # Build output sits beside `src`; a package called `build` inside it is code.
    # The first part, the walked folder's name, counts as a `src` parent, never as a `build`.
    above_src = parts[1 : parts.index("src")] if "src" in parts else below
    if _BUILD.intersection(above_src) or (below and below[-1].endswith(_TEST_ENDINGS)):
        return True
    return any(
        parent == "src" and "test" in child.lower() and not child.endswith(".kt")
        for parent, child in zip(parts, parts[1:])
    )


SPEC = LanguageSpec(
    name="Kotlin",
    extensions=frozenset({".kt"}),
    skips=_skips,
    functions=_functions,
    reports="Kover's XML report",
    lookup=BY_JVM_CLASS,
    # `build` is left out: a package folder called `build` inside `src/` is code.
    prunes=frozenset({".gradle"}),
)
