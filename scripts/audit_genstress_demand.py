from collections import Counter
from pathlib import Path
import json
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


DEMAND_ROOT = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "genstress_v1"
    / "demand"
)


OUTPUT_SUMMARY = (
    ROOT
    / "results"
    / "genstress_demand_audit_summary.csv"
)


OUTPUT_ROUTES = (
    ROOT
    / "results"
    / "genstress_demand_route_audit.csv"
)


LEVELS = [
    "D0",
    "D1",
    "D2",
    "D3",
    "D4",
]


EXPECTED_COUNTS = {
    "D0": 720,
    "D1": 828,
    "D2": 936,
    "D3": 1044,
    "D4": 1152,
}


def route_signature(vehicle):

    route_id = vehicle.attrib.get(
        "route"
    )

    if route_id is not None:

        return (
            "route_id:"
            + route_id
        )


    route = vehicle.find(
        "route"
    )


    if route is not None:

        return (
            "edges:"
            + route.attrib.get(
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


def read_demand(file):

    root = ET.parse(
        file
    ).getroot()


    vehicles = root.findall(
        "vehicle"
    )


    if not vehicles:

        raise RuntimeError(
            f"No vehicles found in {file}"
        )


    routes = Counter(
        route_signature(
            vehicle
        )
        for vehicle
        in vehicles
    )


    departures = np.asarray(
        [
            float(
                vehicle.attrib.get(
                    "depart",
                    0.0,
                )
            )
            for vehicle
            in vehicles
        ],
        dtype=float,
    )


    return {
        "count":
            len(vehicles),

        "routes":
            routes,

        "departures":
            departures,
    }


def normalized_distribution(
    counter,
):

    total = sum(
        counter.values()
    )


    return {
        key:
            value / total

        for key, value
        in counter.items()
    }


def total_variation_distance(
    distribution_a,
    distribution_b,
):

    keys = (
        set(distribution_a)
        | set(distribution_b)
    )


    return 0.5 * sum(
        abs(
            distribution_a.get(
                key,
                0.0,
            )
            -
            distribution_b.get(
                key,
                0.0,
            )
        )
        for key in keys
    )


def temporal_profile(
    departures,
    *,
    bin_size_s=300.0,
    end_s=2400.0,
):

    bins = np.arange(
        0.0,
        end_s + bin_size_s,
        bin_size_s,
    )


    counts, _ = np.histogram(
        departures,
        bins=bins,
    )


    proportions = (
        counts
        / counts.sum()
    )


    return counts, proportions


def main():

    baseline = read_demand(
        BASELINE_FILE
    )


    baseline_routes = (
        normalized_distribution(
            baseline[
                "routes"
            ]
        )
    )


    (
        baseline_time_counts,
        baseline_time_profile,
    ) = temporal_profile(
        baseline[
            "departures"
        ]
    )


    summary_rows = []
    route_rows = []


    for level in LEVELS:

        file = (
            DEMAND_ROOT
            / level
            / f"demand_{level.lower()}.rou.xml"
        )


        manifest_file = (
            DEMAND_ROOT
            / level
            / "manifest.json"
        )


        assert file.exists(), (
            f"Missing {file}"
        )

        assert manifest_file.exists(), (
            f"Missing {manifest_file}"
        )


        stressed = read_demand(
            file
        )


        stressed_routes = (
            normalized_distribution(
                stressed[
                    "routes"
                ]
            )
        )


        (
            time_counts,
            time_profile,
        ) = temporal_profile(
            stressed[
                "departures"
            ]
        )


        route_tvd = (
            total_variation_distance(
                baseline_routes,
                stressed_routes,
            )
        )


        temporal_tvd = float(
            0.5
            * np.abs(
                baseline_time_profile
                - time_profile
            ).sum()
        )


        same_route_set = (
            set(
                stressed[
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


        summary_rows.append(
            {
                "level":
                    level,

                "vehicles":
                    stressed[
                        "count"
                    ],

                "expected":
                    EXPECTED_COUNTS[
                        level
                    ],

                "route_groups":
                    len(
                        stressed[
                            "routes"
                        ]
                    ),

                "same_route_set":
                    same_route_set,

                "route_tvd":
                    route_tvd,

                "temporal_tvd":
                    temporal_tvd,

                "depart_mean_s":
                    float(
                        np.mean(
                            stressed[
                                "departures"
                            ]
                        )
                    ),

                "depart_p50_s":
                    float(
                        np.percentile(
                            stressed[
                                "departures"
                            ],
                            50,
                        )
                    ),

                "depart_p95_s":
                    float(
                        np.percentile(
                            stressed[
                                "departures"
                            ],
                            95,
                        )
                    ),
            }
        )


        for route in sorted(
            baseline[
                "routes"
            ]
        ):

            baseline_count = (
                baseline[
                    "routes"
                ][
                    route
                ]
            )


            stressed_count = (
                stressed[
                    "routes"
                ].get(
                    route,
                    0,
                )
            )


            baseline_share = (
                baseline_count
                / baseline[
                    "count"
                ]
            )


            stressed_share = (
                stressed_count
                / stressed[
                    "count"
                ]
            )


            route_rows.append(
                {
                    "level":
                        level,

                    "route":
                        route,

                    "baseline_count":
                        baseline_count,

                    "stressed_count":
                        stressed_count,

                    "baseline_share":
                        baseline_share,

                    "stressed_share":
                        stressed_share,

                    "share_error":
                        (
                            stressed_share
                            - baseline_share
                        ),
                }
            )


        print()
        print(
            f"{level}"
        )

        print(
            f"Vehicles       : "
            f"{stressed['count']}"
        )

        print(
            f"Route groups   : "
            f"{len(stressed['routes'])}"
        )

        print(
            f"Same route set : "
            f"{same_route_set}"
        )

        print(
            f"Route TVD      : "
            f"{route_tvd:.6f}"
        )

        print(
            f"Temporal TVD   : "
            f"{temporal_tvd:.6f}"
        )


    summary = pd.DataFrame(
        summary_rows
    )


    routes = pd.DataFrame(
        route_rows
    )


    OUTPUT_SUMMARY.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    summary.to_csv(
        OUTPUT_SUMMARY,
        index=False,
    )


    routes.to_csv(
        OUTPUT_ROUTES,
        index=False,
    )


    # =====================================================
    # HARD VALIDATION
    # =====================================================

    assert (
        summary[
            "vehicles"
        ].tolist()
        ==
        [
            EXPECTED_COUNTS[
                level
            ]
            for level
            in LEVELS
        ]
    )


    assert (
        summary[
            "same_route_set"
        ]
    ).all()


    assert (
        summary[
            "route_groups"
        ]
        ==
        len(
            baseline[
                "routes"
            ]
        )
    ).all()


    # D0 must reproduce baseline distribution exactly.

    d0 = summary[
        summary[
            "level"
        ]
        == "D0"
    ].iloc[0]


    assert (
        d0[
            "route_tvd"
        ]
        <= 1e-12
    )


    assert (
        d0[
            "temporal_tvd"
        ]
        <= 1e-12
    )


    print()
    print("=" * 80)
    print(
        "GENSTRESS DEMAND STRUCTURAL AUDIT"
    )
    print("=" * 80)


    print()
    print(
        summary.to_string(
            index=False
        )
    )


    print()
    print(
        f"Summary : {OUTPUT_SUMMARY}"
    )

    print(
        f"Routes  : {OUTPUT_ROUTES}"
    )


if __name__ == "__main__":
    main()