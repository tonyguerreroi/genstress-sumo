from collections import defaultdict
from pathlib import Path
import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

CALIBRATION_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "calibration"
    / "fixedtime"
    / "offsets"
)

RUNS_DIR = (
    CALIBRATION_DIR
    / "holdout_runs"
)

MANIFEST_FILE = (
    CALIBRATION_DIR
    / "offset_candidates.json"
)


DETAIL_FILE = (
    ROOT
    / "results"
    / "fixedtime_holdout_runs.csv"
)

SUMMARY_FILE = (
    ROOT
    / "results"
    / "fixedtime_holdout_summary.csv"
)

SELECTION_FILE = (
    ROOT
    / "results"
    / "fixedtime_holdout_validation.json"
)


EXPECTED_VEHICLES = 720


def origin_group(vehicle_id):

    origin = (
        vehicle_id
        .split("_")[1]
    )

    if origin == "W":
        return "WEST"

    if origin == "E":
        return "EAST"

    if origin.startswith("N"):
        return "NORTH"

    if origin.startswith("S"):
        return "SOUTH"

    return "UNKNOWN"


def p95(values):

    return float(
        np.percentile(
            values,
            95,
        )
    )


def parse_tripinfo(file):

    root = ET.parse(
        file
    ).getroot()

    trips = root.findall(
        "tripinfo"
    )


    time_loss = [
        float(
            trip.attrib["timeLoss"]
        )
        for trip in trips
    ]

    waiting = [
        float(
            trip.attrib["waitingTime"]
        )
        for trip in trips
    ]


    groups = defaultdict(list)


    for trip in trips:

        group = origin_group(
            trip.attrib["id"]
        )

        groups[group].append(
            trip
        )


    result = {
        "completed":
            len(trips),

        "mean_time_loss":
            float(
                np.mean(time_loss)
            ),

        "p95_time_loss":
            p95(time_loss),

        "mean_waiting":
            float(
                np.mean(waiting)
            ),

        "p95_waiting":
            p95(waiting),
    }


    for group in [
        "WEST",
        "EAST",
        "NORTH",
        "SOUTH",
    ]:

        group_trips = groups[
            group
        ]

        group_waiting = [
            float(
                trip.attrib[
                    "waitingTime"
                ]
            )
            for trip in group_trips
        ]

        group_loss = [
            float(
                trip.attrib[
                    "timeLoss"
                ]
            )
            for trip in group_trips
        ]


        result[
            f"{group.lower()}_"
            "mean_waiting"
        ] = float(
            np.mean(
                group_waiting
            )
        )


        result[
            f"{group.lower()}_"
            "p95_waiting"
        ] = p95(
            group_waiting
        )


        result[
            f"{group.lower()}_"
            "mean_time_loss"
        ] = float(
            np.mean(
                group_loss
            )
        )


    return result


def parse_final_state(file):

    root = ET.parse(
        file
    ).getroot()

    last = (
        root.findall("step")[-1]
    )


    return {
        "running":
            int(
                float(
                    last.attrib.get(
                        "running",
                        0,
                    )
                )
            ),

        "waiting":
            int(
                float(
                    last.attrib.get(
                        "waiting",
                        0,
                    )
                )
            ),
    }


def parse_teleports(file):

    root = ET.parse(
        file
    ).getroot()

    element = root.find(
        "teleports"
    )

    if element is None:
        return 0

    return int(
        float(
            element.attrib.get(
                "total",
                0,
            )
        )
    )


def main():

    with MANIFEST_FILE.open(
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)


    rows = []


    for candidate in (
        manifest["candidates"]
    ):

        candidate_id = (
            candidate["candidate"]
        )

        strategy = (
            candidate["strategy"]
        )


        candidate_dir = (
            RUNS_DIR
            / candidate_id
        )


        for seed_dir in sorted(
            candidate_dir.glob(
                "seed_*"
            )
        ):

            seed = int(
                seed_dir.name.split(
                    "_"
                )[1]
            )


            trip = parse_tripinfo(
                seed_dir
                / "tripinfo.xml"
            )

            final = parse_final_state(
                seed_dir
                / "summary.xml"
            )

            teleports = parse_teleports(
                seed_dir
                / "statistics.xml"
            )


            valid = (
                trip["completed"]
                == EXPECTED_VEHICLES

                and final["running"]
                == 0

                and final["waiting"]
                == 0

                and teleports
                == 0
            )


            rows.append(
                {
                    "candidate":
                        candidate_id,

                    "strategy":
                        strategy,

                    "seed":
                        seed,

                    **trip,

                    **final,

                    "teleports":
                        teleports,

                    "valid":
                        valid,
                }
            )


    df = pd.DataFrame(
        rows
    )


    DETAIL_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    df.to_csv(
        DETAIL_FILE,
        index=False,
    )


    summary = (
        df.groupby(
            [
                "candidate",
                "strategy",
            ]
        )
        .agg(
            valid_runs=(
                "valid",
                "sum",
            ),

            mean_time_loss=(
                "mean_time_loss",
                "mean",
            ),

            mean_p95_time_loss=(
                "p95_time_loss",
                "mean",
            ),

            mean_p95_waiting=(
                "p95_waiting",
                "mean",
            ),

            west_mean_waiting=(
                "west_mean_waiting",
                "mean",
            ),

            east_mean_waiting=(
                "east_mean_waiting",
                "mean",
            ),

            north_mean_waiting=(
                "north_mean_waiting",
                "mean",
            ),

            south_mean_waiting=(
                "south_mean_waiting",
                "mean",
            ),
        )
        .reset_index()
    )


    valid = summary[
        summary["valid_runs"]
        == 10
    ].copy()


    if valid.empty:

        raise RuntimeError(
            "No offset candidate "
            "passed all runs."
        )


    valid = (
        valid
        .sort_values(
            by=[
                "mean_time_loss",
                "mean_p95_time_loss",
                "mean_p95_waiting",
            ]
        )
        .reset_index(
            drop=True
        )
    )


    valid["rank"] = (
        valid.index + 1
    )


    valid.to_csv(
        SUMMARY_FILE,
        index=False,
    )


    winner = (
        valid.iloc[0]
        .to_dict()
    )


    selection = {
        "selection_rule": [
            "valid in all calibration seeds",
            "minimum mean_time_loss",
            "minimum mean_p95_time_loss",
            "minimum mean_p95_waiting",
        ],

        "winner":
            winner,
    }


    with SELECTION_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            selection,
            file,
            indent=4,
        )


    print()
    print("=" * 100)
    print(
        "FIXED-TIME HOLDOUT "
        "CALIBRATION RESULTS"
    )
    print("=" * 100)


    columns = [
        "rank",
        "strategy",
        "mean_time_loss",
        "mean_p95_time_loss",
        "mean_p95_waiting",
        "west_mean_waiting",
        "east_mean_waiting",
        "north_mean_waiting",
        "south_mean_waiting",
        "valid_runs",
    ]


    print(
        valid[
            columns
        ].to_string(
            index=False
        )
    )


    print()
    print("=" * 100)

    print(
        "HOLDOUT RANKING "
        "(DIAGNOSTIC ONLY):"
    )

    print(
        winner["strategy"]
    )


if __name__ == "__main__":
    main()