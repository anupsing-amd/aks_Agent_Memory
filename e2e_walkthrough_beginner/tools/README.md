# Walkthrough tools

These Linux command-line helpers generate the QuickGELU model, inspect
`MIGRAPHX_TRACE_PASSES` output, and extract GPU binaries from a compiled-program
JSON dump.

## Requirements

- `make_quickgelu.py`: Python 3 and the `onnx` package.
- `summarize_passes.py`, `show_pass.py`, and `extract_code_object.py`: Python 3
  standard library only.

Install ONNX only if it is not already available:

```bash
python3 -m pip install onnx
```

Set the course location:

```bash
export COURSE=/scratch/anupsing/migraphx/gpu-compiler-second-brain/migraphx/e2e_walkthrough_beginner
mkdir -p "$COURSE/artifacts"
```

## Generate the model

The output argument is optional and defaults to `./quickgelu.onnx`.

```bash
python3 "$COURSE/tools/make_quickgelu.py" \
  "$COURSE/artifacts/quickgelu.onnx"
```

The generated, checked model has one `com.microsoft.QuickGelu` node, standard
opset 17, `com.microsoft` opset 1, alpha `1.7020000219345093`, and float32
input/output shape `[1, 1024, 2048]`.

## Summarize a pass trace

Use the supplied trace:

```bash
python3 "$COURSE/tools/summarize_passes.py" \
  "$COURSE/../e2e_walkthrough/qg-passes.txt"
```

Or capture and summarize a local trace:

```bash
export MIGRAPHX_DRIVER=/absolute/path/to/migraphx-driver
MIGRAPHX_TRACE_PASSES=1 "$MIGRAPHX_DRIVER" compile \
  "$COURSE/artifacts/quickgelu.onnx" --gpu \
  -o "$COURSE/artifacts/quickgelu.mxr" \
  >"$COURSE/artifacts/qg-passes-local.txt" 2>&1
python3 "$COURSE/tools/summarize_passes.py" \
  "$COURSE/artifacts/qg-passes-local.txt"
```

MIGraphX emits two raw records for many passes. The scripts compare and index
only the full-program form headed by `module: "main"`. The summary shows both
that comparable state index and its raw record index.

## Show pass states

Pass one or more **state** indexes printed by `summarize_passes.py`:

```bash
python3 "$COURSE/tools/show_pass.py" \
  "$COURSE/../e2e_walkthrough/qg-passes.txt" 51 60 80
```

## Extract code objects

First serialize a compiled `.mxr` as JSON, then extract every object that
contains a colocated `symbol_name` and `code_object`. The helper accepts both
the current `{"bytes": [...]}` JSON form and older direct integer arrays:

```bash
"$MIGRAPHX_DRIVER" read "$COURSE/artifacts/quickgelu.mxr" --json \
  -o "$COURSE/artifacts/quickgelu.json"
python3 "$COURSE/tools/extract_code_object.py" \
  "$COURSE/artifacts/quickgelu.json" \
  "$COURSE/artifacts/code_objects"
```

Outputs use sanitized symbol names and the `.hsaco` extension. Duplicate names,
sanitization collisions, and existing files receive numeric suffixes instead
of being overwritten.
