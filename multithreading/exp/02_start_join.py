"""Lesson 02: start() runs the function in a new thread; join() waits for it."""
import threading
import time


def cook(name, seconds):
    print(f"  {name} starts")
    time.sleep(seconds)  # pretend to work
    print(f"  {name} finished after {seconds}s")


print("--- run 1: with join()")
t0 = time.time()
a = threading.Thread(target=cook, args=("cook A", 1.0))
b = threading.Thread(target=cook, args=("cook B", 0.5))
a.start()
b.start()
a.join()  # main thread waits here until A is done
b.join()
print(f"main: both done in {time.time() - t0:.1f}s (not 1.5s: they overlapped)")

print("--- run 2: forgot join()")
c = threading.Thread(target=cook, args=("cook C", 0.5))
c.start()
print("main: I did not wait, so this line prints before cook C finishes")
c.join()
