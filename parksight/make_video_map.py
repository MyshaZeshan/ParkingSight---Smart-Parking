"""Draws the simple map of the car park in our video: python make_video_map.py

It writes video/lot.plan.json for the slots marked in video/lot.json. The map
has the same left and right as the video. It is not to scale.
"""
import json
from pathlib import Path

import lot

VIDEO = Path(__file__).parent / "video"
STEP, WIDE, HIGH, LEFT = 36, 33, 56, 60
UPPER, LOWER, RIGHT = 70, 250, 1000  # the two lanes across, and the lane on the right


def numbered(row, first, last):
    return [f"{row}{n}" for n in range(first, last + 1)]


# None is a real slot that we do not watch, because YOLO loses the car in it.
# Each row: top edge, the lane it opens to, and (column, slot) from left to right.
ROWS = [
    (98, UPPER, [*enumerate(["A1", "A2", "A3", "A4", None, None, "A5"], 1), *enumerate(numbered("A", 6, 20), 9)]),
    (158, LOWER, [*enumerate(["B1", "B2", "B3", None, None, None, None, "B4"]), *enumerate(numbered("B", 5, 19), 9)]),
    (282, LOWER, list(zip([-0.5, 1.2, 2.8, 4.4, 6, 7.5, 10.7, 12.3, 14, 15.8, 17.2, 18.8, 20.4, 22, 23.6, 25.2],
                          ["C1", None, None, "C2", None, *numbered("C", 3, 13)]))),
]


def build():
    slots, unwatched, node_of = {}, [], {}
    nodes = {"entrance": [RIGHT, 14], "upper": [RIGHT, UPPER], "lower": [RIGHT, LOWER]}
    edges = [["entrance", "upper"], ["upper", "lower"]]
    stops = {UPPER: set(), LOWER: set()}
    for top, lane, row in ROWS:
        for column, name in row:
            x = round(LEFT + column * STEP)
            corners = [[x, top], [x + WIDE, top], [x + WIDE, top + HIGH], [x, top + HIGH]]
            if name is None:
                unwatched.append(corners)
                continue
            middle = x + WIDE // 2
            slots[name] = corners
            node_of[name] = f"{lane}_{middle}"
            stops[lane].add(middle)
    for lane, corner in ((UPPER, "upper"), (LOWER, "lower")):
        previous = corner
        for x in sorted(stops[lane], reverse=True):
            nodes[f"{lane}_{x}"] = [x, lane]
            edges.append([previous, f"{lane}_{x}"])
            previous = f"{lane}_{x}"
    plan = lot.build(1040, 350, slots, nodes, edges, node_of)
    plan["unwatched"] = unwatched
    return plan


if __name__ == "__main__":
    plan = build()
    marked = {s["id"] for s in lot.load(VIDEO / "lot.json")["slots"]}
    assert {s["id"] for s in plan["slots"]} == marked, "The map and video/lot.json have different slots."
    lot.save(plan, VIDEO / "lot.plan.json")
    print("Wrote video/lot.plan.json with", len(marked), "slots")
