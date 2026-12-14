# 02. Starting a thread and waiting for it

## The idea

Using a thread takes three steps:

1. **Create** it: say which function it should run.
2. **Start** it: from now on that function runs at the same time as your code.
3. **Join** it: wait until that function has finished.

```python
import threading

def cook(name, seconds):
    ...

t = threading.Thread(target=cook, args=("cook A", 1.0))  # 1. create (nothing runs yet)
t.start()                                                 # 2. start (cook runs in a new thread)
# ... the main thread continues here immediately ...
t.join()                                                  # 3. wait for cook to finish
```

`start()` returns **immediately**. It does not wait for the function. The main thread and the new thread now both run.

## Timeline picture

```
main thread:  create A,B -- start A -- start B -- join A (waits) ............ join B -- done
thread A:                   [========== cook A, 1.0s ==========]
thread B:                              [=== cook B, 0.5s ===]
time:         0s                                             0.5s           1.0s
```

Both cooks work at the same time, so the total is about 1.0 s (the longer one), not 1.5 s (the sum).

## Experiment

[`exp/02_start_join.py`](exp/02_start_join.py):

```text
--- run 1: with join()
  cook A starts
  cook B starts
  cook B finished after 0.5s
  cook A finished after 1.0s
main: both done in 1.0s (not 1.5s: they overlapped)
--- run 2: forgot join()
  cook C starts
main: I did not wait, so this line prints before cook C finishes
  cook C finished after 0.5s
```

Notice two things:

- **B finishes before A,** even though A started first. Threads finish whenever their own work is done.
- **Without `join()`,** the main thread just keeps going. If its next line used cook C's result, the result would not exist yet. Forgetting to join is a classic beginner bug.

## Order is not guaranteed

Run the script a few times. The order of lines that print at the same moment can change between runs. The operating system's **scheduler** decides which thread runs on which CPU core and when, and it doesn't promise any order.

The rule that follows: **never assume threads run in a particular order.** If order matters, you must enforce it yourself, with `join()`, a lock, a queue, or an event (lessons 05 and 08).

## Thread life cycle

```
created --start()--> runnable <--> running --function returns--> finished
                         ^            |
                         |            v
                         +------- waiting  (sleep, lock, network, disk, join, ...)
```

A thread spends much of its life **waiting**: for a network reply, for disk, for a lock, or for another thread. That's normal, and lesson 03 shows how threads use that waiting time.

## Check yourself

1. What does `start()` return, and when? (It returns right away; the function runs in the background.)
2. Three threads take 1 s, 2 s and 3 s, and you start all of them, then join all of them. How long does it take? (About 3 s.)
3. You start a thread that fills in a list, then immediately print the list. What can go wrong? (The list may still be empty or half-filled, because you didn't join.)

Next: [03-concurrency-parallelism-gil.md](03-concurrency-parallelism-gil.md).
