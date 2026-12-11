from pathlib import Path
import xml.etree.ElementTree as ET

import pytest


ROOT = Path(__file__).resolve().parents[1]


from genstress.stress.asymmetry import (
    EASTBOUND,
    WESTBOUND,
    OTHER,
    classify_vehicle_direction,
    generate_asymmetry_stress,
    load_route_definitions,
    sha256_file,
)


BASELINE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)


LEVELS = {
    "AW2": -1.0,
    "AW1": -0.5,
    "A0": 0.0,
    "AE1": 0.5,
    "AE2": 1.0,
}


def count_directions(file):

    root = (
        ET.parse(
            file
        )
        .getroot()
    )


    route_definitions = (
        load_route_definitions(
            root
        )
    )


    counts = {
        EASTBOUND: 0,
        WESTBOUND: 0,
        OTHER: 0,
    }


    for vehicle in root.findall(
        "vehicle"
    ):

        direction = (
            classify_vehicle_direction(
                vehicle,
                route_definitions,
            )
        )

        counts[
            direction
        ] += 1


    return counts


def test_a0_is_byte_identical(
    tmp_path,
):

    output = (
        tmp_path
        / "A0.rou.xml"
    )


    generate_asymmetry_stress(
        baseline_file=
            BASELINE_FILE,

        output_file=
            output,

        level=
            "A0",

        stress_value=
            0.0,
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
    "level,stress_value",
    LEVELS.items(),
)
def test_asymmetry_preserves_total_demand(
    tmp_path,
    level,
    stress_value,
):

    output = (
        tmp_path
        / f"{level}.rou.xml"
    )


    result = (
        generate_asymmetry_stress(
            baseline_file=
                BASELINE_FILE,

            output_file=
                output,

            level=
                level,

            stress_value=
                stress_value,
        )
    )


    assert (
        result[
            "generated_count"
        ]
        == 720
    )


def test_ae2_increases_eastbound(
    tmp_path,
):

    output = (
        tmp_path
        / "AE2.rou.xml"
    )


    result = (
        generate_asymmetry_stress(
            baseline_file=
                BASELINE_FILE,

            output_file=
                output,

            level=
                "AE2",

            stress_value=
                1.0,
        )
    )


    baseline = (
        result[
            "baseline_direction_counts"
        ]
    )


    generated = (
        result[
            "generated_direction_counts"
        ]
    )


    assert (
        generated[
            EASTBOUND
        ]
        >
        baseline[
            EASTBOUND
        ]
    )


    assert (
        generated[
            WESTBOUND
        ]
        <
        baseline[
            WESTBOUND
        ]
    )


def test_aw2_increases_westbound(
    tmp_path,
):

    output = (
        tmp_path
        / "AW2.rou.xml"
    )


    result = (
        generate_asymmetry_stress(
            baseline_file=
                BASELINE_FILE,

            output_file=
                output,

            level=
                "AW2",

            stress_value=
                -1.0,
        )
    )


    baseline = (
        result[
            "baseline_direction_counts"
        ]
    )


    generated = (
        result[
            "generated_direction_counts"
        ]
    )


    assert (
        generated[
            WESTBOUND
        ]
        >
        baseline[
            WESTBOUND
        ]
    )


    assert (
        generated[
            EASTBOUND
        ]
        <
        baseline[
            EASTBOUND
        ]
    )


def test_other_demand_is_preserved(
    tmp_path,
):

    baseline_counts = (
        count_directions(
            BASELINE_FILE
        )
    )


    output = (
        tmp_path
        / "AE2.rou.xml"
    )


    generate_asymmetry_stress(
        baseline_file=
            BASELINE_FILE,

        output_file=
            output,

        level=
            "AE2",

        stress_value=
            1.0,
    )


    stressed_counts = (
        count_directions(
            output
        )
    )


    assert (
        stressed_counts[
            OTHER
        ]
        ==
        baseline_counts[
            OTHER
        ]
    )