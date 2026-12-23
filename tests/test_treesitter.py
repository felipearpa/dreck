from dreck.treesitter import node_text, nodes_of_type, parse


def found(source, *types, **options):
    data, tree = parse(source, "javascript")
    value = tree.root_node.children[0].children[0]
    return [node_text(data, node) for node in nodes_of_type(value, *types, **options)]


def test_given_types_when_searching_then_the_node_and_all_below_it_are_found_in_source_order():
    source = "[a, f([b, [1]]), 2];"
    assert found(source, "array") == ["[a, f([b, [1]]), 2]", "[b, [1]]", "[1]"]
    assert found(source, "number", "identifier") == ["a", "f", "b", "1", "2"]


def test_given_no_node_of_the_types_when_searching_then_nothing_is_found():
    assert found("[a, 1];", "arrow_function") == []


def test_given_a_tree_deeper_than_the_call_limit_when_searching_then_its_deepest_node_is_found():
    assert found("[" * 3000 + "a" + "]" * 3000 + ";", "identifier") == ["a"]


def test_given_types_to_stay_outside_of_when_searching_then_nothing_in_them_is_found():
    source = "[a, f(b, [c]), { d: e }];"
    assert found(source, "identifier", outside=("arguments", "object")) == ["a", "f"]
