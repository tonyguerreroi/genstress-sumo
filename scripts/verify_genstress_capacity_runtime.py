from pathlib import Path
import json
import math

import pandas as pd
import sumolib
import traci


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)


NET_FILE = (
    NETWORK_DIR
    / "N1.net.xml"
)


DEMAND_FILE = (
    NETWORK_DIR
    / "demand_od0.rou.xml"
)


CONTROLLER_FILE = (
    NETWORK_DIR
    / "controllers"
    / "C1_FIXEDTIME_v1.add.xml"
)


CAPACITY_ROOT = (
    NETWORK_DIR
    / "genstress_v1"
    / "capacity"
)


RESULTS_FILE = (
    ROOT
    / "results"
    / "genstress_capacity_runtime_validation.csv"
)


# =========================================================
# CONFIGURATION
# =========================================================

LEVELS = [
    "C0",
    "C1",
    "C2",
    "C3",
    "C4",
]


TARGET_LANES = [
    "J3_J4_0",
    "J3_J4_1",
    "J4_J3_0",
    "J4_J3_1",
]


CHECK_TIMES = {
    "before":
        599.5,

    "during":
        600.5,

    "after":
        1800.5,
}


BASELINE_SPEED = 13.89


EXPECTED_FACTORS = {
    "C0": 1.00,
    "C1": 0.85,
    "C2": 0.70,
    "C3": 0.55,
    "C4": 0.40,
}


# =========================================================
# ADVANCE SIMULATION
# =========================================================

def advance_to(
    target_time,
):
    """
    Advance SUMO in 0.5 s steps until target_time.
    """

    while (
        traci.simulation.getTime()
        <
        target_time
    ):

        traci.simulationStep()


# =========================================================
# READ ALL TARGET LANE SPEEDS
# =========================================================

def read_lane_speeds():

    return {
        lane_id:
            float(
                traci.lane.getMaxSpeed(
                    lane_id
                )
            )

        for lane_id
        in TARGET_LANES
    }


# =========================================================
# MAIN
# =========================================================

def main():

    sumo_binary = (
        sumolib.checkBinary(
            "sumo"
        )
    )


    rows = []


    print()
    print("=" * 94)
    print(
        "GENSTRESS CAPACITY - RUNTIME VALIDATION"
    )
    print("=" * 94)


    for level in LEVELS:

        capacity_file = (
            CAPACITY_ROOT
            / level
            / (
                f"capacity_"
                f"{level.lower()}"
                f".add.xml"
            )
        )


        manifest_file = (
            CAPACITY_ROOT
            / level
            / "manifest.json"
        )


        with manifest_file.open(
            encoding="utf-8"
        ) as file:

            manifest = json.load(
                file
            )


        expected_factor = (
            EXPECTED_FACTORS[
                level
            ]
        )


        expected_during = float(
            manifest[
                "stressed_speed_mps"
            ]
        )


        expected_before = float(
            manifest[
                "baseline_speed_mps"
            ]
        )


        expected_after = (
            expected_before
        )


        additional_files = (
            f"{CONTROLLER_FILE},"
            f"{capacity_file}"
        )


        command = [
            sumo_binary,

            "--net-file",
            str(
                NET_FILE
            ),

            "--route-files",
            str(
                DEMAND_FILE
            ),

            "--additional-files",
            additional_files,

            "--begin",
            "0",

            "--end",
            "2400",

            "--step-length",
            "0.5",

            "--seed",
            "17",

            "--no-step-log",
            "true",
        ]


        print()
        print("-" * 94)
        print(level)
        print("-" * 94)


        traci.start(
            command
        )


        try:

            # =================================================
            # BEFORE EVENT
            # =================================================

            advance_to(
                CHECK_TIMES[
                    "before"
                ]
            )


            before = (
                read_lane_speeds()
            )


            # =================================================
            # DURING EVENT
            # =================================================

            advance_to(
                CHECK_TIMES[
                    "during"
                ]
            )


            during = (
                read_lane_speeds()
            )


            # =================================================
            # AFTER EVENT
            # =================================================

            advance_to(
                CHECK_TIMES[
                    "after"
                ]
            )


            after = (
                read_lane_speeds()
            )


        finally:

            traci.close()


        # =====================================================
        # VALIDATE EACH LANE
        # =====================================================

        for lane_id in TARGET_LANES:

            before_ok = (
                math.isclose(
                    before[
                        lane_id
                    ],
                    expected_before,
                    rel_tol=0.0,
                    abs_tol=1e-5,
                )
            )


            during_ok = (
                math.isclose(
                    during[
                        lane_id
                    ],
                    expected_during,
                    rel_tol=0.0,
                    abs_tol=1e-5,
                )
            )


            after_ok = (
                math.isclose(
                    after[
                        lane_id
                    ],
                    expected_after,
                    rel_tol=0.0,
                    abs_tol=1e-5,
                )
            )


            rows.append(
                {
                    "level":
                        level,

                    "lane_id":
                        lane_id,

                    "speed_factor":
                        expected_factor,

                    "before_time_s":
                        CHECK_TIMES[
                            "before"
                        ],

                    "during_time_s":
                        CHECK_TIMES[
                            "during"
                        ],

                    "after_time_s":
                        CHECK_TIMES[
                            "after"
                        ],

                    "expected_before_mps":
                        expected_before,

                    "observed_before_mps":
                        before[
                            lane_id
                        ],

                    "expected_during_mps":
                        expected_during,

                    "observed_during_mps":
                        during[
                            lane_id
                        ],

                    "expected_after_mps":
                        expected_after,

                    "observed_after_mps":
                        after[
                            lane_id
                        ],

                    "before_ok":
                        before_ok,

                    "during_ok":
                        during_ok,

                    "after_ok":
                        after_ok,
                }
            )


        print(
            f"Before @ "
            f"{CHECK_TIMES['before']:.1f}s"
        )

        for lane_id in TARGET_LANES:

            print(
                f"  {lane_id}: "
                f"{before[lane_id]:.3f} m/s"
            )


        print(
            f"During @ "
            f"{CHECK_TIMES['during']:.1f}s"
        )

        for lane_id in TARGET_LANES:

            print(
                f"  {lane_id}: "
                f"{during[lane_id]:.3f} m/s"
            )


        print(
            f"After @ "
            f"{CHECK_TIMES['after']:.1f}s"
        )

        for lane_id in TARGET_LANES:

            print(
                f"  {lane_id}: "
                f"{after[lane_id]:.3f} m/s"
            )


    # =====================================================
    # DATAFRAME
    # =====================================================

    dataframe = pd.DataFrame(
        rows
    )


    RESULTS_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    dataframe.to_csv(
        RESULTS_FILE,
        index=False,
    )


    # =====================================================
    # HARD ASSERTIONS
    # =====================================================

    assert len(
        dataframe
    ) == (
        len(LEVELS)
        * len(TARGET_LANES)
    )


    assert (
        dataframe[
            "before_ok"
        ]
    ).all()


    assert (
        dataframe[
            "during_ok"
        ]
    ).all()


    assert (
        dataframe[
            "after_ok"
        ]
    ).all()


    # =====================================================
    # DIRECTIONAL SYMMETRY
    # =====================================================

    for level in LEVELS:

        subset = dataframe[
            dataframe[
                "level"
            ]
            == level
        ]


        during_values = (
            subset[
                "observed_during_mps"
            ]
            .round(
                6
            )
            .unique()
        )


        assert len(
            during_values
        ) == 1


    # =====================================================
    # FINAL REPORT
    # =====================================================

    print()
    print("=" * 110)
    print(
        "GENSTRESS CAPACITY RUNTIME SUMMARY"
    )
    print("=" * 110)


    summary = (
        dataframe
        .groupby(
            "level",
            as_index=False,
        )
        .agg(
            before_mps=(
                "observed_before_mps",
                "mean",
            ),

            during_mps=(
                "observed_during_mps",
                "mean",
            ),

            after_mps=(
                "observed_after_mps",
                "mean",
            ),

            before_ok=(
                "before_ok",
                "all",
            ),

            during_ok=(
                "during_ok",
                "all",
            ),

            after_ok=(
                "after_ok",
                "all",
            ),
        )
    )


    summary[
        "during_kmh"
    ] = (
        summary[
            "during_mps"
        ]
        * 3.6
    )


    print()
    print(
        summary.to_string(
            index=False
        )
    )


    print()
    print(
        "ALL CAPACITY-STRESS RUNTIME "
        "CHECKS PASSED."
    )


    print()
    print(
        f"Results: "
        f"{RESULTS_FILE}"
    )


if __name__ == "__main__":
    main()