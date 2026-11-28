"""Grid-based orthogonal PCB autorouter.

This is a deterministic geometry engine. It routes explicit pad coordinates; it does not guess
footprint pad locations. Units are millimetres. The router is intentionally conservative and
returns a failure when no legal path is found.
"""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
from typing import Iterable


@dataclass(frozen=True)
class Point:
    x: float
    y: float


@dataclass(frozen=True)
class Pad:
    reference: str
    pin: str
    position: Point
    net: str


@dataclass(frozen=True)
class Track:
    net: str
    layer: str
    width_mm: float
    points: tuple[Point, ...]


@dataclass(frozen=True)
class RouteResult:
    tracks: tuple[Track, ...]
    unrouted: tuple[str, ...]


class RoutingError(ValueError):
    """Invalid geometry or routing parameters."""


class GridRouter:
    def __init__(
        self,
        width_mm: float,
        height_mm: float,
        *,
        grid_mm: float = 0.25,
        clearance_mm: float = 0.2,
        track_width_mm: float = 0.25,
        obstacles: Iterable[tuple[float, float, float, float]] = (),
    ) -> None:
        if min(width_mm, height_mm, grid_mm, track_width_mm) <= 0:
            raise RoutingError("board size, grid and track width must be positive")
        if clearance_mm < 0:
            raise RoutingError("clearance cannot be negative")
        self.width = width_mm
        self.height = height_mm
        self.grid = grid_mm
        self.clearance = clearance_mm
        self.track_width = track_width_mm
        self.obstacles = tuple(obstacles)
        self.nx = int(math.floor(width_mm / grid_mm)) + 1
        self.ny = int(math.floor(height_mm / grid_mm)) + 1
        self.blocked: set[tuple[int, int]] = set()
        self._rasterize_obstacles()

    def _rasterize_obstacles(self) -> None:
        margin = self.clearance + self.track_width / 2
        for x0, y0, x1, y1 in self.obstacles:
            if x1 < x0 or y1 < y0:
                raise RoutingError("obstacle rectangle has inverted coordinates")
            ix0 = max(0, int(math.floor((x0 - margin) / self.grid)))
            iy0 = max(0, int(math.floor((y0 - margin) / self.grid)))
            ix1 = min(self.nx - 1, int(math.ceil((x1 + margin) / self.grid)))
            iy1 = min(self.ny - 1, int(math.ceil((y1 + margin) / self.grid)))
            for ix in range(ix0, ix1 + 1):
                for iy in range(iy0, iy1 + 1):
                    self.blocked.add((ix, iy))

    def _cell(self, point: Point) -> tuple[int, int]:
        if not (0 <= point.x <= self.width and 0 <= point.y <= self.height):
            raise RoutingError(f"pad coordinate outside board: ({point.x}, {point.y})")
        return (round(point.x / self.grid), round(point.y / self.grid))

    def _point(self, cell: tuple[int, int]) -> Point:
        return Point(round(cell[0] * self.grid, 4), round(cell[1] * self.grid, 4))

    @staticmethod
    def _heuristic(a: tuple[int, int], b: tuple[int, int]) -> int:
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def route(self, start: Point, goal: Point, *, net: str, layer: str = "F.Cu") -> Track:
        source, target = self._cell(start), self._cell(goal)
        if source == target:
            return Track(net, layer, self.track_width, (start, goal))
        if target in self.blocked:
            raise RoutingError(f"target pad for net {net} is blocked by a keepout")
        # Allow the source pad to leave its own cell even if a caller placed it in a keepout.
        blocked = self.blocked - {source, target}
        queue: list[tuple[int, int, tuple[int, int]]] = []
        heapq.heappush(queue, (self._heuristic(source, target), 0, source))
        came_from: dict[tuple[int, int], tuple[int, int]] = {}
        cost = {source: 0}
        directions = ((1, 0), (-1, 0), (0, 1), (0, -1))
        found = False
        while queue:
            _, current_cost, current = heapq.heappop(queue)
            if current == target:
                found = True
                break
            if current_cost != cost.get(current):
                continue
            for dx, dy in directions:
                nxt = (current[0] + dx, current[1] + dy)
                if not (0 <= nxt[0] < self.nx and 0 <= nxt[1] < self.ny):
                    continue
                if nxt in blocked:
                    continue
                new_cost = current_cost + 1
                if new_cost < cost.get(nxt, 1 << 60):
                    cost[nxt] = new_cost
                    came_from[nxt] = current
                    priority = new_cost + self._heuristic(nxt, target)
                    heapq.heappush(queue, (priority, new_cost, nxt))
        if not found:
            raise RoutingError(f"no path found for net {net}")
        cells = [target]
        while cells[-1] != source:
            cells.append(came_from[cells[-1]])
        cells.reverse()
        # Remove collinear intermediate grid points.
        simplified: list[tuple[int, int]] = []
        for cell in cells:
            if len(simplified) >= 2:
                a, b = simplified[-2], simplified[-1]
                if (b[0] - a[0], b[1] - a[1]) == (cell[0] - b[0], cell[1] - b[1]):
                    simplified[-1] = cell
                    continue
            simplified.append(cell)
        points = [self._point(cell) for cell in simplified]
        points[0], points[-1] = start, goal
        return Track(net, layer, self.track_width, tuple(points))


def route_two_terminal_nets(
    pads: Iterable[Pad],
    *,
    width_mm: float,
    height_mm: float,
    grid_mm: float = 0.25,
    clearance_mm: float = 0.2,
    track_width_mm: float = 0.25,
    obstacles: Iterable[tuple[float, float, float, float]] = (),
) -> RouteResult:
    """Route nets that each have exactly two explicit pads.

    Multi-terminal nets are reported as unrouted instead of being partially or incorrectly
    connected. This function currently routes on the front copper layer only.
    """
    grouped: dict[str, list[Pad]] = {}
    for pad in pads:
        grouped.setdefault(pad.net, []).append(pad)
    router = GridRouter(
        width_mm, height_mm, grid_mm=grid_mm, clearance_mm=clearance_mm,
        track_width_mm=track_width_mm, obstacles=obstacles,
    )
    tracks: list[Track] = []
    unrouted: list[str] = []
    for net_name in sorted(grouped):
        terminals = grouped[net_name]
        if len(terminals) != 2:
            unrouted.append(net_name)
            continue
        try:
            tracks.append(router.route(
                terminals[0].position, terminals[1].position, net=net_name
            ))
        except RoutingError:
            unrouted.append(net_name)
    return RouteResult(tuple(tracks), tuple(unrouted))



def _track_obstacle(track: Track) -> list[tuple[float, float, float, float]]:
    half = track.width_mm / 2
    rectangles = []
    for a, b in zip(track.points, track.points[1:]):
        rectangles.append((min(a.x, b.x) - half, min(a.y, b.y) - half,
                           max(a.x, b.x) + half, max(a.y, b.y) + half))
    return rectangles


def route_nets(
    pads: Iterable[Pad],
    *,
    width_mm: float,
    height_mm: float,
    grid_mm: float = 0.25,
    clearance_mm: float = 0.2,
    track_width_mm: float = 0.25,
    obstacles: Iterable[tuple[float, float, float, float]] = (),
) -> RouteResult:
    """Route two- and multi-terminal nets as incremental connected trees.

    Each additional terminal is connected to an endpoint of the already-routed tree.
    Previously routed *other-net* tracks become keepouts. This is a single-layer,
    orthogonal grid router; it is not a rip-up/reroute or length-matching engine.
    """
    grouped: dict[str, list[Pad]] = {}
    for pad in pads:
        grouped.setdefault(pad.net, []).append(pad)
    fixed_obstacles = list(obstacles)
    tracks: list[Track] = []
    unrouted: list[str] = []

    for net_name in sorted(grouped):
        terminals = grouped[net_name]
        if len(terminals) < 2:
            unrouted.append(net_name)
            continue
        net_tracks: list[Track] = []
        connected_points: list[Point] = [terminals[0].position]
        failed = False
        for terminal in terminals[1:]:
            other_net_obstacles = [
                rectangle for track in tracks if track.net != net_name
                for rectangle in _track_obstacle(track)
            ]
            # A terminal must be allowed to escape its own component-body keepout.
            # Keepouts containing either endpoint are omitted for this connection only;
            # all unrelated component bodies and previously routed nets remain obstacles.
            endpoints = [terminal.position, *connected_points]
            def contains_endpoint(rectangle):
                x0, y0, x1, y1 = rectangle
                return any(x0 <= point.x <= x1 and y0 <= point.y <= y1
                           for point in endpoints)
            endpoint_obstacles = [rect for rect in fixed_obstacles
                                  if not contains_endpoint(rect)]
            router = GridRouter(
                width_mm, height_mm, grid_mm=grid_mm,
                clearance_mm=clearance_mm, track_width_mm=track_width_mm,
                obstacles=[*endpoint_obstacles, *other_net_obstacles],
            )
            candidates = sorted(
                connected_points,
                key=lambda point: abs(point.x - terminal.position.x)
                                  + abs(point.y - terminal.position.y),
            )
            routed = None
            for target in candidates:
                try:
                    routed = router.route(terminal.position, target, net=net_name)
                    break
                except RoutingError:
                    continue
            if routed is None:
                failed = True
                break
            net_tracks.append(routed)
            connected_points.extend(routed.points)
        if failed:
            unrouted.append(net_name)
        else:
            tracks.extend(net_tracks)
    return RouteResult(tuple(tracks), tuple(unrouted))
