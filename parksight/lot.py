"""The map of one car park: slots, driving lanes and entrance, in photo pixels."""
import json
import math
from pathlib import Path


def nearest_node(point, nodes, names):
    return min(names, key=lambda n: math.dist(nodes[n], point))


def build(width, height, slots, nodes, edges, node_of):
    """slots: {id: corner points}. node_of: {slot id: lane node it is entered from}.
    The first lane node is the entrance."""
    result = []
    for slot_id, points in slots.items():
        centre = [sum(p[i] for p in points) / len(points) for i in (0, 1)]
        result.append({"id": slot_id, "points": points, "centre": centre, "node": node_of[slot_id]})
    return {"width": width, "height": height, "entrance": next(iter(nodes)),
            "nodes": nodes, "edges": edges, "slots": result}


def save(lot, path):
    Path(path).write_text(json.dumps(lot, indent=1))


def load(path):
    return json.loads(Path(path).read_text())
