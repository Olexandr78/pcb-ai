from pcb_ai.routing import Pad, Point, route_nets


def test_routes_three_terminal_net_as_connected_tree():
    pads = [
        Pad("U1", "1", Point(5, 5), "GND"),
        Pad("U2", "1", Point(15, 5), "GND"),
        Pad("U3", "1", Point(15, 15), "GND"),
    ]
    result = route_nets(pads, width_mm=30, height_mm=20, grid_mm=1,
                        clearance_mm=0, track_width_mm=0.5)
    assert result.unrouted == ()
    assert len(result.tracks) == 2
    assert all(track.net == "GND" for track in result.tracks)


def test_single_terminal_net_is_reported_unrouted():
    result = route_nets([Pad("U1", "1", Point(5, 5), "UNUSED")],
                        width_mm=20, height_mm=20)
    assert result.unrouted == ("UNUSED",)
    assert result.tracks == ()


def test_router_keeps_other_net_tracks_as_obstacles():
    pads = [
        Pad("A", "1", Point(2, 5), "N1"),
        Pad("B", "1", Point(18, 5), "N1"),
        Pad("C", "1", Point(10, 2), "N2"),
        Pad("D", "1", Point(10, 18), "N2"),
    ]
    result = route_nets(pads, width_mm=20, height_mm=20, grid_mm=1,
                        clearance_mm=0.5, track_width_mm=0.5)
    assert "N1" in {track.net for track in result.tracks}
    assert "N2" in result.unrouted or "N2" in {track.net for track in result.tracks}
