# 10. Where threads are used, rules of thumb, cheat sheet

## Where threads show up in real software

| Situation | Why threads | Pattern |
|---|---|---|
| **Web and inference servers** (Triton, nginx, Flask) | serve many requests at once; each request mostly waits on network, disk or GPU | thread pool (lesson 09) |
| **Downloading or uploading many files** | each transfer mostly waits on the network | thread pool or semaphore (lessons 08, 09) |
| **Apps with a user interface** | keep the window responsive while slow work runs in the background | background thread + queue |
| **Data loading for ML training** | load and decode the next batch while the GPU trains on this one | producer/consumer queue (lesson 08) |
| **Talking to a GPU** | the CPU prepares the next work while the GPU runs the current one; several model copies feed one GPU | worker per model instance |
| **Logging and monitoring** | write logs or collect metrics without slowing the main work | background thread + queue |
| **Heavy math in C++** (compilers, game engines, MIGraphX compile jobs) | use every CPU core | thread pool, one task per core |
| **Build systems** (`ninja`, `make -j`) | compile many files at once | pool of jobs |

## When NOT to use threads

- **The work is tiny.** Creating and coordinating threads costs more than it saves.
- **Pure-Python calculation.** The GIL blocks the speedup; use processes (lesson 03).
- **The tasks constantly need the same lock.** They'd just wait in line, which is slower than one thread with no lock.
- **Simple and correct beats fast and broken.** Add threads only when you have measured a real need.

## Ten rules of thumb

1. **Know what is shared.** Every global, every object passed to two threads, every file. That's where bugs live.
2. **Prefer not sharing.** Give each thread its own data and combine the results at the end.
3. **Prefer queues** to passing data through shared variables.
4. **If you must share writable data, guard it with one lock,** and use that lock for every access, reads included.
5. **Keep critical sections short.** No network, disk or sleeping while holding a lock.
6. **Take multiple locks in the same order everywhere,** or avoid holding two at once.
7. **Always `join` (or use a pool's `with` block)** so no thread is left running unnoticed.
8. **Never assume an order** between threads; enforce it if it matters.
9. **Test many times, under load.** Races hide. One passing run proves nothing.
10. **Remember a crash in one thread kills the whole process.** Handle errors inside threads, or let a pool return them through futures.

## Debugging checklist

| Symptom | Likely cause | What to do |
|---|---|---|
| Wrong numbers, only sometimes | race condition | find the shared data and add a lock or a queue |
| Program freezes, CPU at 0% | deadlock, or waiting on something that never comes | dump every thread's stack (`py-spy dump`, or `gdb` with `thread apply all bt`) |
| Program freezes, CPU at 100% | busy-wait loop | replace it with Event, Queue or Condition |
| Crash "only under load" | race on a pointer or list in C/C++ | run many times and use a thread sanitizer (`-fsanitize=thread`) |
| Threads but no speedup | GIL (Python, calculating) or a too-big lock | use processes, or shrink the critical section |

## One-page cheat sheet

```
Process  = kitchen: own memory, walled off from other kitchens
Thread   = cook: shares the kitchen's memory, has a private notepad (stack)

start()  = cook begins (returns immediately)      join() = wait for that cook to finish

Threads help with WAITING work (I/O). In Python, not with CALCULATING work (GIL).

Race     = two threads read-modify-write shared data -> lost updates, crashes
Lock     = one at a time in the critical section    (with lock: ...)
Deadlock = each holds one lock, waits for the other -> same lock order everywhere
RW lock  = shared: many together | exclusive: alone, nobody else
Queue    = hand work between threads (does the locking for you)
Event    = green light: wait() until set()
Semaphore= at most N at a time
Pool     = fixed set of workers + task queue + futures for results
```

## Where to go next

- **The real case that started this series:** ROCM-31702. Three Triton model instances (threads in one process) shared one GPU, and one instance's "record a GPU graph" step clashed with another instance's "compile" step. The fix was a readers-writer lock (lesson 07): compiling is shared, recording is exclusive. You now have every concept needed to read that fix.
- **C++ threads:** the same ideas with `std::thread`, `std::mutex`, `std::lock_guard`, `std::shared_mutex`, `std::condition_variable`. Most concepts map one to one.
- **Free-threaded Python (3.13t):** Python without the GIL, where calculating threads run in parallel and races become much easier to hit.
- **Atomics and memory ordering:** the low-level layer under locks. Only once the above feels natural.
