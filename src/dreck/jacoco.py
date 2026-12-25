# Adapted from crapper's src/crapper/coverage.py (0BSD): its JaCoCo reader and its lookup by JVM class.
"""Read a JaCoCo or Kover report, and score a function from the methods of its JVM class."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import NamedTuple

from dreck.lines import percent
from dreck.model import Jvm, Lambdas


class JvmMethod(NamedTuple):
    """One JVM method's instruction counts. `has_line` says whether the report gives its first
    line, as JaCoCo's does. Kover's does not, and credits each line to one method alone."""

    name: str
    missed: int
    covered: int
    has_line: bool


_DOCTYPE = re.compile(r"<!DOCTYPE[^>]*>", re.IGNORECASE)


def _counter(method) -> tuple[int, int] | None:
    for child in method:
        if child.tag == "counter" and child.get("type") == "INSTRUCTION":
            return int(child.get("missed") or "0"), int(child.get("covered") or "0")
    return None


def read_jacoco(text: str) -> dict[str, list[JvmMethod]]:
    """The methods of each JVM class (`pkg.Outer$Inner`) in JaCoCo's XML, and in Kover's, which has its shape without line numbers."""

    found: dict[str, list[JvmMethod]] = {}
    for class_node in ET.fromstring(_DOCTYPE.sub("", text)).iter("class"):
        name = class_node.get("name", "").replace("/", ".")
        for method in class_node:
            counts = _counter(method) if method.tag == "method" else None
            if counts is not None:
                found.setdefault(name, []).append(JvmMethod(method.get("name", ""), *counts, method.get("line") is not None))
    return found


def _of_function(jvm: Jvm, methods: list[str]) -> set[str]:
    starts = (f"{jvm.name}-", f"{jvm.name}$", f"{jvm.inner_name}$")
    return {method for method in methods if method == jvm.name or method.startswith(starts)}


def _of_lambdas(jvm: Jvm, methods: list[str]) -> set[str]:
    """The methods of the lambdas a value holds, `name$lambda$<n>`, or
    `name_delegate$lambda$<n>` when it is delegated.

    Beside a function of the same name, whose lambdas are named alike, the
    first cannot be told to be the value's.
    """

    direct = {method for method in methods if method.startswith(f"{jvm.inner_name}$lambda$")}
    delegated = {method for method in methods if method.startswith(f"{jvm.inner_name}_delegate$lambda$")}
    return delegated if _of_function(jvm, methods) - direct else direct | delegated


def _telling(methods: list[JvmMethod]) -> list[JvmMethod]:
    """The methods that tell whether a lambda sharing its creation line ran.

    One without a line of its own reads as covered once the lambda is
    created, run or not; one not covered at all was not even created.
    """

    if any(method.covered and not method.has_line for method in methods):
        return [method for method in methods if method.has_line]
    return methods


def jvm_percent(methods: list[JvmMethod], jvm: Jvm) -> float | None:
    """Sum the methods one function compiles into, among those of its class; None when it has none there.

    `name-<hash>` is a value-class mangling; `name$<anything>` is a lambda, an
    `internal` module suffix, `$suspendImpl`, or a default-argument bridge.
    Kover writes no line numbers, so overloads share one percentage.
    """

    named = _of_lambdas if jvm.lambdas else _of_function
    names = named(jvm, [method.name for method in methods])
    found = [method for method in methods if method.name in names]
    if jvm.lambdas is Lambdas.ON_CREATION_LINE:
        found = _telling(found)
    if not found:
        return None
    covered = sum(method.covered for method in found)
    return percent(covered, covered + sum(method.missed for method in found))
