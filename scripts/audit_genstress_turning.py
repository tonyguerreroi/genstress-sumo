from collections import Counter, defaultdict
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import yaml


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


BASELINE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)


TURNING_ROOT = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "genstress_v1"
    / "turning"
)


SPEC_FILE = (
    ROOT
    / "configs"
    / "genstress"
    / "genstress_v1.yaml"
)


SUMMARY_OUTPUT = (
    ROOT
    / "results"
    / "genstress_turning_audit.csv"
)


APPROACH_OUTPUT = (
    ROOT
    / "results"
    / "genstress_turning_approach_audit.csv"
)


# =========================================================
# CONSTANTS
# =========================================================

LEFT = "LEFT"
THROUGH = "THROUGH"
RIGHT = "RIGHT"


MOVEMENTS = [
    LEFT,
    THROUGH,
    RIGHT,
]


LEVEL_ORDER = [
    "TL2",
    "TL1",
    "T0",
    "TR1",
    "TR2",
]


# =========================================================
# ROUTE SEMANTICS
# =========================================================

def parse_route_semantics(
    route_id,
):
    """
    Independently parse the baseline route naming scheme.

    Expected:

        r_<approach>_<left|through|right>_<destination>
    """

    match = re.match(
        r"^r_(.+?)_(left|through|right)_(.+)$",
        route_id,
        flags=re.IGNORECASE,
    )


    if match is None:

        raise RuntimeError(
            f"Cannot classify route "
            f"{route_id!r}"
        )


    return {
        "approach":
            match.group(1),

        "movement":
            match.group(2).upper(),

        "destination":
            match.group(3),
    }


# =========================================================
# READ DEMAND
# =========================================================

def read_demand(
    file,
):

    root = ET.parse(
        file
    ).getroot()


    vehicles = root.findall(
        "vehicle"
    )


    approach_movement = defaultdict(
        lambda: {
            LEFT: 0,
            THROUGH: 0,
            RIGHT: 0,
        }
    )


    route_counts = Counter()


    route_counts_by_cell = defaultdict(
        Counter
    )


    departures = []


    for vehicle in vehicles:

        route_id = vehicle.attrib.get(
            "route"
        )


        if route_id is None:

            raise RuntimeError(
                f"Vehicle "
                f"{vehicle.attrib.get('id')} "
                f"does not reference "
                f"a named route."
            )


        semantics = (
            parse_route_semantics(
                route_id
            )
        )


        approach = (
            semantics[
                "approach"
            ]
        )


        movement = (
            semantics[
                "movement"
            ]
        )


        approach_movement[
            approach
        ][
            movement
        ] += 1


        route_counts[
            route_id
        ] += 1


        route_counts_by_cell[
            (
                approach,
                movement,
            )
        ][
            route_id
        ] += 1


        departures.append(
            float(
                vehicle.attrib[
                    "depart"
                ]
            )
        )


    approach_movement = {
        approach:
            dict(
                movements
            )

        for approach, movements
        in approach_movement.items()
    }


    approach_totals = {
        approach:
            sum(
                movements.values()
            )

        for approach, movements
        in approach_movement.items()
    }


    global_movements = {
        movement:
            sum(
                values[
                    movement
                ]
                for values
                in approach_movement.values()
            )

        for movement
        in MOVEMENTS
    }


    return {
        "vehicles":
            len(
                vehicles
            ),

        "departures":
            sorted(
                departures
            ),

        "active_routes":
            set(
                route_counts
            ),

        "route_counts":
            route_counts,

        "route_counts_by_cell":
            route_counts_by_cell,

        "approach_movement":
            approach_movement,

        "approach_totals":
            approach_totals,

        "global_movements":
            global_movements,
    }


# =========================================================
# TOTAL VARIATION DISTANCE
# =========================================================

def normalized(
    counter,
):

    total = sum(
        counter.values()
    )


    if total == 0:

        return {}


    return {
        key:
            value / total

        for key, value
        in counter.items()
    }


def tvd(
    counter_a,
    counter_b,
):

    a = normalized(
        counter_a
    )


    b = normalized(
        counter_b
    )


    keys = (
        set(a)
        | set(b)
    )


    return 0.5 * sum(
        abs(
            a.get(
                key,
                0.0,
            )
            -
            b.get(
                key,
                0.0,
            )
        )

        for key
        in keys
    )


# =========================================================
# LOAD GENSTRESS SPECIFICATION
# =========================================================

def load_turning_spec():

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as file:

        spec = yaml.safe_load(
            file
        )


    turning = (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ][
            "turning"
        ]
    )


    levels = turning[
        "levels"
    ]


    expected_levels = {
        "TL2",
        "TL1",
        "T0",
        "TR1",
        "TR2",
    }


    assert (
        set(
            levels
        )
        == expected_levels
    )


    return (
        levels,
        float(
            turning[
                "max_transfer_fraction"
            ]
        ),
    )


# =========================================================
# EXPECTED MOVEMENTS
# =========================================================

def expected_approach_movements(
    baseline,
    *,
    stress_value,
    target,
    max_transfer_fraction,
):
    """
    Compute expected LEFT / THROUGH / RIGHT counts for
    every approach independently from the generated files.
    """

    target = target.upper()


    result = {}


    for approach, movements in (
        baseline[
            "approach_movement"
        ].items()
    ):

        expected = dict(
            movements
        )


        if (
            stress_value > 0.0
            and target
            in {
                LEFT,
                RIGHT,
            }
        ):

            transfer = int(
                round(
                    max_transfer_fraction
                    * stress_value
                    * movements[
                        THROUGH
                    ]
                )
            )


            expected[
                THROUGH
            ] -= transfer


            expected[
                target
            ] += transfer


        result[
            approach
        ] = expected


    return result


# =========================================================
# MAIN
# =========================================================

def main():

    (
        level_spec,
        max_transfer_fraction,
    ) = load_turning_spec()


    baseline = read_demand(
        BASELINE_FILE
    )


    print()
    print("=" * 94)
    print(
        "GENSTRESS TURNING STRUCTURAL AUDIT"
    )
    print("=" * 94)


    print()
    print(
        "BASELINE"
    )

    print(
        f"Vehicles : "
        f"{baseline['vehicles']}"
    )

    print(
        "Global movements:"
    )

    print(
        f"  LEFT    = "
        f"{baseline['global_movements'][LEFT]}"
    )

    print(
        f"  THROUGH = "
        f"{baseline['global_movements'][THROUGH]}"
    )

    print(
        f"  RIGHT   = "
        f"{baseline['global_movements'][RIGHT]}"
    )


    summary_rows = []

    approach_rows = []


    # =====================================================
    # AUDIT EACH SCENARIO
    # =====================================================

    for level in LEVEL_ORDER:

        parameters = (
            level_spec[
                level
            ]
        )


        stress_value = float(
            parameters[
                "stress_value"
            ]
        )


        target = (
            parameters[
                "target"
            ]
            .upper()
        )


        file = (
            TURNING_ROOT
            / level
            / (
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )


        if not file.exists():

            raise FileNotFoundError(
                file
            )


        demand = read_demand(
            file
        )


        expected = (
            expected_approach_movements(
                baseline,

                stress_value=
                    stress_value,

                target=
                    target,

                max_transfer_fraction=
                    max_transfer_fraction,
            )
        )


        # =================================================
        # GLOBAL INVARIANTS
        # =================================================

        total_preserved = (
            demand[
                "vehicles"
            ]
            ==
            baseline[
                "vehicles"
            ]
        )


        departures_preserved = (
            demand[
                "departures"
            ]
            ==
            baseline[
                "departures"
            ]
        )


        routes_preserved = (
            demand[
                "active_routes"
            ]
            ==
            baseline[
                "active_routes"
            ]
        )


        approach_totals_preserved = (
            demand[
                "approach_totals"
            ]
            ==
            baseline[
                "approach_totals"
            ]
        )


        # =================================================
        # EXPECTED APPROACH COUNTS
        # =================================================

        exact_expected_counts = True


        level_transfer = 0


        cell_tvds = []


        untouched_tvds = []


        for approach in sorted(
            baseline[
                "approach_movement"
            ]
        ):

            base_movements = (
                baseline[
                    "approach_movement"
                ][
                    approach
                ]
            )


            actual_movements = (
                demand[
                    "approach_movement"
                ][
                    approach
                ]
            )


            expected_movements = (
                expected[
                    approach
                ]
            )


            if (
                actual_movements
                != expected_movements
            ):

                exact_expected_counts = False


            transfer = (
                base_movements[
                    THROUGH
                ]
                -
                expected_movements[
                    THROUGH
                ]
            )


            level_transfer += transfer


            # ---------------------------------------------
            # Route-composition TVD for every
            # approach/movement cell.
            # ---------------------------------------------

            tvd_values = {}


            for movement in MOVEMENTS:

                baseline_counter = (
                    baseline[
                        "route_counts_by_cell"
                    ].get(
                        (
                            approach,
                            movement,
                        ),
                        Counter(),
                    )
                )


                generated_counter = (
                    demand[
                        "route_counts_by_cell"
                    ].get(
                        (
                            approach,
                            movement,
                        ),
                        Counter(),
                    )
                )


                value = tvd(
                    baseline_counter,
                    generated_counter,
                )


                tvd_values[
                    movement
                ] = value


                cell_tvds.append(
                    value
                )


                # Non-target movement must remain
                # completely untouched.

                if target == LEFT:

                    untouched = (
                        movement
                        == RIGHT
                    )

                elif target == RIGHT:

                    untouched = (
                        movement
                        == LEFT
                    )

                else:

                    untouched = True


                if untouched:

                    untouched_tvds.append(
                        value
                    )


            approach_rows.append(
                {
                    "level":
                        level,

                    "approach":
                        approach,

                    "stress_value":
                        stress_value,

                    "target":
                        target,

                    "baseline_total":
                        baseline[
                            "approach_totals"
                        ][
                            approach
                        ],

                    "generated_total":
                        demand[
                            "approach_totals"
                        ][
                            approach
                        ],

                    "transfer":
                        transfer,

                    "baseline_left":
                        base_movements[
                            LEFT
                        ],

                    "expected_left":
                        expected_movements[
                            LEFT
                        ],

                    "actual_left":
                        actual_movements[
                            LEFT
                        ],

                    "baseline_through":
                        base_movements[
                            THROUGH
                        ],

                    "expected_through":
                        expected_movements[
                            THROUGH
                        ],

                    "actual_through":
                        actual_movements[
                            THROUGH
                        ],

                    "baseline_right":
                        base_movements[
                            RIGHT
                        ],

                    "expected_right":
                        expected_movements[
                            RIGHT
                        ],

                    "actual_right":
                        actual_movements[
                            RIGHT
                        ],

                    "left_route_tvd":
                        tvd_values[
                            LEFT
                        ],

                    "through_route_tvd":
                        tvd_values[
                            THROUGH
                        ],

                    "right_route_tvd":
                        tvd_values[
                            RIGHT
                        ],
                }
            )


        max_route_tvd = (
            max(
                cell_tvds
            )
            if cell_tvds
            else 0.0
        )


        max_untouched_tvd = (
            max(
                untouched_tvds
            )
            if untouched_tvds
            else 0.0
        )


        global_left = (
            demand[
                "global_movements"
            ][
                LEFT
            ]
        )


        global_through = (
            demand[
                "global_movements"
            ][
                THROUGH
            ]
        )


        global_right = (
            demand[
                "global_movements"
            ][
                RIGHT
            ]
        )


        total = (
            global_left
            + global_through
            + global_right
        )


        left_pct = (
            100.0
            * global_left
            / total
        )


        through_pct = (
            100.0
            * global_through
            / total
        )


        right_pct = (
            100.0
            * global_right
            / total
        )


        summary_rows.append(
            {
                "level":
                    level,

                "stress_value":
                    stress_value,

                "target":
                    target,

                "vehicles":
                    demand[
                        "vehicles"
                    ],

                "left":
                    global_left,

                "through":
                    global_through,

                "right":
                    global_right,

                "left_pct":
                    left_pct,

                "through_pct":
                    through_pct,

                "right_pct":
                    right_pct,

                "transferred":
                    level_transfer,

                "total_preserved":
                    total_preserved,

                "approach_totals_preserved":
                    approach_totals_preserved,

                "departure_multiset_preserved":
                    departures_preserved,

                "active_route_set_preserved":
                    routes_preserved,

                "exact_expected_counts":
                    exact_expected_counts,

                "max_route_tvd":
                    max_route_tvd,

                "max_untouched_tvd":
                    max_untouched_tvd,
            }
        )


        # =================================================
        # CONSOLE
        # =================================================

        print()
        print(
            level
        )

        print(
            f"Target              : "
            f"{target}"
        )

        print(
            f"Vehicles            : "
            f"{demand['vehicles']}"
        )

        print(
            f"LEFT                : "
            f"{global_left}"
        )

        print(
            f"THROUGH             : "
            f"{global_through}"
        )

        print(
            f"RIGHT               : "
            f"{global_right}"
        )

        print(
            f"Transferred         : "
            f"{level_transfer}"
        )

        print(
            f"Approaches same     : "
            f"{approach_totals_preserved}"
        )

        print(
            f"Departures same     : "
            f"{departures_preserved}"
        )

        print(
            f"Same route set      : "
            f"{routes_preserved}"
        )

        print(
            f"Expected counts     : "
            f"{exact_expected_counts}"
        )

        print(
            f"Max route TVD       : "
            f"{max_route_tvd:.6f}"
        )

        print(
            f"Untouched max TVD   : "
            f"{max_untouched_tvd:.6f}"
        )


    # =====================================================
    # DATAFRAMES
    # =====================================================

    summary = pd.DataFrame(
        summary_rows
    )


    approaches = pd.DataFrame(
        approach_rows
    )


    SUMMARY_OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    summary.to_csv(
        SUMMARY_OUTPUT,
        index=False,
    )


    approaches.to_csv(
        APPROACH_OUTPUT,
        index=False,
    )


    # =====================================================
    # HARD ASSERTIONS
    # =====================================================

    assert (
        summary[
            "vehicles"
        ]
        == 720
    ).all()


    assert (
        summary[
            "total_preserved"
        ]
    ).all()


    assert (
        summary[
            "approach_totals_preserved"
        ]
    ).all()


    assert (
        summary[
            "departure_multiset_preserved"
        ]
    ).all()


    assert (
        summary[
            "active_route_set_preserved"
        ]
    ).all()


    assert (
        summary[
            "exact_expected_counts"
        ]
    ).all()


    # Non-target movements must be exactly untouched
    # in their route composition.

    assert np.allclose(
        summary[
            "max_untouched_tvd"
        ],
        0.0,
        atol=1e-12,
        rtol=0.0,
    )


    # =====================================================
    # EXPECTED GLOBAL MOVEMENTS
    # =====================================================

    expected_global = {

        "TL2":
            (
                254,
                358,
                108,
                146,
            ),

        "TL1":
            (
                182,
                430,
                108,
                74,
            ),

        "T0":
            (
                108,
                504,
                108,
                0,
            ),

        "TR1":
            (
                108,
                430,
                182,
                74,
            ),

        "TR2":
            (
                108,
                358,
                254,
                146,
            ),
    }


    for _, row in summary.iterrows():

        (
            expected_left,
            expected_through,
            expected_right,
            expected_transfer,
        ) = expected_global[
            row[
                "level"
            ]
        ]


        assert (
            row[
                "left"
            ]
            == expected_left
        )


        assert (
            row[
                "through"
            ]
            == expected_through
        )


        assert (
            row[
                "right"
            ]
            == expected_right
        )


        assert (
            row[
                "transferred"
            ]
            == expected_transfer
        )


    # =====================================================
    # TL/TR SYMMETRY
    # =====================================================

    indexed = (
        summary
        .set_index(
            "level"
        )
    )


    # Moderate pair

    assert (
        indexed.loc[
            "TL1",
            "left",
        ]
        ==
        indexed.loc[
            "TR1",
            "right",
        ]
    )


    assert (
        indexed.loc[
            "TL1",
            "right",
        ]
        ==
        indexed.loc[
            "TR1",
            "left",
        ]
    )


    assert (
        indexed.loc[
            "TL1",
            "through",
        ]
        ==
        indexed.loc[
            "TR1",
            "through",
        ]
    )


    # Severe pair

    assert (
        indexed.loc[
            "TL2",
            "left",
        ]
        ==
        indexed.loc[
            "TR2",
            "right",
        ]
    )


    assert (
        indexed.loc[
            "TL2",
            "right",
        ]
        ==
        indexed.loc[
            "TR2",
            "left",
        ]
    )


    assert (
        indexed.loc[
            "TL2",
            "through",
        ]
        ==
        indexed.loc[
            "TR2",
            "through",
        ]
    )


    # =====================================================
    # FINAL REPORT
    # =====================================================

    print()
    print("=" * 110)
    print(
        "GENSTRESS TURNING AUDIT SUMMARY"
    )
    print("=" * 110)


    print()
    print(
        summary[
            [
                "level",
                "target",
                "vehicles",
                "left",
                "through",
                "right",
                "left_pct",
                "through_pct",
                "right_pct",
                "transferred",
                "approach_totals_preserved",
                "departure_multiset_preserved",
                "active_route_set_preserved",
                "max_route_tvd",
            ]
        ].to_string(
            index=False
        )
    )


    print()
    print(
        "ALL TURNING-STRESS "
        "STRUCTURAL CHECKS PASSED."
    )


    print()
    print(
        f"Summary  : "
        f"{SUMMARY_OUTPUT}"
    )

    print(
        f"Approach : "
        f"{APPROACH_OUTPUT}"
    )


if __name__ == "__main__":
    main()