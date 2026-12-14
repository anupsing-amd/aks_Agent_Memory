# 09. Thread pools: the practical way

## The idea

Creating one thread per task works for 3 tasks but not for 10,000. Each thread costs memory and setup time, and 10,000 threads fighting over 32 cores mostly waste time switching.

A **thread pool** creates a **fixed number of worker threads once** and feeds them tasks from an internal queue. That's lesson 08's producer/consumer pattern, packaged for you.

Picture a call center with 4 operators (workers) and a waiting line of callers (tasks). Each operator takes the next caller as soon as the current call ends, and nobody hires a new operator per call.

```python
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor(max_workers=4) as pool:   # 4 threads, created once
    future = pool.submit(fetch, url)              # hand one task to the pool
    result = future.result()                      # wait for that task's answer
# leaving the 'with' block waits for every task, then stops the threads
```

## Futures: a receipt for a result that comes later

`submit()` returns immediately with a **future**, which is like an order ticket at a coffee shop. You get the ticket now and the coffee later.

- `future.result()` waits until the task is done and returns its value.
- **If the task raised an error, `result()` raises that same error in your thread.** Errors don't vanish silently.
- `as_completed(futures)` hands you tasks in the order they **finish**, not the order you submitted them.

## Experiment

[`exp/09_thread_pool.py`](exp/09_thread_pool.py) pretends to download 9 pages with 4 workers; one page fails:

```text
t=0.6s  https://example.com/page2      -> 2500 bytes
t=0.6s  https://example.com/page0      -> 2500 bytes
t=0.7s  https://example.com/page1      -> 2500 bytes
t=0.9s  https://example.com/page3      -> 2500 bytes
t=1.0s  https://example.com/page6      -> 2500 bytes
t=1.3s  https://example.com/page4      -> 2500 bytes
t=1.3s  https://example.com/page7      -> 2500 bytes
t=1.3s  https://example.com/page5      -> 2500 bytes
t=1.8s  https://example.com/broken     -> ERROR: https://example.com/broken failed
all done in 1.8s (one after another would take ~5s)
```

- Results arrive in **finishing order** (page2 before page0), because the page delays are random.
- Only 4 threads did all 9 tasks. Each took a new task as soon as it finished one.
- The broken page's error came back through `result()` and was handled like a normal exception.

## How many workers?

- **Waiting work** (network, disk): more workers than cores is fine, often 10 to 50, because they mostly sleep. Stay polite to servers.
- **Calculating work** in C++: about the number of CPU cores. In Python, use `ProcessPoolExecutor` with about the number of cores (lesson 03).
- **A shared limited resource** (one GPU, one database): size the pool to what that resource can handle, sometimes just 1 to 4.

## Real-world pools you have already used

- **Web servers** (nginx, Flask with gunicorn) keep a pool of workers, and each incoming request goes to a free one.
- **Inference servers** like Triton: setting `instance_group { count: 3 }` means 3 workers, each holding its own copy of the model, take requests from a shared queue. That's this exact pattern.
- **Databases** keep a **connection pool**: a fixed set of open connections that threads borrow and return.
- **Build tools:** `make -j 24` and `ninja` run a pool of 24 compile jobs.

## Check yourself

1. Why not create a new thread for each of 10,000 tasks? (Too much memory and switching. A pool reuses a few threads.)
2. A task inside the pool raises an exception. Where do you see it? (When you call `future.result()`.)
3. What does `instance_group { count: 3 }` in Triton correspond to in this lesson? (A pool of 3 workers, each with its own copy of the model.)

Next: [10-where-threads-are-used.md](10-where-threads-are-used.md).
