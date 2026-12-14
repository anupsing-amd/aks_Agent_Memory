"""Lesson 08a: producer / consumer with a Queue. The queue does all the locking for you."""
import queue
import threading
import time

orders = queue.Queue(maxsize=3)  # at most 3 waiting orders; a full queue makes put() wait
STOP = None                      # special value meaning "no more work"


def waiter():  # producer
    for i in range(1, 7):
        orders.put(f"order {i}")
        print(f"waiter : put order {i}   (queue size now {orders.qsize()})")
        time.sleep(0.1)
    for _ in range(2):
        orders.put(STOP)  # one STOP per cook


def cook(name):  # consumer
    while True:
        item = orders.get()  # waits (without busy-looping) until there is something
        if item is STOP:
            print(f"{name}: no more orders, going home")
            return
        print(f"{name}: cooking {item}")
        time.sleep(0.4)


threads = [threading.Thread(target=waiter),
           threading.Thread(target=cook, args=("cook 1",)),
           threading.Thread(target=cook, args=("cook 2",))]
for t in threads:
    t.start()
for t in threads:
    t.join()
