"""Lesson 07: a readers-writer (shared / exclusive) lock.

Many readers may be inside together. A writer must be alone: no readers, no other writer.
Python has no built-in one, so here is a small version built from a Condition.
"""
import threading
import time


class ReadWriteLock:
    def __init__(self):
        self._cond = threading.Condition()
        self._readers = 0        # how many readers are inside right now
        self._writer = False     # is a writer inside right now
        self._writers_waiting = 0

    def acquire_shared(self):
        with self._cond:
            # Wait while a writer is inside or waiting (so writers are not starved).
            self._cond.wait_for(lambda: not self._writer and self._writers_waiting == 0)
            self._readers += 1

    def release_shared(self):
        with self._cond:
            self._readers -= 1
            self._cond.notify_all()

    def acquire_exclusive(self):
        with self._cond:
            self._writers_waiting += 1
            self._cond.wait_for(lambda: not self._writer and self._readers == 0)
            self._writers_waiting -= 1
            self._writer = True

    def release_exclusive(self):
        with self._cond:
            self._writer = False
            self._cond.notify_all()


rw = ReadWriteLock()
t0 = time.time()


def stamp():
    return f"t={time.time() - t0:3.1f}s"


def reader(name, start_delay):
    time.sleep(start_delay)
    print(f"{stamp()}  {name} wants to read")
    rw.acquire_shared()
    print(f"{stamp()}  {name} READING   (other readers may be here too)")
    time.sleep(1.0)
    print(f"{stamp()}  {name} done reading")
    rw.release_shared()


def writer(name, start_delay):
    time.sleep(start_delay)
    print(f"{stamp()}  {name} wants to write, waits until nobody is inside")
    rw.acquire_exclusive()
    print(f"{stamp()}  {name} WRITING   (alone)")
    time.sleep(1.0)
    print(f"{stamp()}  {name} done writing")
    rw.release_exclusive()


threads = [
    threading.Thread(target=reader, args=("reader R1", 0.0)),
    threading.Thread(target=reader, args=("reader R2", 0.1)),
    threading.Thread(target=writer, args=("writer W ", 0.3)),
    threading.Thread(target=reader, args=("reader R3", 0.5)),
]
for t in threads:
    t.start()
for t in threads:
    t.join()
