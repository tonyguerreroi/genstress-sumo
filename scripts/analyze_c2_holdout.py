from collections import defaultdict
from pathlib import Path
import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "c2_maxpressure"
    / "holdout"
)


MANIFEST_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "e2_manifest.json"
)


RESULT_RUNS = (
    ROOT
    / "results"
    / "c2_maxpressure_holdout_runs.csv"
)


RESULT_SUMMARY = (
    ROOT
    / "results"
    / "c2_maxpressure_holdout_summary.json"
)


SEEDS = [
    11,
    13,
    19,
    23,
    31,
    37,
    41,
    53,
    59,
    61,
]


EXPECTED_VEHICLES = 720


def p95(
    values,
):

    if not values:
        return float("nan")

    return float(
        np.percentile(
            values,
            95,
        )
    )


def parse_tripinfo(
    file,
):

    root = ET.parse(
        file
    ).getroot()


    trips = root.findall(
        "tripinfo"
    )


    completed = [
        trip
        for trip in trips
        if float(
            trip.attrib.get(
                "arrival",
                "-1",
            )
        ) >= 0
    ]


    unfinished = (
        len(trips)
        - len(completed)
    )


    durations = [
        float(
            trip.attrib[
                "duration"
            ]
        )
        for trip in completed
    ]


    waiting = [
        float(
            trip.attrib[
                "waitingTime"
            ]
        )
        for trip in completed
    ]


    time_loss = [
        float(
            trip.attrib[
                "timeLoss"
            ]
        )
        for trip in completed
    ]


    depart_delay = [
        float(
            trip.attrib[
                "departDelay"
            ]
        )
        for trip in completed
    ]


    return {
        "tripinfo_count":
            len(trips),

        "completed":
            len(completed),

        "unfinished":
            unfinished,

        "completion_rate":
            len(completed)
            / EXPECTED_VEHICLES,

        "mean_duration":
            float(
                np.mean(
                    durations
                )
            ),

        "p95_duration":
            p95(
                durations
            ),

        "mean_waiting":
            float(
                np.mean(
                    waiting
                )
            ),

        "p95_waiting":
            p95(
                waiting
            ),

        "mean_time_loss":
            float(
                np.mean(
                    time_loss
                )
            ),

        "p95_time_loss":
            p95(
                time_loss
            ),

        "mean_depart_delay":
            float(
                np.mean(
                    depart_delay
                )
            ),
    }


def parse_summary(
    file,
):

    root = ET.parse(
        file
    ).getroot()


    last = (
        root.findall(
            "step"
        )[-1]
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

        "waiting_final":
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


def parse_statistics(
    file,
):

    root = ET.parse(
        file
    ).getroot()


    teleports = (
        root.find(
            "teleports"
        )
    )


    safety = (
        root.find(
            "safety"
        )
    )


    vehicle_stats = (
        root.find(
            "vehicleTripStatistics"
        )
    )


    return {
        "teleports":
            int(
                float(
                    teleports.attrib.get(
                        "total",
                        0,
                    )
                )
            )
            if teleports is not None
            else 0,

        "collisions":
            int(
                float(
                    safety.attrib.get(
                        "collisions",
                        0,
                    )
                )
            )
            if safety is not None
            else 0,

        "stat_duration":
            float(
                vehicle_stats.attrib.get(
                    "duration",
                    "nan",
                )
            )
            if vehicle_stats is not None
            else float("nan"),

        "stat_time_loss":
            float(
                vehicle_stats.attrib.get(
                    "timeLoss",
                    "nan",
                )
            )
            if vehicle_stats is not None
            else float("nan"),
    }


def parse_decisions(
    file,
):

    df = pd.read_csv(
        file
    )


    switched = df[
        df["switched"] == True
    ]


    reason_counts = (
        df["reason"]
        .value_counts()
        .to_dict()
    )


    return {
        "decisions":
            len(df),

        "switches":
            len(switched),

        "switches_pressure":
            int(
                (
                    switched["reason"]
                    == "pressure"
                ).sum()
            ),

        "switches_max_green":
            int(
                (
                    switched["reason"]
                    == "max_green"
                ).sum()
            ),

        "minimum_switch_green":
            float(
                switched[
                    "green_elapsed_s"
                ].min()
            )
            if len(switched)
            else float("nan"),

        "maximum_decision_green":
            float(
                df[
                    "green_elapsed_s"
                ].max()
            ),

        "reason_min_green":
            int(
                reason_counts.get(
                    "min_green",
                    0,
                )
            ),

        "reason_keep":
            int(
                reason_counts.get(
                    "keep",
                    0,
                )
            ),
    }


def parse_e2(
    file,
    detector_manifest,
):

    detector_info = {
        detector["id"]:
            detector

        for detector
        in detector_manifest[
            "detectors"
        ]
    }


    root = ET.parse(
        file
    ).getroot()


    aggregated = defaultdict(
        lambda: 0.0
    )


    max_jam_m = 0.0


    for interval in root.findall(
        "interval"
    ):

        detector_id = (
            interval.attrib[
                "id"
            ]
        )


        approach = (
            detector_info[
                detector_id
            ][
                "approach"
            ]
        )


        begin = float(
            interval.attrib[
                "begin"
            ]
        )


        aggregated[
            (
                begin,
                approach,
            )
        ] += float(
            interval.attrib[
                "meanMaxJamLengthInVehicles"
            ]
        )


        max_jam_m = max(
            max_jam_m,

            float(
                interval.attrib[
                    "maxJamLengthInMeters"
                ]
            ),
        )


    queue_values = list(
        aggregated.values()
    )


    return {
        "mean_queue":
            float(
                np.mean(
                    queue_values
                )
            ),

        "p95_queue":
            p95(
                queue_values
            ),

        "max_queue":
            float(
                np.max(
                    queue_values
                )
            ),

        "max_jam_m":
            max_jam_m,
    }


def main():

    with MANIFEST_FILE.open(
        encoding="utf-8"
    ) as file:

        detector_manifest = (
            json.load(
                file
            )
        )


    rows = []


    for seed in SEEDS:

        run_dir = (
            RUNS_DIR
            / f"seed_{seed}"
        )


        trip = parse_tripinfo(
            run_dir
            / "tripinfo.xml"
        )


        final = parse_summary(
            run_dir
            / "summary.xml"
        )


        stats = parse_statistics(
            run_dir
            / "statistics.xml"
        )


        decisions = parse_decisions(
            run_dir
            / "decisions.csv"
        )


        queues = parse_e2(
            run_dir
            / "e2.xml",

            detector_manifest,
        )


        valid = (
            trip["completed"]
            == EXPECTED_VEHICLES

            and trip[
                "unfinished"
            ]
            == 0

            and final["running"]
            == 0

            and final[
                "waiting_final"
            ]
            == 0

            and stats[
                "teleports"
            ]
            == 0

            and stats[
                "collisions"
            ]
            == 0

            and decisions[
                "minimum_switch_green"
            ]
            >= 10.0 - 1e-9

            and decisions[
                "maximum_decision_green"
            ]
            <= 60.0 + 1e-9
        )


        rows.append(
            {
                "seed":
                    seed,

                **trip,

                **final,

                **stats,

                **decisions,

                **queues,

                "valid":
                    valid,
            }
        )


    df = pd.DataFrame(
        rows
    )


    RESULT_RUNS.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    df.to_csv(
        RESULT_RUNS,
        index=False,
    )


    numeric_summary = {}


    for column in [
        "mean_duration",
        "p95_duration",
        "mean_waiting",
        "p95_waiting",
        "mean_time_loss",
        "p95_time_loss",
        "mean_depart_delay",
        "mean_queue",
        "p95_queue",
        "max_queue",
        "max_jam_m",
        "switches",
        "switches_pressure",
        "switches_max_green",
    ]:

        numeric_summary[
            column
        ] = {
            "mean":
                float(
                    df[column]
                    .mean()
                ),

            "std":
                float(
                    df[column]
                    .std()
                ),

            "min":
                float(
                    df[column]
                    .min()
                ),

            "max":
                float(
                    df[column]
                    .max()
                ),
        }


    result = {
        "experiment":
            "C2_MAXPRESSURE_OD0_HOLDOUT",

        "controller":
            "C2_MAXPRESSURE_v1",

        "seeds":
            SEEDS,

        "valid_runs":
            int(
                df["valid"].sum()
            ),

        "total_runs":
            len(df),

        "metrics":
            numeric_summary,
    }


    with RESULT_SUMMARY.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            indent=4,
        )


    print()
    print("=" * 95)
    print(
        "C2 MAXPRESSURE / OD0 "
        "HOLDOUT RESULTS"
    )
    print("=" * 95)


    print(
        df[
            [
                "seed",
                "mean_time_loss",
                "p95_time_loss",
                "mean_waiting",
                "p95_waiting",
                "mean_queue",
                "p95_queue",
                "max_queue",
                "switches",
                "valid",
            ]
        ].to_string(
            index=False
        )
    )


    print()
    print(
        f"Valid runs: "
        f"{int(df['valid'].sum())}"
        f"/{len(df)}"
    )


    print()
    print(
        "MEAN ACROSS HOLDOUT SEEDS"
    )

    print("-" * 60)


    for metric in [
        "mean_time_loss",
        "p95_time_loss",
        "mean_waiting",
        "p95_waiting",
        "mean_queue",
        "p95_queue",
        "max_queue",
    ]:

        print(
            f"{metric:20s}: "
            f"{df[metric].mean():.3f}"
        )


    print()
    print(
        f"Runs CSV : "
        f"{RESULT_RUNS}"
    )

    print(
        f"Summary  : "
        f"{RESULT_SUMMARY}"
    )


if __name__ == "__main__":
    main()