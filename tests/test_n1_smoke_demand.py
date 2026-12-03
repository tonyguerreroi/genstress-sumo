from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

DEMAND_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_smoke.rou.xml"
)


def test_smoke_demand_file_exists():
    assert DEMAND_FILE.exists()


def test_smoke_route_is_correct():
    root = ET.parse(DEMAND_FILE).getroot()

    route = root.find(
        "./route[@id='route_W_E']"
    )

    assert route is not None

    edges = route.attrib["edges"].split()

    assert edges == [
        "W_J1",
        "J1_J2",
        "J2_J3",
        "J3_J4",
        "J4_J5",
        "J5_J6",
        "J6_E",
    ]


def test_smoke_flow_parameters():
    root = ET.parse(DEMAND_FILE).getroot()

    flow = root.find(
        "./flow[@id='flow_W_E_smoke']"
    )

    assert flow is not None

    assert float(flow.attrib["begin"]) == 0
    assert float(flow.attrib["end"]) == 900
    assert float(flow.attrib["vehsPerHour"]) == 300