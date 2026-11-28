from pcb_ai.routing import Pad, Point, route_nets


def test_router_escapes_endpoint_component_keepouts_but_avoids_other_bodies():
    pads = [
        Pad("R1", "1", Point(2, 5), "SIGNAL"),
        Pad("R2", "2", Point(18, 5), "SIGNAL"),
    ]
    # First and last rectangles represent the endpoint components; the centre rectangle
    # is an unrelated component body and must remain a routing obstacle.
    keepouts = [
        (1, 4, 4, 6),
        (8, 0, 12, 8),
        (16, 4, 19, 6),
    ]
    result = route_nets(
        pads, width_mm=20, height_mm=12, grid_mm=0.5,
        clearance_mm=0, track_width_mm=0.25, obstacles=keepouts,
    )
    assert result.unrouted == ()
    assert len(result.tracks) == 1
    points = result.tracks[0].points
    assert any(point.y > 8 for point in points)
    assert all(not (8 <= point.x <= 12 and 0 <= point.y <= 8) for point in points[1:-1])
