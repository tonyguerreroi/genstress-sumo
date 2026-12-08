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
    / "c2_persistence"
    / "development"
)


RESULT_RUNS = (
    ROOT
    / "results"
    / "c2_persistence_runs.csv"
)


RESULT_SUMMARY = (
    ROOT
    / "results"
    / "c2_persistence_summary.csv"
)


RESULT_SELECTION = (
    ROOT
    / "results"
    / "c2_persistence_selection.json"
)


SEEDS = [
    17,
    29,
    43,
    71,
    97,
]


CANDIDATES = {
    "MP10": 10.0,
    "MP15": 15.0,
    "MP20": 20.0,
    "MP25": 25.0,
    "MP30": 30.0,
}


EXPECTED_VEHICLES = 720

NUMBER_OF_TLS = 6
SIMULATION_END_S = 2400.0

TRANSITION_S = 4.0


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


    return {
        "tripinfo":
            len(trips),

        "completed":
            len(completed),

        "unfinished":
            len(trips)
            - len(completed),

        "mean_duration":
            float(
                np.mean(
                    durations
                )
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
    }


def parse_summary(file):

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
    }


def parse_statistics(file):

    root = ET.parse(
        file
    ).getroot()


    teleports = root.find(
        "teleports"
    )

    safety = root.find(
        "safety"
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
    }


def parse_decisions(file):

    df = pd.read_csv(
        file
    )


    switch_mask = (
        df["switched"]
        .astype(str)
        .str.lower()
        .isin(
            [
                "true",
                "1",
            ]
        )
    )


    switches = df[
        switch_mask
    ]


    switch_count = len(
        switches
    )


    transition_fraction = (
        switch_count
        * TRANSITION_S
        /
        (
            NUMBER_OF_TLS
            * SIMULATION_END_S
        )
    )


    return {
        "switches":
            switch_count,

        "switches_pressure":
            int(
                (
                    switches[
                        "reason"
                    ]
                    == "pressure"
                ).sum()
            ),

        "switches_max_green":
            int(
                (
                    switches[
                        "reason"
                    ]
                    == "max_green"
                ).sum()
            ),

        "mean_green_s":
            float(
                switches[
                    "green_elapsed_s"
                ].mean()
            ),

        "minimum_switch_green_s":
            float(
                switches[
                    "green_elapsed_s"
                ].min()
            ),

        "transition_pct":
            100.0
            * transition_fraction,
    }


def main():

    rows = []


    for candidate, min_green in (
        CANDIDATES.items()
    ):

        for seed in SEEDS:

            run_dir = (
                RUNS_DIR
                / candidate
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


            valid = (
                trip["completed"]
                == EXPECTED_VEHICLES

                and trip["unfinished"]
                == 0

                and final["running"]
                == 0

                and final[
                    "waiting_final"
                ] == 0

                and stats[
                    "teleports"
                ] == 0

                and stats[
                    "collisions"
                ] == 0

                and decisions[
                    "minimum_switch_green_s"
                ]
                >= min_green - 1e-9
            )


            rows.append(
                {
                    "candidate":
                        candidate,

                    "min_green_s":
                        min_green,

                    "seed":
                        seed,

                    **trip,
                    **final,
                    **stats,
                    **decisions,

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


    summary = (
        df.groupby(
            [
                "candidate",
                "min_green_s",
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

            mean_switches=(
                "switches",
                "mean",
            ),

            mean_green_s=(
                "mean_green_s",
                "mean",
            ),

            mean_transition_pct=(
                "transition_pct",
                "mean",
            ),
        )
        .reset_index()
    )


    valid = summary[
        summary[
            "valid_runs"
        ] == len(SEEDS)
    ].copy()


    if valid.empty:

        raise RuntimeError(
            "No persistence candidate "
            "passed all development seeds."
        )


    valid = (
        valid
        .sort_values(
            by=[
                "mean_time_loss",
                "mean_p95_time_loss",
                "mean_p95_waiting",
                "mean_transition_pct",
            ]
        )
        .reset_index(
            drop=True
        )
    )


    valid["rank"] = (
        valid.index
        + 1
    )


    valid.to_csv(
        RESULT_SUMMARY,
        index=False,
    )


    winner = (
        valid
        .iloc[0]
        .to_dict()
    )


    result = {
        "experiment":
            "C2_PERSISTENCE_CALIBRATION",

        "development_seeds":
            SEEDS,

        "selection_rule": [
            "valid in all development seeds",
            "minimum mean_time_loss",
            "minimum mean_p95_time_loss",
            "minimum mean_p95_waiting",
            "minimum mean_transition_pct",
        ],

        "winner":
            winner,
    }


    with RESULT_SELECTION.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            indent=4,
        )


    print()
    print("=" * 100)
    print(
        "C2 PERSISTENCE CALIBRATION RESULTS"
    )
    print("=" * 100)


    columns = [
        "rank",
        "candidate",
        "min_green_s",
        "mean_time_loss",
        "mean_p95_time_loss",
        "mean_waiting",
        "mean_p95_waiting",
        "mean_switches",
        "mean_green_s",
        "mean_transition_pct",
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
        "SELECTED PERSISTENCE CANDIDATE:"
    )

    print(
        winner["candidate"]
    )

    print(
        f"min_green = "
        f"{winner['min_green_s']} s"
    )


    print()
    print(
        f"Runs     : {RESULT_RUNS}"
    )

    print(
        f"Summary  : {RESULT_SUMMARY}"
    )

    print(
        f"Selection: {RESULT_SELECTION}"
    )


if __name__ == "__main__":
    main()