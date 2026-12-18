# aks_Agent_Memory
Capturing several things, I asked Agent to explain to me.

Personal index of the notes in this repo. Add a row when a new folder lands.

| Folder | What it is |
|---|---|
| [ci-cd-migraphx](ci-cd-migraphx/) | How MIGraphX CI/CD works: Jenkins as the GPU build/test gate and weekly ONNX zoo sweep, GitHub Actions for lint and CPU builds, plus the shared ideas (Docker images, node labels, stage skipping). |
| [e2e_walkthrough_beginner](e2e_walkthrough_beginner/) | Beginner tour of one small model (QuickGELU) from ONNX, through MIGraphX IR and GPU passes, down to the code object and a runtime launch. |
| [ep-intree-vs-plugin](ep-intree-vs-plugin/) | The two ways an execution provider attaches to ONNX Runtime: compiled into `libonnxruntime.so` (in-tree) versus loaded at runtime as a separate `.so` (plugin). Same tiny model, three runs. |
| [ep-plugin-from-source](ep-plugin-from-source/) | Hands-on path to build the MIGraphX plugin EP yourself: venv, run on CPU then GPU, compile the EP, and follow how tensors cross into the GPU. |
| [linking-and-loading](linking-and-loading/) ✅ | How a program finds a library: `-I`, `-L`, `-l` at compile and link time, the loader at run time, static (`.a`) vs shared (`.so`), and rpath. Runnable demo in `demo/`. |
| [multithreading](multithreading/) ✅ | Beginner series on threads. **Key terms:** **Program** = code sitting on disk. **Process** = a running program with its own RAM. **Thread** = a lightweight worker inside a process, sharing the same RAM. **Shared memory** = RAM all threads in a process can read/write. **Race condition** = two threads writing the same data at the same time, corrupting it. **Lock / Mutex** = only one thread enters at a time — the fix for races. **Deadlock** = two threads each waiting for the other's lock, frozen forever. **GIL** = Python's global lock — only one thread runs Python bytecode at a time (threads still help for I/O). **I/O-bound vs CPU-bound** = threads speed up waiting work (I/O), processes speed up calculating work (CPU). **Readers-Writer lock** = many readers allowed simultaneously, writer must be alone. **Queue** = thread-safe way to pass work between threads. **ThreadPoolExecutor** = high-level abstraction — give it tasks, it manages the threads. |
