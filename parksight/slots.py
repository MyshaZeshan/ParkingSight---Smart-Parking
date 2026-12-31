"""Reading slot labels, cutting out slots and running the trained model."""
import xml.etree.ElementTree as ET

import cv2
import numpy as np

SIZE = 64


def read_labels(xml_path):
    """PKLot label file -> {slot id: (occupied or None, [(x, y), ...])}."""
    slots = {}
    for space in ET.parse(xml_path).getroot().iter("space"):
        points = [(float(p.get("x")), float(p.get("y")))
                  for p in space.iter() if p.tag.lower() == "point"]
        occupied = {"0": False, "1": True}.get(space.get("occupied"))
        slots[space.get("id")] = (occupied, points)
    return slots


def crop_slot(image, points):
    """Straighten one slot into a square, exactly as in the training notebook."""
    box = cv2.boxPoints(cv2.minAreaRect(np.float32(points)))
    square = np.float32([[0, 0], [SIZE, 0], [SIZE, SIZE], [0, SIZE]])
    return cv2.warpPerspective(image, cv2.getPerspectiveTransform(box, square),
                               (SIZE, SIZE))


class SlotModel:
    """The YOLO classifier trained in Colab. Classes: 0 empty, 1 occupied."""

    def __init__(self, path):
        self.net = cv2.dnn.readNetFromONNX(str(path))

    def occupied_chance(self, image, points):
        # Same input as Ultralytics classification: RGB, 0 to 1.
        blob = cv2.dnn.blobFromImage(crop_slot(image, points), 1 / 255,
                                     (SIZE, SIZE), swapRB=True)
        self.net.setInput(blob)
        return float(self.net.forward()[0][1])
