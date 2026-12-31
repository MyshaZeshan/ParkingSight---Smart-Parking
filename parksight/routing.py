"""Shortest path from the entrance to a slot, plus turn-by-turn text."""
import heapq
import math


class Router:
    def __init__(self, lot):
        self.nodes = lot["nodes"]
        self.slots = {s["id"]: s for s in lot["slots"]}
        graph = {n: [] for n in self.nodes}
        for a, b in lot["edges"]:
            d = math.dist(self.nodes[a], self.nodes[b])
            graph[a].append((b, d))
            graph[b].append((a, d))
        # Dijkstra once: the start point is always the entrance.
        self.dist = {lot["entrance"]: 0}
        self.prev = {}
        queue = [(0, lot["entrance"])]
        while queue:
            d, node = heapq.heappop(queue)
            if d > self.dist[node]:
                continue
            for other, length in graph[node]:
                if d + length < self.dist.get(other, math.inf):
                    self.dist[other] = d + length
                    self.prev[other] = node
                    heapq.heappush(queue, (d + length, other))

    def nearest(self, free_ids):
        reachable = [s for s in free_ids if self.slots[s]["node"] in self.dist]
        return min(reachable, key=lambda s: (self.dist[self.slots[s]["node"]], s),
                   default=None)

    def route(self, slot_id):
        slot = self.slots[slot_id]
        node = slot["node"]
        if node not in self.dist:
            return None
        path = [node]
        while path[-1] in self.prev:
            path.append(self.prev[path[-1]])
        points = [self.nodes[n] for n in reversed(path)]
        centre = slot["centre"]
        return points + [centre], self._steps(points, centre, slot_id)

    @staticmethod
    def _side(a, b, c, min_degrees=0):
        """Side of c when driving a -> b, or None if the bend is small."""
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        dot = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])
        if cross == 0 or math.degrees(math.atan2(abs(cross), dot)) < min_degrees:
            return None
        # Screen y grows downwards, so a positive cross product is a right turn.
        return "right" if cross > 0 else "left"

    def _steps(self, points, centre, slot_id):
        steps = ["Enter the car park"]
        for a, b, c in zip(points, points[1:], points[2:]):
            side = self._side(a, b, c, min_degrees=50)
            if side:
                steps.append(f"Turn {side}")
        steps.append("Follow the lane")
        side = self._side(points[-2], points[-1], centre) if len(points) > 1 else None
        steps.append(f"Slot {slot_id} is on your {side}" if side
                     else f"Slot {slot_id} is ahead")
        return steps
