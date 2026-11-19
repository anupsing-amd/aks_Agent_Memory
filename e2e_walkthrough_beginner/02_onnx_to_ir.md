# 02 — From ONNX to MIGraphX IR

## Central question

**How does one ONNX `QuickGelu` node become the first MIGraphX instructions?**

## Story

The ONNX file presents one node:

```text
com.microsoft.QuickGelu(input) -> output
alpha = 1.702
input/output = float32 [1,1024,2048]
```

MIGraphX does not keep that node opaque. Two source files divide the import job.

### Step 1: the ONNX parser recognizes the name

[`parse_gelu.cpp`](../../../AMDMIGraphX/src/onnx/parse_gelu.cpp) registers several
GELU spellings, including `QuickGelu`. For this spelling, it:

1. takes the first input as `x`;
2. checks that `x` has a floating-point type;
3. reads the ONNX `alpha` attribute;
4. asks the operation-builder system to add `gelu_quick`.

```text
ONNX QuickGelu + alpha
           │
           ▼
builder request: gelu_quick(x, alpha)
```

The parser chooses the meaning of the ONNX node. It delegates construction of
that meaning to the builder.

### Step 2: the builder spells out the formula

[`op/builder/gelu.cpp`](../../../AMDMIGraphX/src/op/builder/gelu.cpp) implements
`gelu_quick`. It inserts:

```text
alpha literal ─┐
               ├─► mul ─► sigmoid ─┐
x parameter ───┘                   ├─► mul ─► result
x parameter ───────────────────────┘
```

That is the model equation, in order:

```text
t0 = 1.702 * x
t1 = sigmoid(t0)
y  = x * t1
```

`insert_common_op` makes the scalar and tensor shapes compatible. In the
recorded initial IR, that introduces `multibroadcast`.

### The recorded initial IR

The first dump in
[`../e2e_walkthrough/qg-passes.txt`](../e2e_walkthrough/qg-passes.txt) is:

```text
@0 = @literal{1.702} -> float_type, {1}, {0}
input = @param:input -> float_type, {1, 1024, 2048}, {2097152, 2048, 1}
@2 = multibroadcast[out_lens={1, 1024, 2048}](@0)
     -> float_type, {1, 1024, 2048}, {0, 0, 0}
@3 = mul(@2,input) -> float_type, {1, 1024, 2048}, {2097152, 2048, 1}
@4 = sigmoid(@3) -> float_type, {1, 1024, 2048}, {2097152, 2048, 1}
@5 = mul(input,@4) -> float_type, {1, 1024, 2048}, {2097152, 2048, 1}
@6 = @return(@5)
```

Read each line as:

```text
result = operation(inputs) -> type, lens, strides
```

Only five IR ideas are needed here.

#### `literal`

`@literal{1.702}` is a value stored in the program rather than supplied at run
time. Its one-element lens is `{1}`. The recorded float value may have the
usual float32 approximation internally.

#### `param`

`@param:input` is a named value the caller must provide at run time. It is the
model's `float32 [1,1024,2048]` input.

#### `return`

`@return(@5)` marks which computed value leaves the module. It is not another
piece of QuickGELU arithmetic.

#### Lens

Lens are dimension lengths: `{1, 1024, 2048}` means the same shape as ONNX
`[1,1024,2048]`. “Lens” answers **how many positions exist along each axis**.

#### Strides

Strides answer **how many elements to move in storage when an index increases
by one along an axis**.

For the dense input:

```text
lens:    {1,       1024, 2048}
strides: {2097152, 2048,    1}
```

- move one position in the last axis: move `1` element;
- move one row in the middle axis: move `2048` elements;
- the first-axis stride is `1024 × 2048 = 2,097,152` elements, although that
  axis has only one position.

Lens describe the logical box. Strides describe how that box maps to storage.

### Why the broadcast has zero strides

The alpha literal contains one value, but `mul` needs to pair an alpha with
every input position. `multibroadcast` presents the one stored value through
tensor-shaped indexing:

```text
logical alpha[0,0,0] ─┐
logical alpha[0,0,1] ─┼──► same stored float: 1.702
logical alpha[0,1,0] ─┤
          ...         ┘
```

Its strides are `{0,0,0}`. Increasing any index moves zero elements, so every
position reads the same alpha. This representation does not require storing
2,097,152 copies of `1.702`.

The formula now maps directly to instruction names:

```text
multibroadcast(literal 1.702)  supplies alpha at every position
mul(alpha, input)              computes 1.702 * x
sigmoid(...)                   computes sigmoid(1.702 * x)
mul(input, ...)                computes x * sigmoid(1.702 * x)
return(...)                    names y as the output
```

## Try it

Set the course paths and generate the model when the generator is available:

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
mkdir -p "$COURSE/artifacts"

python3 "$COURSE/tools/make_quickgelu.py" \
  "$COURSE/artifacts/quickgelu.onnx"
```

Read the current source tree's imported IR:

```bash
"$MIGRAPHX_DRIVER" read \
  "$COURSE/artifacts/quickgelu.onnx" \
  --text -o "$COURSE/artifacts/quickgelu-imported-ir.txt"

cat "$COURSE/artifacts/quickgelu-imported-ir.txt"
```

Then locate the same chain in the supplied recorded pass trace:

```bash
rg -n -m 1 -A 6 'Pass: split_single_dyn_dim' \
  "$COURSE/../e2e_walkthrough/qg-passes.txt"
```

Finally, inspect the two implementation handoff points:

```bash
rg -n -A 8 'opd.onnx_name == "QuickGelu"' \
  "$COURSE/../../../AMDMIGraphX/src/onnx/parse_gelu.cpp"

rg -n -A 24 'struct gelu_quick' \
  "$COURSE/../../../AMDMIGraphX/src/op/builder/gelu.cpp"
```

Instruction numbers and formatting can change with the source revision. Check
the dependency chain and shapes, not a particular `@N`.

## Source and artifact trail

- ONNX name and attribute handling:
  [`../../../AMDMIGraphX/src/onnx/parse_gelu.cpp`](../../../AMDMIGraphX/src/onnx/parse_gelu.cpp)
- QuickGELU formula builder:
  [`../../../AMDMIGraphX/src/op/builder/gelu.cpp`](../../../AMDMIGraphX/src/op/builder/gelu.cpp)
- Recorded initial and transformed IR:
  [`../e2e_walkthrough/qg-passes.txt`](../e2e_walkthrough/qg-passes.txt)
- Recorded generated pointwise formula:
  [`../e2e_walkthrough/qg-src.txt`](../e2e_walkthrough/qg-src.txt)
- Locally imported IR (after running the command):
  `artifacts/quickgelu-imported-ir.txt`

## Stop and check

1. **Which file recognizes ONNX `QuickGelu`?**
   `AMDMIGraphX/src/onnx/parse_gelu.cpp`.

2. **Which file expands its math?**
   `AMDMIGraphX/src/op/builder/gelu.cpp`.

3. **What is the difference between lens and strides?**
   Lens give axis lengths; strides map axis movement to storage movement.

4. **Why are the broadcast strides `{0,0,0}`?**
   Every logical position reuses the same stored alpha.

5. **Which IR instruction computes the final formula step?**
   The second `mul`, combining `x` with the sigmoid result.

## Keep this mental model

**The parser recognizes the ONNX request; the builder expands it into ordinary
IR whose shapes and dataflow make the formula explicit.**
