# aks_Agent_Memory
Capturing several things, I asked Agent to explain to me.

Personal index of the notes in this repo. Add a row when a new folder lands.

| Folder | What it is |
|---|---|
| [ci-cd-migraphx](ci-cd-migraphx/) | How MIGraphX CI/CD works: Jenkins as the GPU build/test gate and weekly ONNX zoo sweep, GitHub Actions for lint and CPU builds, plus the shared ideas (Docker images, node labels, stage skipping). |
| [e2e_walkthrough_beginner](e2e_walkthrough_beginner/) | Beginner tour of one small model (QuickGELU) from ONNX, through MIGraphX IR and GPU passes, down to the code object and a runtime launch. |
| [ep-intree-vs-plugin](ep-intree-vs-plugin/) | The two ways an execution provider attaches to ONNX Runtime: compiled into `libonnxruntime.so` (in-tree) versus loaded at runtime as a separate `.so` (plugin). Same tiny model, three runs. |
| [ep-plugin-from-source](ep-plugin-from-source/) | Hands-on path to build the MIGraphX plugin EP yourself: venv, run on CPU then GPU, compile the EP, and follow how tensors cross into the GPU. |
| [multithreading](multithreading/) | Beginner series on threads: process vs thread, races, locks, deadlock, shared/exclusive locks, queues, pools, and where threads are used. Ten short lessons, each with a runnable Python example. |
