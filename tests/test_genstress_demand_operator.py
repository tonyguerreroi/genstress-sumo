from pathlib import Path
import xml.etree.ElementTree as ET

import pytest


ROOT = Path(__file__).resolve().parents[1]


from genstress.stress.demand import (
    detect_demand_mode,
    demand_count,
    generate_demand_stress,
    sha256_file,
    vehicle_route_signature,
)


BASELINE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)


LEVELS = {
    "D0": 1.00,
    "D1": 1.15,
    "D2": 1.30,
    "D3": 1.45,
    "D4": 1.60,
}


EXPECTED_COUNTS = {
    "D0": 720,
    "D1": 828,
    "D2": 936,
    "D3": 1044,
    "D4": 1152,
}


def baseline_root():

    return (
        ET.parse(
            BASELINE_FILE
        )
        .getroot()
    )


def test_baseline_has_720_vehicles_or_flow_equivalent():

    root = baseline_root()

    mode = detect_demand_mode(
        root
    )

    assert (
        demand_count(
            root,
            mode,
        )
        == 720
    )


def test_d0_is_byte_identical(
    tmp_path,
):

    output = (
        tmp_path
        / "d0.rou.xml"
    )


    generate_demand_stress(
        baseline_file=
            BASELINE_FILE,

        output_file=
            output,

        level=
            "D0",

        multiplier=
            1.0,
    )


    assert (
        sha256_file(
            output
        )
        ==
        sha256_file(
            BASELINE_FILE
        )
    )


@pytest.mark.parametrize(
    "level,multiplier",
    LEVELS.items(),
)
def test_demand_level_counts(
    tmp_path,
    level,
    multiplier,
):

    output = (
        tmp_path
        / f"{level}.rou.xml"
    )


    generate_demand_stress(
        baseline_file=
            BASELINE_FILE,

        output_file=
            output,

        level=
            level,

        multiplier=
            multiplier,
    )


    root = (
        ET.parse(
            output
        )
        .getroot()
    )


    mode = detect_demand_mode(
        root
    )


    assert (
        demand_count(
            root,
            mode,
        )
        ==
        EXPECTED_COUNTS[
            level
        ]
    )


def test_d4_does_not_create_new_route_signatures(
    tmp_path,
):

    baseline = baseline_root()

    baseline_mode = (
        detect_demand_mode(
            baseline
        )
    )


    if baseline_mode != "vehicles":

        pytest.skip(
            "Route-signature test applies "
            "to explicit vehicle demand."
        )


    output = (
        tmp_path
        / "D4.rou.xml"
    )


    generate_demand_stress(
        baseline_file=
            BASELINE_FILE,

        output_file=
            output,

        level=
            "D4",

        multiplier=
            1.60,
    )


    stressed = (
        ET.parse(
            output
        )
        .getroot()
    )


    baseline_signatures = {
        vehicle_route_signature(
            vehicle
        )

        for vehicle
        in baseline.findall(
            "vehicle"
        )
    }


    stressed_signatures = {
        vehicle_route_signature(
            vehicle
        )

        for vehicle
        in stressed.findall(
            "vehicle"
        )
    }


    assert (
        stressed_signatures
        ==
        baseline_signatures
    )


def test_d4_preserves_all_original_vehicle_ids(
    tmp_path,
):

    baseline = baseline_root()

    baseline_mode = (
        detect_demand_mode(
            baseline
        )
    )


    if baseline_mode != "vehicles":

        pytest.skip(
            "Vehicle-ID test applies "
            "to explicit vehicle demand."
        )


    output = (
        tmp_path
        / "D4.rou.xml"
    )


    generate_demand_stress(
        baseline_file=
            BASELINE_FILE,

        output_file=
            output,

        level=
            "D4",

        multiplier=
            1.60,
    )


    stressed = (
        ET.parse(
            output
        )
        .getroot()
    )


    baseline_ids = {
        vehicle.attrib[
            "id"
        ]

        for vehicle
        in baseline.findall(
            "vehicle"
        )
    }


    stressed_ids = {
        vehicle.attrib[
            "id"
        ]

        for vehicle
        in stressed.findall(
            "vehicle"
        )
    }


    assert baseline_ids.issubset(
        stressed_ids
    )