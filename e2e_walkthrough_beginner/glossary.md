# Small glossary

Read an entry only when the word blocks you. Definitions are deliberately
practical rather than complete.

## Model and graph words

**ONNX model**  
A portable file describing tensor operations and their connections. It says
what to compute, not exactly how an AMD GPU should compute it.

**Tensor**  
A rectangular collection of same-type values. Our input is a float32 tensor
with shape `[1,1024,2048]`.

**Shape / lens**  
The number of values along each tensor dimension.

**Stride**  
How far to move in memory to advance one position in a dimension. A zero stride
means reuse the same value, which is how a scalar can be broadcast.

**Node / operation / instruction**  
A node is a box in the ONNX graph. An operation is a kind of computation such
as `mul`. A MIGraphX instruction is one concrete operation plus its inputs and
result shape.

**Program**  
The complete MIGraphX representation of a model.

**Module**  
An ordered group of instructions. `main` is the top-level module. Fusion can
create small submodules that describe a fused calculation.

**IR (intermediate representation)**  
The compiler's editable form of the program between ONNX and machine code.

## Compiler words

**Pass**  
One walk over the IR that analyzes or rewrites it. Most passes do nothing to a
small model because the pattern they handle is absent.

**Optimization**  
A rewrite intended to preserve answers while improving execution or making a
later compiler stage possible.

**Fusion**  
Combining several operations into one kernel. QuickGELU's multiply, sigmoid,
and multiply can then keep intermediate values in registers.

**DCE (dead code elimination)**  
Removing instructions or submodules whose results can no longer affect output.

**Lowering**  
Replacing a general operation with a representation closer to a target. GPU
lowering makes output buffers and GPU-specific operations explicit.

**Destination-passing style**  
A function receives the place where it must write its answer, instead of
creating and returning new storage.

**JIT (just-in-time) compilation**  
Generating machine code during GPU target compilation on the target system.
Loading an already compiled `.mxr` loads its existing code object and resolves
the kernel symbol; it does not regenerate machine code.

**Code object**  
A byte array containing GPU machine code plus metadata. MIGraphX stores it in a
`gpu::code_object` instruction.

**ELF / offload bundle / HSACO**  
Binary container formats around AMD GPU code. These are packaging layers; they
do not add new model math.

## GPU words

**Kernel**  
A GPU function launched many times in parallel over different data positions.

**Work item (thread)**  
One logical execution of a kernel body. In this walkthrough one work item
handles four adjacent float values.

**Workgroup (block)**  
A group of work items scheduled together. The recorded kernel uses 1,024 work
items per workgroup.

**Wavefront**  
A hardware execution group inside a workgroup. Work items in one wavefront
advance through instructions together.

**CU (compute unit)**  
A GPU hardware unit that executes wavefronts.

**Vectorization / `float4`**  
Doing the same operation on four neighboring floats together. This is distinct
from having many work items execute in parallel.

**Register / VGPR / SGPR**  
Very fast per-wave hardware storage. VGPRs hold values that can vary by work
item; SGPRs hold values shared across a wave.

**LDS (local data share)**  
Fast memory shared by work items in one workgroup. The recorded QuickGELU
kernel does not use it.

**Scratch**
This overloaded word has three meanings in these notes:

1. MIGraphX program scratch: reusable device buffers for live intermediates.
2. GPU private scratch: register spills or private per-work-item memory.
3. Compiler temporary files: host files used while producing a binary.

Always ask which meaning is intended.

**Global memory**  
Large device memory holding model inputs and outputs.

**Launch geometry**  
The global and local work counts used to launch a kernel.

**Stream / asynchronous launch**  
A stream orders GPU work. A launch usually returns before the GPU is finished;
synchronization waits for completion.

## Correctness words

**Reference target (`ref`)**  
MIGraphX's simple CPU-oriented implementation used as a correctness baseline.

**Tolerance**  
The permitted numerical difference between GPU and reference results.
Floating-point implementations can be correct without producing identical
bits.

