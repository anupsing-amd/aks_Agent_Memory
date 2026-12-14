# 03. When do threads make things faster?

## Two different words

- **Concurrency:** several tasks are *in progress* at the same time. One cook switching between three dishes is concurrent: while the soup simmers, she chops vegetables.
- **Parallelism:** several tasks are *executing* at the same instant. Three cooks each working on a dish is parallel.

With one CPU core you can have concurrency but not parallelism. The operating system switches quickly between threads (a **context switch**), so they appear to run together. With many cores, threads can truly run at the same instant.

## Two kinds of work

| Kind | What the thread does most of the time | Examples |
|---|---|---|
| **Waiting (I/O-bound)** | waits for something outside the CPU | network requests, reading files, database queries, waiting for a GPU |
| **Calculating (CPU-bound)** | keeps the CPU busy | math loops, image processing, compressing data |

Threads shine at waiting work. While one thread waits for a reply, another can use the CPU. Five downloads that each wait 1 s take about 1 s with five threads, not 5 s.

## Python's special case: the GIL

Standard Python (CPython) has a **Global Interpreter Lock (GIL)**: only one thread at a time may execute Python code. That means:

- **Waiting work:** threads still help a lot. A thread releases the GIL while it waits (sleep, network, disk), so others can run.
- **Calculating work in pure Python:** threads give no speedup. They take turns holding the GIL. To use many cores you need **processes** (each has its own GIL) or code that releases the GIL, such as numpy or C extensions.

This is a Python limitation, not a limitation of threads. In C++ (and in the new "free-threaded" Python 3.13t builds) calculating threads run truly in parallel on many cores.

## Experiment

[`exp/03_io_vs_cpu.py`](exp/03_io_vs_cpu.py) runs 4 tasks of each kind, first one after another, then on 4 threads, and for the calculating work also on 4 processes:

```text
4 tasks each (best of 3 runs)

waiting work, one after another         2.00s
waiting work, 4 threads                 0.50s

calculating work, one after another     0.40s
calculating work, 4 threads             0.39s
calculating work, 4 processes           0.11s
```

- **Waiting, 4 threads:** 4 times faster. All 4 waits overlapped.
- **Calculating, 4 threads:** no faster. The GIL lets only one thread calculate at a time.
- **Calculating, 4 processes:** about 4 times faster. Four separate Pythons ran on four cores.

## Which to choose

```
Is the work mostly WAITING (network, disk, GPU, user)?
    yes -> threads
    no, it is CALCULATING ->
        in Python: processes (or numpy / a C library that releases the GIL)
        in C++:    threads (they run in parallel on all cores)
```

## Check yourself

1. A script downloads 100 web pages. Threads or processes? (Threads: it's waiting work.)
2. A pure-Python loop resizes 100 images. Threads or processes, in Python? (Processes, because of the GIL.)
3. Would the answer to question 2 change in C++? (Yes: C++ threads run calculating work in parallel.)

Next: [04-race-conditions.md](04-race-conditions.md).
