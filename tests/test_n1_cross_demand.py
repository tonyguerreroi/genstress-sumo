from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

DEMAND_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_cross.rou.xml"
)


def load_demand():

    assert DEMAND_FILE.exists()

    return ET.parse(
        DEMAND_FILE
    ).getroot()


def test_cross_demand_has_expected_routes():

    root = load_demand()

    routes = {
        route.attrib["id"]:
        route.attrib["edges"].split()
        for route in root.findall("route")
    }

    assert len(routes) == 14

    assert routes["route_W_E"] == [
        "W_J1",
        "J1_J2",
        "J2_J3",
        "J3_J4",
        "J4_J5",
        "J5_J6",
        "J6_E",
    ]

    assert routes["route_E_W"] == [
        "E_J6",
        "J6_J5",
        "J5_J4",
        "J4_J3",
        "J3_J2",
        "J2_J1",
        "J1_W",
    ]

    for i in range(1, 7):

        assert routes[
            f"route_N{i}_S{i}"
        ] == [
            f"N{i}_J{i}",
            f"J{i}_S{i}",
        ]

        assert routes[
            f"route_S{i}_N{i}"
        ] == [
            f"S{i}_J{i}",
            f"J{i}_N{i}",
        ]


def test_cross_demand_has_expected_flows():

    root = load_demand()

    flows = {
        flow.attrib["id"]: flow
        for flow in root.findall("flow")
    }

    assert len(flows) == 14

    assert float(
        flows["flow_W_E"].attrib[
            "vehsPerHour"
        ]
    ) == 300

    assert float(
        flows["flow_E_W"].attrib[
            "vehsPerHour"
        ]
    ) == 300

    for i in range(1, 7):

        assert float(
            flows[
                f"flow_N{i}_S{i}"
            ].attrib["vehsPerHour"]
        ) == 120

        assert float(
            flows[
                f"flow_S{i}_N{i}"
            ].attrib["vehsPerHour"]
        ) == 120


def test_all_cross_flows_use_same_interval():

    root = load_demand()

    for flow in root.findall("flow"):

        assert float(
            flow.attrib["begin"]
        ) == 0

        assert float(
            flow.attrib["end"]
        ) == 900