from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


BASELINE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)


PULSE_ROOT = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "genstress_v1"
    / "pulse"
)


SUMMARY_OUTPUT = (
    ROOT
    / "results"
    / "genstress_pulse_audit.csv"
)


LEVELS = [
    "P0",
    "P1",
    "P2",
    "P3",
    "P4",
]


EXPECTED = {
    "P0": {
        "moved": 0,
        "pulse": 180,
        "source": 180,
        "factor": 1.00,
    },

    "P1": {
        "moved": 27,
        "pulse": 207,
        "source": 153,
        "factor": 1.15,
    },

    "P2": {
        "moved": 54,
        "pulse": 234,
        "source": 126,
        "factor": 1.30,
    },

    "P3": {
        "moved": 81,
        "pulse": 261,
        "source": 99,
        "factor": 1.45,
    },

    "P4": {
        "moved": 108,
        "pulse": 288,
        "source": 72,
        "factor": 1.60,
    },
}


PULSE_BEGIN = 600.0
PULSE_END = 900.0

SOURCE_BEGIN = 900.0
SOURCE_END = 1200.0


# =========================================================
# HELPERS
# =========================================================

def route_signature(
    vehicle,
):

    route_id = vehicle.attrib.get(
        "route"
    )


    if route_id is not None:

        return (
            "route_id:"
            + route_id
        )


    embedded = vehicle.find(
        "route"
    )


    if embedded is not None:

        return (
            "edges:"
            + embedded.attrib.get(
                "edges",
                "",
            )
        )


    return (
        "from:"
        + vehicle.attrib.get(
            "from",
            "",
        )
        + "|to:"
        + vehicle.attrib.get(
            "to",
            "",
        )
    )


def read_demand(
    file,
):

    root = (
        ET.parse(
            file
        )
        .getroot()
    )


    vehicles = list(
        root.findall(
            "vehicle"
        )
    )


    ids = {
        vehicle.attrib[
            "id"
        ]
        for vehicle
        in vehicles
    }


    routes = Counter(
        route_signature(
            vehicle
        )
        for vehicle
        in vehicles
    )


    departures = {
        vehicle.attrib[
            "id"
        ]:
            float(
                vehicle.attrib[
                    "depart"
                ]
            )

        for vehicle
        in vehicles
    }


    return {
        "vehicles":
            len(
                vehicles
            ),

        "ids":
            ids,

        "routes":
            routes,

        "departures":
            departures,

        "root":
            root,
    }


def window_vehicles(
    demand,
    begin_s,
    end_s,
):

    return {
        vehicle_id

        for (
            vehicle_id,
            depart,
        )
        in demand[
            "departures"
        ].items()

        if (
            begin_s
            <= depart
            < end_s
        )
    }


def window_route_set(
    demand,
    begin_s,
    end_s,
):

    root = demand[
        "root"
    ]


    result = set()


    for vehicle in root.findall(
        "vehicle"
    ):

        depart = float(
            vehicle.attrib[
                "depart"
            ]
        )


        if (
            begin_s
            <= depart
            < end_s
        ):

            result.add(
                route_signature(
                    vehicle
                )
            )


    return result


# =========================================================
# MAIN
# =========================================================

def main():

    baseline = read_demand(
        BASELINE_FILE
    )


    baseline_pulse = (
        window_vehicles(
            baseline,
            PULSE_BEGIN,
            PULSE_END,
        )
    )


    baseline_source = (
        window_vehicles(
            baseline,
            SOURCE_BEGIN,
            SOURCE_END,
        )
    )


    baseline_source_routes = (
        window_route_set(
            baseline,
            SOURCE_BEGIN,
            SOURCE_END,
        )
    )


    rows = []


    print()
    print("=" * 94)
    print(
        "GENSTRESS PULSE STRUCTURAL AUDIT"
    )
    print("=" * 94)


    for level in LEVELS:

        file = (
            PULSE_ROOT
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


        pulse = (
            window_vehicles(
                demand,
                PULSE_BEGIN,
                PULSE_END,
            )
        )


        source = (
            window_vehicles(
                demand,
                SOURCE_BEGIN,
                SOURCE_END,
            )
        )


        source_routes = (
            window_route_set(
                demand,
                SOURCE_BEGIN,
                SOURCE_END,
            )
        )


        # -------------------------------------------------
        # Vehicles whose depart changed relative to OD0
        # -------------------------------------------------

        changed_ids = {
            vehicle_id

            for vehicle_id
            in baseline[
                "ids"
            ]

            if (
                demand[
                    "departures"
                ][
                    vehicle_id
                ]
                !=
                baseline[
                    "departures"
                ][
                    vehicle_id
                ]
            )
        }


        ids_preserved = (
            demand[
                "ids"
            ]
            ==
            baseline[
                "ids"
            ]
        )


        route_counts_preserved = (
            demand[
                "routes"
            ]
            ==
            baseline[
                "routes"
            ]
        )


        active_route_set_preserved = (
            set(
                demand[
                    "routes"
                ]
            )
            ==
            set(
                baseline[
                    "routes"
                ]
            )
        )


        source_support_preserved = (
            source_routes
            ==
            baseline_source_routes
        )


        expected = EXPECTED[
            level
        ]


        moved_ok = (
            len(
                changed_ids
            )
            ==
            expected[
                "moved"
            ]
        )


        pulse_ok = (
            len(
                pulse
            )
            ==
            expected[
                "pulse"
            ]
        )


        source_ok = (
            len(
                source
            )
            ==
            expected[
                "source"
            ]
        )


        pulse_factor = (
            len(
                pulse
            )
            / len(
                baseline_pulse
            )
        )


        pulse_factor_ok = (
            abs(
                pulse_factor
                -
                expected[
                    "factor"
                ]
            )
            <= 1e-12
        )


        # -------------------------------------------------
        # Every modified vehicle must originate from the
        # original source window.
        # -------------------------------------------------

        moved_from_source_only = (
            changed_ids
            <= baseline_source
        )


        # -------------------------------------------------
        # Every changed vehicle must now be inside pulse.
        # -------------------------------------------------

        moved_into_pulse_only = (
            changed_ids
            <= pulse
        )


        rows.append(
            {
                "level":
                    level,

                "vehicles":
                    demand[
                        "vehicles"
                    ],

                "moved":
                    len(
                        changed_ids
                    ),

                "pulse_count":
                    len(
                        pulse
                    ),

                "source_count":
                    len(
                        source
                    ),

                "pulse_factor":
                    pulse_factor,

                "pulse_share_pct":
                    (
                        100.0
                        * len(
                            pulse
                        )
                        / demand[
                            "vehicles"
                        ]
                    ),

                "route_groups":
                    len(
                        demand[
                            "routes"
                        ]
                    ),

                "source_route_support":
                    len(
                        source_routes
                    ),

                "ids_preserved":
                    ids_preserved,

                "route_counts_preserved":
                    route_counts_preserved,

                "active_route_set_preserved":
                    active_route_set_preserved,

                "source_support_preserved":
                    source_support_preserved,

                "moved_ok":
                    moved_ok,

                "pulse_ok":
                    pulse_ok,

                "source_ok":
                    source_ok,

                "pulse_factor_ok":
                    pulse_factor_ok,

                "moved_from_source_only":
                    moved_from_source_only,

                "moved_into_pulse_only":
                    moved_into_pulse_only,
            }
        )


        print()
        print(
            level
        )

        print(
            f"Vehicles       : "
            f"{demand['vehicles']}"
        )

        print(
            f"Moved          : "
            f"{len(changed_ids)}"
        )

        print(
            f"Pulse          : "
            f"{len(pulse)}"
        )

        print(
            f"Source         : "
            f"{len(source)}"
        )

        print(
            f"Pulse factor   : "
            f"{pulse_factor:.2f}"
        )

        print(
            f"Route groups   : "
            f"{len(demand['routes'])}"
        )

        print(
            f"Source routes  : "
            f"{len(source_routes)}"
        )

        print(
            f"IDs same       : "
            f"{ids_preserved}"
        )

        print(
            f"Route counts   : "
            f"{route_counts_preserved}"
        )

        print(
            f"Source support : "
            f"{source_support_preserved}"
        )

        print(
            f"Moved source   : "
            f"{moved_from_source_only}"
        )

        print(
            f"Moved to pulse : "
            f"{moved_into_pulse_only}"
        )


    # =====================================================
    # DATAFRAME
    # =====================================================

    dataframe = pd.DataFrame(
        rows
    )


    SUMMARY_OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    dataframe.to_csv(
        SUMMARY_OUTPUT,
        index=False,
    )


    # =====================================================
    # HARD ASSERTIONS
    # =====================================================

    assert (
        dataframe[
            "vehicles"
        ]
        == 720
    ).all()


    assert (
        dataframe[
            "route_groups"
        ]
        == 62
    ).all()


    boolean_columns = [
        "ids_preserved",
        "route_counts_preserved",
        "active_route_set_preserved",
        "source_support_preserved",
        "moved_ok",
        "pulse_ok",
        "source_ok",
        "pulse_factor_ok",
        "moved_from_source_only",
        "moved_into_pulse_only",
    ]


    for column in boolean_columns:

        assert (
            dataframe[
                column
            ]
        ).all(), (
            f"Pulse audit failed: "
            f"{column}"
        )


    # =====================================================
    # MONOTONIC PULSE INTENSITY
    # =====================================================

    assert (
        dataframe[
            "pulse_count"
        ].tolist()
        ==
        [
            180,
            207,
            234,
            261,
            288,
        ]
    )


    assert (
        dataframe[
            "source_count"
        ].tolist()
        ==
        [
            180,
            153,
            126,
            99,
            72,
        ]
    )


    assert (
        dataframe[
            "moved"
        ].tolist()
        ==
        [
            0,
            27,
            54,
            81,
            108,
        ]
    )


    # =====================================================
    # FINAL REPORT
    # =====================================================

    print()
    print("=" * 106)
    print(
        "GENSTRESS PULSE AUDIT SUMMARY"
    )
    print("=" * 106)


    print()
    print(
        dataframe[
            [
                "level",
                "vehicles",
                "moved",
                "pulse_count",
                "source_count",
                "pulse_factor",
                "pulse_share_pct",
                "route_groups",
                "source_route_support",
                "ids_preserved",
                "route_counts_preserved",
                "source_support_preserved",
            ]
        ].to_string(
            index=False
        )
    )


    print()
    print(
        "ALL PULSE-STRESS STRUCTURAL "
        "CHECKS PASSED."
    )


    print()
    print(
        f"Summary: "
        f"{SUMMARY_OUTPUT}"
    )


if __name__ == "__main__":
    main()