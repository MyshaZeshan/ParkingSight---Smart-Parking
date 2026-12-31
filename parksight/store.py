"""SQLite storage shared by the web app and whatever feeds it (images or test data)."""
import sqlite3
import time
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS slots (id TEXT PRIMARY KEY, occupied INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, t REAL NOT NULL, kind TEXT NOT NULL,
    slot TEXT, seconds REAL);
DROP TABLE IF EXISTS reservations;  -- they do not outlive a restart
CREATE TABLE reservations (
    place TEXT NOT NULL, slot TEXT NOT NULL, user TEXT NOT NULL, until REAL NOT NULL,
    parked INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (place, slot), UNIQUE (place, user));
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""
# Event kinds. "seconds" holds search time for parked, duration for left_slot.
KINDS = {"entered", "parked", "left_slot", "exited", "left_without_parking"}


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self._db() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def reset(self, slot_ids, source):
        """Start a new session. source is 'test', 'recording' or 'camera' (live)."""
        with self._db() as db:
            db.execute("DELETE FROM slots")
            db.execute("DELETE FROM events")
            db.execute("DELETE FROM reservations WHERE place = 'lot'")
            db.executemany("INSERT INTO slots VALUES (?, 0)", [(s,) for s in slot_ids])
            db.execute("INSERT OR REPLACE INTO meta VALUES ('source', ?)", (source,))
        self.heartbeat()

    def heartbeat(self, camera_time=None):
        with self._db() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES ('camera_time', ?)", (camera_time,))
            db.execute("INSERT OR REPLACE INTO meta VALUES ('updated', ?)",
                       (str(time.time()),))

    def set_slot(self, slot_id, occupied):
        with self._db() as db:
            db.execute("UPDATE slots SET occupied = ? WHERE id = ?",
                       (int(occupied), slot_id))
            if occupied:  # a car is there now, so the reservation is over
                db.execute("DELETE FROM reservations WHERE place = 'lot' AND slot = ?", (slot_id,))

    def reserve(self, slot_id, user, seconds, place="lot"):
        """Hold a free slot for one user, who can hold one slot at a time.
        Returns False if a car or another user has it. place is "lot" or "video".
        Cars are only checked for "lot": each page plays the video at its own time."""
        now = time.time()
        with self._db() as db:
            # The first write locks the database, so two users cannot both get the slot.
            db.execute("DELETE FROM reservations WHERE until <= ?", (now,))
            free = place != "lot" or db.execute(
                "SELECT 1 FROM slots WHERE id = ? AND occupied = 0", (slot_id,)).fetchone()
            other = db.execute("SELECT 1 FROM reservations WHERE place = ? AND slot = ? AND user != ?",
                               (place, slot_id, user)).fetchone()
            if not free or other:
                return False
            db.execute("DELETE FROM reservations WHERE place = ? AND user = ?", (place, user))
            db.execute("INSERT INTO reservations (place, slot, user, until) VALUES (?, ?, ?, ?)", (place, slot_id, user, now + seconds))
        return True

    def arrive(self, user, seconds, place="lot"):
        """The user says they reached their reserved slot. False if they no longer have one."""
        now = time.time()
        with self._db() as db:
            return db.execute("UPDATE reservations SET parked = 1, until = ? WHERE place = ? AND user = ? AND until > ?",
                              (now + seconds, place, user, now)).rowcount > 0

    def cancel(self, user, place="lot"):
        with self._db() as db:
            db.execute("DELETE FROM reservations WHERE place = ? AND user = ?", (place, user))

    def reservations(self, place="lot"):
        """{slot: (user, seconds left, parked)}"""
        now = time.time()
        with self._db() as db:
            return {slot: (user, until - now, bool(parked)) for slot, user, until, parked in db.execute(
                "SELECT slot, user, until, parked FROM reservations WHERE place = ? AND until > ?",
                (place, now))}

    def add_event(self, t, kind, slot=None, seconds=None):
        if kind not in KINDS:
            raise ValueError(kind)
        with self._db() as db:
            db.execute("INSERT INTO events (t, kind, slot, seconds) VALUES (?, ?, ?, ?)",
                       (t, kind, slot, seconds))

    def state(self):
        with self._db() as db:
            slots = {i: bool(o) for i, o in db.execute("SELECT id, occupied FROM slots")}
            meta = dict(db.execute("SELECT key, value FROM meta"))
            rows = {k: (n, avg) for k, n, avg in db.execute(
                "SELECT kind, COUNT(*), AVG(seconds) FROM events GROUP BY kind")}
        return {
            "slots": slots,
            "source": meta.get("source"),
            "camera_time": float(meta["camera_time"]) if meta.get("camera_time") else None,
            "age": time.time() - float(meta.get("updated", 0)),
            "stats": {
                "entered": rows.get("entered", (0, None))[0],
                "avg_search": rows.get("parked", (0, None))[1],
                "avg_duration": rows.get("left_slot", (0, None))[1],
                "left_without_parking": rows.get("left_without_parking", (0, None))[0],
            },
        }
