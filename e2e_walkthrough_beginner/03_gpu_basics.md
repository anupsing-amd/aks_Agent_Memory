# 03 — The minimum GPU model

## Central question

**How can a GPU divide this QuickGELU tensor into parallel work?**

## Story

We need only a small GPU vocabulary. Start with the data, then add the workers.

### Tensor values become bytes in memory

QuickGELU receives:

```text
float32 [1,1024,2048]
```

The element count is:

```text
1 × 1024 × 2048 = 2,097,152 values
```

Each float32 value occupies 32 bits, or 4 bytes:

```text
2,097,152 × 4 = 8,388,608 bytes
8,388,608 / 1,048,576 = 8 MiB
```

Therefore one input tensor is exactly **8 MiB**, and the same-shaped output is
another **8 MiB**. “MiB” uses powers of two; `1 MiB = 1,048,576 bytes`.

The input and output buffers live in GPU **global memory** when a GPU program
runs. Global memory is the large device storage visible to kernels. At this
stage, picture two numbered shelves:

```text
input global-memory shelf             output global-memory shelf
[x0][x1][x2] ... [x2097151]    ───►  [y0][y1][y2] ... [y2097151]
```

### A kernel is the repeated GPU function

A **kernel** is a GPU function launched across many logical workers. For every
input position, QuickGELU applies the same formula:

```text
y[i] = x[i] * sigmoid(1.702 * x[i])
```

The recorded compilation fuses that formula into one kernel named
`mul_sigmoid_mul_kernel`. “One kernel” means one launched GPU function, not one
worker and not one arithmetic instruction.

### Work items are logical workers

A **work item** is one logical execution of the kernel body. “Thread” is often
used informally for the same idea.

The recorded kernel is **vectorized** with width 4. Vectorization means one work
item handles four adjacent float values together:

```text
work item 0: x[0..3]
work item 1: x[4..7]
work item 2: x[8..11]
...
```

Vectorization is one worker handling several values. It is different from
parallelism, where many work items are active.

The required recorded work-item count follows directly:

```text
2,097,152 values / 4 values per work item = 524,288 work items
```

MIGraphX records this total as `global=524288`.

### Workgroups organize work items

A **workgroup** is a collection of work items launched as a group. The recorded
kernel chooses `local=1024`, meaning 1,024 work items per workgroup:

```text
524,288 work items / 1,024 work items per workgroup
= 512 workgroups
```

So the recorded launch can be pictured as:

```text
512 workgroups
└── 1,024 work items per workgroup
    └── 4 float32 values per work item

512 × 1,024 × 4 = 2,097,152 values
```

Here, **global** is the total work-item count, while **local** is the
work-item count in one workgroup.

### Wavefronts are the hardware execution groups

The hardware executes work items in smaller groups called **wavefronts**. Work
items in one wavefront advance through instructions together. A workgroup
contains multiple wavefronts.

Wavefront size is a device property and can be 32 or 64 on AMD GPU targets. The
recorded `gfx1151` build used wavefront size 32, but the arithmetic above does
not require you to memorize that value.

### Compute units execute wavefronts

A **compute unit (CU)** is a hardware unit that schedules and executes
wavefronts. Workgroups are distributed over available CUs over time. A CU is
physical hardware; a work item, workgroup, and launch grid are logical
organization.

Use this nesting picture:

```text
GPU
├── compute units (hardware)
│   └── execute wavefronts (hardware-sized execution groups)
│       └── drawn from workgroups (logical groups)
│           └── containing work items (logical workers)
│               └── each handles 4 values in this recorded kernel
└── global memory holds input and output buffers
```

Do not turn the recorded numbers into universal rules. Vector width 4 and local
size 1024 were choices made for this model, compiler revision, and recorded
target. A different shape, operation, target, or MIGraphX revision can choose
different vectorization and launch geometry while computing the same formula.

## Try it

Set the standard paths:

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
mkdir -p "$COURSE/artifacts"
```

Derive the fixed model quantities with Linux shell arithmetic:

```bash
values=$((1 * 1024 * 2048))
bytes=$((values * 4))
work_items=$((values / 4))
workgroups=$((work_items / 1024))

printf 'values=%d\nbytes=%d\nwork_items=%d\nworkgroups=%d\n' \
  "$values" "$bytes" "$work_items" "$workgroups"
```

Expected output:

```text
values=2097152
bytes=8388608
work_items=524288
workgroups=512
```

No GPU is needed to inspect the recorded evidence:

```bash
rg -n 'vectorize<4|global=524288,local=1024' \
  "$COURSE/../e2e_walkthrough/qg-src.txt"

rg -n -m 1 'gpu::code_object.*global=524288,local=1024' \
  "$COURSE/../e2e_walkthrough/qg-passes.txt"
```

If this machine has a supported AMD GPU and a working ROCm/MIGraphX GPU setup,
you may generate a local source dump. This is optional and its choices may
differ from the recording:

```bash
python3 "$COURSE/tools/make_quickgelu.py" \
  "$COURSE/artifacts/quickgelu.onnx"

MIGRAPHX_GPU_DUMP_SRC=1 \
  "$MIGRAPHX_DRIVER" compile \
  "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu-gpu.mxr" \
  >"$COURSE/artifacts/quickgelu-gpu-src.txt" 2>&1
```

Compilation success is still not proof of execution; the previous lecture's
`run` and `verify` distinction continues to apply.

## Source and artifact trail

- Recorded generated kernel and launch IR:
  [`../e2e_walkthrough/qg-src.txt`](../e2e_walkthrough/qg-src.txt)
- Recorded pass trace containing the compiled code object:
  [`../e2e_walkthrough/qg-passes.txt`](../e2e_walkthrough/qg-passes.txt)
- Senior launch-geometry explanation:
  [`../e2e_walkthrough/README.md`](../e2e_walkthrough/README.md)
- Pointwise kernel source generator:
  [`../../../AMDMIGraphX/src/targets/gpu/jit/pointwise.cpp`](../../../AMDMIGraphX/src/targets/gpu/jit/pointwise.cpp)
- Optional local compiled program: `artifacts/quickgelu-gpu.mxr`
- Optional local source dump: `artifacts/quickgelu-gpu-src.txt`

## Stop and check

1. **How many values are in the tensor?**
   `2,097,152`.

2. **Why is one float32 tensor 8 MiB?**
   `2,097,152 × 4 = 8,388,608 bytes = 8 MiB`.

3. **Why are there 524,288 recorded work items?**
   Each handles four values: `2,097,152 / 4 = 524,288`.

4. **Why are there 512 recorded workgroups?**
   Each has 1,024 work items: `524,288 / 1,024 = 512`.

5. **Are width 4 and local size 1024 required for every QuickGELU build?**
   No. They are recorded compiler choices and can vary.

## Keep this mental model

**A kernel applies one formula across logical work items; workgroups organize
them, wavefronts execute them on CUs, and global memory holds their tensors.**
