"""A value that holds functions, scored by the methods a compiler makes for them, as a Cobertura report lists them."""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from dreck.lines import Lines, Method, added, outcomes_or_lines_percent, sum_within
from dreck.model import Block, Function, Held


class Origin(NamedTuple):
    """Where a method comes from: the line it is named after, and whether it is
    the value itself, which no other code creates."""

    line: int
    is_value: bool


Origins = Callable[[Function, Method], Origin | None]


def _ran(lines: Lines) -> bool:
    return any(covered for covered, _total in lines.values())


def _is_unreached(record: Lines, blocks: tuple[Block, ...]) -> bool:
    """Whether the report has lines in the blocks, and none ran."""

    counts = [record[number] for block in blocks for number in range(block.start, block.end + 1) if number in record]
    return bool(counts) and not any(covered for covered, _total in counts)


def _block_of(blocks: tuple[Block, ...], line: int, lines: Lines) -> Block | None:
    """The smallest block that a method named after `line` can be made for: one whose code holds all its lines."""

    holding = [
        block
        for block in blocks
        if block.start <= line <= block.end and all(block.code <= number <= block.end for number in lines)
    ]
    return min(holding, key=lambda block: block.end - block.start, default=None)


def _part_of(held: Held, block: Block, lines: Lines) -> Block:
    """The function of the value that a method made for `block` is part of: the member that
    holds its lines, or else the block that holds `block` and is in no other, by their lines."""

    for member in held.members:
        if all(member.start <= number <= member.end for number in lines):
            return member
    holding = [each for each in held.blocks if each.start <= block.start and block.end <= each.end]
    return max(holding, key=lambda each: each.end - each.start)


def _never_ran(lines: Lines) -> Lines:
    found = Lines()
    found.update((number, (0, total)) for number, (_covered, total) in lines.items())
    found.branches = {number: (0, total) for number, (_happened, total) in lines.branches.items()}
    return found


def _told(block: Block, lines: Lines) -> Lines | None:
    """A method's lines where each has the hits of all the code on it; None when they do not tell whether it ran.

    The code that creates a block runs on the lines it opens and closes on,
    so only the lines between them are the block's alone.
    """

    between = [number for number in lines if block.start < number < block.end]
    if not _ran(lines) or any(lines[number][0] or lines.branches.get(number, (0, 0))[0] for number in between):
        return lines
    happened = any(count for count, _total in lines.branches.values())
    return _never_ran(lines) if (between or lines.branches) and not happened else None


def _share(record: Lines, function: Function, own_counts: bool, origins: Origins) -> float | None:
    """The coverage of the methods made for the value's blocks; None when there are none or they cannot tell.

    Those made for one outermost block, or one member of an object, and for what is inside it count together, as one function.
    """

    held = function.held
    unlisted = set(held.blocks)
    found: dict[Block, list[Lines]] = {}
    is_doubtful = False
    for method, lines in record.methods.items():
        origin = origins(function, method) if method.own_counts == own_counts else None
        block = None if origin is None else _block_of(held.blocks, origin.line, lines)
        if block is None:
            continue
        unlisted.discard(block)
        # Such a method may be made for the code around or beside the block.
        is_doubtful = is_doubtful or not held.shared_lines.isdisjoint(lines)
        told = lines if own_counts or origin.is_value else _told(block, lines)
        if told is None:
            return None
        found.setdefault(_part_of(held, block, lines), []).append(told)
    if not found or (is_doubtful and any(_ran(lines) for made in found.values() for lines in made)):
        return None
    # Where each method has its own counts, a block without one was compiled into the code around it.
    if not own_counts and any(not _is_unreached(record, (block,)) for block in unlisted):
        return None
    outcomes = {block: added(sum_within(lines.branches, function) for lines in made) for block, made in found.items()}
    branchless = [added(sum_within(lines, function) for lines in made) for block, made in found.items() if not outcomes[block][1]]
    return outcomes_or_lines_percent(added(outcomes.values()), branchless)


def methods_percent(record: Lines, function: Function, origins: Origins) -> float | None:
    """The coverage of the methods made for the `blocks` of a value, and of nothing
    else in it; None when the report lists none or cannot tell whether they ran.

    `origins` tells where a method comes from, or None for one of other code.
    When reports of both kinds list the methods, the highest share is taken.
    """

    if _is_unreached(record, function.held.blocks):
        return 0.0
    shares = (_share(record, function, own_counts, origins) for own_counts in (True, False))
    return max((share for share in shares if share is not None), default=None)
