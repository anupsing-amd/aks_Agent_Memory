# 01 — Your first MIGraphX run

## Central question

**What is the difference between reading, compiling, running, and verifying a
model?**

## Story

These four actions answer different questions. Keeping them separate prevents a
successful early step from being mistaken for successful execution.

```text
read       compile          run             verify
file ─► IR ─► target program ─► one result ─► compare with reference
```

### 1. Read: “Can MIGraphX understand this file?”

Reading loads the ONNX model and parses it into MIGraphX's intermediate
representation (IR). It reveals instructions and shapes. It does not by itself
prove that target compilation or execution works.

### 2. Compile: “Can MIGraphX prepare it for this target?”

Compilation transforms the IR and creates target-specific operations. A target
must be named: `--ref` selects MIGraphX's simple reference implementation;
`--gpu` selects the GPU target.

Compilation is not execution. GPU compilation can also require a compatible
ROCm setup and device information, depending on how it is invoked and built.
A driver binary existing on disk does **not** prove that an AMD GPU is available.

### 3. Run: “Can this compiled program execute once?”

`run` loads the model, compiles it if necessary, creates input values, and
evaluates the program. Success proves that this invocation reached execution on
the selected target. It does not, by itself, compare the answer with an
independent expected answer.

### 4. Verify: “Does the selected target agree with a reference?”

`verify` runs a target program and compares its output with MIGraphX's reference
implementation using floating-point tolerances. Floating-point results need not
be bit-for-bit identical to be correct.

For our model, all four stages preserve the request:

```text
float32 [1,1024,2048]       y = x * sigmoid(1.702 * x)
```

## Try it

Set the standard paths and create the model after its generator is available:

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
mkdir -p "$COURSE/artifacts"

python3 "$COURSE/tools/make_quickgelu.py" \
  "$COURSE/artifacts/quickgelu.onnx"
```

### Read without selecting a target

```bash
"$MIGRAPHX_DRIVER" read \
  "$COURSE/artifacts/quickgelu.onnx" \
  --text -o "$COURSE/artifacts/quickgelu-read.txt"

cat "$COURSE/artifacts/quickgelu-read.txt"
```

This parses and prints MIGraphX IR. It should expose the shape
`{1, 1024, 2048}` and the multiply/sigmoid/multiply formula. No GPU conclusion
follows from this command.

### Compile for the reference target

The reference target is useful for learning the command flow without claiming a
GPU is present:

```bash
"$MIGRAPHX_DRIVER" compile \
  "$COURSE/artifacts/quickgelu.onnx" \
  --ref -o "$COURSE/artifacts/quickgelu-ref.mxr"

"$MIGRAPHX_DRIVER" read \
  "$COURSE/artifacts/quickgelu-ref.mxr" \
  --text -o "$COURSE/artifacts/quickgelu-ref.txt"
```

The `.mxr` file is a serialized MIGraphX program compiled for the selected
target. It is not the original ONNX model.

### Run once on the reference target

```bash
"$MIGRAPHX_DRIVER" run \
  "$COURSE/artifacts/quickgelu.onnx" \
  --ref
```

This executes the model through the reference target. It is a real run, but not
a GPU run and not an independent correctness comparison.

### Verify only the target you intend to test

This command exercises the verification path on `ref`, but comparison of `ref`
against the reference implementation is only a workflow check:

```bash
"$MIGRAPHX_DRIVER" verify \
  "$COURSE/artifacts/quickgelu.onnx" \
  --ref
```

If this machine has a supported AMD GPU and a working ROCm/MIGraphX GPU setup,
the meaningful GPU check is:

```bash
"$MIGRAPHX_DRIVER" verify \
  "$COURSE/artifacts/quickgelu.onnx" \
  --gpu
```

Do not infer GPU availability in advance. A failure can occur before execution
because of device, runtime, library, or compilation setup; read the reported
error rather than relabeling it as a wrong QuickGELU answer.

## Source and artifact trail

- Driver command implementations (`read`, `verify`, `compile`, `run`):
  [`../../../AMDMIGraphX/src/driver/main.cpp`](../../../AMDMIGraphX/src/driver/main.cpp)
- Verification implementation:
  [`../../../AMDMIGraphX/src/driver/verify.cpp`](../../../AMDMIGraphX/src/driver/verify.cpp)
- Generated ONNX model: `artifacts/quickgelu.onnx`
- Readable uncompiled IR: `artifacts/quickgelu-read.txt`
- Reference-compiled program: `artifacts/quickgelu-ref.mxr`
- Recorded GPU traces for study when no GPU is available:
  [`../e2e_walkthrough/qg-passes.txt`](../e2e_walkthrough/qg-passes.txt) and
  [`../e2e_walkthrough/qg-src.txt`](../e2e_walkthrough/qg-src.txt)

## Stop and check

1. **Does `read` execute the model?**
   No. It loads and represents the model as IR.

2. **Does successful `compile --gpu` necessarily mean a kernel ran?**
   No. Compilation and execution are separate stages.

3. **What does `run --ref` establish?**
   The model executed once on the reference target.

4. **What extra work does `verify --gpu` do?**
   It compares GPU output with reference output under tolerances.

5. **Does finding `migraphx-driver` prove this host has a usable GPU?**
   No.

## Keep this mental model

**Read understands, compile prepares, run executes, and verify compares.**
