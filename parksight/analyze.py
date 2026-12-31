"""Works out one day's parking figures for the dashboard: python analyze.py

Runs the model on every photo of the demo day and writes report.json.
"""
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean, median

import cv2

import lot
from slots import SlotModel

HERE = Path(__file__).parent


def report(readings):
    """readings: [(datetime, {slot: taken})] in time order."""
    size = len(readings[0][1])
    by_hour = defaultdict(lambda: {"taken": [], "arrivals": 0, "departures": 0})
    parked_at, stays, full = {}, [], 0
    previous = None
    for when, slots in readings:
        hour = by_hour[when.hour]
        hour["taken"].append(sum(slots.values()))
        if previous:
            before, old = previous
            if all(old.values()):
                full += (when - before).total_seconds() / 60
            for slot, taken in slots.items():
                if taken and not old[slot]:
                    hour["arrivals"] += 1
                    parked_at[slot] = when
                elif old[slot] and not taken:
                    hour["departures"] += 1
                    if slot in parked_at:
                        stays.append((when - parked_at.pop(slot)).total_seconds() / 60)
        previous = when, slots
    hours = [{"hour": h, "percent": round(100 * mean(d["taken"]) / size, 1),
              "arrivals": d["arrivals"], "departures": d["departures"]}
             for h, d in sorted(by_hour.items())]
    arrivals = sum(h["arrivals"] for h in hours)
    top = max(h["percent"] for h in hours)
    return {
        "date": readings[0][0].strftime("%Y-%m-%d"), "slots": size,
        "from": readings[0][0].strftime("%H:%M"), "to": readings[-1][0].strftime("%H:%M"),
        "hours": hours, "peak_hours": [h["hour"] for h in hours if h["percent"] == top],
        "peak_percent": top, "minutes_full": round(full), "arrivals": arrivals,
        "turnover": round(arrivals / size, 2), "complete_stays": len(stays),
        "mean_stay": round(mean(stays)) if stays else None,
        "median_stay": round(median(stays)) if stays else None,
    }


if __name__ == "__main__":
    model = SlotModel(HERE / "model" / "parksight.onnx")
    places = {s["id"]: s["points"] for s in lot.load(HERE / "lot.json")["slots"]}
    readings = []
    for photo in sorted((HERE / "model" / "demo_day").glob("*.jpg")):
        image = cv2.imread(str(photo))
        readings.append((datetime.strptime(photo.stem[:19], "%Y-%m-%d_%H_%M_%S"),
                         {k: model.occupied_chance(image, p) > 0.5 for k, p in places.items()}))
    (HERE / "report.json").write_text(json.dumps(report(readings), indent=1))
    print("Wrote report.json from", len(readings), "photos")
