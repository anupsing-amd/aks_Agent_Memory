"""Lesson 03: threads speed up WAITING work, not (in standard Python) CALCULATING work."""
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor


def wait_task(_):
    time.sleep(0.5)  # like waiting for a network reply or a disk read


def cpu_task(_):
    total = 0
    for i in range(3_000_000):  # pure calculation, never waits
        total += i * i
    return total


def timed(label, fn):
    best = float("inf")
    for _ in range(3):  # best of 3, so CPU warm-up does not skew the numbers
        t0 = time.time()
        fn()
        best = min(best, time.time() - t0)
    print(f"{label:38s} {best:5.2f}s")


if __name__ == "__main__":
    N = 4
    [cpu_task(i) for i in range(N)]  # warm up the CPU clock before measuring
    print(f"{N} tasks each (best of 3 runs)\n")
    timed("waiting work, one after another", lambda: [wait_task(i) for i in range(N)])
    timed("waiting work, 4 threads", lambda: list(ThreadPoolExecutor(N).map(wait_task, range(N))))
    print()
    timed("calculating work, one after another", lambda: [cpu_task(i) for i in range(N)])
    timed("calculating work, 4 threads", lambda: list(ThreadPoolExecutor(N).map(cpu_task, range(N))))
    timed("calculating work, 4 processes", lambda: list(ProcessPoolExecutor(N).map(cpu_task, range(N))))
