from pathlib import Path
import xml.etree.ElementTree as ET

import pytest


ROOT = Path(__file__).resolve().parents[1]


from genstress.stress.capacity import (
    generate_capacity_stress,
)


NET_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "N1.net.xml"
)


TARGET_LANES = [
    "J3_J4_0",
    "J3_J4_1",
    "J4_J3_0",
    "J4_J3_1",
]


LEVELS = {
    "C0": (0.00, 1.00),
    "C1": (0.25, 0.85),
    "C2": (0.50, 0.70),
    "C3": (0.75, 0.55),
    "C4": (1.00, 0.40),
}


def test_c0_contains_no_vss(
    tmp_path,
):

    output = (
        tmp_path
        / "C0.add.xml"
    )


    generate_capacity_stress(
        net_file=
            NET_FILE,

        output_file=
            output,

        level=
            "C0",

        stress_value=
            0.0,

        speed_factor=
            1.0,

        target_lanes=
            TARGET_LANES,

        begin_s=
            600,

        end_s=
            1800,
    )


    root = (
        ET.parse(
            output
        )
        .getroot()
    )


    assert root.tag == "additional"


    assert (
        root.find(
            "variableSpeedSign"
        )
        is None
    )


@pytest.mark.parametrize(
    "level,parameters",
    LEVELS.items(),
)
def test_capacity_preserves_target_structure(
    tmp_path,
    level,
    parameters,
):

    stress_value, speed_factor = (
        parameters
    )


    output = (
        tmp_path
        / f"{level}.add.xml"
    )


    result = (
        generate_capacity_stress(
            net_file=
                NET_FILE,

            output_file=
                output,

            level=
                level,

            stress_value=
                stress_value,

            speed_factor=
                speed_factor,

            target_lanes=
                TARGET_LANES,

            begin_s=
                600,

            end_s=
                1800,
        )
    )


    assert (
        result[
            "target_lane_count"
        ]
        == 4
    )


    assert (
        set(
            result[
                "target_edges"
            ]
        )
        ==
        {
            "J3_J4",
            "J4_J3",
        }
    )


    assert (
        result[
            "network_topology_modified"
        ]
        is False
    )


    assert (
        result[
            "lane_availability_modified"
        ]
        is False
    )


    assert (
        result[
            "route_set_modified"
        ]
        is False
    )


    assert (
        result[
            "directionally_symmetric"
        ]
        is True
    )


@pytest.mark.parametrize(
    "level,parameters",
    [
        ("C1", (0.25, 0.85)),
        ("C2", (0.50, 0.70)),
        ("C3", (0.75, 0.55)),
        ("C4", (1.00, 0.40)),
    ],
)
def test_active_capacity_xml(
    tmp_path,
    level,
    parameters,
):

    stress_value, speed_factor = (
        parameters
    )


    output = (
        tmp_path
        / f"{level}.add.xml"
    )


    result = (
        generate_capacity_stress(
            net_file=
                NET_FILE,

            output_file=
                output,

            level=
                level,

            stress_value=
                stress_value,

            speed_factor=
                speed_factor,

            target_lanes=
                TARGET_LANES,

            begin_s=
                600,

            end_s=
                1800,
        )
    )


    root = (
        ET.parse(
            output
        )
        .getroot()
    )


    vss = root.find(
        "variableSpeedSign"
    )


    assert vss is not None


    assert (
        vss.attrib[
            "lanes"
        ].split()
        ==
        TARGET_LANES
    )


    steps = vss.findall(
        "step"
    )


    assert len(
        steps
    ) == 2


    assert float(
        steps[0].attrib[
            "time"
        ]
    ) == 600.0


    assert float(
        steps[0].attrib[
            "speed"
        ]
    ) == pytest.approx(
        result[
            "stressed_speed_mps"
        ],
        abs=1e-5,
    )


    assert float(
        steps[1].attrib[
            "time"
        ]
    ) == 1800.0


    assert float(
        steps[1].attrib[
            "speed"
        ]
    ) < 0.0


def test_capacity_speed_is_monotonic(
    tmp_path,
):

    speeds = []


    for (
        level,
        (
            stress_value,
            speed_factor,
        ),
    ) in LEVELS.items():

        output = (
            tmp_path
            / f"{level}.add.xml"
        )


        result = (
            generate_capacity_stress(
                net_file=
                    NET_FILE,

                output_file=
                    output,

                level=
                    level,

                stress_value=
                    stress_value,

                speed_factor=
                    speed_factor,

                target_lanes=
                    TARGET_LANES,

                begin_s=
                    600,

                end_s=
                    1800,
            )
        )


        speeds.append(
            result[
                "stressed_speed_mps"
            ]
        )


    assert speeds == sorted(
        speeds,
        reverse=True,
    )