# 04. Race conditions: the core danger

## The idea

Remember lesson 01: threads share memory. Danger starts when two threads **change** the same data at the same time.

A **race condition** is a bug where the result depends on the exact timing of threads: who got there first. It's called a race because the threads "race" each other to the data, and the outcome depends on who wins.

## The shape of every race: read, then write

Almost every race has this pattern:

1. **Read** a shared value.
2. **Compute** something from it.
3. **Write** the result back.

If another thread changes the value between step 1 and step 3, your write is based on an old, stale value, and the other thread's change is silently lost.

## Example 1: a bank account

Two people withdraw from one account at the same moment: 30 and 50 from a balance of 100. The right answer is 20.

[`exp/04_race.py`](exp/04_race.py):

```text
  T1 reads balance = 100
  T2 reads balance = 100
  T1 writes balance = 70
  T2 writes balance = 50
final balance = 50   (correct answer is 100 - 30 - 50 = 20)
```

What happened, step by step:

```
time   T1 (withdraw 30)          T2 (withdraw 50)          balance
 1     read 100                                             100
 2                               read 100                   100
 3     write 100-30 = 70                                     70
 4                               write 100-50 = 50           50   <- T1's withdrawal is lost
```

Both threads read 100 before either wrote. T2's write replaced T1's. The bank just handed out 30 for free.

## Example 2: `count += 1` is not one step

It looks like one action, but the computer does three:

[`exp/04b_counter_race.py`](exp/04b_counter_race.py):

```text
What Python actually runs for 'count += 1':
   LOAD_GLOBAL    count
   BINARY_OP      +=
   STORE_GLOBAL   count
   -> READ count, ADD 1, WRITE count. A thread switch can happen between them.

attempt 1: count =  2004   expected 8000   lost 5996
attempt 2: count =  2000   expected 8000   lost 6000
attempt 3: count =  2000   expected 8000   lost 6000
```

Four threads each added 1 two thousand times, so 8000 was expected. About three quarters of the additions were lost. The script places a tiny pause (`time.sleep(0)`) between read and write so the bad switch happens every time. In real programs the switch happens there *sometimes*, which is worse, as the next section explains.

## Why races are nasty

- **They don't happen every time.** The program works 99 times and fails on the 100th, because the bad timing is rare.
- **They hide on your machine and appear elsewhere.** A faster CPU, more cores, more load, or a different OS changes the timing.
- **Adding print statements can make them disappear,** because printing changes the timing.
- **The damage can be silent:** a wrong number with no error message. Or loud: a crash, if the shared data was a pointer or a list that got half-updated.

That's why testing threaded code means **running it many times**, not once.

## When is shared data safe without protection?

- **Every thread only reads it,** and nobody writes. Reading together is always safe.
- **Each thread works on its own data** (its own local variables, or its own slice of a list).
- **The data type is specifically documented as thread-safe,** like Python's `queue.Queue` (lesson 08).

If at least one thread **writes** and at least one other thread **reads or writes** the same data, you need protection. That's lesson 05.

## Check yourself

1. Two threads only read the same big list and never change it. Race? (No.)
2. One thread appends to a list while another loops over it. Race? (Yes: one writes while another reads.)
3. Your threaded test passed once. Is the code correct? (Not proven. Run it many times, under load.)

Next: [05-locks.md](05-locks.md).
