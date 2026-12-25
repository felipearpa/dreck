# Adapted from crapper's src/crapper/coverage.py (0BSD): its report-path matching.
"""Match the paths a report names with the selected source files."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote


def normalize_path(path: str) -> str:
    text = unquote(path).replace("\\", "/")
    if text.startswith("file:"):
        text = text[5:]
    while text.startswith("./"):
        text = text[2:]
    while "//" in text:
        text = text.replace("//", "/")
    return text


def _segments(path: str) -> list[str]:
    return [part for part in normalize_path(path).split("/") if part]


def _candidates(path: str) -> list[str]:
    """The ways a report may spell a source file: as given, absolute, and each without `src/`."""

    relative = normalize_path(path)
    absolute = normalize_path(str(Path(path).resolve())) if path else relative
    found: list[str] = []
    for value in (relative, absolute, re.sub(r"^src/", "", relative), re.sub(r"/src/", "/", absolute)):
        if value and value not in found:
            found.append(value)
    return found


def source_parts(paths: list[str]) -> list[tuple[str, ...]]:
    """Each spelling of each selected file, split into folders, once."""

    found: dict[tuple[str, ...], None] = {}
    for path in paths:
        for candidate in _candidates(path):
            parts = tuple(_segments(candidate))
            if parts:
                found.setdefault(parts)
    return list(found)


def _ends_with(parts: list[str], suffix: list[str] | tuple[str, ...]) -> bool:
    return len(suffix) <= len(parts) and parts[len(parts) - len(suffix) :] == list(suffix)


def _longer_source_owns(key: list[str], length: int, sources: list[tuple[str, ...]]) -> bool:
    return any(len(other) > length and _ends_with(key, other) for other in sources)


def _another_source_ends_with(key: list[str], sources: list[tuple[str, ...]], own: set[tuple[str, ...]]) -> bool:
    return any(other not in own and len(other) >= len(key) and _ends_with(list(other), key) for other in sources)


def _forward(keys: list[tuple[str, str]], spellings: list[list[str]], sources: list[tuple[str, ...]]) -> list[str]:
    """Keys that are a spelling plus a prefix, fewest extra folders first."""

    found: list[tuple[int, str]] = []
    for parts in spellings:
        for key, normal in keys:
            key_parts = _segments(normal)
            if _ends_with(key_parts, parts) and not _longer_source_owns(key_parts, len(parts), sources):
                found.append((len(key_parts) - len(parts), key))
    if not found:
        return []
    fewest = min(extra for extra, _key in found)
    return list(dict.fromkeys(key for extra, key in found if extra == fewest))


def _reverse(keys: list[tuple[str, str]], spellings: list[list[str]], sources: list[tuple[str, ...]]) -> str | None:
    """The one key that is a shorter tail of a spelling, and of no other source."""

    own = {tuple(parts) for parts in spellings}
    found: list[str] = []
    for parts in spellings:
        for key, normal in keys:
            key_parts = _segments(normal)
            if not key_parts or len(key_parts) >= len(parts) or not _ends_with(parts, key_parts):
                continue
            if not _another_source_ends_with(key_parts, sources, own):
                found.append(key)
    unique = list(dict.fromkeys(found))
    return unique[0] if len(unique) == 1 else None


def select_key(keys: list[str], path: str, sources: list[tuple[str, ...]]) -> str | None:
    """The report key for one source file.

    An exact path wins. A report path may be the source path plus a prefix
    (`proj/src/a` for `src/a`), the fewest extra folders winning and a tie
    matching nothing. It is not a match when another source file is a longer
    suffix of that key, so `b/main` does not take `a/b/main`. Failing both,
    a key that is a shorter tail of the path matches when no other source
    ends with it.
    """

    normals = [(key, normalize_path(key)) for key in keys]
    candidates = _candidates(path)
    for candidate in candidates:
        for key, normal in normals:
            if normal == candidate:
                return key
    spellings = [parts for parts in (_segments(candidate) for candidate in candidates) if parts]
    forward = _forward(normals, spellings, sources)
    if forward:
        return forward[0] if len(forward) == 1 else None
    return _reverse(normals, spellings, sources)
