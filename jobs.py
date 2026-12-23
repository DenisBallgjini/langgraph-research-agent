"""Cooperative cancellation between model calls, search queries and graph nodes."""

from threading import Event, Lock
from time import monotonic


class Stopped(Exception):
    pass


class Control:
    def __init__(self, seconds):
        self.deadline = monotonic() + seconds
        self.event = Event()

    def check(self):
        if self.event.is_set():
            raise Stopped("Research cancelled.")
        if monotonic() >= self.deadline:
            raise Stopped("Time limit reached. Try a narrower question.")


lock = Lock()
active = {}


def start(owner, key, seconds):
    with lock:
        if owner in active or len(active) >= 2:
            return None
        control = Control(seconds)
        active[owner] = (key, control)
        return control


def cancel(owner, key):
    with lock:
        job = active.get(owner)
        if job and job[0] == key:
            job[1].event.set()
            return True
        return False


def finish(owner, control):
    with lock:
        if owner in active and active[owner][1] is control:
            del active[owner]
