# Adapted from doppel's src/doppel/treesitter.py, adapted from dryer, https://github.com/unclebob/dryer/blob/66ff6d21a42c04afcad89c78a80066176d1294b0/src/dryer/treesitter.py (0BSD), with `complexity` from crapper's src/crapper/languages/treesitter.py (0BSD).
from functools import lru_cache


@lru_cache(maxsize=None)
def parser_for(language: str):
    from tree_sitter_language_pack import download, get_parser

    download([language])
    return get_parser(language)


def parse(source: str, language: str):
    data = source.encode("utf-8")
    tree = parser_for(language).parse(data)
    return data, tree


def node_text(data: bytes, node) -> str:
    return data[node.start_byte : node.end_byte].decode("utf-8")


def start_line(node) -> int:
    return node.start_point[0] + 1


def end_line(node) -> int:
    row, col = node.end_point
    if col == 0:
        return max(start_line(node), row)
    return row + 1


def child_of_type(node, *types: str):
    for child in node.children:
        if child.type in types:
            return child
    return None


def _descendants(node, outside=()):
    """`node` and every node below it, in source order, leaving out each node of a type in `outside` with all it holds.

    The walk is a stack, not recursion. A generated expression can be deeper
    than Python's call limit.
    """

    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in outside:
            continue
        yield current
        stack.extend(reversed(current.children))


def nodes_of_type(node, *types: str, outside=()):
    """`node` and the nodes below it, at any depth, whose type is one of `types`, none in a node of a type in `outside`."""

    return (found for found in _descendants(node, outside) if found.type in types)


def outermost(node, *types: str):
    """The nodes of one of `types`, `node` included, that lie in no other of them, in source order."""

    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in types:
            yield current
        else:
            stack.extend(reversed(current.children))


def complexity(node, is_decision) -> int:
    """McCabe complexity of `node`: 1 plus each decision in the subtree."""

    return 1 + sum(1 for found in _descendants(node) if is_decision(found))
