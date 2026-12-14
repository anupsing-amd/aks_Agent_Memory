"""Lesson 06: deadlock. Two threads each hold one lock and wait forever for the other's.

acquire(timeout=...) is used so the demo reports the deadlock instead of hanging.
"""
import threading
import time

lock_a = threading.Lock()  # e.g. protects account A
lock_b = threading.Lock()  # e.g. protects account B


def transfer(first, second, first_name, second_name, who):
    with first:
        print(f"  {who} holds {first_name}, now wants {second_name}")
        time.sleep(0.1)  # give the other thread time to grab its first lock
        if second.acquire(timeout=2):
            print(f"  {who} got both locks, transfer done")
            second.release()
        else:
            print(f"  {who} gave up after 2s waiting for {second_name}: DEADLOCK")


print("--- bad: T1 locks A then B, T2 locks B then A")
t1 = threading.Thread(target=transfer, args=(lock_a, lock_b, "A", "B", "T1"))
t2 = threading.Thread(target=transfer, args=(lock_b, lock_a, "B", "A", "T2"))
t1.start(); t2.start(); t1.join(); t2.join()

print("\n--- good: both threads lock A first, then B (same order everywhere)")
t1 = threading.Thread(target=transfer, args=(lock_a, lock_b, "A", "B", "T1"))
t2 = threading.Thread(target=transfer, args=(lock_a, lock_b, "A", "B", "T2"))
t1.start(); t2.start(); t1.join(); t2.join()
