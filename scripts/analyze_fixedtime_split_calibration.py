from pathlib import Path
import csv
import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]

CALIBRATION_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "calibration"
    / "fixedtime"
)

RUNS_DIR = (
    CALIBRATION_DIR
    / "runs"
)

MANIFEST_FILE = (
    CALIBRATION_DIR
    / "split_candidates.json"
)

RESULT_DETAIL = (
    ROOT
    / "results"
    / "fixedtime_split_runs.csv"
)

RESULT_SUMMARY = (
    ROOT
    / "results"
    / "fixedtime_split_summary.csv"
)

RESULT_JSON = (
    ROOT
    / "results"
    / "fixedtime_split_selection.json"
)


EXPECTED_VEHICLES = 720


# =========================================================
# HELPERS
# =========================================================

def percentile(values, p):

    if not values:
        return float("nan")

    return float(
        np.percentile(
            values,
            p,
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


    return {
        "completed":
            len(trips),

        "mean_time_loss":
            float(
                np.mean(time_loss)
            ),

        "p95_time_loss":
            percentile(
                time_loss,
                95,
            ),

        "mean_waiting":
            float(
                np.mean(waiting)
            ),

        "p95_waiting":
            percentile(
                waiting,
                95,
            ),
    }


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

        "ended":
            int(
                float(
                    last.attrib.get(
                        "ended",
                        0,
                    )
                )
            ),
    }


def parse_teleports(file):

    root = ET.parse(
        file
    ).getroot()

    teleports = root.find(
        "teleports"
    )

    if teleports is None:
        return 0

    return int(
        float(
            teleports.attrib.get(
                "total",
                0,
            )
        )
    )


# =========================================================
# MAIN
# =========================================================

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

                    "ew_green_s":
                        candidate[
                            "ew_green_s"
                        ],

                    "ns_green_s":
                        candidate[
                            "ns_green_s"
                        ],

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


    RESULT_DETAIL.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    df.to_csv(
        RESULT_DETAIL,
        index=False,
    )


    summary = (
        df.groupby(
            [
                "candidate",
                "ew_green_s",
                "ns_green_s",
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

            std_time_loss=(
                "mean_time_loss",
                "std",
            ),

            mean_p95_time_loss=(
                "p95_time_loss",
                "mean",
            ),

            mean_waiting=(
                "mean_waiting",
                "mean",
            ),

            mean_p95_waiting=(
                "p95_waiting",
                "mean",
            ),

            max_teleports=(
                "teleports",
                "max",
            ),
        )
        .reset_index()
    )


    # Only candidates valid in all five runs

    valid_summary = summary[
        summary["valid_runs"]
        == 5
    ].copy()


    if valid_summary.empty:

        raise RuntimeError(
            "No candidate passed "
            "all five calibration seeds."
        )


    # Frozen lexicographic rule

    valid_summary = (
        valid_summary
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


    valid_summary[
        "rank"
    ] = (
        valid_summary.index
        + 1
    )


    valid_summary.to_csv(
        RESULT_SUMMARY,
        index=False,
    )


    winner = (
        valid_summary
        .iloc[0]
        .to_dict()
    )


    selection = {
        "selection_rule": [
            "valid in all calibration seeds",
            "minimize mean_time_loss",
            "minimize mean_p95_time_loss",
            "minimize mean_p95_waiting",
        ],

        "calibration_seeds": [
            17,
            29,
            43,
            71,
            97,
        ],

        "winner":
            winner,
    }


    with RESULT_JSON.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            selection,
            file,
            indent=4,
        )


    print()
    print("=" * 85)
    print(
        "FIXED-TIME SPLIT CALIBRATION RESULTS"
    )
    print("=" * 85)

    columns = [
        "rank",
        "candidate",
        "ew_green_s",
        "ns_green_s",
        "mean_time_loss",
        "mean_p95_time_loss",
        "mean_p95_waiting",
        "valid_runs",
    ]

    print(
        valid_summary[
            columns
        ].to_string(
            index=False
        )
    )


    print()
    print("=" * 85)

    print(
        "SELECTED SPLIT:"
    )

    print(
        winner["candidate"]
    )

    print(
        f"EW green = "
        f"{winner['ew_green_s']} s"
    )

    print(
        f"NS green = "
        f"{winner['ns_green_s']} s"
    )


    print()
    print(
        f"Detailed results: "
        f"{RESULT_DETAIL}"
    )

    print(
        f"Summary: "
        f"{RESULT_SUMMARY}"
    )

    print(
        f"Selection: "
        f"{RESULT_JSON}"
    )


if __name__ == "__main__":
    main()