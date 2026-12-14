# Multithreading from zero

A beginner series for building a solid mental model of threads. It is not an API tour: each lesson is one idea, one picture, and one small program you run and watch.

The examples are in Python because it is the quickest way to see the behavior. The ideas (threads, shared memory, races, locks, deadlock) are the same in C++, Java, or any other language. Where Python differs, the lesson says so.

## Order

Read in order. Each lesson takes about 15 minutes.

| File | You will learn |
|---|---|
| [01-process-and-thread.md](01-process-and-thread.md) | What a process and a thread are, and what threads share |
| [02-start-and-join.md](02-start-and-join.md) | How to start a thread and wait for it |
| [03-concurrency-parallelism-gil.md](03-concurrency-parallelism-gil.md) | When threads make things faster, and when they don't |
| [04-race-conditions.md](04-race-conditions.md) | The core danger: two threads changing the same data |
| [05-locks.md](05-locks.md) | The core fix: a lock (mutex) |
| [06-deadlock.md](06-deadlock.md) | The danger that locks introduce, and the rule that prevents it |
| [07-readers-writer-lock.md](07-readers-writer-lock.md) | Shared vs exclusive locking: many readers, or one writer |
| [08-coordination.md](08-coordination.md) | Making threads wait for each other: Queue, Event, Semaphore |
| [09-thread-pools.md](09-thread-pools.md) | The practical way to use threads: a pool of workers |
| [10-where-threads-are-used.md](10-where-threads-are-used.md) | Real-world uses, rules of thumb, and a one-page cheat sheet |

## How to run the experiments

Every lesson points to one script in [`exp/`](exp/). They only need a normal Python 3 (no packages):

```bash
cd /scratch/anupsing/migraphx/aks_Agent_Memory/multithreading/exp
python3 01_process_and_threads.py
```

The output in each lesson came from this machine (Python 3.12, 32 CPU cores). Your output may come out in a slightly different order. That is not a mistake, and lesson 02 explains why.

## The picture to keep in your head

Throughout the series we use one analogy:

- **Process** = a restaurant kitchen. It has its own walls, ingredients, and equipment.
- **Thread** = a cook working in that kitchen.
- **Shared memory** = the ingredients and equipment that every cook in the kitchen can use.
- **Lock** = a key to a tool that only one cook may use at a time.

Start with [01-process-and-thread.md](01-process-and-thread.md).
