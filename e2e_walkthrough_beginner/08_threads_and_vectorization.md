# 08 — Threads and vectorization

## Central question

**Why does a 2,097,152-element tensor launch 524,288 work items?**

## Plain story

The recorded kernel applies QuickGELU to four adjacent floats per work item:

```text
vectorize<4, 0>()
```

Therefore:

```text
2,097,152 scalar elements / 4 vector lanes = 524,288 work items
524,288 work items / 1,024 per workgroup = 512 workgroups
```

These are three different levels:

- a **vector lane** is one value inside one work item's vector operation;
- a **work item** (often called a GPU thread) is one logical kernel execution;
- a **wavefront** is the hardware-sized group of work items executing together.

Four vector lanes do not mean four work items or a four-work-item wavefront.
The recorded target uses wavefront size 32, independently of vector width 4.

```text
one wavefront
  32 work items
    each work item handles 4 float lanes
      128 float values represented at that instruction
```

That picture explains organization, not a promise that all values finish in one
hardware cycle.

### Why the three-dimensional tensor becomes one-dimensional

The original contiguous shape is:

```text
lens    {1, 1024, 2048}
strides {2097152, 2048, 1}
```

Before choosing vectorization, `normalize_permutation` and `reduce_dims` simplify
compatible dimensions. For this dense tensor they produce a virtual view:

```text
{2097152} contiguous floats
```

No tensor data is copied. This is a compile-time view used by the kernel
templates and generated `args.hpp`.

Flattening matters: the fast axis now contains all 2,097,152 contiguous values.
The vectorization chooser can safely group four adjacent floats, and the
transform chain changes pointer views approximately like this:

```text
void* input/output
  -> typed tensor views: float[2097152]
  -> vectorize<4,0>: vector-of-4[524288]
  -> rotate_and_pack_last: outputs first, then inputs
```

`transform_args()` is an identity slot in this recorded non-tiled case; it gives
the harness a uniform transformation pipeline.

### Geometry and the grid-stride loop

The pointwise compiler asks for one logical vector per work item and records:

```text
global=524288, local=1024
```

Here `global` means total work items, not workgroups. The kernel template is
capable of a grid-stride loop:

```text
for (i = global_id; i < vector_count; i += global_size)
    process(i)
```

But the vector count and global size are both compile-time constants equal to
524,288. The template proves there is exactly one iteration per work item.
Clang removes the loop and bounds check. The assembly's absence of branch
instructions is evidence for this recorded specialization.

The current `compute_global_for` implementation may cap global work to available
hardware capacity for other shapes, in which case each work item can process
multiple positions through the grid-stride loop. Do not assume every pointwise
kernel has one iteration.

### Compact derivation

```text
tensor values       1 × 1024 × 2048 = 2,097,152
reduced view                              {2,097,152}
vector width                                       4
work items             2,097,152 / 4 =       524,288
local size                                     1,024
workgroups               524,288 / 1,024 =        512
```

## Optional deeper layer

`args.hpp` bakes virtual shapes into typed tensor views. `vectorize_tensor`
changes the view while `pointwise.hpp` rotates outputs to the first tuple slot.
Compile-time `MIGRAPHX_NGLOBAL` and `MIGRAPHX_NLOCAL` values let
[`index.hpp`](../../../AMDMIGraphX/src/targets/gpu/kernels/include/migraphx/kernels/index.hpp)
specialize iteration.

Read:
[`pointwise.cpp`](../../../AMDMIGraphX/src/targets/gpu/jit/pointwise.cpp),
[`vectorize.hpp`](../../../AMDMIGraphX/src/targets/gpu/kernels/include/migraphx/kernels/vectorize.hpp),
and
[`pointwise.hpp`](../../../AMDMIGraphX/src/targets/gpu/kernels/include/migraphx/kernels/pointwise.hpp).

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver

values=$((1 * 1024 * 2048))
lanes=4
local=1024
global=$((values / lanes))
printf 'values=%d lanes/work-item=%d global=%d workgroups=%d\n' \
  "$values" "$lanes" "$global" "$((global / local))"

rg -n 'vectorize<4, 0>|global=524288,local=1024' \
  "$COURSE/../e2e_walkthrough/qg-src.txt" \
  "$COURSE/../e2e_walkthrough/qg-passes.txt"

if rg -n 's_(c?branch|branch)' "$COURSE/../e2e_walkthrough/qg-asm.txt"; then
  echo 'branch found'
else
  echo 'no branch instruction found in the recorded kernel'
fi
```

Make a local dump and compare compiler choices:

```bash
mkdir -p "$COURSE/artifacts"
python3 "$COURSE/tools/make_quickgelu.py" "$COURSE/artifacts/quickgelu.onnx"
MIGRAPHX_GPU_DUMP_SRC=1 "$MIGRAPHX_DRIVER" compile \
  "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu.mxr" \
  >"$COURSE/artifacts/qg-vector-local.txt" 2>&1
rg -n 'vectorize<|gpu::code_object.*global=.*local=' \
  "$COURSE/artifacts/qg-vector-local.txt"
```

## Source and artifact trail

- [Recorded generated source](../e2e_walkthrough/qg-src.txt)
- [Recorded pass trace](../e2e_walkthrough/qg-passes.txt)
- [Recorded assembly](../e2e_walkthrough/qg-asm.txt)
- [Pointwise compiler](../../../AMDMIGraphX/src/targets/gpu/jit/pointwise.cpp)
- [Dimension reduction](../../../AMDMIGraphX/src/reduce_dims.cpp)

## Stop and check

1. **What is vector width 4?**  
   Four scalar values handled by one work item.

2. **Is a vector lane a work item?**  
   No. It is one component of a work item's vector value.

3. **Is a work item a wavefront?**  
   No. A wavefront contains multiple work items.

4. **Why are there 524,288 work items?**  
   `2,097,152 / 4 = 524,288`.

5. **Why does the recorded loop disappear?**  
   Compile-time work count and global size are equal, proving one iteration.

## Keep this mental model

**Shapes are reduced to expose contiguous data, vector lanes pack values within
each work item, and work items are separately grouped into workgroups and
hardware wavefronts.**
