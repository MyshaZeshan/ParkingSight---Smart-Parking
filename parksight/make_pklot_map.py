"""Writes the two maps of the PKLot UFPR04 car park: python make_pklot_map.py

lot.json is drawn over the camera photo. lot.plan.json is a simple drawing
seen from above. It is not to scale.

Slot positions come from the dataset. The lanes and the entrance are our own
estimate from looking at the photo. Edit LANES if they need correcting.
"""
from pathlib import Path

import lot
from slots import read_labels

HERE = Path(__file__).parent
# Every lane starts at the entrance junction. Points are photo pixels.
STREET, GATE = [660, 40], [660, 80]
LANES = {
    "middle": [[695, 125], [705, 165], [690, 200], [675, 240], [650, 285],
               [610, 335], [530, 420], [440, 530], [420, 610]],
    "right": [[800, 82], [990, 88], [1035, 125], [1020, 175], [1005, 220], [985, 265],
              [965, 320], [945, 385], [915, 460], [885, 535], [850, 650]],
    "left": [[590, 85], [490, 95], [445, 125], [400, 150], [350, 180], [300, 215],
             [230, 250], [170, 300]],
}
# Which lane each slot is entered from. The nearest lane is not always right,
# because slots stand back to back.
SLOTS_ON = {"right": range(1, 10), "middle": range(10, 22), "left": range(22, 29)}
# The drawing: column -> (left edge x, lane, slots from the street downwards).
# None leaves a gap: trees hide the slots between 11 and 10 in the photo.
PLAN = {
    "a": (66, "left", [28, 27, 26, 25, 24, 23, 22]),
    "b": (122, "middle", [21, 20, 19, 18, 17, 16]),
    "c": (226, "middle", [15, 14, 13, 12, 11, None, None, None, 10]),
    "d": (282, "right", [9, 8, 7, 6, 5, 4, 3, 2, 1]),
}
PLAN_LANES = {"left": 40, "middle": 200, "right": 360}
ROWS, ROW_HEIGHT, TOP = 9, 54, 90


def build_plan():
    nodes = {"entrance": [200, 14], "gate": [200, 55]}
    edges = [["entrance", "gate"]]
    for lane, x in PLAN_LANES.items():
        previous = "gate"
        if x != 200:
            nodes[lane] = [x, 55]
            edges.append(["gate", lane])
            previous = lane
        for row in range(ROWS):
            node = f"{lane}_{row}"
            nodes[node] = [x, TOP + row * ROW_HEIGHT + ROW_HEIGHT // 2]
            edges.append([previous, node])
            previous = node
    slots, node_of = {}, {}
    for x, lane, numbers in PLAN.values():
        for row, number in enumerate(numbers):
            if number is None:
                continue
            y = TOP + row * ROW_HEIGHT + 2
            right, bottom = x + 52, y + ROW_HEIGHT - 4
            slots[str(number)] = [[x, y], [right, y], [right, bottom], [x, bottom]]
            node_of[str(number)] = f"{lane}_{row}"
    return lot.build(400, 590, slots, nodes, edges, node_of)


if __name__ == "__main__":
    label_file = next((HERE / "model" / "demo_day").glob("*.xml"))
    slots = {k: points for k, (_, points) in read_labels(label_file).items()}
    nodes, edges = {"entrance": STREET, "gate": GATE}, [["entrance", "gate"]]
    for name, points in LANES.items():
        previous = "gate"
        for i, point in enumerate(points):
            node = f"{name}_{i}"
            nodes[node] = point
            edges.append([previous, node])
            previous = node
    node_of = {}
    for name, numbers in SLOTS_ON.items():
        names = [n for n in nodes if n.startswith(name)]
        for slot in map(str, numbers):
            points = slots[slot]
            centre = [sum(p[i] for p in points) / len(points) for i in (0, 1)]
            node_of[slot] = lot.nearest_node(centre, nodes, names)
    lot.save(lot.build(1280, 720, slots, nodes, edges, node_of), HERE / "lot.json")
    plan = build_plan()
    assert {s["id"] for s in plan["slots"]} == set(slots)
    lot.save(plan, HERE / "lot.plan.json")
    print("Wrote lot.json and lot.plan.json with", len(slots), "slots")
