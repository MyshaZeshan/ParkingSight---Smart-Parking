"""Fake cars, so the app can be built and shown before the images are ready.

The numbers are random. Never report them as results.
"""
import heapq
import itertools
import random
import time


def run(store, slot_ids):
    store.reset(slot_ids, "test")
    order = itertools.count()
    queue = []
    occupied = set()

    def later(seconds, action, *args):
        heapq.heappush(queue, (time.time() + seconds, next(order), action, args))

    def arrive():
        store.add_event(time.time(), "entered")
        later(random.uniform(4, 12), choose, time.time())
        later(random.uniform(3, 8), arrive)

    def choose(entered):
        free = [s for s in slot_ids if s not in occupied]
        if not free or random.random() < 0.1:
            store.add_event(time.time(), "left_without_parking")
            store.add_event(time.time(), "exited")
            return
        park(random.choice(free), entered)

    def park(slot, entered):
        now = time.time()
        occupied.add(slot)
        store.set_slot(slot, True)
        if entered is not None:
            store.add_event(now, "parked", slot, now - entered)
        later(random.uniform(40, 200), leave, slot, now)

    def leave(slot, parked):
        occupied.discard(slot)
        store.set_slot(slot, False)
        store.add_event(time.time(), "left_slot", slot, time.time() - parked)
        store.add_event(time.time(), "exited")

    for slot in random.sample(slot_ids, len(slot_ids) * 6 // 10):
        park(slot, None)
    later(1, arrive)
    while True:
        while queue and queue[0][0] <= time.time():
            _, _, action, args = heapq.heappop(queue)
            action(*args)
        store.heartbeat()
        time.sleep(0.5)
