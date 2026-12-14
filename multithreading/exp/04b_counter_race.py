"""Lesson 04b: 'count += 1' looks like one step but is three: read, add, write."""
import dis
import threading
import time

count = 0


def increment():
    global count
    count += 1


print("What Python actually runs for 'count += 1':")
for ins in dis.get_instructions(increment):
    if ins.opname in ("LOAD_GLOBAL", "BINARY_OP", "STORE_GLOBAL"):
        print(f"   {ins.opname:14s} {ins.argrepr}")
print("   -> READ count, ADD 1, WRITE count. A thread switch can happen between them.\n")


def add_many(n):
    global count
    for _ in range(n):
        current = count      # READ
        time.sleep(0)        # "let someone else run now" (in C++ or on many cores this
                             #  switch can happen here at any time, without asking)
        count = current + 1  # WRITE


for attempt in range(1, 4):
    count = 0
    threads = [threading.Thread(target=add_many, args=(2_000,)) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print(f"attempt {attempt}: count = {count:5d}   expected 8000   lost {8000 - count}")
