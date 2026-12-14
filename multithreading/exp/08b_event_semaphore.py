"""Lesson 08b: Event (a green light) and Semaphore (only N at a time)."""
import threading
import time

t0 = time.time()


def stamp():
    return f"t={time.time() - t0:3.1f}s"


print("--- Event: workers wait until the main thread says 'go'")
go = threading.Event()


def runner(name):
    print(f"{stamp()}  {name} ready, waiting for the signal")
    go.wait()  # blocks until go.set() is called
    print(f"{stamp()}  {name} running")


rs = [threading.Thread(target=runner, args=(f"runner {i}",)) for i in range(3)]
for r in rs:
    r.start()
time.sleep(1)
print(f"{stamp()}  main: GO!")
go.set()
for r in rs:
    r.join()

print("\n--- Semaphore(2): 5 downloads, but only 2 allowed at the same time")
t0 = time.time()
slots = threading.Semaphore(2)


def download(name):
    with slots:  # takes one of the 2 slots; waits if both are taken
        print(f"{stamp()}  {name} downloading")
        time.sleep(1)
        print(f"{stamp()}  {name} done")


ds = [threading.Thread(target=download, args=(f"file{i}",)) for i in range(5)]
for d in ds:
    d.start()
for d in ds:
    d.join()
