"""Lesson 04: a race condition. Two threads do read -> compute -> write on shared data."""
import threading
import time

balance = 100


def withdraw(amount, who):
    global balance
    current = balance            # 1. READ
    print(f"  {who} reads balance = {current}")
    time.sleep(0.1)              # 2. something slow happens (other thread gets to run)
    balance = current - amount   # 3. WRITE (based on a value that may now be stale)
    print(f"  {who} writes balance = {balance}")


t1 = threading.Thread(target=withdraw, args=(30, "T1"))
t2 = threading.Thread(target=withdraw, args=(50, "T2"))
t1.start()
t2.start()
t1.join()
t2.join()
print(f"final balance = {balance}   (correct answer is 100 - 30 - 50 = 20)")
