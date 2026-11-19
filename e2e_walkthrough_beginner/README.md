# QuickGELU through MIGraphX: a beginner's guided tour

This course follows one small ONNX model all the way to an AMD GPU. You do not
need compiler or GPU experience. We will add one idea at a time and keep using
the same model, so every new detail has somewhere to attach.

The model computes:

```text
y = x * sigmoid(1.702 * x)
```

Its input and output each contain `1 × 1024 × 2048 = 2,097,152` float32 values.

## The mental map

Keep this picture in mind. Every lecture fills in one arrow.

```mermaid
flowchart LR
    Model["1. ONNX model<br/>what to compute"] --> Import["2. MIGraphX IR<br/>a manipulable program"]
    Import --> Optimize["3. Optimized GPU IR<br/>one fused operation"]
    Optimize --> Binary["4. GPU code object<br/>machine instructions"]
    Binary --> Run["5. Runtime launch<br/>input becomes output"]
```

At first, “MIGraphX compiles an ONNX model for the GPU” is enough. Do not try
to memorize every pass, C++ template, or assembly instruction.

## Repository map

All paths in this course are relative to:

```text
/scratch/anupsing/migraphx
```

- `AMDMIGraphX/` — the current MIGraphX source tree.
- `gpu-compiler-second-brain/migraphx/e2e_walkthrough/` — the senior
  walkthrough and its recorded traces.
- `gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner/` — this course.
- `artifacts/` — files you generate while following the course; it is not
  checked in here.

The recorded traces were produced on Windows for `gfx1151` from dirty revision
`2ad2a21...`. The source tree may be newer and your GPU may have another
architecture. Exact pass counts, binary sizes, launch choices, and assembly can
therefore differ. The pipeline and the mental model remain useful.

## Before starting

You need:

1. Python 3 with the `onnx` package for creating the model.
2. A MIGraphX build containing `migraphx-driver`.
3. ROCm and an AMD GPU for the GPU lectures.
4. Optional: [Netron](https://netron.app/) for viewing the ONNX graph.

Find your driver once and save the path:

```bash
cd /scratch/anupsing/migraphx
find AMDMIGraphX -type f -name migraphx-driver -perm -111 2>/dev/null
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
```

If no path is printed, you can still read levels 00–06 and use the supplied
recorded artifacts. Building MIGraphX is outside this walkthrough.

## Learning path

Read in order. Stop when a level feels dense; later levels assume the earlier
mental picture, not memorized syntax.

1. [The model and the goal](00_model_and_goal.md)
2. [Your first MIGraphX run](01_first_migraphx_run.md)
3. [From ONNX to MIGraphX IR](02_onnx_to_ir.md)
4. [The minimum GPU model](03_gpu_basics.md)
5. [Passes and pointwise fusion](04_passes_and_fusion.md)
6. [Lowering and memory ownership](05_lowering_and_memory.md)
7. [What changes without fusion](06_without_fusion.md)
8. [Generating GPU code](07_generating_gpu_code.md)
9. [Threads and vectorization](08_threads_and_vectorization.md)
10. [Binary and selected assembly](09_binary_and_assembly.md)
11. [Runtime and correctness](10_runtime_and_verification.md)
12. [How to navigate the source](11_source_navigation.md)
13. [Next steps and exercises](12_next_steps.md)

Use the [glossary](glossary.md) when a word blocks understanding. It is a
reference, not homework.

## How each level works

Each level has four parts:

- **Question:** the one thing the level answers.
- **Story:** the idea in plain language.
- **Try it:** commands using the same QuickGELU model.
- **Stop and check:** a tiny test of your mental model, with answers hidden
  immediately below it.

Commands create files under:

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
mkdir -p "$COURSE/artifacts"
```

## The one-sentence destination

MIGraphX reads the ONNX request, rewrites it into a GPU-friendly program,
generates one kernel that processes four values per work item, compiles that
kernel into AMD GPU machine code, loads it, launches it, and checks its output
against a reference implementation.

