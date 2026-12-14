"""Lesson 05: a lock makes read -> compute -> write happen as one uninterruptible step."""
import threading
import time

# Part 1: the bank account from lesson 04, fixed
balance = 100
balance_lock = threading.Lock()


def withdraw(amount, who):
    global balance
    with balance_lock:               # only one thread at a time past this line
        current = balance
        print(f"  {who} reads balance = {current}")
        time.sleep(0.1)
        balance = current - amount
        print(f"  {who} writes balance = {balance}")
    # lock released here automatically, even if an exception happened


print("--- bank account with a lock")
ts = [threading.Thread(target=withdraw, args=(30, "T1")), threading.Thread(target=withdraw, args=(50, "T2"))]
for t in ts:
    t.start()
for t in ts:
    t.join()
print(f"final balance = {balance}   (correct: 20)")

# Part 2: the counter from lesson 04b, fixed
count = 0
count_lock = threading.Lock()


def add_many(n):
    global count
    for _ in range(n):
        with count_lock:         # same code as lesson 04b, now inside the lock
            current = count
            time.sleep(0)        # other threads may run, but cannot enter the lock
            count = current + 1


print("\n--- counter with a lock")
for attempt in range(1, 4):
    count = 0
    ts = [threading.Thread(target=add_many, args=(2_000,)) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print(f"attempt {attempt}: count = {count}   expected 8000")
