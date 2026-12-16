"""Work on the numbered pieces of a page in a few threads, without queueing every piece.

A thread pool's ``map`` makes a task for each piece before the first is done (about 2 KB each): a
page of thousands of one-row strips then held more than its memory plan (#723). Here each thread
takes the next number when it has finished one.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor


def sum_pieces(work: Callable[[int], int], count: int, threads: int) -> int:
    """Return the sum of ``work(0)`` to ``work(count - 1)``, computed in ``threads`` threads.

    The first piece that fails, in the order of their numbers, gives the error raised, whatever
    the threads' timing: numbers are handed out in order, and pieces already begun are finished.
    An interrupt (Ctrl-C, a notebook's stop button) ends the work in the same way.
    """
    threads = min(threads, count)
    if threads < 2:
        return sum(map(work, range(count)))
    numbers, lock, failed = iter(range(count)), threading.Lock(), {}
    stopped = threading.Event()

    def work_through() -> int:
        total = 0
        while True:
            with lock:
                number = None if failed or stopped.is_set() else next(numbers, None)
            if number is None:
                return total
            try:
                total += work(number)
            except Exception as exc:  # raised below, in the caller's thread
                failed[number] = exc
                return total

    with ThreadPoolExecutor(threads) as pool:
        totals = [pool.submit(work_through) for _ in range(threads)]
        try:
            placed = sum(total.result() for total in totals)
        except BaseException:  # an interrupt: the pool waits for the threads before it goes on
            stopped.set()
            raise
    if failed:
        raise failed[min(failed)]
    return placed
