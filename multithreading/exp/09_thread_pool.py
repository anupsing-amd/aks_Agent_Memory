"""Lesson 09: a thread pool. Reuse a few threads for many tasks and collect their results."""
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed


def fetch(url):
    """Pretend to download a page: wait a bit, return its 'size'."""
    time.sleep(random.uniform(0.2, 1.0))
    if url.endswith("/broken"):
        raise ConnectionError(f"{url} failed")
    return len(url) * 100


urls = [f"https://example.com/page{i}" for i in range(8)] + ["https://example.com/broken"]

t0 = time.time()
with ThreadPoolExecutor(max_workers=4) as pool:          # 4 threads, reused for 9 tasks
    futures = {pool.submit(fetch, u): u for u in urls}   # submit returns a "future": a result-to-come
    for fut in as_completed(futures):                    # yields each task as soon as it finishes
        url = futures[fut]
        try:
            print(f"t={time.time() - t0:3.1f}s  {url:30s} -> {fut.result()} bytes")
        except Exception as e:                           # exceptions come back through result()
            print(f"t={time.time() - t0:3.1f}s  {url:30s} -> ERROR: {e}")
print(f"all done in {time.time() - t0:.1f}s (one after another would take ~{0.6 * len(urls):.0f}s)")
