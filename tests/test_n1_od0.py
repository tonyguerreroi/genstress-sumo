from pathlib import Path
from collections import Counter
import json
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

ROUTE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)

MANIFEST_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "od0_manifest.json"
)


def load_routes():
    assert ROUTE_FILE.exists()

    return ET.parse(
        ROUTE_FILE
    ).getroot()


def load_manifest():
    assert MANIFEST_FILE.exists()

    with MANIFEST_FILE.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)


def test_od0_total_vehicles():

    root = load_routes()

    vehicles = root.findall(
        "vehicle"
    )

    assert len(vehicles) == 720


def test_od0_number_of_routes():

    root = load_routes()

    routes = root.findall(
        "route"
    )

    assert len(routes) == 62


def test_od0_departures_are_sorted():

    root = load_routes()

    departures = [
        float(
            vehicle.attrib["depart"]
        )
        for vehicle
        in root.findall("vehicle")
    ]

    assert departures == sorted(
        departures
    )


def test_od0_origin_counts():

    root = load_routes()

    vehicles = root.findall(
        "vehicle"
    )

    origins = Counter()

    for vehicle in vehicles:

        origin = (
            vehicle
            .attrib["id"]
            .split("_")[1]
        )

        origins[origin] += 1


    assert origins["W"] == 120
    assert origins["E"] == 120

    for i in range(1, 7):

        assert origins[f"N{i}"] == 40
        assert origins[f"S{i}"] == 40


def test_od0_manifest():

    manifest = load_manifest()

    assert (
        manifest[
            "expected_total_vehicles"
        ]
        == 720
    )

    assert (
        manifest[
            "number_of_routes"
        ]
        == 62
    )

    assert (
        manifest[
            "turning_shares"
        ]
        == {
            "right": 0.15,
            "through": 0.70,
            "left": 0.15,
        }
    )