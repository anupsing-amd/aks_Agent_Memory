# 01. Process and thread

## The idea

When you run a program, the operating system creates a **process** for it. A process is a running program plus everything it owns:

- its code,
- its memory (variables, lists, objects),
- open files and network connections.

Processes are walled off from each other. Your editor cannot read your browser's memory.

A **thread** is one path of execution *inside* a process: "the CPU is currently running this line, and next it will run that one." Every process starts with one thread, the **main thread**. A program can create more threads, and each one runs its own function at the same time as the others.

## The kitchen picture

```
+---------------- process (kitchen) -----------------+
|                                                    |
|   shared: ingredients, fridge, stove  (memory)     |
|                                                    |
|   cook 1 (thread)   cook 2 (thread)   cook 3       |
|   own notepad       own notepad       own notepad  |
|   (stack)           (stack)           (stack)      |
+----------------------------------------------------+
```

- All cooks use the same ingredients and stove. **Threads share the process's memory**: global variables, lists, objects, open files.
- Each cook has a private notepad. **Each thread has its own stack**: the local variables of the functions it is running, plus "which line am I on."

That one fact, *shared memory with private stacks*, explains almost everything in this series:

- **The good part:** threads can work on the same data without copying it. Cook 1 chops onions straight into the shared pot.
- **The bad part:** two threads can change the same data at the same moment and spoil it. Two cooks salt the same pot, and nobody knows whether it has been salted. Lessons 04 to 07 are about this.

## Thread vs process

| | Thread | Process |
|---|---|---|
| Memory | shared with other threads of the same process | private |
| Creating one | cheap (microseconds) | expensive (milliseconds, copies a lot) |
| Talking to each other | just use the same variable | need pipes, sockets, files, shared-memory setup |
| If one crashes | the whole process (all threads) dies | the others keep running |

The last row matters. One thread that crashes, for example with a segmentation fault in C++, takes down every other thread in the process with it.

## Experiment

[`exp/01_process_and_threads.py`](exp/01_process_and_threads.py) starts 3 threads. Each one counts in a local variable and appends its name to a global list.

```bash
python3 exp/01_process_and_threads.py
```

```text
main  : process id=1096097  thread id=128160031998080
T0: process id=1096097  thread id=128160023705280  private_counter=3
T1: process id=1096097  thread id=128159945062080  private_counter=3
T2: process id=1096097  thread id=128159945062080  private_counter=3
shared_list after all threads: ['T0', 'T1', 'T2']
```

Read it like this:

- **Same process id everywhere:** all 4 threads, including main, live in one process (one kitchen).
- **Different thread ids:** each one is a separate cook. (T1 and T2 show the same id because T1 had already finished and the system reused its id for T2.)
- **`private_counter=3` for each:** every thread had its own copy. They did not add up to 9.
- **`shared_list` has all three names:** one list, visible to and changed by every thread.

## Check yourself

1. Two threads in the same program both change a global variable `x`. Do they see each other's changes? (Yes: one process, shared memory.)
2. Two threads each have a local variable `i` inside their function. Do they interfere? (No: each has its own stack.)
3. Why is a crash in one thread worse than a crash in one process? (A thread takes the whole process down with it.)

Next: [02-start-and-join.md](02-start-and-join.md).
