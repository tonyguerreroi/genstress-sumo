from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

DEMAND_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_bidirectional.rou.xml"
)


def load_demand():
    assert DEMAND_FILE.exists()

    return ET.parse(
        DEMAND_FILE
    ).getroot()


def test_bidirectional_routes_exist():

    root = load_demand()

    route_ids = {
        route.attrib["id"]
        for route in root.findall("route")
    }

    assert route_ids == {
        "route_W_E",
        "route_E_W",
    }


def test_west_east_route():

    root = load_demand()

    route = root.find(
        "./route[@id='route_W_E']"
    )

    assert route is not None

    assert route.attrib["edges"].split() == [
        "W_J1",
        "J1_J2",
        "J2_J3",
        "J3_J4",
        "J4_J5",
        "J5_J6",
        "J6_E",
    ]


def test_east_west_route():

    root = load_demand()

    route = root.find(
        "./route[@id='route_E_W']"
    )

    assert route is not None

    assert route.attrib["edges"].split() == [
        "E_J6",
        "J6_J5",
        "J5_J4",
        "J4_J3",
        "J3_J2",
        "J2_J1",
        "J1_W",
    ]


def test_bidirectional_flow_rates():

    root = load_demand()

    flows = {
        flow.attrib["id"]: flow
        for flow in root.findall("flow")
    }

    assert set(flows) == {
        "flow_W_E",
        "flow_E_W",
    }

    for flow in flows.values():

        assert float(
            flow.attrib["begin"]
        ) == 0

        assert float(
            flow.attrib["end"]
        ) == 900

        assert float(
            flow.attrib["vehsPerHour"]
        ) == 300