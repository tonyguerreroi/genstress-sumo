from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

DEMAND_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_turns_j3.rou.xml"
)


def load_demand():

    assert DEMAND_FILE.exists()

    return ET.parse(
        DEMAND_FILE
    ).getroot()


def test_four_route_distributions_exist():

    root = load_demand()

    distributions = {
        rd.attrib["id"]
        for rd in root.findall(
            "routeDistribution"
        )
    }

    assert distributions == {
        "rd_W_J3",
        "rd_E_J3",
        "rd_N_J3",
        "rd_S_J3",
    }


def test_route_distribution_probabilities():

    root = load_demand()

    for distribution in root.findall(
        "routeDistribution"
    ):

        probabilities = [
            float(route.attrib["probability"])
            for route in distribution.findall(
                "route"
            )
        ]

        assert len(probabilities) == 3

        assert abs(
            sum(probabilities) - 1.0
        ) < 1e-9

        assert sorted(probabilities) == [
            0.15,
            0.15,
            0.70,
        ]


def test_turn_smoke_flows():

    root = load_demand()

    flows = root.findall("flow")

    assert len(flows) == 4

    for flow in flows:

        assert float(
            flow.attrib["begin"]
        ) == 0

        assert float(
            flow.attrib["end"]
        ) == 900

        assert float(
            flow.attrib["vehsPerHour"]
        ) == 240