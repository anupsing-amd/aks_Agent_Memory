# 07 — Generating GPU code

## Central question

**How does `gpu::compile_ops` turn a fused IR submodule into a compiled kernel?**

## Plain story

Immediately before compilation, the program contains a promise:

```text
gpu::precompile_op(pointwise)(input, output), [main:pointwise0]
```

Immediately after:

```text
gpu::code_object[
  code_object=9920,
  symbol_name=mul_sigmoid_mul_kernel,
  global=524288,
  local=1024
](input, output)
```

The promise has become an operation carrying binary bytes, an entry-point name,
and launch geometry. The old submodule is now unreferenced; the following DCE
removes it.

### The architecture around `compile_ops`

`compile_ops` is an organizer, not one universal code generator:

```text
find each gpu::precompile_op
  -> compiler registry dispatches by original operation name
  -> build a compile plan
  -> obtain candidate tuning solutions
  -> reuse problem/binary cache entries when valid
  -> compile candidates, benchmark when needed
  -> replace precompile_op with compiled operation(s)
```

The registry maps names such as `pointwise` to compiler implementations.
Pointwise has no tuning configuration in this recording, so it has one
candidate and needs no benchmark. Operations such as GEMM or convolution may
have several solutions. Their winning solution can be stored in the problem
cache; compiled fragments can also use the binary cache when a compiler supplies
a complete key.

Do not generalize “one candidate” from QuickGELU to all GPU operations.

### Read the source dump as three things

`MIGRAPHX_GPU_DUMP_SRC=1` prints every source submitted to the compiler. The
recorded [`qg-src.txt`](../e2e_walkthrough/qg-src.txt) contains:

1. a **feature probe**, a throwaway deduction-guide test;
2. a fixed pointwise **skeleton**;
3. the model-specific generated **body**.

Search for `MIGRAPHX_GLOBAL` to find real kernel wrappers. Probe output is not a
model kernel.

```text
fused scalar IR
  -> cpp_generator -> inner_pointwise() body
  -> interpolate into fixed pointwise skeleton
  -> compile with embedded headers and generated args.hpp
```

### Skeleton versus generated body

The fixed skeleton owns pointer arguments, indexing, and traversal:

```cpp
MIGRAPHX_GLOBAL void mul_sigmoid_mul_kernel(void* p0, void* p1)
{
    auto idx = make_index();
    pointwise<1, false>(idx, transform_args(), vectorize<4, 0>())
        (MIGRAPHX_LIFT(inner_pointwise), p0, p1);
}
```

The generated body owns only arithmetic:

```cpp
template<class Tx0>
__device__ auto inner_pointwise(Tx0 x0)
{
    auto a = float(1.7020000219345093);
    auto b = migraphx::convert<float>(a * x0);
    auto c = migraphx::convert<float>(1.f / (1.f + migraphx::exp(-b)));
    return make_tuple(migraphx::convert<float>(x0 * c));
}
```

The snippets are shortened but preserve the recorded source's operations.

## Optional deeper layer

### `cpp_generator` and `point_op`

`cpp_generator` walks the scalar submodule. Parameters become function
parameters, literals become typed constants, instructions become local
expressions, and returns become tuples. Operator templates supply expressions:

```text
mul:     ${0} * ${1}
sigmoid: 1.f / (1.f + ${function:exp}(-${0}))
```

`${0}` becomes an input expression. `${function:exp}` is mapped to
`migraphx::exp`. Explicit result conversions preserve the IR's declared type.

`MIGRAPHX_LIFT(inner_pointwise)` wraps a function-template name in a generic
lambda. The harness can then instantiate it for a scalar or vector argument
type.

### Headers and `args.hpp`

MIGraphX embeds its GPU kernel header tree into the library. At JIT time those
headers accompany `main.cpp`; they are not discovered from a mutable source
checkout. A generated `args.hpp` specializes pointer-to-tensor conversion with
the reduced lens, strides, and element types for each argument.

### External clang versus HIPRTC

The build selects the compilation path:

- with `MIGRAPHX_USE_HIPRTC=OFF`, MIGraphX writes a temporary virtual source
  tree and starts external clang;
- with `MIGRAPHX_USE_HIPRTC=ON`, MIGraphX normally sends the sources to the
  `migraphx-hiprtc-driver` subprocess. It can use HIPRTC directly in-process
  when subprocesses are disabled or the helper is unavailable.

Both consume generated source plus headers and produce code objects. They are
build alternatives, not two mandatory stages.

Relevant source:
[`compile_ops.cpp`](../../../AMDMIGraphX/src/targets/gpu/compile_ops.cpp),
[`compiler.cpp`](../../../AMDMIGraphX/src/targets/gpu/compiler.cpp),
[`compile_gen.cpp`](../../../AMDMIGraphX/src/targets/gpu/compile_gen.cpp), and
[`compile_hip_code_object.cpp`](../../../AMDMIGraphX/src/targets/gpu/compile_hip_code_object.cpp).

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver

rg -n 'template<class T>|MIGRAPHX_GLOBAL|inner_pointwise|MIGRAPHX_LIFT|vectorize<' \
  "$COURSE/../e2e_walkthrough/qg-src.txt"

rg -n 'gpu::precompile_op|gpu::code_object.*mul_sigmoid_mul_kernel' \
  "$COURSE/../e2e_walkthrough/qg-passes.txt"
```

Generate a local source dump:

```bash
mkdir -p "$COURSE/artifacts"
python3 "$COURSE/tools/make_quickgelu.py" "$COURSE/artifacts/quickgelu.onnx"
MIGRAPHX_GPU_DUMP_SRC=1 MIGRAPHX_TRACE_BENCHMARKING=1 \
"$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu.mxr" \
  >"$COURSE/artifacts/qg-src-local.txt" 2>&1
rg -n 'MIGRAPHX_GLOBAL|Benchmarking|gpu::code_object' \
  "$COURSE/artifacts/qg-src-local.txt"
```

Local source, byte size, and compiler probes can differ by revision and target.

## Source and artifact trail

- [Recorded generated source](../e2e_walkthrough/qg-src.txt)
- [Senior code-generation walkthrough](../e2e_walkthrough/codegen.md)
- [Pointwise JIT skeleton](../../../AMDMIGraphX/src/targets/gpu/jit/pointwise.cpp)
- [C++ IR generator](../../../AMDMIGraphX/src/cpp_generator.cpp)
- [Compiler registry](../../../AMDMIGraphX/src/targets/gpu/compiler.cpp)

## Stop and check

1. **What does `compile_ops` replace?**  
   A `gpu::precompile_op` with compiled operation(s), here one code object.

2. **Is every block in a source dump a model kernel?**  
   No. Compiler feature probes are dumped too.

3. **Which part is model-specific?**  
   The generated arithmetic body and values interpolated into the skeleton.

4. **Why is `MIGRAPHX_LIFT` needed?**  
   It makes a function template passable as a generic callable.

5. **Does pointwise benchmark many tuning choices here?**  
   No. It has one untuned candidate in this recording.

## Keep this mental model

**`compile_ops` plans and dispatches; a registered compiler puts generated
arithmetic inside a reusable kernel skeleton, then replaces the IR promise with
target code and launch facts.**
