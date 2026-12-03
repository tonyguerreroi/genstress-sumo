from pathlib import Path

import sumolib


# ---------------------------------------------------------
# Paths
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

NET_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "N1.net.xml"
)


# ---------------------------------------------------------
# Helper
# ---------------------------------------------------------

def load_network():
    """
    Load the N1 CORRIDOR-6 SUMO network.

    This helper is used by all tests so that the network
    loading logic is defined only once.
    """

    assert NET_FILE.exists(), (
        f"Network file does not exist: {NET_FILE}"
    )

    return sumolib.net.readNet(str(NET_FILE))


# ---------------------------------------------------------
# Basic network structure
# ---------------------------------------------------------

def test_n1_basic_structure():
    net = load_network()

    assert len(net.getNodes()) == 20
    assert len(net.getEdges()) == 38
    assert len(net.getTrafficLights()) == 6


# ---------------------------------------------------------
# Traffic lights
# ---------------------------------------------------------

def test_n1_traffic_light_ids():
    net = load_network()

    tls_ids = {
        tls.getID()
        for tls in net.getTrafficLights()
    }

    assert tls_ids == {
        "J1",
        "J2",
        "J3",
        "J4",
        "J5",
        "J6",
    }


# ---------------------------------------------------------
# Main corridor properties
# ---------------------------------------------------------

def test_main_corridor_properties():
    net = load_network()

    edge = net.getEdge("J2_J3")

    assert edge.getLaneNumber() == 2

    assert abs(
        edge.getSpeed() - 13.89
    ) < 1e-6


# ---------------------------------------------------------
# Cross street properties
# ---------------------------------------------------------

def test_cross_street_properties():
    net = load_network()

    edge = net.getEdge("N3_J3")

    assert edge.getLaneNumber() == 1

    assert abs(
        edge.getSpeed() - 11.11
    ) < 1e-6


# ---------------------------------------------------------
# No U-turns
# ---------------------------------------------------------

def test_no_uturns():
    net = load_network()

    uturn_pairs = [
        # Main corridor
        ("J1_J2", "J2_J1"),
        ("J2_J1", "J1_J2"),

        ("J2_J3", "J3_J2"),
        ("J3_J2", "J2_J3"),

        ("J3_J4", "J4_J3"),
        ("J4_J3", "J3_J4"),

        ("J4_J5", "J5_J4"),
        ("J5_J4", "J4_J5"),

        ("J5_J6", "J6_J5"),
        ("J6_J5", "J5_J6"),

        # Cross streets
        ("N1_J1", "J1_N1"),
        ("S1_J1", "J1_S1"),

        ("N2_J2", "J2_N2"),
        ("S2_J2", "J2_S2"),

        ("N3_J3", "J3_N3"),
        ("S3_J3", "J3_S3"),

        ("N4_J4", "J4_N4"),
        ("S4_J4", "J4_S4"),

        ("N5_J5", "J5_N5"),
        ("S5_J5", "J5_S5"),

        ("N6_J6", "J6_N6"),
        ("S6_J6", "J6_S6"),
    ]

    for incoming_id, uturn_id in uturn_pairs:

        incoming_edge = net.getEdge(
            incoming_id
        )

        outgoing_ids = {
            edge.getID()
            for edge
            in incoming_edge.getOutgoing().keys()
        }

        assert uturn_id not in outgoing_ids, (
            f"U-turn detected: "
            f"{incoming_id} -> {uturn_id}"
        )


# ---------------------------------------------------------
# Internal intersections:
# left + through + right
# ---------------------------------------------------------

def test_internal_approaches_have_three_movements():
    net = load_network()

    incoming_edges = [
        # J2
        "J1_J2",
        "J3_J2",
        "N2_J2",
        "S2_J2",

        # J3
        "J2_J3",
        "J4_J3",
        "N3_J3",
        "S3_J3",

        # J4
        "J3_J4",
        "J5_J4",
        "N4_J4",
        "S4_J4",

        # J5
        "J4_J5",
        "J6_J5",
        "N5_J5",
        "S5_J5",
    ]

    for edge_id in incoming_edges:

        incoming_edge = net.getEdge(
            edge_id
        )

        outgoing_ids = {
            edge.getID()
            for edge
            in incoming_edge.getOutgoing().keys()
        }

        assert len(outgoing_ids) == 3, (
            f"{edge_id} has "
            f"{len(outgoing_ids)} outgoing movements: "
            f"{outgoing_ids}"
        )

def test_j3_west_approach_lane_assignment():
    net = load_network()

    edge = net.getEdge("J2_J3")

    connections = {
        (
            connection.getFromLane().getIndex(),
            connection.getTo().getID(),
            connection.getToLane().getIndex(),
        )
        for connection_list in edge.getOutgoing().values()
        for connection in connection_list
    }

    expected = {
        (0, "J3_S3", 0),  # right turn
        (0, "J3_J4", 0),  # through, right lane
        (1, "J3_J4", 1),  # through, left lane
        (1, "J3_N3", 0),  # left turn
    }

    assert connections == expected

def test_j3_has_expected_number_of_controlled_links():
    net = sumolib.net.readNet(
    str(NET_FILE),
    withPrograms=True,
    )

    tls = net.getTLS("J3")

    assert len(tls.getConnections()) == 14

def test_all_tls_have_six_phases():
    net = sumolib.net.readNet(
        str(NET_FILE),
        withPrograms=True,
    )

    for junction_id in [
        "J1",
        "J2",
        "J3",
        "J4",
        "J5",
        "J6",
    ]:
        tls = net.getTLS(junction_id)

        program = tls.getPrograms()["0"]

        assert len(program.getPhases()) == 6

def test_tls_phase_durations():
    net = sumolib.net.readNet(
        str(NET_FILE),
        withPrograms=True,
    )

    expected_durations = [
        30,
        3,
        1,
        20,
        3,
        1,
    ]

    for junction_id in [
        "J1",
        "J2",
        "J3",
        "J4",
        "J5",
        "J6",
    ]:
        program = (
            net
            .getTLS(junction_id)
            .getPrograms()["0"]
        )

        actual = [
            phase.duration
            for phase in program.getPhases()
        ]

        assert actual == expected_durations

def test_tls_phase_states():
    net = sumolib.net.readNet(
        str(NET_FILE),
        withPrograms=True,
    )

    expected_states = [
        "rrrGGGgrrrGGGg",
        "rrryyyyrrryyyy",
        "rrrrrrrrrrrrrr",
        "GGgrrrrGGgrrrr",
        "yyyrrrryyyrrrr",
        "rrrrrrrrrrrrrr",
    ]

    for junction_id in [
        "J1",
        "J2",
        "J3",
        "J4",
        "J5",
        "J6",
    ]:
        program = (
            net
            .getTLS(junction_id)
            .getPrograms()["0"]
        )

        actual = [
            phase.state
            for phase in program.getPhases()
        ]

        assert actual == expected_states