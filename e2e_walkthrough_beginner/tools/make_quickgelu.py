#!/usr/bin/env python3
"""Generate the one-node QuickGELU ONNX model used by the walkthrough."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

try:
    import onnx
    from onnx import TensorProto, helper
except ModuleNotFoundError as error:
    if error.name == "onnx":
        raise SystemExit(
            "error: make_quickgelu.py requires the 'onnx' package; "
            "install it with: python3 -m pip install onnx"
        ) from error
    raise


ALPHA = 1.7020000219345093
SHAPE = [1, 1024, 2048]


def build_model() -> onnx.ModelProto:
    """Build and validate a one-node com.microsoft QuickGelu model."""
    input_info = helper.make_tensor_value_info("input", TensorProto.FLOAT, SHAPE)
    output_info = helper.make_tensor_value_info("output", TensorProto.FLOAT, SHAPE)
    node = helper.make_node(
        "QuickGelu",
        inputs=["input"],
        outputs=["output"],
        domain="com.microsoft",
        alpha=ALPHA,
    )
    graph = helper.make_graph([node], "quickgelu", [input_info], [output_info])
    model = helper.make_model(
        graph,
        producer_name="migraphx-e2e-walkthrough",
        opset_imports=[
            helper.make_opsetid("", 17),
            helper.make_opsetid("com.microsoft", 1),
        ],
    )
    onnx.checker.check_model(model)
    return model


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=Path("quickgelu.onnx"),
        help="output model path (default: quickgelu.onnx)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Write the checked model and print a concise description."""
    args = parse_args(argv)
    model = build_model()
    try:
        onnx.save_model(model, args.output)
    except OSError as error:
        raise SystemExit(f"error: cannot write {args.output}: {error}") from error
    print(
        f"wrote {args.output}: com.microsoft.QuickGelu, "
        f"alpha={ALPHA}, float32[1,1024,2048]"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
