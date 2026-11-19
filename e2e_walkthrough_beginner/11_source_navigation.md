# 11 — Source navigation

## Central question

**Given any ONNX operator, how can I trace it from parser registration to GPU
runtime without reading the whole repository?**

## Plain story

Treat source navigation as following one value through boundaries. For an
operator such as QuickGELU, use this repeatable chain:

```text
ONNX name
  -> parser registration and parse()
  -> builder or primitive operations
  -> ordinary MIGraphX IR
  -> target pipeline and graph passes
  -> GPU lowering to gpu::precompile_op
  -> registered compiler and generated code
  -> gpu::code_object
  -> finalize and runtime launch
```

At each boundary, write down only four facts:

```text
input name/shape -> representation now -> file/function -> next representation
```

This small notebook is more durable than memorizing line numbers, which move.

### 1. Start from the external name

QuickGELU appears in ONNX as `com.microsoft.QuickGelu`. Search the exact
operator spelling. `parse_gelu` derives from `op_parser<parse_gelu>`, and its
`operators()` list includes `QuickGelu`. The `op_parser` base uses automatic
registration; the ONNX parser builds its map from all registered parsers.

The QuickGELU branch reads `alpha` and calls the `gelu_quick` builder.

### 2. Follow a builder until primitive IR appears

`gelu_quick` is not a runtime kernel operation. Its builder inserts ordinary
MIGraphX operations:

```text
alpha literal ----\
                   mul -> sigmoid --\
x ----------------/                 mul -> y
x ---------------------------------/
```

After parsing, investigate the emitted `mul`, `sigmoid`, shapes, literals, and
uses. The IR—not the ONNX node—is what later passes consume.

### 3. Find the selected target pipeline

The GPU target owns the ordered pass list. Read it in groups:

1. target-independent rewrites and simplification;
2. fusion, including pointwise fusion;
3. backend lowering, allocation, compilation, scheduling, and context checks.

Do not memorize every pass. Capture the few passes that change your operator
and verify them against `MIGRAPHX_TRACE_PASSES=1`.

### 4. Follow lowering, then compiler dispatch

GPU lowering turns supported work into target operations. For generated
kernels it commonly produces `gpu::precompile_op`, carrying the operation to
compile plus its data and output-buffer inputs.

`compile_ops` asks the compiler registry for an implementation. For pointwise
work, the pointwise compiler and C++ generator produce the kernel source;
`compile_hip_code_object` invokes the toolchain and returns bytes. The
placeholder is replaced with `gpu::code_object`.

Operator-specific paths can differ: library calls, MLIR, CK, or specialized
compilers may branch away from pointwise JIT. Let the IR and registry search
tell you which path applies.

### 5. End at runtime

The runtime path is operator-agnostic once a `gpu::code_object` exists:

```text
code_object_op::finalize
  -> kernel constructor
  -> hipModuleLoadData
  -> hipModuleGetFunction

program::eval -> generic_eval
  -> code_object_op::compute
  -> kernel::launch
  -> hipExtModuleLaunchKernel
```

You have completed the trace when you can connect the external operator to the
final operation that executes it and identify the representation at every
handoff.

## A durable source map

Use symbols first and line numbers second:

- [ONNX parser registry interface](../../../AMDMIGraphX/src/onnx/include/migraphx/onnx/op_parser.hpp)
- [ONNX parser registry implementation](../../../AMDMIGraphX/src/onnx/op_parser.cpp)
- [ONNX parser map construction](../../../AMDMIGraphX/src/onnx/onnx_parser.cpp)
- [QuickGELU parser](../../../AMDMIGraphX/src/onnx/parse_gelu.cpp)
- [GELU builders](../../../AMDMIGraphX/src/op/builder/gelu.cpp)
- [GPU pipeline](../../../AMDMIGraphX/src/targets/gpu/target.cpp)
- [Pointwise fusion](../../../AMDMIGraphX/src/fuse_pointwise.cpp)
- [GPU lowering](../../../AMDMIGraphX/src/targets/gpu/lowering.cpp)
- [Compile planning and replacement](../../../AMDMIGraphX/src/targets/gpu/compile_ops.cpp)
- [Compiler registry dispatch](../../../AMDMIGraphX/src/targets/gpu/compiler.cpp)
- [Pointwise compiler](../../../AMDMIGraphX/src/targets/gpu/jit/pointwise.cpp)
- [IR-to-C++ generator](../../../AMDMIGraphX/src/cpp_generator.cpp)
- [HIP code-object compilation](../../../AMDMIGraphX/src/targets/gpu/compile_hip_code_object.cpp)
- [Code-object runtime operation](../../../AMDMIGraphX/src/targets/gpu/code_object_op.cpp)
- [HIP load and launch wrapper](../../../AMDMIGraphX/src/targets/gpu/kernel.cpp)
- [Ordered evaluator](../../../AMDMIGraphX/src/program.cpp)

### Tests answer three different questions

- A **parse test** checks that an ONNX file becomes the expected MIGraphX IR:
  [QuickGELU parse test](../../../AMDMIGraphX/test/onnx/parse/gelu_quick_test.cpp).
- A **verify test** evaluates known inputs and compares numerical output:
  [QuickGELU verify test](../../../AMDMIGraphX/test/onnx/verify/gelu_quick_test.cpp).
- A **builder test** checks the builder's expansion independently of ONNX:
  [GELU builder test](../../../AMDMIGraphX/test/op/builder/gelu_test.cpp).

The repository's generated test model uses shape `[3,3]` and `alpha = 0.5`
([generator](../../../AMDMIGraphX/test/onnx/gen_onnx.py)). This walkthrough
uses `[1,1024,2048]` and `alpha = 1.702`. The test is evidence for parser,
builder, and numerical behavior; it is **not** the same workload, launch
geometry, constant, or recorded assembly as this walkthrough.

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
cd "$COURSE/../../.."
```

Trace the frontend:

```bash
rg -n '"QuickGelu"|gelu_quick' \
  AMDMIGraphX/src/onnx AMDMIGraphX/src/op AMDMIGraphX/test/onnx AMDMIGraphX/test/op

rg -n 'register_op_parser|get_op_parsers|op_parser<' \
  AMDMIGraphX/src/onnx

rg -n 'alpha|insert_common_op|sigmoid' \
  AMDMIGraphX/src/onnx/parse_gelu.cpp \
  AMDMIGraphX/src/op/builder/gelu.cpp
```

Trace the backend by stable symbols:

```bash
rg -n 'fusion_pipeline|backend_pipeline|lowering|compile_ops|check_context' \
  AMDMIGraphX/src/targets/gpu/target.cpp

rg -n 'gpu::precompile_op|insert_precompile_op' \
  AMDMIGraphX/src/targets/gpu/lowering.cpp \
  AMDMIGraphX/src/targets/gpu/compile_ops.cpp

rg -n 'pointwise_compiler|compile_hip_code_object|code_object_op' \
  AMDMIGraphX/src/targets/gpu AMDMIGraphX/src/cpp_generator.cpp

rg -n 'hipModuleLoadData|hipModuleGetFunction|hipExtModuleLaunchKernel' \
  AMDMIGraphX/src/targets/gpu/{code_object_op,kernel}.cpp
```

Correlate source with observed representations:

```bash
mkdir -p "$COURSE/artifacts"
python3 "$COURSE/tools/make_quickgelu.py" \
  "$COURSE/artifacts/quickgelu.onnx"

"$MIGRAPHX_DRIVER" read "$COURSE/artifacts/quickgelu.onnx" --text \
  -o "$COURSE/artifacts/qg-parsed.txt"

MIGRAPHX_TRACE_PASSES=1 \
  "$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu.mxr" \
  >"$COURSE/artifacts/qg-passes-local.txt" 2>&1

rg -n 'sigmoid|pointwise|gpu::precompile_op|gpu::code_object|check_context' \
  "$COURSE/artifacts/qg-parsed.txt" \
  "$COURSE/artifacts/qg-passes-local.txt"
```

When no GPU is available, practice the same correlation on the
[recorded pass trace](../e2e_walkthrough/qg-passes.txt),
[recorded generated source](../e2e_walkthrough/qg-src.txt), and
[senior code-generation map](../e2e_walkthrough/codegen.md).

## Repeatable operator-trace worksheet

For the next unfamiliar operator, fill this in:

```text
ONNX spelling/domain:
parser class and registration:
attributes read:
builder or primitive op emitted:
parsed IR:
passes that materially change it:
lowered GPU operation:
compiler selected:
generated source/symbol:
runtime operation:
parse / builder / verify tests:
```

If a row is unknown, search the representation from the previous row. Do not
jump directly from ONNX spelling to assembly.

## Stop and check

1. **What representation do GPU passes consume for QuickGELU?**  
   Primitive MIGraphX IR inserted by the `gelu_quick` builder.

2. **Where is parser registration expressed?**  
   Through `op_parser<parse_gelu>` automatic registration and its
   `operators()` names.

3. **Must every operator use the pointwise compiler?**  
   No. Specialized and library-backed paths exist.

4. **What is the difference between parse and verify tests?**  
   Parse tests compare IR; verify tests compare evaluated values.

5. **Why should the `[3,3]`, `alpha=.5` test not predict this walkthrough's
   assembly?**  
   Its shape and constant differ from `[1,1024,2048]`, `alpha=1.702`.

## Keep this mental model

**Trace one representation at a time: external name, parser, builder, IR,
passes, lowering, compiler, code object, runtime—and use tests and traces to
confirm each handoff.**
