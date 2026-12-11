from pathlib import Path
import hashlib
import json
import math
import xml.etree.ElementTree as ET

import pandas as pd
import sumolib
import yaml


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


NET_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "N1.net.xml"
)


SPEC_FILE = (
    ROOT
    / "configs"
    / "genstress"
    / "genstress_v1.yaml"
)


CAPACITY_ROOT = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "genstress_v1"
    / "capacity"
)


SUMMARY_OUTPUT = (
    ROOT
    / "results"
    / "genstress_capacity_audit.csv"
)


LANE_OUTPUT = (
    ROOT
    / "results"
    / "genstress_capacity_lane_audit.csv"
)


LEVEL_ORDER = [
    "C0",
    "C1",
    "C2",
    "C3",
    "C4",
]


# =========================================================
# HASH
# =========================================================

def sha256_file(file):

    digest = hashlib.sha256()

    with Path(file).open("rb") as stream:

        for block in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):

            digest.update(block)

    return digest.hexdigest()


# =========================================================
# LOAD SPEC
# =========================================================

def load_capacity_spec():

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as file:

        spec = yaml.safe_load(file)


    return (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ][
            "capacity"
        ]
    )


# =========================================================
# NETWORK LANE DATA
# =========================================================

def inspect_network_lanes(
    target_lanes,
):

    net = sumolib.net.readNet(
        str(NET_FILE)
    )


    records = {}


    for lane_id in target_lanes:

        lane = net.getLane(
            lane_id
        )


        records[
            lane_id
        ] = {
            "edge":
                lane.getEdge().getID(),

            "speed_mps":
                float(
                    lane.getSpeed()
                ),

            "length_m":
                float(
                    lane.getLength()
                ),
        }


    return records


# =========================================================
# READ ADDITIONAL FILE
# =========================================================

def inspect_additional(
    file,
):

    root = ET.parse(
        file
    ).getroot()


    if root.tag != "additional":

        raise RuntimeError(
            f"{file} does not have "
            f"<additional> as root."
        )


    vss = root.findall(
        "variableSpeedSign"
    )


    if not vss:

        return {
            "vss_count": 0,
            "vss_id": None,
            "lanes": [],
            "steps": [],
        }


    if len(vss) != 1:

        raise RuntimeError(
            f"{file}: expected at most "
            f"one variableSpeedSign."
        )


    element = vss[0]


    steps = []


    for step in element.findall(
        "step"
    ):

        steps.append(
            {
                "time":
                    float(
                        step.attrib[
                            "time"
                        ]
                    ),

                "speed":
                    float(
                        step.attrib[
                            "speed"
                        ]
                    ),
            }
        )


    return {
        "vss_count": 1,

        "vss_id":
            element.attrib.get(
                "id"
            ),

        "lanes":
            element.attrib.get(
                "lanes",
                "",
            ).split(),

        "steps":
            steps,
    }


# =========================================================
# MAIN
# =========================================================

def main():

    capacity = (
        load_capacity_spec()
    )


    levels = capacity[
        "levels"
    ]


    target_lanes = capacity[
        "target_lanes"
    ]


    target_edges = set(
        capacity[
            "target_edges"
        ]
    )


    begin_s = float(
        capacity[
            "event"
        ][
            "begin_s"
        ]
    )


    end_s = float(
        capacity[
            "event"
        ][
            "end_s"
        ]
    )


    network_hash_before = (
        sha256_file(
            NET_FILE
        )
    )


    lane_data = (
        inspect_network_lanes(
            target_lanes
        )
    )


    baseline_speeds = {
        round(
            value[
                "speed_mps"
            ],
            9,
        )
        for value
        in lane_data.values()
    }


    assert len(
        baseline_speeds
    ) == 1


    baseline_speed = (
        next(
            iter(
                baseline_speeds
            )
        )
    )


    # =====================================================
    # TARGET STRUCTURE
    # =====================================================

    actual_edges = {
        value[
            "edge"
        ]
        for value
        in lane_data.values()
    }


    assert (
        actual_edges
        == target_edges
    )


    assert (
        set(
            lane_data
        )
        == set(
            target_lanes
        )
    )


    rows = []

    lane_rows = []


    print()
    print("=" * 88)
    print(
        "GENSTRESS CAPACITY STRUCTURAL AUDIT"
    )
    print("=" * 88)


    for level in LEVEL_ORDER:

        parameters = levels[
            level
        ]


        expected_stress = float(
            parameters[
                "stress_value"
            ]
        )


        expected_factor = float(
            parameters[
                "speed_factor"
            ]
        )


        expected_speed = (
            baseline_speed
            * expected_factor
        )


        directory = (
            CAPACITY_ROOT
            / level
        )


        additional_file = (
            directory
            / (
                f"capacity_"
                f"{level.lower()}"
                f".add.xml"
            )
        )


        manifest_file = (
            directory
            / "manifest.json"
        )


        assert additional_file.exists()
        assert manifest_file.exists()


        additional = (
            inspect_additional(
                additional_file
            )
        )


        with manifest_file.open(
            encoding="utf-8"
        ) as file:

            manifest = json.load(
                file
            )


        # =================================================
        # MANIFEST CHECKS
        # =================================================

        manifest_level_ok = (
            manifest[
                "level"
            ]
            == level
        )


        stress_ok = math.isclose(
            float(
                manifest[
                    "stress_value"
                ]
            ),
            expected_stress,
            abs_tol=1e-12,
        )


        factor_ok = math.isclose(
            float(
                manifest[
                    "speed_factor"
                ]
            ),
            expected_factor,
            abs_tol=1e-12,
        )


        baseline_speed_ok = (
            math.isclose(
                float(
                    manifest[
                        "baseline_speed_mps"
                    ]
                ),
                baseline_speed,
                abs_tol=1e-6,
            )
        )


        stressed_speed_ok = (
            math.isclose(
                float(
                    manifest[
                        "stressed_speed_mps"
                    ]
                ),
                expected_speed,
                abs_tol=1e-6,
            )
        )


        target_lanes_ok = (
            manifest[
                "target_lanes"
            ]
            == target_lanes
        )


        target_edges_ok = (
            set(
                manifest[
                    "target_edges"
                ]
            )
            == target_edges
        )


        window_ok = (
            math.isclose(
                float(
                    manifest[
                        "begin_s"
                    ]
                ),
                begin_s,
                abs_tol=1e-12,
            )
            and
            math.isclose(
                float(
                    manifest[
                        "end_s"
                    ]
                ),
                end_s,
                abs_tol=1e-12,
            )
        )


        symmetry_ok = bool(
            manifest[
                "directionally_symmetric"
            ]
        )


        topology_ok = (
            manifest[
                "network_topology_modified"
            ]
            is False
        )


        availability_ok = (
            manifest[
                "lane_availability_modified"
            ]
            is False
        )


        route_set_ok = (
            manifest[
                "route_set_modified"
            ]
            is False
        )


        # =================================================
        # XML CHECKS
        # =================================================

        if level == "C0":

            xml_structure_ok = (
                additional[
                    "vss_count"
                ]
                == 0
            )


            restore_ok = True

            activation_ok = True

            xml_lanes_ok = True


        else:

            steps = additional[
                "steps"
            ]


            xml_lanes_ok = (
                additional[
                    "lanes"
                ]
                == target_lanes
            )


            xml_structure_ok = (
                additional[
                    "vss_count"
                ]
                == 1
                and
                len(
                    steps
                )
                == 2
            )


            if (
                xml_structure_ok
            ):

                activation_ok = (
                    math.isclose(
                        steps[0][
                            "time"
                        ],
                        begin_s,
                        abs_tol=1e-12,
                    )
                    and
                    math.isclose(
                        steps[0][
                            "speed"
                        ],
                        expected_speed,
                        abs_tol=1e-5,
                    )
                )


                restore_ok = (
                    math.isclose(
                        steps[1][
                            "time"
                        ],
                        end_s,
                        abs_tol=1e-12,
                    )
                    and
                    steps[1][
                        "speed"
                    ]
                    < 0.0
                )

            else:

                activation_ok = False

                restore_ok = False


        # =================================================
        # MANIFEST HASH
        # =================================================

        output_hash_ok = (
            manifest[
                "output_sha256"
            ]
            ==
            sha256_file(
                additional_file
            )
        )


        network_hash_manifest_ok = (
            manifest[
                "net_sha256"
            ]
            ==
            network_hash_before
        )


        # =================================================
        # ROW
        # =================================================

        row = {
            "level":
                level,

            "stress_value":
                expected_stress,

            "speed_factor":
                expected_factor,

            "baseline_speed_mps":
                baseline_speed,

            "stressed_speed_mps":
                expected_speed,

            "stressed_speed_kmh":
                expected_speed
                * 3.6,

            "speed_reduction_pct":
                100.0
                * (
                    1.0
                    - expected_factor
                ),

            "target_lane_count":
                len(
                    target_lanes
                ),

            "manifest_level_ok":
                manifest_level_ok,

            "stress_ok":
                stress_ok,

            "factor_ok":
                factor_ok,

            "baseline_speed_ok":
                baseline_speed_ok,

            "stressed_speed_ok":
                stressed_speed_ok,

            "target_lanes_ok":
                target_lanes_ok,

            "target_edges_ok":
                target_edges_ok,

            "window_ok":
                window_ok,

            "symmetry_ok":
                symmetry_ok,

            "topology_ok":
                topology_ok,

            "availability_ok":
                availability_ok,

            "route_set_ok":
                route_set_ok,

            "xml_structure_ok":
                xml_structure_ok,

            "xml_lanes_ok":
                xml_lanes_ok,

            "activation_ok":
                activation_ok,

            "restore_ok":
                restore_ok,

            "output_hash_ok":
                output_hash_ok,

            "network_hash_manifest_ok":
                network_hash_manifest_ok,
        }


        rows.append(
            row
        )


        # =================================================
        # LANE DETAILS
        # =================================================

        for lane_id in target_lanes:

            lane_rows.append(
                {
                    "level":
                        level,

                    "lane_id":
                        lane_id,

                    "edge_id":
                        lane_data[
                            lane_id
                        ][
                            "edge"
                        ],

                    "baseline_speed_mps":
                        lane_data[
                            lane_id
                        ][
                            "speed_mps"
                        ],

                    "stressed_speed_mps":
                        expected_speed,

                    "length_m":
                        lane_data[
                            lane_id
                        ][
                            "length_m"
                        ],
                }
            )


        print()
        print(
            level
        )

        print(
            f"Speed factor   : "
            f"{expected_factor:.2f}"
        )

        print(
            f"Stressed speed : "
            f"{expected_speed:.3f} m/s "
            f"({expected_speed * 3.6:.1f} km/h)"
        )

        print(
            f"XML structure  : "
            f"{xml_structure_ok}"
        )

        print(
            f"Target lanes   : "
            f"{xml_lanes_ok}"
        )

        print(
            f"Window         : "
            f"{window_ok}"
        )

        print(
            f"Activation     : "
            f"{activation_ok}"
        )

        print(
            f"Restore        : "
            f"{restore_ok}"
        )

        print(
            f"Symmetric      : "
            f"{symmetry_ok}"
        )

        print(
            f"Topology clean : "
            f"{topology_ok}"
        )

        print(
            f"Hash valid     : "
            f"{output_hash_ok}"
        )


    # =====================================================
    # NETWORK MUST STILL BE IDENTICAL
    # =====================================================

    network_hash_after = (
        sha256_file(
            NET_FILE
        )
    )


    network_unchanged = (
        network_hash_before
        ==
        network_hash_after
    )


    # =====================================================
    # DATAFRAMES
    # =====================================================

    summary = pd.DataFrame(
        rows
    )


    lane_summary = pd.DataFrame(
        lane_rows
    )


    SUMMARY_OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    summary.to_csv(
        SUMMARY_OUTPUT,
        index=False,
    )


    lane_summary.to_csv(
        LANE_OUTPUT,
        index=False,
    )


    # =====================================================
    # HARD ASSERTIONS
    # =====================================================

    boolean_columns = [
        "manifest_level_ok",
        "stress_ok",
        "factor_ok",
        "baseline_speed_ok",
        "stressed_speed_ok",
        "target_lanes_ok",
        "target_edges_ok",
        "window_ok",
        "symmetry_ok",
        "topology_ok",
        "availability_ok",
        "route_set_ok",
        "xml_structure_ok",
        "xml_lanes_ok",
        "activation_ok",
        "restore_ok",
        "output_hash_ok",
        "network_hash_manifest_ok",
    ]


    for column in boolean_columns:

        assert (
            summary[
                column
            ]
        ).all(), (
            f"Capacity audit failed: "
            f"{column}"
        )


    assert network_unchanged


    # =====================================================
    # MONOTONICITY
    # =====================================================

    speeds = (
        summary[
            "stressed_speed_mps"
        ].tolist()
    )


    assert speeds == sorted(
        speeds,
        reverse=True,
    )


    reductions = (
        summary[
            "speed_reduction_pct"
        ].tolist()
    )


    assert reductions == sorted(
        reductions
    )


    # =====================================================
    # FINAL REPORT
    # =====================================================

    print()
    print("=" * 100)
    print(
        "GENSTRESS CAPACITY AUDIT SUMMARY"
    )
    print("=" * 100)


    print()
    print(
        summary[
            [
                "level",
                "stress_value",
                "speed_factor",
                "stressed_speed_mps",
                "stressed_speed_kmh",
                "speed_reduction_pct",
                "xml_structure_ok",
                "window_ok",
                "symmetry_ok",
                "output_hash_ok",
            ]
        ].to_string(
            index=False
        )
    )


    print()
    print(
        f"Network SHA256 before : "
        f"{network_hash_before}"
    )

    print(
        f"Network SHA256 after  : "
        f"{network_hash_after}"
    )

    print(
        f"Network unchanged     : "
        f"{network_unchanged}"
    )


    print()
    print(
        "ALL CAPACITY-STRESS "
        "STRUCTURAL CHECKS PASSED."
    )


    print()
    print(
        f"Summary : "
        f"{SUMMARY_OUTPUT}"
    )

    print(
        f"Lanes   : "
        f"{LANE_OUTPUT}"
    )


if __name__ == "__main__":
    main()