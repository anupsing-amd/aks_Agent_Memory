# 04 — Passes and fusion

## Central question

**How does MIGraphX turn three elementwise operations into one GPU-sized unit of work?**

## Plain story

A compiler pass reads a program and may rewrite it. MIGraphX runs many passes,
but most are checks that leave this tiny program unchanged. The important rewrite
here is fusion:

```text
mul(1.702, x) -> sigmoid -> mul(x, ...)
                    |
                    v
one pointwise operation with a scalar submodule
```

The outer operation says, “apply this to every tensor element.” The submodule
says what to do to one element.
### Example
```Example
module: "main"
input = @param:input
result = pointwise(input), [main:pointwise0] // meaning apply refrenced submodule to every element 
@return(result)

module: "main:pointwise0" // recipie for one element
x = @param:x //here x represents one element 
alpha = @literal{1.702}
scaled = mul(alpha, x)
activated = sigmoid(scaled)
result = mul(x, activated)
@return(result)


```

### First learn the trace anatomy

The recorded trace contains 320 pass **records**, not 320 different program
states. A pass name usually prints twice:

```text
Pass: gpu::lowering
input = @param:input ...
...

Pass: gpu::lowering
module: "main"
input = @param:input ...
...
```

These are not “before” and “after.” The first is a main-module-only view. The
second starts with `module: "main"` and includes nested submodules. Compare only
these top-level, full-program records with the previous comparable record.

There are 95 such comparable states in this recording. During
`gpu::compile_ops`, the trace also shows passes over a copied six-line pointwise
submodule. Those are a **nested pass pipeline**, not sudden changes to `main`.
Finally, the driver prints the completed program again, which can fool a naive
line diff.

```text
320 pass records
  -> 95 comparable "module: main" states
  -> 12 textual changes
  -> about 6 substantive transformations
```

### Before and after fusion

Before:

```text
@3 = mul(@2,input)
@4 = sigmoid(@3)
@5 = mul(input,@4)
@6 = @return(@5)
```

After `fuse_pointwise_reduce`:

```text
module: "main"
input = @param:input ...
@1 = pointwise(input), [main:pointwise0]
@2 = @return(@1)

module: "main:pointwise0"
x0 = @param:x0 -> float_type, {1}, {0}
@1 = @literal{1.702}
@2 = mul(@1,x0)
@3 = sigmoid(@2)
@4 = mul(x0,@3)
@5 = @return(@4)
```

The `{1}, {0}` shapes are scalar. The submodule does not know the full tensor
has 2,097,152 elements.

### Why these operations are eligible

An operation advertises attributes. Unary and binary operator bases normally
publish `pointwise: true` and a `point_op` C++ expression. For example,
`sigmoid` supplies:

```text
1.f / (1.f + ${function:exp}(-${0}))
```

That single contract serves two later decisions:

1. the fusion pass may combine the operation with neighboring pointwise work;
2. the C++ generator knows how to emit its per-element expression.

Eligibility does not mean every eligible operation must fuse. Graph structure,
shape/layout rules, multiple users, and pass policy still matter.

### Fusion and DCE are partners

Fusion builds a replacement submodule and can leave old `-deleted` module
snapshots behind. `dead_code_elimination` (DCE) removes instructions and modules
that no live result uses.

```text
fusion: build useful replacement + leave old breadcrumbs
DCE:    remove unreachable breadcrumbs
```

DCE appears 132 times in this trace because it is routinely scheduled after
rewriting passes. It is a janitor, not evidence that 132 meaningful things died.

### Why some textual changes are not new computation

The summary reports 12 textual changes, but only about six substantive
transformations:

- `fuse_attention` only reorders the parameter and literal; this model has no
  attention to fuse.
- `gpu::write_literals` finds no remaining tensor literal because `1.702` is
  already embedded in the kernel.
- `schedule` has no useful concurrency to create for one kernel and one stream.
- the final `eliminate_identity` entry includes the driver's extra final print;
  it is not a last rewrite.
- the DCE states after `replace_allocate` and `compile_ops` are cleanup of those
  preceding transformations.

This is why compiler traces must be interpreted semantically, not by counting
changed lines.

## Optional deeper layer

The merged module keeps the producer's name. Temporary names such as
`main:pointwise0:main:pointwise1-deleted` record merge history. DCE removes them
afterward. Read the implementation in
[`fuse_pointwise.cpp`](../../../AMDMIGraphX/src/fuse_pointwise.cpp) and the
pointwise attributes in
[`unary.hpp`](../../../AMDMIGraphX/src/include/migraphx/op/unary.hpp) and
[`binary.hpp`](../../../AMDMIGraphX/src/include/migraphx/op/binary.hpp).

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver

rg -n 'Pass: fuse_pointwise_reduce|module: "main:pointwise0"|Pass: gpu::lowering' \
  "$COURSE/../e2e_walkthrough/qg-passes.txt"

printf 'pass records: '
rg -c '^Pass: ' "$COURSE/../e2e_walkthrough/qg-passes.txt"
printf 'full main-module records: '
rg -c '^module: "main"$' "$COURSE/../e2e_walkthrough/qg-passes.txt"
```

To make a local Linux trace:

```bash
mkdir -p "$COURSE/artifacts"
python3 "$COURSE/tools/make_quickgelu.py" "$COURSE/artifacts/quickgelu.onnx"
MIGRAPHX_TRACE_PASSES=1 "$MIGRAPHX_DRIVER" compile \
  "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu.mxr" \
  >"$COURSE/artifacts/qg-passes-local.txt" 2>&1
```

Local pass counts can differ with the MIGraphX revision.

## Source and artifact trail

- [Recorded pass trace](../e2e_walkthrough/qg-passes.txt)
- [Senior end-to-end explanation](../e2e_walkthrough/README.md)
- [Pointwise fusion implementation](../../../AMDMIGraphX/src/fuse_pointwise.cpp)
- [Sigmoid point expression](../../../AMDMIGraphX/src/include/migraphx/op/sigmoid.hpp)

## Stop and check

1. **Are the two prints after a pass a before/after pair?**  
   No. They are main-only and full-program views of the same state.

2. **Which states should a trace summarizer compare?**  
   Successive records beginning with `module: "main"`.

3. **What does the fused submodule describe?**  
   Scalar math for one element.

4. **Why does DCE run so often?**  
   It cleans unreachable leftovers after many rewriting passes.

5. **Does `pointwise: true` guarantee fusion?**  
   No. It grants eligibility; graph and pass constraints still decide.

## Keep this mental model

**A pass trace is a log of views, not a flipbook of unique states; fusion packs
per-element math into a submodule, and DCE removes the abandoned pieces.**
