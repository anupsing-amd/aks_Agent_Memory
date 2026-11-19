# 06 — What changes without fusion?

## Central question

**What extra kernels, storage, and data movement appear when QuickGELU is not fused?**

## Plain story

Fusion does not remove QuickGELU's required arithmetic. It changes where the
intermediate results live.

```text
fused:
input -> [mul + sigmoid + mul] -> output
             one kernel

not fused:
input -> [mul] -> A -> [sigmoid] -> B -> [mul] -> output
          kernel 1      kernel 2          kernel 3
```

The recorded no-fusion trace contains three code objects:

```text
mul_kernel(input, A)
sigmoid_kernel(A, B)
mul_kernel(input, B, output)
```

Each intermediate has the full float32 tensor shape:

```text
2,097,152 values × 4 bytes = 8,388,608 bytes = 8 MiB
```

### Why capacity is 16 MiB

During the middle kernel, buffer A is read while buffer B is written. Their
lifetimes overlap, so they cannot occupy the same bytes:

```text
time       A (8 MiB)       B (8 MiB)
mul        written
sigmoid    read            written       <- both live
mul-2                     read
```

The coloring debug artifact gives ranges in 16-byte units:

```text
0,       524288
524288, 1048576
```

`524288 × 16 = 8,388,608` bytes. Two simultaneous ranges therefore require
16 MiB of **capacity**. The final IR expresses them as views at offsets 0 and
8,388,608 in one `scratch` parameter of 16,777,216 bytes.

### Why added traffic is about 32 MiB

Capacity and traffic are not the same measurement. Relative to the fused path,
the two materialized intermediate tensors add:

```text
write A    8 MiB
read  A    8 MiB
write B    8 MiB
read  B    8 MiB
          ------
about     32 MiB
```

The fused kernel can keep those intermediate values in registers and still
performs the required input read and output write. “About” is deliberate:
this is logical tensor traffic, not a measurement of memory-controller bytes,
cache effects, or transaction overhead.

This evidence supports claims about kernel count, allocated capacity, and
logical intermediate traffic. It does **not** by itself support a speedup,
latency, bandwidth, or energy claim. Those require controlled measurements.

### Accurate no-fusion result

```text
scratch = @param:scratch -> int8_type, {16777216}, {1}
@2 = load[offset=8388608,end=16777216](scratch)  # A
@3 = gpu::code_object[symbol_name=mul_kernel](input,@2)
@4 = load[offset=0,end=8388608](scratch)         # B
@5 = gpu::code_object[symbol_name=sigmoid_kernel](@3,@4)
main:#output_0 = @param:main:#output_0
@7 = gpu::code_object[symbol_name=mul_kernel](input,@5,main:#output_0)
```

The `load` operations here create typed tensor views into scratch; they are not
the GPU ISA loads discussed later.

## Optional deeper layer

Memory coloring is a lifetime-interference problem. Two buffers can share a
range only if their live intervals do not conflict. Finding an optimal coloring
is difficult in general, so MIGraphX uses allocation planning rather than
assuming every temporary can be reused. See
[`memory_coloring.cpp`](../../../AMDMIGraphX/src/memory_coloring.cpp).

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver

rg -n 'scratch = @param:scratch|symbol_name=(mul|sigmoid)_kernel|load\\[offset=' \
  "$COURSE/../e2e_walkthrough/qg-passes-nofuse.txt"

cat "$COURSE/../e2e_walkthrough/qg-coloring-debug.txt"

tensor=$((1 * 1024 * 2048 * 4))
printf 'one intermediate=%d bytes (%d MiB)\n' "$tensor" "$((tensor / 1024 / 1024))"
printf 'capacity=%d MiB; added logical traffic=%d MiB\n' \
  "$((2 * tensor / 1024 / 1024))" "$((4 * tensor / 1024 / 1024))"
```

Generate a local comparison:

```bash
mkdir -p "$COURSE/artifacts"
python3 "$COURSE/tools/make_quickgelu.py" "$COURSE/artifacts/quickgelu.onnx"
MIGRAPHX_DISABLE_POINTWISE_FUSION=1 \
MIGRAPHX_DEBUG_MEMORY_COLORING=1 \
"$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu-nofuse.mxr" \
  >"$COURSE/artifacts/qg-coloring-local.txt" 2>&1
"$MIGRAPHX_DRIVER" read "$COURSE/artifacts/quickgelu-nofuse.mxr" --text \
  -o "$COURSE/artifacts/qg-nofuse-final.txt"
rg -n 'scratch|gpu::code_object' "$COURSE/artifacts/qg-nofuse-final.txt"
```

## Source and artifact trail

- [Recorded no-fusion trace](../e2e_walkthrough/qg-passes-nofuse.txt)
- [Recorded coloring conflicts](../e2e_walkthrough/qg-coloring-debug.txt)
- [Recorded fused trace](../e2e_walkthrough/qg-passes.txt)
- [Memory coloring implementation](../../../AMDMIGraphX/src/memory_coloring.cpp)

## Stop and check

1. **How many kernels are recorded without fusion?**  
   Three: multiply, sigmoid, multiply.

2. **Why can A and B not reuse the same bytes?**  
   The middle kernel reads A while writing B, so both are live.

3. **What is the no-fusion intermediate capacity?**  
   Two 8 MiB buffers, or 16 MiB.

4. **What is the added logical intermediate traffic?**  
   About 32 MiB: two writes and two reads of 8 MiB.

5. **Does this prove fusion is a particular amount faster?**  
   No. Performance requires measurement.

## Keep this mental model

**Without fusion, scalar intermediates become full tensors: overlapping
lifetimes cost 16 MiB of capacity, while materializing and consuming them adds
about 32 MiB of logical traffic.**
