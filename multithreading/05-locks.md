# 05. Locks: the core fix

## The idea

A **lock** (also called a **mutex**, short for "mutual exclusion") is like the single key to a bathroom:

- To enter, you take the key (**acquire** the lock).
- While you have it, anyone else who wants in must **wait** at the door.
- When you leave, you hang the key back (**release** the lock), and the next person in line takes it.

The code between acquire and release is called the **critical section**. Only one thread can be inside it at a time, so the read, compute and write steps of lesson 04 happen as one piece that no other thread can interrupt.

```python
balance_lock = threading.Lock()   # one lock that guards one piece of data

def withdraw(amount):
    global balance
    with balance_lock:              # acquire; wait here if another thread has it
        current = balance           # read
        balance = current - amount  # write
    # released here automatically, even if an error was raised inside
```

Always prefer `with lock:` over calling `lock.acquire()` and `lock.release()` yourself. If an error happens in the middle, `with` still releases the lock. A forgotten release means every other thread waits forever.

## Experiment

[`exp/05_lock.py`](exp/05_lock.py) is the same code as lesson 04, with a lock added:

```text
--- bank account with a lock
  T1 reads balance = 100
  T1 writes balance = 70
  T2 reads balance = 70
  T2 writes balance = 20
final balance = 20   (correct: 20)

--- counter with a lock
attempt 1: count = 8000   expected 8000
attempt 2: count = 8000   expected 8000
attempt 3: count = 8000   expected 8000
```

Compare with lesson 04: T2 now reads **70**, not 100. It had to wait at the door until T1 finished its whole read-and-write. The counter is right every time.

## How a waiting thread "knows" the lock is taken

You don't check anything yourself. The lock keeps track of who holds it. When a thread calls acquire on a held lock, the operating system puts that thread to sleep (it uses no CPU) and wakes it up when the lock is released. Waiting is automatic.

## Rules for using locks well

1. **One lock guards specific data.** Decide which data each lock protects, and take that lock *every* time you touch that data, for reads and writes alike. A lock only works if everyone uses it. One careless thread that skips it brings the race back.
2. **Keep critical sections short.** While one thread holds the lock, all others that need it are stuck. Do slow work (network, disk, heavy math) outside the lock when you can.
3. **Never forget to release.** Use `with`.
4. **Be careful holding two locks at once.** That leads to deadlock, the subject of lesson 06.

## The cost: locks make threads wait

A lock turns "at the same time" back into "one at a time" for the protected part. Too big a critical section, and your threads spend most of their time waiting in line, so you lose the benefit of threads. Good design locks the *smallest* piece that must not be interrupted, and nothing more.

## Check yourself

1. Two threads update a shared dictionary. One uses the lock, the other doesn't. Is it safe? (No. Everyone must use the lock.)
2. Why use `with lock:` instead of acquire and release? (It releases even when an error happens.)
3. You put a 5-second network call inside the critical section. What happens to the other threads? (They wait up to 5 s each, one after another.)

Next: [06-deadlock.md](06-deadlock.md).
