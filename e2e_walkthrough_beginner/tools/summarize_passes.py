#!/usr/bin/env python3
"""Summarize comparable full-module states in a MIGRAPHX pass trace."""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


PASS_HEADER = re.compile(r"^Pass:[ \t]*(.*?)[ \t]*\r?$", re.MULTILINE)
MAIN_MODULE = re.compile(r'^module:\s*"main"\s*$')


@dataclass(frozen=True)
class PassRecord:
    """One raw ``Pass:`` record, including either trace representation."""

    raw_index: int
    name: str
    body: str


@dataclass(frozen=True)
class ModuleState:
    """A comparable full-program state headed by ``module: "main"``."""

    state_index: int
    raw_index: int
    pass_name: str
    lines: tuple[str, ...]


def parse_pass_records(text: str) -> list[PassRecord]:
    """Split trace text into raw pass records without conflating duplicate forms."""
    headers = list(PASS_HEADER.finditer(text))
    records: list[PassRecord] = []
    for raw_index, header in enumerate(headers):
        name = header.group(1).strip()
        if not name:
            raise ValueError(f"raw pass record {raw_index} has an empty pass name")
        body_end = headers[raw_index + 1].start() if raw_index + 1 < len(headers) else len(text)
        records.append(PassRecord(raw_index, name, text[header.end() : body_end]))
    return records


def comparable_states(records: Sequence[PassRecord]) -> list[ModuleState]:
    """Return only full-module records, normalized for meaningful comparison."""
    states: list[ModuleState] = []
    for record in records:
        lines = tuple(
            line.rstrip()
            for line in record.body.splitlines()
            if line.strip() and "[INFO]" not in line
        )
        if lines and MAIN_MODULE.fullmatch(lines[0].strip()):
            states.append(
                ModuleState(
                    state_index=len(states),
                    raw_index=record.raw_index,
                    pass_name=record.name,
                    lines=lines,
                )
            )
    return states


def read_trace(path: Path) -> str:
    """Read a trace while preserving undecodable bytes as replacement characters."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        raise ValueError(f"cannot read {path}: {error}") from error


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="MIGRAPHX_TRACE_PASSES output")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Print changed full-module states and totals."""
    args = parse_args(argv)
    try:
        records = parse_pass_records(read_trace(args.trace))
    except ValueError as error:
        raise SystemExit(f"error: {error}") from error
    if not records:
        raise SystemExit(f"error: {args.trace} contains no 'Pass:' records")

    states = comparable_states(records)
    if not states:
        raise SystemExit(
            f"error: {args.trace} has {len(records)} raw pass records but no "
            'full-module states headed by module: "main"'
        )

    print(f"{'state':>5} {'raw':>5}  {'pass':<34} {'lines':>6}  change")
    print("-" * 72)
    previous: tuple[str, ...] | None = None
    changed = 0
    for state in states:
        if previous is None:
            change = "(initial)"
        elif state.lines != previous:
            changed += 1
            change = f"CHANGED {len(state.lines) - len(previous):+d}"
        else:
            previous = state.lines
            continue
        print(
            f"{state.state_index:>5} {state.raw_index:>5}  "
            f"{state.pass_name:<34} {len(state.lines):>6}  {change}"
        )
        previous = state.lines

    print()
    print(
        f"{len(records)} raw records; {len(states)} comparable full-module "
        f"states; {changed} changed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
