#!/usr/bin/env python3
"""Extract embedded GPU code objects from a compiled MIGraphX JSON dump."""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any


UNSAFE_FILENAME = re.compile(r"[^A-Za-z0-9_.-]+")


def code_objects(node: Any) -> Iterator[tuple[str, list[int]]]:
    """Recursively yield colocated symbol names and integer byte arrays."""
    if isinstance(node, dict):
        name = node.get("symbol_name")
        data = node.get("code_object")
        # Current MIGraphX JSON wraps binary data as {"bytes": [...]};
        # older dumps emitted the integer array directly.
        if isinstance(data, dict):
            data = data.get("bytes")
        if (
            isinstance(name, str)
            and name
            and isinstance(data, list)
            and all(isinstance(value, int) and not isinstance(value, bool) for value in data)
        ):
            yield name, data
        for value in node.values():
            yield from code_objects(value)
    elif isinstance(node, list):
        for value in node:
            yield from code_objects(value)


def safe_stem(symbol_name: str) -> str:
    """Convert an arbitrary symbol into a short, non-traversing filename stem."""
    stem = UNSAFE_FILENAME.sub("_", symbol_name).strip("._-")
    return (stem or "code_object")[:80]


def unique_destination(outdir: Path, stem: str, used: set[str]) -> Path:
    """Choose a destination that does not collide with this run or existing files."""
    suffix = 0
    while True:
        numbered = stem if suffix == 0 else f"{stem}_{suffix}"
        filename = f"{numbered}.hsaco"
        destination = outdir / filename
        if filename not in used and not destination.exists():
            used.add(filename)
            return destination
        suffix += 1


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program_json", type=Path, help="compiled program JSON")
    parser.add_argument("output_dir", type=Path, help="directory for .hsaco files")
    return parser.parse_args(argv)


def load_json(path: Path) -> Any:
    """Load JSON with contextual errors."""
    try:
        with path.open("r", encoding="utf-8") as source:
            return json.load(source)
    except OSError as error:
        raise ValueError(f"cannot read {path}: {error}") from error
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"invalid JSON in {path}: {error}") from error


def main(argv: Sequence[str] | None = None) -> int:
    """Extract every valid embedded code object without overwriting files."""
    args = parse_args(argv)
    try:
        program = load_json(args.program_json)
        args.output_dir.mkdir(parents=True, exist_ok=True)
    except (ValueError, OSError) as error:
        raise SystemExit(f"error: {error}") from error
    if not args.output_dir.is_dir():
        raise SystemExit(f"error: output path is not a directory: {args.output_dir}")

    extracted = 0
    used: set[str] = set()
    for symbol_name, values in code_objects(program):
        invalid = next((value for value in values if not 0 <= value <= 255), None)
        if invalid is not None:
            raise SystemExit(
                f"error: code_object for {symbol_name!r} contains "
                f"out-of-range byte {invalid}"
            )
        destination = unique_destination(
            args.output_dir, safe_stem(symbol_name), used
        )
        try:
            destination.write_bytes(bytes(values))
        except OSError as error:
            raise SystemExit(f"error: cannot write {destination}: {error}") from error
        print(f"{destination.name}: {len(values)} bytes ({symbol_name})")
        extracted += 1

    if extracted == 0:
        raise SystemExit(
            "error: no objects containing both a non-empty symbol_name and "
            "a code_object byte array were found"
        )
    print(f"extracted {extracted} code object(s) to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
