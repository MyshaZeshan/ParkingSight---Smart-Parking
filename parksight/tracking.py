"""Turns car tracks from track_video.ipynb into parking events.

A slot counts as taken when a car stays in it, whatever number the tracker
gave the car. Search time, visit time and "left without parking" need one car
to keep the same number, so cars that lose their number are counted separately.
"""
import json
from collections import defaultdict, deque
from pathlib import Path

import lot as lots
from routing import Router

PARKED_AFTER = 5  # seconds in a slot to count as parked, or out of it to count as left;
                  # tracks.json can give a shorter time for a short clip
MOVE_WINDOW = 2  # seconds over which movement is measured
MOVE_PART = 0.3  # a car is driving if it moved this part of its own width


def inside(point, polygon):
    x, y = point
    result = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            result = not result
    return result


def ground_point(box):
    """Roughly where the car touches the ground, seen from a high camera."""
    x1, y1, x2, y2 = box
    return (x1 + x2) / 2, y1 + 0.7 * (y2 - y1)


def find_events(tracks, lot):
    frames, slots = tracks["frames"], {s["id"]: s["points"] for s in lot["slots"]}
    way_in, way_out = lot["entrance_zone"], lot["exit_zone"]
    start = frames[0][0]
    wait = tracks.get("parked_after", PARKED_AFTER)
    events, traffic = [], []
    taken = {s: False for s in slots}
    since, last_in, visitor, arrived = {}, {}, {}, {}
    cars = {}  # number -> what we know about the car
    trail = defaultdict(deque)

    for t, boxes in frames:
        in_slot, driving = {}, 0
        for number, *box in boxes:
            p = ground_point(box)
            at_entrance = inside(p, way_in)
            car = cars.setdefault(number, {"began_at_entrance": at_entrance, "entered": None,
                                           "parked": False, "last": t, "at_exit": False})
            car["last"], car["at_exit"] = t, inside(p, way_out)
            if car["began_at_entrance"] and car["entered"] is None and not at_entrance:
                car["entered"] = t
                events.append({"t": t, "kind": "entered", "car": number})
            slot = next((s for s, polygon in slots.items() if inside(p, polygon)), None)
            if slot:
                in_slot.setdefault(slot, number)
            path = trail[number]
            path.append((t, p))
            while path[0][0] < t - MOVE_WINDOW:
                path.popleft()
            moved = ((p[0] - path[0][1][0]) ** 2 + (p[1] - path[0][1][1]) ** 2) ** 0.5
            if not slot and moved > MOVE_PART * (box[2] - box[0]):
                driving += 1
        traffic.append([t, driving])

        for slot in slots:
            if slot in in_slot:
                if slot not in since:
                    since[slot], visitor[slot] = t, in_slot[slot]
                last_in[slot] = t
                if not taken[slot] and t - since[slot] >= wait:
                    taken[slot] = True
                    if since[slot] - start < 1:  # already there when the video began
                        events.append({"t": start, "kind": "already_parked", "slot": slot})
                        continue
                    car = cars[visitor[slot]]
                    event = {"t": since[slot], "kind": "parked", "slot": slot, "car": visitor[slot]}
                    if car["entered"] is not None and not car["parked"]:
                        event["search"] = round(max(0, since[slot] - car["entered"]), 1)
                    car["parked"], arrived[slot] = True, since[slot]
                    events.append(event)
            elif slot in since and t - last_in[slot] >= wait:
                if taken[slot]:
                    event = {"t": last_in[slot], "kind": "left_slot", "slot": slot}
                    if slot in arrived:
                        event["stay"] = round(last_in[slot] - arrived.pop(slot), 1)
                    events.append(event)
                taken[slot] = False
                del since[slot]

    end, lost = frames[-1][0], 0
    for number, car in cars.items():
        if car["entered"] is None:
            continue
        gone = end - car["last"] > 1
        if gone and car["at_exit"]:
            events.append({"t": car["last"], "kind": "left_after_parking" if car["parked"] else "left_without_parking",
                           "car": number, "visit": round(car["last"] - car["entered"], 1)})
        elif gone and not car["parked"]:
            lost += 1
    events.sort(key=lambda e: e["t"])
    return events, traffic, lost


def routes_to_slots(lot):
    router, routes = Router(lot), {}
    for slot in router.slots:
        path = router.route(slot)
        if path:
            routes[slot] = {"points": path[0], "steps": path[1],
                            "distance": router.dist[router.slots[slot]["node"]]}
    return routes


def build(folder):
    """Read tracks.json and lot.json from the folder and write report.json."""
    folder = Path(folder)
    tracks = json.loads((folder / "tracks.json").read_text())
    lot = lots.load(folder / "lot.json")
    if (tracks["width"], tracks["height"]) != (lot["width"], lot["height"]):
        raise ValueError("lot.json was not marked on this video. Mark video/video.mp4.")
    if "entrance_zone" not in lot:
        raise ValueError("Mark the entrance area in mark_lot.py (press E).")
    events, traffic, lost = find_events(tracks, lot)
    # The drawn map is optional, and only used if it has the same slots.
    plan_file, plan = folder / "lot.plan.json", None
    if plan_file.exists():
        plan = lots.load(plan_file)
        if {s["id"] for s in plan["slots"]} != {s["id"] for s in lot["slots"]}:
            plan = None
    report = {"lot": lot, "frames": tracks["frames"], "events": events, "traffic": traffic,
              "lost_cars": lost, "routes": routes_to_slots(lot),
              "plan": plan, "plan_routes": plan and routes_to_slots(plan)}
    (folder / "report.json").write_text(json.dumps(report))
    return report


def ready(folder):
    """Make sure report.json is up to date. Returns a problem in words, or None."""
    folder = Path(folder)
    sources = [folder / "tracks.json", folder / "lot.json", Path(__file__)]
    if not (folder / "video.mp4").exists() or not sources[0].exists():
        return "No video yet. Run track_video.ipynb on Colab and unpack its zip into the video folder."
    if not sources[1].exists():
        return "The slots are not marked yet. Run: python mark_lot.py video/video.mp4 video/lot.json"
    if (folder / "lot.plan.json").exists():
        sources.append(folder / "lot.plan.json")
    report = folder / "report.json"
    if report.exists() and report.stat().st_mtime > max(s.stat().st_mtime for s in sources):
        return None
    try:
        build(folder)
    except ValueError as problem:
        return str(problem)
    return None
