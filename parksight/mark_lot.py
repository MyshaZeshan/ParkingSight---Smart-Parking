"""Set up a new car park by clicking on one frame of its video.

python mark_lot.py video/video.mp4 video/lot.json

S  slots: click the 4 corners of a slot, going round it. Start with the 2
   corners on the side where cars drive in. Repeat for every slot.
L  lanes: click along the driving lanes, starting at the entrance. Click an
   existing point to join it. Press N to start another branch.
E  entrance area: click 4 corners round the place where cars first appear.
X  exit area: the same, only if cars leave somewhere else.
U  undo in the current step. Enter saves. Esc quits without saving.
"""
import math
import sys

import cv2
import numpy as np

import lot

MODES = {"s": "SLOTS: 4 corners each, entry side first", "l": "LANES: start at the entrance. N = new branch",
         "e": "ENTRANCE AREA: 4 corners", "x": "EXIT AREA: 4 corners"}


class Marker:
    def __init__(self):
        self.mode, self.corners = "s", []
        self.slots, self.zones = {}, {}
        self.nodes, self.edges, self.last = {}, [], None

    def set_mode(self, mode):
        self.mode, self.corners = mode, []

    def click(self, x, y):
        if self.mode == "l":
            near = next((n for n, p in self.nodes.items() if math.dist(p, (x, y)) < 12), None)
            node = near or f"n{len(self.nodes)}"
            self.nodes.setdefault(node, [x, y])
            if self.last and self.last != node:
                self.edges.append([self.last, node])
            self.last = node
            return
        self.corners.append([x, y])
        if len(self.corners) == 4:
            if self.mode == "s":
                self.slots[str(len(self.slots) + 1)] = self.corners
            else:
                self.zones[self.mode] = self.corners
            self.corners = []

    def undo(self):
        if self.mode == "l":
            if self.nodes:
                node, _ = self.nodes.popitem()
                self.edges = [e for e in self.edges if node not in e]
                self.last = next(reversed(self.nodes), None)
        elif self.corners:
            self.corners = []
        elif self.mode == "s" and self.slots:
            self.slots.popitem()
        else:
            self.zones.pop(self.mode, None)

    def missing(self):
        if not self.slots:
            return "Mark at least one slot (S)."
        if len(self.nodes) < 2:
            return "Mark the lanes with at least two points (L)."
        if "e" not in self.zones:
            return "Mark the entrance area (E)."
        return None

    def result(self, width, height):
        lane_nodes = list(self.nodes)[1:]
        node_of = {}
        for slot, (a, b, *_) in self.slots.items():
            opening = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
            node_of[slot] = lot.nearest_node(opening, self.nodes, lane_nodes)
        result = lot.build(width, height, self.slots, self.nodes, self.edges, node_of)
        result["entrance_zone"] = self.zones["e"]
        result["exit_zone"] = self.zones.get("x", self.zones["e"])
        return result

    def draw(self, frame, note=""):
        view = frame.copy()
        for name, points in self.slots.items():
            cv2.polylines(view, [np.int32(points)], True, (0, 255, 0), 2)
            cv2.putText(view, name, np.int32(points).mean(0).astype(int).tolist(), 0, 0.7, (0, 255, 255), 2)
        for mode, points in self.zones.items():
            cv2.polylines(view, [np.int32(points)], True, (255, 0, 255), 3)
            cv2.putText(view, "IN" if mode == "e" else "OUT", points[0], 0, 1, (255, 0, 255), 2)
        for a, b in self.edges:
            cv2.line(view, self.nodes[a], self.nodes[b], (255, 200, 0), 3)
        for p in [*self.nodes.values(), *self.corners]:
            cv2.circle(view, p, 5, (0, 0, 255), -1)
        cv2.rectangle(view, (0, 0), (view.shape[1], 66), (0, 0, 0), -1)
        cv2.putText(view, MODES[self.mode], (10, 26), 0, 0.7, (255, 255, 255), 2)
        cv2.putText(view, note or "S slots  L lanes  E entrance  X exit  U undo  Enter save  Esc quit",
                    (10, 54), 0, 0.6, (0, 255, 255), 1)
        return view


def main(video, output):
    ok, frame = cv2.VideoCapture(video).read()
    if not ok:
        sys.exit(f"Cannot read {video}")
    marker, note = Marker(), ""
    # a resizable window, so a large picture still fits on a laptop screen
    cv2.namedWindow("ParkSight setup", cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
    height, width = frame.shape[:2]
    fit = min(1, 1300 / width, 720 / height)
    cv2.resizeWindow("ParkSight setup", round(width * fit), round(height * fit))
    cv2.setMouseCallback("ParkSight setup",
                         lambda event, x, y, *_: event == cv2.EVENT_LBUTTONDOWN and marker.click(x, y))
    while True:
        cv2.imshow("ParkSight setup", marker.draw(frame, note))
        key = cv2.waitKey(30) & 0xFF
        if key == 255:
            continue
        note = ""
        if key == 27:
            return
        if chr(key).lower() in MODES:
            marker.set_mode(chr(key).lower())
        elif key == ord("n"):
            marker.last = None
        elif key == ord("u"):
            marker.undo()
        elif key == 13:
            note = marker.missing() or ""
            if not note:
                lot.save(marker.result(frame.shape[1], frame.shape[0]), output)
                print("Saved", output)
                return


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
