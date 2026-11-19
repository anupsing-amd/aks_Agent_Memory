# 00 — The model and the goal

## Central question

**What are we asking MIGraphX to compute, and what will the compiler eventually
produce?**

## Story

Our entire journey starts with one tensor and one equation:

```text
x: float32 [1, 1024, 2048]

y = x * sigmoid(1.702 * x)
```

This operation is **QuickGELU** with `alpha = 1.702`. `sigmoid(z)` means
`1 / (1 + exp(-z))`. The same calculation is performed independently for every
value in `x`; no value needs a neighbor.

The three dimensions are a way to organize the values:

```text
1 group × 1024 rows × 2048 values per row
```

They contain:

```text
1 × 1024 × 2048 = 2,097,152 float32 values
```

For one value, the dataflow is small:

```text
                    ┌───────────┐
x ──┬──────────────►│ final mul │──► y
    │               └─────▲─────┘
    │                     │
    └─► × 1.702 ─► sigmoid┘
```

An ONNX model is the saved recipe. It records the input and output shapes, the
`QuickGelu` node, and its `alpha`; it is not AMD GPU machine code. Think of ONNX
as a recipe card and MIGraphX as the kitchen that turns the recipe into an
executable plan for a chosen target.

```text
ONNX recipe       MIGraphX's editable plan        target code
quickgelu.onnx ─────────► IR ─────────────────► CPU or GPU work
```

The long-term skill is not memorizing one model. It is learning to follow facts
across these layers:

1. **Model:** what computation was requested?
2. **IR:** how does MIGraphX represent and rewrite it?
3. **Target code:** how will the selected device execute it?
4. **Runtime:** were inputs supplied, work executed, and results checked?

QuickGELU is a useful first model because its math is visible while its tensor is
large enough to motivate parallel execution.

## Try it

Use the course conventions from [the course README](README.md):

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
mkdir -p "$COURSE/artifacts"
```

The bundled model generator is
[`tools/make_quickgelu.py`](tools/make_quickgelu.py). Generate the model now:

```bash
python3 "$COURSE/tools/make_quickgelu.py" \
  "$COURSE/artifacts/quickgelu.onnx"
```

Once the model exists, ask ONNX to show its essential facts:

```bash
python3 - "$COURSE/artifacts/quickgelu.onnx" <<'PY'
import sys
import onnx

m = onnx.load(sys.argv[1])
n = m.graph.node[0]
shape = [d.dim_value for d in m.graph.input[0].type.tensor_type.shape.dim]
alpha = next(a.f for a in n.attribute if a.name == "alpha")
print("node:", n.domain + "." + n.op_type)
print("shape:", shape)
print("alpha:", alpha)
PY
```

The stored float may print as approximately `1.7020000219`; that is the
float32 representation of `1.702`, not a different requested formula.

For a visual check, open
`$COURSE/artifacts/quickgelu.onnx` in [Netron](https://netron.app/). Expect one
`com.microsoft.QuickGelu` node from `input` to `output`. Netron shows the model
graph, not the kernels MIGraphX will later create.

The driver is not needed to understand the equation, but verify that the
configured path names a program before later lectures:

```bash
"$MIGRAPHX_DRIVER" --version
```

## Source and artifact trail

- Model generator:
  [`tools/make_quickgelu.py`](tools/make_quickgelu.py)
- Generated model (after running the command): `artifacts/quickgelu.onnx`
- Recorded model description and full senior journey:
  [`../e2e_walkthrough/README.md`](../e2e_walkthrough/README.md)
- MIGraphX QuickGELU parser:
  [`../../../AMDMIGraphX/src/onnx/parse_gelu.cpp`](../../../AMDMIGraphX/src/onnx/parse_gelu.cpp)

## Stop and check

1. **What is the exact input type and shape?**
   `float32 [1, 1024, 2048]`.

2. **How many values does the tensor contain?**
   `2,097,152`.

3. **What does QuickGELU compute here?**
   `y = x * sigmoid(1.702 * x)`, independently per value.

4. **Is the ONNX file already GPU machine code?**
   No. It describes what to compute.

5. **What does Netron show?**
   The saved model graph and metadata, not MIGraphX's eventual GPU launch.

## Keep this mental model

**ONNX states the computation; MIGraphX turns that request into an executable
program for a chosen target.**
