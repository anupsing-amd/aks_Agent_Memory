# 05 — Lowering and memory

## Central question

**How does abstract tensor math become a GPU operation with explicit memory?**

## Plain story

Before GPU lowering, the graph says that an operation returns a tensor:

```text
y = pointwise(x)
```

A GPU kernel cannot return a tensor like an ordinary function. It receives
pointers and writes into memory. `gpu::lowering` makes that reality explicit:

```text
before: y = pointwise(x)

after:
out = allocate(shape-of-y)
gpu::precompile_op(pointwise)(x, out)
```

This is **destination-passing style**: the destination is passed to the
operation. `additional_args=1` records that one trailing argument is an output
buffer.

### Accurate before and after

Before `gpu::lowering`:

```text
input = @param:input
@1 = pointwise(input), [main:pointwise0]
@2 = @return(@1)
```

After:

```text
input = @param:input
@1 = allocate[shape=float_type,{1,1024,2048},...]
@2 = gpu::precompile_op[op=pointwise,additional_args=1](input,@1),
     [main:pointwise0]
@3 = @return(@2)
```

`gpu::precompile_op` is not machine code. It means “this operation and attached
submodule are now ready for the GPU compiler registry.” The scalar submodule is
carried through unchanged.

Making buffers into instructions also exposes lifetimes. Later passes can ask
when each allocation is first and last needed, then reuse non-overlapping
storage.

### Why the output allocation disappears

The program's final output should go directly into memory supplied by its
caller. `replace_allocate` rewires the operation:

```text
before:
@1 = allocate[shape=...]
@2 = gpu::precompile_op(input,@1)

after:
main:#output_0 = @param:main:#output_0
@2 = gpu::precompile_op(input,main:#output_0)
```

The old allocation is now unused, so the next DCE removes it. The fused
QuickGELU program needs no internal intermediate buffer.

### Three meanings of “scratch”

The word is overloaded. Keep these meanings separate:

1. **MIGraphX program scratch** is a caller-visible/preallocated byte buffer used
   to back temporary tensor allocations after memory coloring. The no-fusion
   graph needs 16 MiB of this.
2. **GPU private scratch** is spill/private memory reported in the code-object
   metadata for a kernel. This recorded fused kernel has
   `private_segment_fixed_size: 0`.
3. **Informal temporary values** are ordinary compiler or register temporaries.
   Saying “scratch value” conversationally does not imply either allocated
   program scratch or hardware spill memory.

Zero in one category proves nothing about another. Here both program scratch and
private kernel scratch happen to be zero in the fused result, for different
reasons.

### `check_context` is a context-type guard

The completed program begins with:

```text
@0 = check_context::migraphx::gpu::context -> float_type, {}, {}
```

`check_context` verifies that the program is being used with a
`migraphx::gpu::context`. It does **not** compare GPU architecture or device
identity. HIP's code-object loader is where incompatible target machine code
can be rejected. `check_context` is not a tensor calculation or allocation.

```text
generic IR
  -> gpu::lowering: explicit output allocation + precompile_op
  -> memory planning / replace_allocate
  -> compile_ops: embedded code object
  -> check_context: require a GPU context
```

## Optional deeper layer

`precompile_op::output_alias` says its result aliases the final argument. That
is how the IR represents “the operation's value is the destination it filled.”
See
[`lowering.cpp`](../../../AMDMIGraphX/src/targets/gpu/lowering.cpp),
[`compile_ops.cpp`](../../../AMDMIGraphX/src/targets/gpu/compile_ops.cpp), and
the GPU pipeline in
[`target.cpp`](../../../AMDMIGraphX/src/targets/gpu/target.cpp).

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver

rg -n 'Pass: gpu::lowering|gpu::precompile_op|replace_allocate|check_context' \
  "$COURSE/../e2e_walkthrough/qg-passes.txt"

rg -n 'scratch = @param:scratch|private_segment_fixed_size' \
  "$COURSE/../e2e_walkthrough/qg-passes-nofuse.txt" \
  "$COURSE/../e2e_walkthrough/qg-asm.txt"
```

Generate and inspect a local compiled program:

```bash
mkdir -p "$COURSE/artifacts"
python3 "$COURSE/tools/make_quickgelu.py" "$COURSE/artifacts/quickgelu.onnx"
"$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu.mxr"
"$MIGRAPHX_DRIVER" read "$COURSE/artifacts/quickgelu.mxr" --text \
  -o "$COURSE/artifacts/quickgelu-compiled.txt"
rg -n 'check_context|#output_0|scratch|gpu::code_object' \
  "$COURSE/artifacts/quickgelu-compiled.txt"
```

## Source and artifact trail

- [Recorded fused pass trace](../e2e_walkthrough/qg-passes.txt)
- [Recorded no-fusion pass trace](../e2e_walkthrough/qg-passes-nofuse.txt)
- [GPU lowering source](../../../AMDMIGraphX/src/targets/gpu/lowering.cpp)
- [GPU target pipeline](../../../AMDMIGraphX/src/targets/gpu/target.cpp)

## Stop and check

1. **Why add an output argument?**  
   A GPU kernel writes through pointers; it does not return a tensor value.

2. **Is `gpu::precompile_op` compiled machine code?**  
   No. It is an explicit request awaiting code generation.

3. **Why can the final `allocate` be deleted?**  
   The kernel is rewired to the caller-provided `#output_0` parameter.

4. **Does zero private scratch imply zero program scratch?**  
   No. They are different memory concepts.

5. **What does `check_context` protect?**  
   It rejects use without the expected MIGraphX GPU context type.

## Keep this mental model

**Lowering turns returned values into explicit destinations; memory planning
decides who owns those destinations, while context checking protects the
expected runtime context type.**
