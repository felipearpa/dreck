# Adapted from doppel's src/doppel/scan.py, adapted from dryer, https://github.com/unclebob/dryer/blob/66ff6d21a42c04afcad89c78a80066176d1294b0/src/dryer/scan.py (0BSD).
from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

from dreck.discover import spec_of
from dreck.model import Function
from dreck.paths import display_path
from dreck.spec import LanguageSpec


def _read(spec: LanguageSpec, path: Path, file: str) -> tuple[list[Function], bool] | None:
    """The functions of one file and whether it has parse errors; None when it cannot be read."""

    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return spec.functions(source, file)


def read_files(files: list[Path], root: Path) -> tuple[list[Function], list[str], list[str]]:
    """The functions read, the files the grammar could not fully parse, and
    the files that could not be read.

    A file with parse errors is scored as parsed; an unreadable one is left out.
    """

    functions: list[Function] = []
    broken: list[str] = []
    unreadable: list[str] = []
    for path in files:
        spec = spec_of(path)
        if spec is None:
            continue
        file = display_path(path, root)
        read = _read(spec, path, file)
        if read is None:
            unreadable.append(file)
            continue
        found, has_error = read
        if has_error:
            broken.append(file)
        functions.extend(found)
    return functions, broken, unreadable


class UnchangedFiles:
    """The selected files git does not report as changed, each read only the
    first time a question about the reports needs its functions.

    None of their functions prints, so their parse errors and read failures
    are not reported.
    """

    def __init__(self, files: list[Path], root: Path):
        self._files = files
        self._root = root
        self._read: dict[Path, list[Function]] = {}

    def functions(self, wanted: Callable[[LanguageSpec, str], bool]) -> Iterator[Function]:
        """The functions of each file whose language and printed path `wanted` accepts."""

        for path in self._files:
            spec = spec_of(path)
            file = display_path(path, self._root)
            if spec is None or not wanted(spec, file):
                continue
            if path not in self._read:
                read = _read(spec, path, file)
                self._read[path] = [] if read is None else read[0]
            yield from self._read[path]
