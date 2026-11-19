# 10 — Runtime and verification

## Central question

**How does a compiled MIGraphX program become GPU work, and how do we know its
answer is acceptable?**

## Plain story

Three phases are easy to blur together:

```text
compile, usually once        finalize, once per loaded program       eval, every run
IR -> embedded code bytes    bytes -> loaded HIP function            pointers -> launch
```

### Compile makes an executable instruction

GPU passes lower the graph to `gpu::precompile_op`. The compiler generates
source, invokes the GPU compiler, and replaces that placeholder with a
`gpu::code_object`. The new instruction stores the compiled bytes, kernel
symbol, launch sizes, expected shapes, and argument-layout information.

Compile does **not** launch the model. Saving an `.mxr` preserves this compiled
program, including its embedded code-object bytes.

### Finalize connects stored bytes to HIP

Every instruction is offered a `finalize` call. Most operations have nothing to
do. A `gpu::code_object` constructs its runtime `kernel`:

```text
embedded bytes
  -> hipModuleLoadData(...)             load a HIP module
  -> hipModuleGetFunction(..., symbol)  find the named kernel
  -> cache hipFunction_t                reuse it during eval
```

Finalization happens after normal compilation and after a compiled `.mxr` is
deserialized. Loading an `.mxr` therefore normally skips source generation and
clang, but still loads its embedded binary and resolves its symbol.

`check_context` is inserted at the front of a GPU-compiled program. It checks
that the runtime context has the expected GPU context type during finalization
and evaluation. This is a guard, not proof that arbitrary target-specific
machine code is portable to every AMD GPU.

### Eval walks instructions in dependency order

`program::eval` reaches `generic_eval`, which visits the module in its stored
topological order. Parameters and literals produce values; an ordinary
instruction gathers the already-computed values of its inputs and calls its
operation's `compute`; `@return` gathers the outputs.

```text
@param / @literal
        |
        v
instruction 1 -> results[instruction 1]
        |
        v
instruction 2 -> results[instruction 2]
        |
       ...
        v
@return -> output arguments
```

“Generic” means the walker is shared by targets. The behavior inside
`compute` is target-specific. For `gpu::code_object`, it is a GPU launch.

### Eval patches pointers and enqueues a launch

Current code can prepare a packed kernel-argument buffer during finalization.
Constant argument bytes stay fixed. On each evaluation, MIGraphX copies that
template and patches its pointer slots with the current `argument::data()`
device addresses. A fallback path gathers all argument pointers directly.

The launch path supplies the cached function, recorded global/local sizes,
packed arguments, and the current HIP stream to:

```text
hipExtModuleLaunchKernel(function,
                         global, 1, 1,
                         local,  1, 1,
                         shared_memory=0,
                         stream, ...)
```

The returned MIGraphX `argument` names the output buffer already passed to the
kernel. The launch normally enqueues work asynchronously: return from the HIP
launch does not by itself mean the GPU has finished. Stream order preserves
dependencies among queued operations. `context::finish()` waits through
`hipStreamSynchronize`; `program::finish()` finishes all program contexts.
Tracing, output copies, timing events, or a synchronous caller may introduce
additional waits.

## Correctness: reference versus GPU

`migraphx-driver verify model.onnx --gpu` evaluates a reference version and a
GPU-target version on the same generated inputs, then compares results.
Floating-point transformations can change rounding, so equality is tolerance
based rather than bit-for-bit.

- `--rms-tol` limits normalized root-mean-square error over the result.
- `--atol` and `--rtol` configure an elementwise check:
  `abs(actual-reference) < atol + rtol*abs(reference)`.

Important current behavior: ordinary verification enforces the RMS check.
Elementwise `atol`/`rtol` checking is disabled unless
`MIGRAPHX_VERIFY_ENABLE_ALLCLOSE=1` is set. Float32 defaults are `0.001` for
all three values; lower-precision modes can select looser defaults. Tightening
tolerances is useful only when the model's numerical contract justifies it.

Normal verification compares program outputs. `--per-instruction` recompiles
and checks intermediate instructions to localize a discrepancy.
`--layerwise` compares matched layer outputs in a single run; it is usually a
more scalable localization tool, but only layers that can be matched are
compared. These modes diagnose where divergence begins; they do not replace
understanding the operator's intended tolerance.

### The trace caveat

`MIGRAPHX_TRACE_EVAL=1` prints each instruction and timing; level `2` also
inspects outputs and prints summaries. The trace path calls `finish()` around
instructions and may copy device results to the host. It therefore destroys
normal asynchronous overlap and adds printing/copying overhead.

**Never use `MIGRAPHX_TRACE_EVAL` timings as production performance numbers.**
Use it to understand execution order and values.

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
mkdir -p "$COURSE/artifacts"

python3 "$COURSE/tools/make_quickgelu.py" \
  "$COURSE/artifacts/quickgelu.onnx"
```

Compile once, then inspect the serialized compiled program:

```bash
"$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu.mxr"

"$MIGRAPHX_DRIVER" read "$COURSE/artifacts/quickgelu.mxr" --text \
  -o "$COURSE/artifacts/quickgelu-final.txt"

rg -n 'check_context|gpu::code_object|symbol_name=|global=.*local=' \
  "$COURSE/artifacts/quickgelu-final.txt"
```

Verify output first with defaults. To exercise both RMS and elementwise checks,
enable all-close explicitly:

```bash
"$MIGRAPHX_DRIVER" verify "$COURSE/artifacts/quickgelu.onnx" --gpu

MIGRAPHX_VERIFY_ENABLE_ALLCLOSE=1 \
  "$MIGRAPHX_DRIVER" verify "$COURSE/artifacts/quickgelu.onnx" --gpu \
  --rms-tol 0.001 --atol 0.001 --rtol 0.001
```

If output verification fails, localize it:

```bash
"$MIGRAPHX_DRIVER" verify "$COURSE/artifacts/quickgelu.onnx" --gpu \
  --per-instruction

"$MIGRAPHX_DRIVER" verify "$COURSE/artifacts/quickgelu.onnx" --gpu \
  --layerwise
```

Trace one run for order, not speed:

```bash
MIGRAPHX_TRACE_FINALIZE=1 MIGRAPHX_TRACE_EVAL=1 \
  "$MIGRAPHX_DRIVER" run "$COURSE/artifacts/quickgelu.onnx" --gpu \
  >"$COURSE/artifacts/qg-eval-trace.txt" 2>&1

rg -n 'Run instruction:|Time:' "$COURSE/artifacts/qg-eval-trace.txt"
```

Read the exact current runtime calls:

```bash
cd "$COURSE/../../.."
rg -n 'generic_eval|program::finish|MIGRAPHX_TRACE_EVAL' \
  AMDMIGraphX/src/program.cpp
rg -n 'packed_kernargs|runtime_arg_offsets|k\.launch' \
  AMDMIGraphX/src/targets/gpu/code_object_op.cpp
rg -n 'hipModuleLoadData|hipModuleGetFunction|hipExtModuleLaunchKernel' \
  AMDMIGraphX/src/targets/gpu/kernel.cpp
```

## Source and artifact trail

- [Evaluation walker and tracing](../../../AMDMIGraphX/src/program.cpp)
- [Code-object finalization, pointer patching, and compute](../../../AMDMIGraphX/src/targets/gpu/code_object_op.cpp)
- [HIP module loading, symbol lookup, and launch](../../../AMDMIGraphX/src/targets/gpu/kernel.cpp)
- [GPU stream synchronization](../../../AMDMIGraphX/src/targets/gpu/include/migraphx/gpu/context.hpp)
- [`check_context` implementation](../../../AMDMIGraphX/src/include/migraphx/check_context.hpp)
- [Driver verification options](../../../AMDMIGraphX/src/driver/main.cpp)
- [Tolerance selection and verification modes](../../../AMDMIGraphX/src/driver/verify.cpp)
- [Recorded final IR and runtime narrative](../e2e_walkthrough/README.md)
- [Senior code-generation/runtime map](../e2e_walkthrough/codegen.md)

## Stop and check

1. **Does finalization compile HIP source?**  
   No. It loads embedded bytes and resolves the kernel symbol.

2. **What changes in the packed arguments on each eval?**  
   Pointer slots are patched with the current buffers' device addresses.

3. **Why can eval return before GPU work is complete?**  
   A stream launch is normally asynchronous.

4. **What establishes completion?**  
   A required synchronization, such as `context::finish()` /
   `hipStreamSynchronize`, or an equivalent downstream dependency.

5. **Why is `MIGRAPHX_TRACE_EVAL` unsuitable for benchmarking?**  
   It adds synchronization, possible device-to-host copies, inspection, and
   printing.

6. **What does ordinary `verify --gpu` compare?**  
   Reference and GPU outputs under an RMS tolerance. Elementwise absolute and
   relative checks also run when `MIGRAPHX_VERIFY_ENABLE_ALLCLOSE=1`.

## Keep this mental model

**Compile creates embedded target code, finalize loads and resolves it, eval
patches current pointers and enqueues kernels, synchronization establishes
completion, and verification compares GPU results with a reference.**
