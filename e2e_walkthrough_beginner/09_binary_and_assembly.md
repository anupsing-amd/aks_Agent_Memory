# 09 — Binary and assembly

## Central question

**What is packaged after HIP source is compiled, and what can the recorded ISA safely tell us?**

## Plain story

The recorded artifact flow is:

```text
generated HIP/C++ source
  -> clang output: HIP offload bundle (saved as .hsaco), 9,920 bytes
  -> unbundle gfx1151 image: AMDGPU ELF, 5,824 bytes
  -> ELF contains AMDGPU code object, metadata, and machine instructions
  -> bundle bytes stored in gpu::code_object inside the MIGraphX program
  -> serialized program stored as .mxr
```

Names overlap in practice. MIGraphX calls the instruction field `code_object`;
in this recording its 9,920 bytes are a clang offload bundle. The selected
device image inside that bundle is an ELF AMDGPU code object. `.hsaco` is a
common filename for loadable AMD GPU code, but the filename alone does not prove
whether bytes are bundled or already a single ELF image.

The `.mxr` is larger in scope: it serializes the compiled MIGraphX program,
including IR structure, parameters, launch attributes, and embedded kernel
bytes. It is not merely a renamed ELF file.

### Why `qg-asm.txt` begins with unrelated assembly

`MIGRAPHX_GPU_DUMP_ASM=1` records every compiler invocation. Before the real
kernel, MIGraphX asks clang small capability questions. Their output includes
empty `gfx900` metadata blocks and no model kernel:

```text
amdhsa.kernels: []
amdhsa.target: amdgcn-amd-amdhsa--gfx900
```

This is **probe noise**, not QuickGELU. The real section starts at:

```text
.amdgcn_target "amdgcn-amd-amdhsa--gfx1151"
.protected mul_sigmoid_mul_kernel
mul_sigmoid_mul_kernel:
```

Always locate the symbol or target before interpreting a dump.

### Read only a few selected instructions first

Addressing and load:

```asm
v_mad_u64_u32 v[0:1], null, s2, s0, v[0:1]
v_lshlrev_b64 v[4:5], 4, v[0:1]
global_load_b128 v[0:3], v[0:1], off
```

The 4-bit left shift multiplies the vector index by 16 bytes. The 128-bit load
fetches four float32 values, matching vector width 4.

Selected math:

```asm
v_mul_f32_e32 ... 0xbfd9db23 ...  # -1.702-related multiply
v_fma_f32 ... 0x3fb8aa3b ...     # log2(e)-related range conversion
v_exp_f32_e32 ...
v_rcp_f32_e32 ...
v_div_fmas_f32 ...
```

These instructions are part of the lowered sigmoid calculation. Do not expect a
one-to-one map from IR operations to ISA: clang combines operations and lowers
`exp` through target instructions and supporting arithmetic.

Store and exit:

```asm
global_store_b128 v[4:5], v[0:3], off
s_endpgm
```

The selected shape is one 128-bit load, straight-line arithmetic, one 128-bit
store, then exit. The dump contains no `s_branch` or `s_cbranch` for this kernel.
That observation applies to this recorded compiler and target.

### Read metadata conservatively

The recorded metadata reports:

```text
.vgpr_count: 30
.sgpr_count: 10
.group_segment_fixed_size: 0
.private_segment_fixed_size: 0
; Occupancy: 16
```

Safe interpretations:

- the compiled kernel metadata accounts for 30 vector and 10 scalar registers;
- fixed group-segment use is zero, so it requests no static LDS;
- fixed private-segment use is zero, so it requests no per-work-item private
  scratch allocation in this code object;
- the tool reports occupancy 16 for this compiled target.

Do **not** call occupancy 16 “maximum occupancy” without architecture-specific
limits and launch/resource evidence. Do not infer that all memory traffic is
only the displayed load/store; instruction fetches, caches, and implementation
details are outside this small reading.

### Loading is not recompiling

At program finalization, MIGraphX passes embedded bytes to the HIP module loader
and resolves `mul_sigmoid_mul_kernel`. At evaluation it supplies pointers and
launches with recorded `global` and `local` values. A loaded `.mxr` therefore
usually skips source generation and clang.

However, a compiled `.mxr` is not universally device-portable. Embedded
machine code targets a GPU architecture/context (here recorded as `gfx1151`),
and HIP's module loader determines whether that code object can load on the
device. `check_context` only checks for the expected MIGraphX GPU context type;
it does not compare architectures. Another GPU family may require
recompilation. Treat compatibility as target- and runtime-dependent, not as
“runs on any AMD GPU.”

## Optional deeper layer

The offload bundle can contain images selected by a target identifier. Unbundling
isolates the AMDGPU ELF so `llvm-objdump` can disassemble it and ELF tools can
read notes/metadata. Runtime loading, symbol resolution, and launch are in
[`kernel.cpp`](../../../AMDMIGraphX/src/targets/gpu/kernel.cpp) and
[`code_object_op.cpp`](../../../AMDMIGraphX/src/targets/gpu/code_object_op.cpp).

## Try it

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver

rg -n 'amdgcn_target|mul_sigmoid_mul_kernel:|global_(load|store)_b128|s_endpgm' \
  "$COURSE/../e2e_walkthrough/qg-asm.txt"

rg -n 'Occupancy:|vgpr_count:|sgpr_count:|group_segment_fixed_size:|private_segment_fixed_size:' \
  "$COURSE/../e2e_walkthrough/qg-asm.txt"

if rg -n 's_(c?branch|branch)' "$COURSE/../e2e_walkthrough/qg-asm.txt"; then
  echo 'branch found'
else
  echo 'no branch instruction found in the recording'
fi
```

Create local `.mxr`, source, and assembly dumps:

```bash
mkdir -p "$COURSE/artifacts"
python3 "$COURSE/tools/make_quickgelu.py" "$COURSE/artifacts/quickgelu.onnx"
MIGRAPHX_GPU_DUMP_SRC=1 MIGRAPHX_GPU_DUMP_ASM=1 \
"$MIGRAPHX_DRIVER" compile "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu.mxr" \
  >"$COURSE/artifacts/qg-codegen-local.txt" 2>&1

"$MIGRAPHX_DRIVER" read "$COURSE/artifacts/quickgelu.mxr" --text \
  -o "$COURSE/artifacts/qg-final-local.txt"
stat -c '%n %s bytes' "$COURSE/artifacts/quickgelu.mxr"
rg -n 'check_context|code_object=|symbol_name=|global=.*local=' \
  "$COURSE/artifacts/qg-final-local.txt"
```

To extract and unbundle bytes, follow the platform-adjustable helper described
in the [senior walkthrough appendix](../e2e_walkthrough/README.md). Its target
string and `--mcpu` must match your GPU; do not copy `gfx1151` blindly.

## Source and artifact trail

- [Recorded compiler assembly dump](../e2e_walkthrough/qg-asm.txt)
- [Recorded extracted kernel disassembly](../e2e_walkthrough/kernels/mul_sigmoid_mul_kernel.s)
- [Senior packaging and extraction walkthrough](../e2e_walkthrough/README.md)
- [HIP code-object compilation](../../../AMDMIGraphX/src/targets/gpu/compile_hip_code_object.cpp)
- [Runtime module loading](../../../AMDMIGraphX/src/targets/gpu/kernel.cpp)

## Stop and check

1. **Is every assembly block in `qg-asm.txt` QuickGELU?**  
   No. Early empty blocks are compiler-probe output.

2. **What does `global_load_b128` suggest here?**  
   A 128-bit load, matching four adjacent float32 lanes.

3. **What do zero group/private fixed sizes mean?**  
   No static LDS and no fixed private scratch for this kernel.

4. **May we call reported occupancy 16 the maximum?**  
   No, not without target-specific architectural evidence.

5. **Can this `.mxr` be assumed to run on every GPU?**  
   No. Its embedded code is target-specific; HIP can reject an incompatible
   code object during module loading.

## Keep this mental model

**HIP becomes target machine code inside an ELF/bundle, that binary travels
inside the `.mxr`, and assembly claims must stay tied to the recorded symbol,
metadata, compiler, and GPU target.**
