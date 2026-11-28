from pcb_ai.routing import Pad, Point, RoutingError, route_two_terminal_nets


def test_routes_simple_two_terminal_net():
    result = route_two_terminal_nets(
        [Pad("J1", "1", Point(2, 2), "SIG"), Pad("U1", "3", Point(8, 2), "SIG")],
        width_mm=10, height_mm=6, grid_mm=0.5,
    )
    assert result.unrouted == ()
    assert len(result.tracks) == 1
    assert result.tracks[0].points[0] == Point(2, 2)
    assert result.tracks[0].points[-1] == Point(8, 2)


def test_multi_terminal_net_is_not_falsely_marked_routed():
    result = route_two_terminal_nets(
        [
            Pad("J1", "1", Point(1, 1), "GND"),
            Pad("U1", "2", Point(5, 1), "GND"),
            Pad("C1", "2", Point(8, 1), "GND"),
        ],
        width_mm=10, height_mm=5,
    )
    assert result.unrouted == ("GND",)
    assert result.tracks == ()


def test_obstacle_can_make_route_fail():
    result = route_two_terminal_nets(
        [Pad("J1", "1", Point(1, 2), "X"), Pad("J2", "1", Point(9, 2), "X")],
        width_mm=10, height_mm=4, grid_mm=0.5,
        obstacles=[(4, 0, 6, 4)],
    )
    assert result.unrouted == ("X",)
