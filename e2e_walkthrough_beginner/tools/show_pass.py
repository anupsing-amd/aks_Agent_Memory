#!/usr/bin/env python3
"""Print selected comparable full-module states from a MIGRAPHX pass trace."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from summarize_passes import comparable_states, parse_pass_records, read_trace


def state_index(value: str) -> int:
    """Parse a non-negative full-module state index."""
    try:
        index = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"{value!r} is not an integer") from error
    if index < 0:
        raise argparse.ArgumentTypeError("state indexes must be non-negative")
    return index


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="MIGRAPHX_TRACE_PASSES output")
    parser.add_argument(
        "indexes",
        nargs="+",
        type=state_index,
        help="full-module state indexes reported by summarize_passes.py",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Print each requested state, rejecting malformed or out-of-range input."""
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

    invalid = sorted({index for index in args.indexes if index >= len(states)})
    if invalid:
        requested = ", ".join(str(index) for index in invalid)
        raise SystemExit(
            f"error: state index(es) out of range: {requested}; "
            f"valid range is 0..{len(states) - 1}"
        )

    for index in args.indexes:
        state = states[index]
        print(
            f"===== state {state.state_index} / raw record {state.raw_index}: "
            f"{state.pass_name} ====="
        )
        print("\n".join(state.lines))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
