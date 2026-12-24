# Adapted from doppel's tests/helpers.py.
import re
import subprocess
from collections.abc import Callable
from pathlib import Path


def write(root: Path, name: str, text: str = "") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def functions(spec, source: str, path: str) -> list:
    """The functions `spec` reads in `source`, parse errors or not."""

    found, _has_error = spec.functions(source, path)
    return found


def complexity_in(spec, source: str, path: str, name: str) -> int:
    return {fn.name: fn.complexity for fn in functions(spec, source, path)}[name]


LINE = re.compile(r"crap (\S+)  cc (\d+)  cov (\S+)  (\S+):(\d+)-(\d+)  (.+)")


def scores(out: str) -> dict[tuple[str, int], tuple[str, str]]:
    """Coverage and CRAP of each printed line, keyed by name and first line."""

    found = {}
    for line in out.splitlines():
        match = LINE.fullmatch(line)
        assert match, line
        found[(match[7], int(match[5]))] = (match[3], match[1])
    return found


def coverages(out: str) -> dict[str, str]:
    """The coverage of each printed line, by name."""

    return {name: coverage for (name, _line), (coverage, _crap) in scores(out).items()}


def fake_xcrun(
    monkeypatch,
    llvm_cov: Callable[[list[str]], str | subprocess.CompletedProcess],
    archs: dict[str, str] | None = None,
    xcrun: bool = True,
) -> None:
    """`xcrun` is on the PATH, or not, and `llvm-cov` answers `llvm_cov(command)`, what it prints or how it ended; git runs.

    `lipo -archs` lists each binary's slices, `archs[name]` or one arm64 slice; an empty `archs[name]` is a file it cannot read.
    """

    ran = subprocess.run

    def lipo(command) -> str | subprocess.CompletedProcess:
        found = (archs or {}).get(Path(command[-1]).name, "arm64")
        return found or subprocess.CompletedProcess(command, 1, stdout="", stderr="can't figure out the architecture")

    def run(command, **kwargs):
        if command[0] != "xcrun":
            return ran(command, **kwargs)
        answer = lipo(command) if command[1] == "lipo" else llvm_cov(command)
        return subprocess.CompletedProcess(command, 0, stdout=answer, stderr="") if isinstance(answer, str) else answer

    monkeypatch.setattr("dreck.llvm.shutil.which", lambda name: f"/usr/bin/{name}" if xcrun else None)
    monkeypatch.setattr("dreck.llvm.subprocess.run", run)


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=dreck", "-c", "user.email=dreck@example.com", "-c", "commit.gpgsign=false", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


def commit_all(root: Path) -> None:
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "committed")
