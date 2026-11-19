# 12 — Next steps and exercises

## Central question

**How do I turn this one walkthrough into a repeatable way to learn and change
MIGraphX safely?**

## Plain story

You do not become effective by memorizing the repository. You become effective
by repeating a short evidence loop:

```text
make one small hypothesis
  -> change one input or setting
  -> capture IR/source/output
  -> compare before and after
  -> explain the first meaningful difference
  -> verify correctness
```

The exercises below grow from model inspection to a small operator extension.
Keep separate artifact names, record your command, and change one variable at a
time. Exact pass counts, source text, and assembly depend on the revision,
compiler, and GPU.

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
export REPO="$COURSE/../../.."
mkdir -p "$COURSE/artifacts"

python3 "$COURSE/tools/make_quickgelu.py" \
  "$COURSE/artifacts/quickgelu.onnx"
```

## Exercise ladder

### 1. Inspect, then change `alpha`

Print the node, shape, and `alpha`. Save a second model with `alpha = 0.5`
without editing the original:

```bash
python3 - "$COURSE/artifacts/quickgelu.onnx" \
  "$COURSE/artifacts/quickgelu-alpha05.onnx" <<'PY'
import sys
import onnx

m = onnx.load(sys.argv[1])
n = m.graph.node[0]
shape = [d.dim_value for d in m.graph.input[0].type.tensor_type.shape.dim]
a = next(a for a in n.attribute if a.name == "alpha")
print(n.domain, n.op_type, shape, a.f)
a.f = 0.5
onnx.save(m, sys.argv[2])
PY

"$MIGRAPHX_DRIVER" read "$COURSE/artifacts/quickgelu-alpha05.onnx" --text \
  -o "$COURSE/artifacts/qg-alpha05-ir.txt"
rg -n '0\.5|sigmoid|mul' "$COURSE/artifacts/qg-alpha05-ir.txt"
```

**Hint:** the graph topology should stay the same; the literal should change.

**Answer:** `alpha` changes the value entering `sigmoid`, not the number of
primitive operations. Generated constants and numerical output can change.

### 2. Change the shape

Create another copy with input and output shape `[1,256,256]`:

```bash
python3 - "$COURSE/artifacts/quickgelu.onnx" \
  "$COURSE/artifacts/quickgelu-small.onnx" <<'PY'
import sys
import onnx

m = onnx.load(sys.argv[1])
for value in [*m.graph.input, *m.graph.output]:
    dims = value.type.tensor_type.shape.dim
    for d, n in zip(dims, [1, 256, 256]):
        d.dim_value = n
onnx.checker.check_model(m)
onnx.save(m, sys.argv[2])
PY

"$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu-small.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu-small.mxr"
"$MIGRAPHX_DRIVER" read "$COURSE/artifacts/quickgelu-small.mxr" --text \
  -o "$COURSE/artifacts/qg-small-final.txt"
rg -n 'global=.*local=|shape' "$COURSE/artifacts/qg-small-final.txt"
```

**Hint:** compare element count, launch geometry, and vectorization; do not
assume all three change.

**Answer:** the formula is unchanged, while tensor size and usually global work
change. Local size or vector width may remain the same because they are chosen
under separate constraints.

### 3. Trace the parser

Starting only from the spelling `QuickGelu`, identify registration, attribute
reading, builder, and primitive IR:

```bash
cd "$REPO"
rg -n '"QuickGelu"|gelu_quick' \
  AMDMIGraphX/src/onnx AMDMIGraphX/src/op/builder
rg -n 'register_op_parser|get_op_parsers|op_parser<' \
  AMDMIGraphX/src/onnx
```

**Hint:** follow the name returned by `operators()`, then the string passed to
`op::builder::add`.

**Answer:** `parse_gelu` registers `QuickGelu`, reads `alpha`, calls
`gelu_quick`, and the builder emits `literal -> mul -> sigmoid -> mul`.

### 4. Summarize the pass pipeline

Capture a local trace and reduce it to a short story:

```bash
MIGRAPHX_TRACE_PASSES=1 \
  "$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/qg-pass-study.mxr" \
  >"$COURSE/artifacts/qg-pass-study.txt" 2>&1

rg -n '^Pass:|pointwise|gpu::precompile_op|gpu::code_object|check_context' \
  "$COURSE/artifacts/qg-pass-study.txt"
```

**Hint:** report transformations, not every cleanup pass.

**Answer:** a useful summary is: primitive pointwise IR is fused, GPU lowering
introduces buffers and a compile placeholder, compilation replaces the
placeholder with a code object, and final passes schedule/reuse memory and add
the context guard. Names and counts can vary by revision.

### 5. Disable pointwise fusion

Compile the same model with fusion disabled and compare:

```bash
MIGRAPHX_DISABLE_POINTWISE_FUSION=1 MIGRAPHX_TRACE_PASSES=1 \
  "$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/qg-nofuse.mxr" \
  >"$COURSE/artifacts/qg-nofuse-passes.txt" 2>&1

rg -c 'gpu::code_object' \
  "$COURSE/artifacts/qg-pass-study.txt" \
  "$COURSE/artifacts/qg-nofuse-passes.txt"
```

**Hint:** inspect the final IR too; trace text may repeat instructions across
many snapshots, so raw occurrence counts are not kernel counts.

**Answer:** without fusion, separate pointwise stages generally survive into
more kernels and intermediate buffers. Compare corresponding final snapshots,
not totals across the whole trace.

### 6. Dump generated source and assembly

```bash
MIGRAPHX_GPU_DUMP_SRC=1 MIGRAPHX_GPU_DUMP_ASM=1 \
  "$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/qg-dump.mxr" \
  >"$COURSE/artifacts/qg-src-asm-local.txt" 2>&1

rg -n 'mul_sigmoid_mul_kernel|amdgcn_target|global_(load|store)' \
  "$COURSE/artifacts/qg-src-asm-local.txt"
```

**Hint:** compiler capability probes may also be dumped. Anchor analysis at the
kernel symbol and your GPU's target.

**Answer:** source shows the generated kernel-level computation; assembly shows
the target compiler's lowering. Neither is a one-to-one copy of the original
ONNX node.

### 7. Verify before measuring

```bash
"$MIGRAPHX_DRIVER" verify "$COURSE/artifacts/quickgelu.onnx" --gpu
"$MIGRAPHX_DRIVER" verify "$COURSE/artifacts/quickgelu.onnx" --gpu \
  --layerwise
```

If needed, use `--per-instruction`. `--rms-tol` controls the ordinary RMS
check. To also enforce `--atol` and `--rtol`, set
`MIGRAPHX_VERIFY_ENABLE_ALLCLOSE=1`; the elementwise rule is
`abs(actual-reference) < atol + rtol*abs(reference)`.

**Hint:** use defaults first. Choose tighter tolerances from a numerical
requirement, not because smaller looks better.

**Answer:** output verification establishes agreement with the reference under
selected tolerances. Layerwise/per-instruction modes localize divergence; they
do not prove bitwise identity.

### 8. Trace an unfamiliar operator

Choose a small ONNX operator such as `LeakyRelu`. Complete the worksheet from
[lecture 11](11_source_navigation.md):

```bash
cd "$REPO"
rg -n 'LeakyRelu|leaky_relu' \
  AMDMIGraphX/src AMDMIGraphX/test
```

Then locate its parser, emitted IR/op, tests, pipeline changes, compiler path,
and runtime operation.

**Hint:** naming conventions are clues, not contracts. Search both ONNX
spelling and likely internal spellings.

**Answer:** there is no single filename answer valid for every operator. A
complete answer names each representation boundary and cites source or trace
evidence. If it ends as `gpu::code_object`, the generic load/launch path is the
same as QuickGELU even when frontend and compilation paths differ.

### 9. Design and add a simple pointwise operator

Start as a paper design before editing code. For a unary `softsign`:

```text
y = x / (1 + abs(x))
```

List:

1. operator semantics and supported types;
2. shape rule;
3. host/reference computation;
4. pointwise expression used by generated GPU code;
5. registration or parser needs;
6. builder/operator/parse/verify tests;
7. source dump and ref-vs-GPU verification.

**Hint:** inspect existing simple unary operations and the extension discussion
in the [senior code-generation document](../e2e_walkthrough/codegen.md).

**Answer:** at a safe high level, a plain pointwise operation usually provides
the semantic operation plus pointwise code-generation metadata/expression,
then relies on common unary shape logic, pointwise fusion, C++ generation,
vectorization, launch geometry, allocation, compilation, and runtime. If it
must be imported from ONNX, add parser registration and attribute handling.
Add focused builder/operator tests, parser tests when applicable, reference
verification, and GPU verification. Do not copy the senior hypothetical
snippet blindly: interfaces evolve, so use nearby current operators and tests
as the implementation contract.

## Extension mechanics: what is automatic and what is not

For an ordinary elementwise operator, MIGraphX's shared machinery can often
provide:

```text
same-shape inference
  -> pointwise fusion eligibility
  -> generated scalar expression
  -> vector instantiation
  -> launch geometry
  -> output allocation
  -> code-object loading and launch
```

You still own semantics, type/domain rules, numerical behavior, attributes,
frontend parsing if needed, and tests. Reductions, layout-changing operations,
library-backed operations, multi-output operations, or target-specific
algorithms need more than the simple pointwise route. Start from the closest
current operation, then verify which shared interfaces it actually uses.

Useful current entry points:

- [Unary operator base](../../../AMDMIGraphX/src/include/migraphx/op/unary.hpp)
- [Operation headers](../../../AMDMIGraphX/src/include/migraphx/op)
- [Operator builders](../../../AMDMIGraphX/src/op/builder)
- [Pointwise fusion](../../../AMDMIGraphX/src/fuse_pointwise.cpp)
- [C++ generator](../../../AMDMIGraphX/src/cpp_generator.cpp)
- [Pointwise GPU compiler](../../../AMDMIGraphX/src/targets/gpu/jit/pointwise.cpp)
- [Operator tests](../../../AMDMIGraphX/test/op)
- [ONNX parser tests](../../../AMDMIGraphX/test/onnx/parse)
- [ONNX verification tests](../../../AMDMIGraphX/test/onnx/verify)

## What to learn next

Choose the next topic from the problem you want to solve:

- **Frontend work:** ONNX domains, dynamic dimensions, broadcasting, and parser
  diagnostics.
- **Graph optimization:** matcher APIs, rewrite legality, dead-code
  elimination, and pass tests.
- **GPU backend:** layouts, memory coloring, scheduling, tuning, and specialized
  compiler/library paths.
- **Code generation:** scalar semantics, vectorization, launch geometry,
  generated headers, and compiler flags.
- **Numerics:** precision conversion, fast math, tolerance design, NaN/Inf, and
  reproducible input sets.
- **Runtime:** streams, events, asynchronous ownership, serialization, and
  target compatibility.
- **Engineering practice:** build/test subsets, formatting, reviewable commits,
  CI, and debugging with minimized models.

Read code on demand. Keep a personal source map of stable symbols and update it
as the repository changes. **Do not try to memorize the whole repository.**

## Backend diagnostics for later

These controls become useful after the basic pipeline is familiar:

- `MIGRAPHX_TRACE_SCHEDULE=1` annotates scheduling decisions.
- `MIGRAPHX_TRACE_BENCHMARKING=1` (up to `3`) shows tuning candidates and
  progressively more benchmark detail.
- `MIGRAPHX_SKIP_BENCHMARKING=1` selects the first available solution instead
  of timing candidates. Use it for diagnosis, not performance conclusions.
- `MIGRAPHX_GPU_COMPILE_PARALLEL=N` limits parallel JIT compilation.
- `MIGRAPHX_MLIR_DUMP=<dir>` and `MIGRAPHX_TRACE_MLIR=2` expose rocMLIR paths.
  They produce nothing for this pointwise QuickGELU kernel; they matter for
  eligible convolution, dot, backward-convolution, or attention paths.

Enable one diagnostic at a time and record the command, source revision, GPU,
and environment. A diagnostic trace is evidence about that run, not a stable
compiler API.

## Source and artifact trail

- [Senior end-to-end recording](../e2e_walkthrough/README.md)
- [Senior code-generation and extension guide](../e2e_walkthrough/codegen.md)
- [Recorded fused pass trace](../e2e_walkthrough/qg-passes.txt)
- [Recorded no-fusion trace](../e2e_walkthrough/qg-passes-nofuse.txt)
- [Recorded generated source](../e2e_walkthrough/qg-src.txt)
- [Recorded assembly](../e2e_walkthrough/qg-asm.txt)
- [Current GPU pass pipeline](../../../AMDMIGraphX/src/targets/gpu/target.cpp)
- [Current QuickGELU parser](../../../AMDMIGraphX/src/onnx/parse_gelu.cpp)
- [Current QuickGELU builder](../../../AMDMIGraphX/src/op/builder/gelu.cpp)

## Stop and check

1. **What should change in one experiment?**  
   One main variable, so the first meaningful difference is explainable.

2. **Should every pass in the pipeline be memorized?**  
   No. Learn the major boundaries and inspect the current ordered list.

3. **What must happen before trusting a performance comparison?**  
   Verify correctness, use equivalent inputs/settings, and avoid tracing
   overhead.

4. **Does adding a pointwise operator usually require a new runtime launcher?**  
   No. Shared code generation and `gpu::code_object` runtime normally handle
   the launch.

5. **When is the simple pointwise extension recipe insufficient?**  
   When semantics involve reductions, layouts, multiple outputs, libraries,
   specialized algorithms, or other non-elementwise behavior.

## Keep this mental model

**Long-term MIGraphX skill is a loop—trace one representation, make one small
change, capture evidence, verify the result, and deepen only the layer the
current problem requires.**
