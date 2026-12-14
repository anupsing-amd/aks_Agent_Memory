# 07. Shared vs exclusive: the readers-writer lock

## The problem with a plain lock

A plain lock lets only one thread in at a time, but from lesson 04:

- Many threads **reading** the same data together is always safe.
- Trouble only starts when someone **writes**.

If 10 threads mostly read a shared table and rarely update it, a plain lock makes the readers wait for each other for no reason.

## The idea

A **readers-writer lock** (also called a **shared/exclusive lock**) has two ways to enter:

| Mode | Who can be inside at the same time | Used for |
|---|---|---|
| **Shared** (read) | any number of shared holders, but no exclusive holder | work that is safe to do together |
| **Exclusive** (write) | exactly one exclusive holder, and nobody else | work that must be alone |

A library reading room is a good picture:
- **Readers** can sit in the room together, any number of them.
- **The person rearranging the shelves** needs the room empty. They wait until every reader has left, then lock the door. While they work, new readers wait outside.

## Experiment

[`exp/07_readers_writer.py`](exp/07_readers_writer.py) builds a small readers-writer lock and runs 3 readers and 1 writer:

```text
t=0.0s  reader R1 wants to read
t=0.0s  reader R1 READING   (other readers may be here too)
t=0.1s  reader R2 wants to read
t=0.1s  reader R2 READING   (other readers may be here too)
t=0.3s  writer W  wants to write, waits until nobody is inside
t=0.5s  reader R3 wants to read
t=1.0s  reader R1 done reading
t=1.1s  reader R2 done reading
t=1.1s  writer W  WRITING   (alone)
t=2.1s  writer W  done writing
t=2.1s  reader R3 READING   (other readers may be here too)
t=3.1s  reader R3 done reading
```

Walk through it:

```
time:  0.0   0.1   0.3   0.5   1.0  1.1         2.1         3.1
R1:    [====== reading =======]
R2:          [====== reading ======]
W:                 (waits) .........[== writing ==]
R3:                      (waits) ..................[== reading ==]
```

1. **R1 and R2 read together.** Shared mode allows that.
2. **W arrives** and needs to be alone, so it waits for R1 and R2 to leave.
3. **R3 arrives after W.** It waits too, even though only readers are inside. Otherwise a steady stream of readers could keep W waiting forever (this is called **starvation**). Our lock makes new readers queue behind a waiting writer.
4. **R1 and R2 leave,** so W writes alone. Then R3 reads.

## In other languages

- **C++:** `std::shared_mutex`. Use `std::shared_lock` for shared mode and `std::unique_lock` for exclusive mode.
- **Java:** `ReentrantReadWriteLock`.
- **Python:** nothing built in. You write a small one, as the experiment does, or use a library.

## "Reader" and "writer" are really just names

What matters is **who may run together** and **who must run alone**. Shared and exclusive don't have to mean literal reading and writing. Real example (the ROCM-31702 fix): several threads may compile models at the same time (shared), but recording a GPU graph must happen with no compile running anywhere (exclusive). Same lock, different meaning of the two modes.

## When to use one instead of a plain lock

- **Use it when** many threads do the shared-safe kind of work, the exclusive kind is rarer, and the shared work takes a noticeable amount of time.
- **Use a plain lock when** the critical section is tiny, or writes are common. A readers-writer lock costs more to acquire than a plain one, so for tiny sections it can even be slower.

## Check yourself

1. Five threads hold the lock in shared mode. Can a sixth join in shared mode? (Yes, unless a writer is waiting, depending on the lock's fairness rule.)
2. A writer holds the lock exclusively. Can a reader get in? (No, it waits.)
3. Why should new readers wait behind a waiting writer? (Otherwise the writer may wait forever: starvation.)

Next: [08-coordination.md](08-coordination.md).
