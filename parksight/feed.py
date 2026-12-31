"""Reads images, asks the model about every slot and saves the answers."""
import time
from datetime import datetime
from pathlib import Path

import cv2


def photo_frames(folder, interval):
    """Replay dated photos in order, for ever. Yields (image, time, first)."""
    photos = sorted(Path(folder).glob("*.jpg"))
    if not photos:
        raise SystemExit(f"No .jpg photos in {folder}")
    while True:
        for i, photo in enumerate(photos):
            taken = datetime.strptime(photo.stem[:19], "%Y-%m-%d_%H_%M_%S")
            yield cv2.imread(str(photo)), taken.timestamp(), i == 0
            time.sleep(interval)


def is_live(source):
    """A camera number or a stream address, not a file."""
    return str(source).isdigit() or "://" in str(source)


def video_frames(source, interval):
    """A video file at normal speed, repeated, or a live camera (number or URL)."""
    live = is_live(source)
    video = cv2.VideoCapture(int(source) if str(source).isdigit() else str(source))
    if not video.isOpened():
        raise SystemExit(f"Cannot open {source}")
    fps = video.get(cv2.CAP_PROP_FPS) or 25
    start, first, next_read = time.time(), True, 0
    while True:
        ok = video.grab()
        if not ok:
            if live or first:
                return
            video.set(cv2.CAP_PROP_POS_FRAMES, 0)
            start, first, next_read = time.time(), True, 0
            continue
        position = time.time() - start if live else video.get(cv2.CAP_PROP_POS_FRAMES) / fps
        if position < next_read:
            continue
        next_read = position + interval
        if not live:
            time.sleep(max(0, start + position - time.time()))
        ok, image = video.retrieve()
        if ok:
            yield image, start + position, first
            first = False


class Feed:
    def __init__(self, store, lot, model, frames, readings_needed, recorded=True):
        """readings_needed: equal answers in a row before a slot changes, so
        that a car driving past does not count as parked."""
        self.store, self.lot, self.model, self.frames = store, lot, model, frames
        self.needed = readings_needed
        self.source = "recording" if recorded else "camera"
        self.jpeg = None

    def run(self):
        self.store.reset([s["id"] for s in self.lot["slots"]], self.source)
        state, streak, parked_at = {}, {}, {}
        for image, t, first in self.frames:
            size = (self.lot["width"], self.lot["height"])
            if image.shape[1::-1] != size:
                image = cv2.resize(image, size)
            if first:  # start, or replay began again: arrival times are unknown
                state, streak, parked_at = {}, {}, {}
            for slot in self.lot["slots"]:
                name = slot["id"]
                taken = self.model.occupied_chance(image, slot["points"]) > 0.5
                if name not in state:
                    state[name] = taken
                    self.store.set_slot(name, taken)
                    continue
                streak[name] = streak.get(name, 0) + 1 if taken != state[name] else 0
                if streak[name] < self.needed:
                    continue
                state[name], streak[name] = taken, 0
                self.store.set_slot(name, taken)
                if taken:
                    parked_at[name] = t
                    self.store.add_event(t, "parked", name)
                else:
                    since = parked_at.pop(name, None)
                    self.store.add_event(t, "left_slot", name, t - since if since else None)
            self.jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()
            self.store.heartbeat(t)
