# 08. Making threads wait for each other

Locks answer "who may touch this data right now?" Threads also need to **coordinate**:

- "Here is work for you."
- "Wait until I say go."
- "Only 2 of you at a time."

Three tools cover most of it.

## 1. Queue: hand work from one thread to another

**Producer/consumer** is the most common thread pattern: one or more threads **produce** work items, and one or more **consume** them.

Restaurant picture: the waiter (producer) pins orders on the rail, and the cooks (consumers) take the next order whenever they're free.

A **queue** is that rail. It's thread-safe: it does all the locking inside, so you never touch a lock yourself.

- `put(item)` adds work. If the queue has a size limit and is full, `put` waits.
- `get()` takes the next item. If the queue is empty, `get` waits, sleeping without using CPU.

[`exp/08_queue_producer_consumer.py`](exp/08_queue_producer_consumer.py): one waiter, two cooks.

```text
waiter : put order 1   (queue size now 1)
cook 1: cooking order 1
waiter : put order 2   (queue size now 1)
cook 2: cooking order 2
waiter : put order 3   (queue size now 1)
waiter : put order 4   (queue size now 2)
cook 1: cooking order 3
waiter : put order 5   (queue size now 2)
cook 2: cooking order 4
waiter : put order 6   (queue size now 2)
cook 1: cooking order 5
cook 2: cooking order 6
cook 1: no more orders, going home
cook 2: no more orders, going home
```

- Orders pile up in the queue when the cooks are busy, and cooks pick them up as they become free.
- To stop the cooks, the waiter puts one special `STOP` item per cook. That's the usual way to shut down consumer threads cleanly.

**If you remember only one thing from this lesson:** when threads need to pass data to each other, use a queue rather than a shared list plus your own lock. It's simpler and much harder to get wrong.

## 2. Event: a green light

An **event** is a flag that starts as "red." Threads call `wait()` and sleep until some thread calls `set()` ("green"), which wakes them all at once.

Typical uses are "start all workers at the same moment" and "tell background threads to stop."

From [`exp/08b_event_semaphore.py`](exp/08b_event_semaphore.py):

```text
--- Event: workers wait until the main thread says 'go'
t=0.0s  runner 0 ready, waiting for the signal
t=0.0s  runner 1 ready, waiting for the signal
t=0.0s  runner 2 ready, waiting for the signal
t=1.0s  main: GO!
t=1.0s  runner 0 running
t=1.0s  runner 1 running
t=1.0s  runner 2 running
```

## 3. Semaphore: only N at a time

A lock lets in 1 thread. A **semaphore** lets in up to N. Think of a parking lot with N spaces: cars enter while there's a free space, and the rest wait at the gate.

Typical uses:
- Limit how many simultaneous connections you open to a server.
- Limit how many big jobs run at once so you don't run out of memory.

```text
--- Semaphore(2): 5 downloads, but only 2 allowed at the same time
t=0.0s  file0 downloading
t=0.0s  file1 downloading
t=1.0s  file0 done
t=1.0s  file1 done
t=1.0s  file3 downloading
t=1.0s  file2 downloading
t=2.0s  file3 done
t=2.0s  file4 downloading
t=2.0s  file2 done
t=3.0s  file4 done
```

There are never more than 2 downloads at once. Five files at 1 s each take 3 s instead of 5 s, and the server never sees more than 2 connections from us.

## Which tool when

| Need | Tool |
|---|---|
| Protect shared data | Lock (lesson 05) |
| Many may share, some must be alone | Readers-writer lock (lesson 07) |
| Pass work or results between threads | Queue |
| Signal "go" or "stop" to waiting threads | Event |
| Allow at most N at a time | Semaphore |
| Wait for a thread to finish | `join()` (lesson 02) |

## Never busy-wait

Don't write `while not ready: pass`. That spins the CPU at 100% doing nothing. Every tool above makes waiting threads **sleep** until they're needed.

## Check yourself

1. A web scraper finds new links while other threads download pages. What connects them? (A queue: finders put links in, downloaders take them out.)
2. You want at most 4 GPU jobs at once out of 100. What do you use? (A semaphore of 4, or a pool of 4 workers, which is lesson 09.)
3. How do you tell 8 consumer threads to stop? (Put 8 `STOP` items in the queue, or set a stop event they check.)

Next: [09-thread-pools.md](09-thread-pools.md).
