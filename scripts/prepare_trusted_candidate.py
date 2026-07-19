#!/usr/bin/env python3
"""Overlay trusted-base CI controls onto an isolated candidate checkout."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import stat


TRUSTED_PATHS = (
    ".github",
    ".githooks",
    "AGENTS.md",
    "requirements-dev.txt",
    "scripts",
)


class PreparationError(RuntimeError):
    """The trusted or candidate tree cannot be prepared safely."""


def _remove(path: Path) -> None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode):
        shutil.rmtree(path)
    else:
        path.unlink()


def _assert_trusted_tree(path: Path) -> None:
    try:
        entries = (path, *path.rglob("*")) if path.is_dir() else (path,)
        for entry in entries:
            info = entry.lstat()
            if stat.S_ISLNK(info.st_mode):
                raise PreparationError(f"trusted control path is a symlink: {entry}")
            if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise PreparationError(f"trusted control path has an unsafe type: {entry}")
    except OSError as exc:
        raise PreparationError(f"could not inspect trusted control path: {path}") from exc


def prepare(trusted_root: Path, candidate_root: Path, output_root: Path) -> None:
    trusted = trusted_root.resolve(strict=True)
    candidate = candidate_root.resolve(strict=True)
    output = output_root.absolute()
    if output.exists() or output.is_symlink():
        raise PreparationError("output root must not already exist")
    if trusted == candidate or trusted in candidate.parents or candidate in trusted.parents:
        raise PreparationError("trusted and candidate roots must be separate")
    if (
        output == trusted
        or output == candidate
        or output in trusted.parents
        or output in candidate.parents
        or trusted in output.parents
        or candidate in output.parents
    ):
        raise PreparationError("output root overlaps an input root")

    shutil.copytree(candidate, output, symlinks=True)
    try:
        for relative in TRUSTED_PATHS:
            source = trusted / relative
            if not source.exists() or source.is_symlink():
                raise PreparationError(f"trusted control path is missing or unsafe: {relative}")
            _assert_trusted_tree(source)
            destination = output / relative
            _remove(destination)
            if source.is_dir():
                shutil.copytree(source, destination, symlinks=False)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
    except BaseException:
        shutil.rmtree(output, ignore_errors=True)
        raise


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trusted-root", required=True, type=Path)
    parser.add_argument("--candidate-root", required=True, type=Path)
    parser.add_argument("--output-root", required=True, type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        prepare(args.trusted_root, args.candidate_root, args.output_root)
    except (OSError, RuntimeError) as exc:
        raise SystemExit(f"trusted candidate preparation failed: {exc}") from exc
    print(f"prepared trusted candidate at {args.output_root.absolute()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
