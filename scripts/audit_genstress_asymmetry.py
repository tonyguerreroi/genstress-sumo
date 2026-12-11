from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


BASELINE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)


ASYMMETRY_ROOT = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "genstress_v1"
    / "asymmetry"
)


OUTPUT_FILE = (
    ROOT
    / "results"
    / "genstress_asymmetry_audit.csv"
)


OUTPUT_ROUTES = (
    ROOT
    / "results"
    / "genstress_asymmetry_route_audit.csv"
)


LEVELS = [
    "AW2",
    "AW1",
    "A0",
    "AE1",
    "AE2",
]


EXPECTED = {

    "AW2": {
        "EASTBOUND": 84,
        "WESTBOUND": 156,
        "OTHER": 480,
    },

    "AW1": {
        "EASTBOUND": 102,
        "WESTBOUND": 138,
        "OTHER": 480,
    },

    "A0": {
        "EASTBOUND": 120,
        "WESTBOUND": 120,
        "OTHER": 480,
    },

    "AE1": {
        "EASTBOUND": 138,
        "WESTBOUND": 102,
        "OTHER": 480,
    },

    "AE2": {
        "EASTBOUND": 156,
        "WESTBOUND": 84,
        "OTHER": 480,
    },
}


# =========================================================
# ROUTES
# =========================================================

def load_route_definitions(root):

    definitions = {}

    for route in root.findall(
        "route"
    ):

        route_id = route.attrib.get(
            "id"
        )

        edges = route.attrib.get(
            "edges",
            "",
        ).split()


        if (
            route_id is not None
            and edges
        ):

            definitions[
                route_id
            ] = edges


    return definitions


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
            ""
        )
        + "|to:"
        + vehicle.attrib.get(
            "to",
            ""
        )
    )


def vehicle_direction(
    vehicle,
    route_definitions,
):

    route_id = vehicle.attrib.get(
        "route"
    )


    if route_id is not None:

        edges = route_definitions[
            route_id
        ]

    else:

        embedded = vehicle.find(
            "route"
        )

        if embedded is not None:

            edges = embedded.attrib.get(
                "edges",
                "",
            ).split()

        else:

            edges = [
                vehicle.attrib.get(
                    "from",
                    "",
                )
            ]


    first_edge = edges[0]


    if first_edge == "W_J1":

        return "EASTBOUND"


    if first_edge == "E_J6":

        return "WESTBOUND"


    return "OTHER"


# =========================================================
# READ DEMAND
# =========================================================

def read_demand(file):

    root = ET.parse(
        file
    ).getroot()


    route_definitions = (
        load_route_definitions(
            root
        )
    )


    vehicles = root.findall(
        "vehicle"
    )


    directions = Counter()

    routes = Counter()

    routes_by_direction = {
        "EASTBOUND": Counter(),
        "WESTBOUND": Counter(),
        "OTHER": Counter(),
    }


    departures = []


    for vehicle in vehicles:

        direction = (
            vehicle_direction(
                vehicle,
                route_definitions,
            )
        )


        signature = (
            route_signature(
                vehicle
            )
        )


        directions[
            direction
        ] += 1


        routes[
            signature
        ] += 1


        routes_by_direction[
            direction
        ][
            signature
        ] += 1


        departures.append(
            float(
                vehicle.attrib.get(
                    "depart",
                    0.0,
                )
            )
        )


    return {

        "count":
            len(vehicles),

        "directions":
            directions,

        "routes":
            routes,

        "routes_by_direction":
            routes_by_direction,

        "departures":
            np.asarray(
                departures,
                dtype=float,
            ),
    }


# =========================================================
# TVD
# =========================================================

def normalized(counter):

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
        for key in keys
    )


# =========================================================
# MAIN
# =========================================================

def main():

    baseline = read_demand(
        BASELINE_FILE
    )


    baseline_departures = np.sort(
        baseline[
            "departures"
        ]
    )


    baseline_route_set = set(
        baseline[
            "routes"
        ]
    )


    rows = []
    route_rows = []


    for level in LEVELS:

        file = (
            ASYMMETRY_ROOT
            / level
            / (
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )


        assert file.exists(), (
            f"Missing {file}"
        )


        demand = read_demand(
            file
        )


        e = demand[
            "directions"
        ][
            "EASTBOUND"
        ]


        w = demand[
            "directions"
        ][
            "WESTBOUND"
        ]


        other = demand[
            "directions"
        ][
            "OTHER"
        ]


        arterial = (
            e
            + w
        )


        east_share = (
            e / arterial
        )


        west_share = (
            w / arterial
        )


        asymmetry_index = (
            (e - w)
            / arterial
        )


        # -------------------------------------------------
        # Exact departure-time multiset comparison
        # -------------------------------------------------

        departures_equal = (
            len(
                demand[
                    "departures"
                ]
            )
            ==
            len(
                baseline_departures
            )

            and

            np.array_equal(
                np.sort(
                    demand[
                        "departures"
                    ]
                ),
                baseline_departures,
            )
        )


        # -------------------------------------------------
        # Active route set
        # -------------------------------------------------

        route_set = set(
            demand[
                "routes"
            ]
        )


        same_route_set = (
            route_set
            ==
            baseline_route_set
        )


        # -------------------------------------------------
        # Within-direction composition
        # -------------------------------------------------

        east_route_tvd = tvd(
            baseline[
                "routes_by_direction"
            ][
                "EASTBOUND"
            ],

            demand[
                "routes_by_direction"
            ][
                "EASTBOUND"
            ],
        )


        west_route_tvd = tvd(
            baseline[
                "routes_by_direction"
            ][
                "WESTBOUND"
            ],

            demand[
                "routes_by_direction"
            ][
                "WESTBOUND"
            ],
        )


        other_route_tvd = tvd(
            baseline[
                "routes_by_direction"
            ][
                "OTHER"
            ],

            demand[
                "routes_by_direction"
            ][
                "OTHER"
            ],
        )


        rows.append(
            {
                "level":
                    level,

                "vehicles":
                    demand[
                        "count"
                    ],

                "eastbound":
                    e,

                "westbound":
                    w,

                "other":
                    other,

                "arterial_total":
                    arterial,

                "east_share":
                    east_share,

                "west_share":
                    west_share,

                "asymmetry_index":
                    asymmetry_index,

                "departure_multiset_equal":
                    departures_equal,

                "same_route_set":
                    same_route_set,

                "east_route_tvd":
                    east_route_tvd,

                "west_route_tvd":
                    west_route_tvd,

                "other_route_tvd":
                    other_route_tvd,
            }
        )


        # -------------------------------------------------
        # Route-level diagnostic
        # -------------------------------------------------

        all_routes = sorted(
            baseline_route_set
            | route_set
        )


        for route in all_routes:

            route_rows.append(
                {
                    "level":
                        level,

                    "route":
                        route,

                    "baseline_count":
                        baseline[
                            "routes"
                        ].get(
                            route,
                            0,
                        ),

                    "stressed_count":
                        demand[
                            "routes"
                        ].get(
                            route,
                            0,
                        ),
                }
            )


        print()
        print(level)

        print(
            f"Vehicles       : "
            f"{demand['count']}"
        )

        print(
            f"Eastbound      : {e}"
        )

        print(
            f"Westbound      : {w}"
        )

        print(
            f"Other          : {other}"
        )

        print(
            f"Arterial total : "
            f"{arterial}"
        )

        print(
            f"E share        : "
            f"{100*east_share:.1f}%"
        )

        print(
            f"W share        : "
            f"{100*west_share:.1f}%"
        )

        print(
            f"Asymmetry idx  : "
            f"{asymmetry_index:+.3f}"
        )

        print(
            f"Departures same: "
            f"{departures_equal}"
        )

        print(
            f"Same route set : "
            f"{same_route_set}"
        )

        print(
            f"E route TVD    : "
            f"{east_route_tvd:.6f}"
        )

        print(
            f"W route TVD    : "
            f"{west_route_tvd:.6f}"
        )

        print(
            f"Other TVD      : "
            f"{other_route_tvd:.6f}"
        )


    df = pd.DataFrame(
        rows
    )


    routes_df = pd.DataFrame(
        route_rows
    )


    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    df.to_csv(
        OUTPUT_FILE,
        index=False,
    )


    routes_df.to_csv(
        OUTPUT_ROUTES,
        index=False,
    )


    # =====================================================
    # HARD INVARIANTS
    # =====================================================

    assert (
        df[
            "vehicles"
        ]
        == 720
    ).all()


    assert (
        df[
            "other"
        ]
        == 480
    ).all()


    assert (
        df[
            "arterial_total"
        ]
        == 240
    ).all()


    assert (
        df[
            "departure_multiset_equal"
        ]
    ).all()


    assert (
        df[
            "same_route_set"
        ]
    ).all()


    # -----------------------------------------------------
    # Exact expected directional counts
    # -----------------------------------------------------

    for _, row in df.iterrows():

        expected = EXPECTED[
            row[
                "level"
            ]
        ]


        assert (
            row[
                "eastbound"
            ]
            ==
            expected[
                "EASTBOUND"
            ]
        )


        assert (
            row[
                "westbound"
            ]
            ==
            expected[
                "WESTBOUND"
            ]
        )


        assert (
            row[
                "other"
            ]
            ==
            expected[
                "OTHER"
            ]
        )


    # -----------------------------------------------------
    # OTHER must be completely unchanged
    # -----------------------------------------------------

    assert np.allclose(
        df[
            "other_route_tvd"
        ],
        0.0,
        atol=1e-12,
        rtol=0.0,
    )


    print()
    print("=" * 92)
    print(
        "GENSTRESS ASYMMETRY STRUCTURAL AUDIT"
    )
    print("=" * 92)


    display = df.copy()


    display[
        "east_share_pct"
    ] = (
        100.0
        * display[
            "east_share"
        ]
    )


    display[
        "west_share_pct"
    ] = (
        100.0
        * display[
            "west_share"
        ]
    )


    print()
    print(
        display[
            [
                "level",
                "vehicles",
                "eastbound",
                "westbound",
                "other",
                "east_share_pct",
                "west_share_pct",
                "asymmetry_index",
                "departure_multiset_equal",
                "same_route_set",
                "east_route_tvd",
                "west_route_tvd",
                "other_route_tvd",
            ]
        ].to_string(
            index=False
        )
    )


    print()
    print(
        f"Summary: {OUTPUT_FILE}"
    )

    print(
        f"Routes : {OUTPUT_ROUTES}"
    )


if __name__ == "__main__":
    main()