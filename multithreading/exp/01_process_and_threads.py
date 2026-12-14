"""Lesson 01: one process, several threads. What is shared and what is private."""
import os
import threading

shared_list = []  # one copy, lives in the process: every thread sees it


def worker(name):
    private_counter = 0  # lives on this thread's own stack: nobody else sees it
    for _ in range(3):
        private_counter += 1
    shared_list.append(name)
    print(f"{name}: process id={os.getpid()}  thread id={threading.get_ident()}  "
          f"private_counter={private_counter}")


print(f"main  : process id={os.getpid()}  thread id={threading.get_ident()}")
argss=[f"T{i}" for i in range(3)]
print(argss)

threads = [threading.Thread(target=worker, args=(f"T{i}",)) for i in range(3)]
for t in threads:
    t.start()
for t in threads:
    t.join()
print("shared_list after all threads:", shared_list)
