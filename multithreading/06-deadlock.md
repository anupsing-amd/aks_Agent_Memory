# 06. Deadlock: when locks wait for each other forever

## The idea

Locks fix races but introduce a new danger. A **deadlock** is when two (or more) threads each hold a lock and each waits for a lock the other one holds. Neither can continue, so both wait forever. The program doesn't crash; it just freezes.

## The picture

Two people at a dinner table with one fork and one knife; each needs both to eat:

```
Person 1 picks up the FORK   ... then waits for the knife
Person 2 picks up the KNIFE  ... then waits for the fork
```

Each holds what the other needs, and neither will put theirs down. They wait forever.

In code: thread T1 transfers money from account A to account B, so it locks A, then B. At the same time T2 transfers from B to A, so it locks B, then A.

```
time   T1                         T2
 1     lock A  (got it)
 2                                lock B  (got it)
 3     lock B  -> waits for T2
 4                                lock A  -> waits for T1     <- both stuck forever
```

## Experiment

[`exp/06_deadlock.py`](exp/06_deadlock.py) uses a 2-second timeout so the demo reports the deadlock instead of hanging your terminal:

```text
--- bad: T1 locks A then B, T2 locks B then A
  T1 holds A, now wants B
  T2 holds B, now wants A
  T2 gave up after 2s waiting for A: DEADLOCK
  T1 got both locks, transfer done

--- good: both threads lock A first, then B (same order everywhere)
  T1 holds A, now wants B
  T1 got both locks, transfer done
  T2 holds A, now wants B
  T2 got both locks, transfer done
```

In the bad case, T1 only finished because T2 gave up (its timeout fired, so it released B). Without timeouts, which is the normal case, both would wait forever.

## The four conditions, and the one rule that breaks them

A deadlock needs all four of these at once:

1. A lock can be held by only one thread.
2. A thread holds one lock while waiting for another.
3. Nobody can take a lock away from a thread.
4. There's a cycle: T1 waits for T2, which waits for T1.

Breaking any one prevents deadlock. The easiest is number 4:

> **Always take locks in the same order, everywhere in the program.**

If every thread locks A before B, no cycle can form. Whoever gets A first also gets B; the other waits for A and then gets both. That's the "good" run above.

## Other ways to avoid deadlock

- **Hold only one lock at a time** whenever you can. No second lock, no deadlock.
- **Don't call unknown code while holding a lock.** That code might take another lock you don't know about.
- **Use a timeout** (`acquire(timeout=...)`) and treat a timeout as an error to report, as the experiment does.
- **Watch out for a thread waiting on itself.** With a plain `Lock`, the same thread acquiring it twice deadlocks itself. (`RLock` allows the same thread to re-acquire, but needing that is usually a sign the design should be simpler.)

## How a deadlock looks in real life

The program stops making progress but uses no CPU, and nothing is printed. To debug it, take a snapshot of what every thread is doing (in Python, `py-spy dump`; in C++, `gdb` with `thread apply all bt`). You'll see two threads each sitting in "acquire," waiting on each other.

## Check yourself

1. Can deadlock happen with only one lock? (Not between two threads. A single plain `Lock` acquired twice by the same thread can deadlock that thread.)
2. Function `f` locks A then B, and function `g` locks B then A. Both run in parallel. Problem? (Yes, a possible deadlock. Make them use the same order.)
3. Your program freezes and the CPU is at 0%. What do you suspect? (A deadlock, or a thread waiting on something that never happens.)

Next: [07-readers-writer-lock.md](07-readers-writer-lock.md).
