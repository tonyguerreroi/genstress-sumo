from collections import defaultdict
from pathlib import Path
import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "coord_maxpressure"
    / "development"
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
    / "coord_maxpressure_runs.csv"
)


RESULT_SUMMARY = (
    ROOT
    / "results"
    / "coord_maxpressure_summary.csv"
)


RESULT_SELECTION = (
    ROOT
    / "results"
    / "coord_maxpressure_selection.json"
)


# Used to verify CMP0 == vanilla MaxPressure

PERSISTENCE_RUNS_FILE = (
    ROOT
    / "results"
    / "c2_persistence_runs.csv"
)


# =========================================================
# EXPERIMENT DESIGN
# =========================================================

SEEDS = [
    17,
    29,
    43,
    71,
    97,
]


CANDIDATES = {
    "CMP0": 0.0,
    "CMP1": 1.0,
    "CMP2": 2.0,
    "CMP3": 3.0,
    "CMP4": 4.0,
}


EXPECTED_VEHICLES = 720

MIN_GREEN_S = 10.0
MAX_GREEN_S = 60.0

NUMBER_OF_TLS = 6
SIMULATION_END_S = 2400.0

TRANSITION_S = 4.0


# =========================================================
# HELPERS
# =========================================================

def p95(values):

    values = np.asarray(
        values,
        dtype=float,
    )

    if len(values) == 0:
        return float("nan")

    return float(
        np.percentile(
            values,
            95,
        )
    )


def bool_series(series):

    return (
        series
        .astype(str)
        .str.lower()
        .isin(
            [
                "true",
                "1",
            ]
        )
    )


# =========================================================
# TRIPINFO
# =========================================================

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
        "tripinfo_count":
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
    }


# =========================================================
# SUMMARY
# =========================================================

def parse_summary(file):

    root = ET.parse(
        file
    ).getroot()


    final_step = (
        root.findall(
            "step"
        )[-1]
    )


    return {
        "running":
            int(
                float(
                    final_step.attrib.get(
                        "running",
                        0,
                    )
                )
            ),

        "waiting_final":
            int(
                float(
                    final_step.attrib.get(
                        "waiting",
                        0,
                    )
                )
            ),

        "ended":
            int(
                float(
                    final_step.attrib.get(
                        "ended",
                        0,
                    )
                )
            ),
    }


# =========================================================
# STATISTICS
# =========================================================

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


# =========================================================
# E2 QUEUES
# =========================================================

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


    # Aggregate lane detectors into approaches.

    queue_by_approach_interval = (
        defaultdict(float)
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


        queue_by_approach_interval[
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
        queue_by_approach_interval
        .values()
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
            float(
                max_jam_m
            ),
    }


# =========================================================
# CONTROL POLICY
# =========================================================

def parse_decisions(file):

    df = pd.read_csv(
        file
    )


    switch_mask = bool_series(
        df["switched"]
    )


    coordination_override_mask = (
        bool_series(
            df[
                "coordination_overrode_pressure"
            ]
        )
    )


    switches = df[
        switch_mask
    ].copy()


    # -----------------------------------------------------
    # Legal decision region:
    # after min-green, before max-green forced switch
    # -----------------------------------------------------

    legal = (
        (
            df[
                "green_elapsed_s"
            ]
            >= MIN_GREEN_S
        )
        &
        (
            df[
                "green_elapsed_s"
            ]
            < MAX_GREEN_S
        )
    )


    coordination_present = (
        df[
            "coordination_preference"
        ]
        .isin(
            [
                "EW",
                "NS",
            ]
        )
    )


    # -----------------------------------------------------
    # Conflict:
    #
    # Vanilla pressure wants one orientation,
    # coordination wants the opposite orientation.
    # -----------------------------------------------------

    conflict = (
        legal
        & coordination_present
        &
        (
            df[
                "raw_pressure_preference"
            ]
            !=
            df[
                "coordination_preference"
            ]
        )
    )


    conflict_df = df[
        conflict
    ]


    coordination_wins = (
        conflict
        &
        (
            df[
                "desired_action"
            ]
            ==
            df[
                "coordination_preference"
            ]
        )
    )


    pressure_wins = (
        conflict
        &
        (
            df[
                "desired_action"
            ]
            ==
            df[
                "raw_pressure_preference"
            ]
        )
    )


    n_conflicts = int(
        conflict.sum()
    )


    n_coordination_wins = int(
        coordination_wins.sum()
    )


    n_pressure_wins = int(
        pressure_wins.sum()
    )


    # Every conflict should resolve to one side.

    assert (
        n_coordination_wins
        + n_pressure_wins
        ==
        n_conflicts
    )


    # -----------------------------------------------------
    # Zero-pressure coordination switches
    # -----------------------------------------------------

    zero_pressure_coord_switch = (
        switch_mask
        &
        (
            df["reason"]
            == "coord_pressure"
        )
        &
        (
            df[
                "pressure_ew"
            ].abs()
            <= 1e-9
        )
        &
        (
            df[
                "pressure_ns"
            ].abs()
            <= 1e-9
        )
    )


    n_zero_pressure = int(
        zero_pressure_coord_switch
        .sum()
    )


    # -----------------------------------------------------
    # Transition overhead
    # -----------------------------------------------------

    switch_count = len(
        switches
    )


    transition_pct = (
        100.0
        * switch_count
        * TRANSITION_S
        /
        (
            NUMBER_OF_TLS
            * SIMULATION_END_S
        )
    )


    # -----------------------------------------------------
    # Green-time invariants
    # -----------------------------------------------------

    minimum_switch_green = (
        float(
            switches[
                "green_elapsed_s"
            ].min()
        )
        if len(switches)
        else float("nan")
    )


    maximum_decision_green = float(
        df[
            "green_elapsed_s"
        ].max()
    )


    # -----------------------------------------------------
    # Rates
    # -----------------------------------------------------

    override_count = int(
        coordination_override_mask
        .sum()
    )


    override_rate_total = (
        override_count
        / len(df)
        if len(df)
        else 0.0
    )


    coordination_win_rate = (
        n_coordination_wins
        / n_conflicts
        if n_conflicts
        else 0.0
    )


    pressure_win_rate = (
        n_pressure_wins
        / n_conflicts
        if n_conflicts
        else 0.0
    )


    return {
        "decisions":
            len(df),

        "switches":
            switch_count,

        "switches_pressure":
            int(
                (
                    switches[
                        "reason"
                    ]
                    == "coord_pressure"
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
            )
            if len(switches)
            else float("nan"),

        "minimum_switch_green_s":
            minimum_switch_green,

        "maximum_decision_green_s":
            maximum_decision_green,

        "transition_pct":
            transition_pct,

        "coordination_overrides":
            override_count,

        "coordination_override_rate":
            override_rate_total,

        "conflict_decisions":
            n_conflicts,

        "coordination_wins":
            n_coordination_wins,

        "pressure_wins":
            n_pressure_wins,

        "coordination_win_rate":
            coordination_win_rate,

        "pressure_win_rate":
            pressure_win_rate,

        "zero_pressure_coord_switches":
            n_zero_pressure,

        "zero_pressure_coord_switch_rate":
            (
                n_zero_pressure
                / switch_count
                if switch_count
                else 0.0
            ),
    }


# =========================================================
# CMP0 VALIDATION
# =========================================================

def validate_cmp0_equivalence(
    runs,
):

    if not PERSISTENCE_RUNS_FILE.exists():

        print()
        print(
            "WARNING: persistence results not found; "
            "CMP0 equivalence check skipped."
        )

        return


    baseline = pd.read_csv(
        PERSISTENCE_RUNS_FILE
    )


    baseline = baseline[
        baseline[
            "candidate"
        ]
        == "MP10"
    ].copy()


    cmp0 = runs[
        runs[
            "candidate"
        ]
        == "CMP0"
    ].copy()


    merged = baseline.merge(
        cmp0,
        on="seed",
        suffixes=(
            "_mp10",
            "_cmp0",
        ),
        validate="one_to_one",
    )


    assert len(
        merged
    ) == len(SEEDS)


    for metric in [
        "mean_time_loss",
        "p95_time_loss",
        "mean_waiting",
        "p95_waiting",
        "switches",
    ]:

        a = merged[
            f"{metric}_mp10"
        ].to_numpy()

        b = merged[
            f"{metric}_cmp0"
        ].to_numpy()


        assert np.allclose(
            a,
            b,
            atol=1e-9,
            rtol=0.0,
        ), (
            f"CMP0 does not reproduce MP10 "
            f"for metric {metric}"
        )


    assert (
        cmp0[
            "coordination_overrides"
        ]
        == 0
    ).all()


    print()
    print(
        "CMP0 equivalence check: PASS"
    )

    print(
        "CMP0 reproduces MP10/C2-v1 "
        "for all development seeds."
    )


# =========================================================
# MAIN
# =========================================================

def main():

    with MANIFEST_FILE.open(
        encoding="utf-8"
    ) as file:

        detector_manifest = (
            json.load(file)
        )


    rows = []


    # =====================================================
    # READ ALL 25 RUNS
    # =====================================================

    for (
        candidate,
        weight,
    ) in CANDIDATES.items():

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


            queue = parse_e2(
                run_dir
                / "e2.xml",

                detector_manifest,
            )


            decisions = parse_decisions(
                run_dir
                / "decisions.csv"
            )


            valid = (
                trip["completed"]
                == EXPECTED_VEHICLES

                and trip[
                    "unfinished"
                ]
                == 0

                and final[
                    "running"
                ]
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
                    "minimum_switch_green_s"
                ]
                >= MIN_GREEN_S - 1e-9

                and decisions[
                    "maximum_decision_green_s"
                ]
                <= MAX_GREEN_S + 1e-9
            )


            rows.append(
                {
                    "candidate":
                        candidate,

                    "coordination_weight":
                        weight,

                    "seed":
                        seed,

                    **trip,
                    **final,
                    **stats,
                    **queue,
                    **decisions,

                    "valid":
                        valid,
                }
            )


    runs = pd.DataFrame(
        rows
    )


    RESULT_RUNS.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    runs.to_csv(
        RESULT_RUNS,
        index=False,
    )


    # =====================================================
    # CRITICAL ABLATION CHECK
    # =====================================================

    validate_cmp0_equivalence(
        runs
    )


    # =====================================================
    # AGGREGATE CANDIDATES
    # =====================================================

    summary = (
        runs.groupby(
            [
                "candidate",
                "coordination_weight",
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

            mean_queue=(
                "mean_queue",
                "mean",
            ),

            mean_p95_queue=(
                "p95_queue",
                "mean",
            ),

            mean_max_queue=(
                "max_queue",
                "mean",
            ),

            mean_switches=(
                "switches",
                "mean",
            ),

            mean_transition_pct=(
                "transition_pct",
                "mean",
            ),

            mean_coordination_override_rate=(
                "coordination_override_rate",
                "mean",
            ),

            mean_conflict_decisions=(
                "conflict_decisions",
                "mean",
            ),

            mean_coordination_win_rate=(
                "coordination_win_rate",
                "mean",
            ),

            mean_pressure_win_rate=(
                "pressure_win_rate",
                "mean",
            ),

            mean_zero_pressure_coord_switches=(
                "zero_pressure_coord_switches",
                "mean",
            ),

            mean_zero_pressure_coord_switch_rate=(
                "zero_pressure_coord_switch_rate",
                "mean",
            ),
        )
        .reset_index()
    )


    valid = summary[
        summary[
            "valid_runs"
        ]
        == len(SEEDS)
    ].copy()


    if valid.empty:

        raise RuntimeError(
            "No CA-MP candidate passed "
            "all development seeds."
        )


    # =====================================================
    # FROZEN SELECTION RULE
    # =====================================================

    valid = (
        valid
        .sort_values(
            by=[
                "mean_time_loss",
                "mean_p95_time_loss",
                "mean_p95_waiting",
                "mean_coordination_override_rate",
            ]
        )
        .reset_index(
            drop=True
        )
    )


    valid[
        "rank"
    ] = (
        valid.index + 1
    )


    valid.to_csv(
        RESULT_SUMMARY,
        index=False,
    )


    winner = (
        valid.iloc[0]
        .to_dict()
    )


    result = {
        "experiment":
            "COORDINATION_AWARE_MAXPRESSURE_CALIBRATION",

        "development_seeds":
            SEEDS,

        "selection_rule": [
            "valid in all development seeds",
            "minimum mean_time_loss",
            "minimum mean_p95_time_loss",
            "minimum mean_p95_waiting",
            "minimum coordination override rate",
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


    # =====================================================
    # CONSOLE OUTPUT
    # =====================================================

    print()
    print("=" * 125)
    print(
        "COORDINATION-AWARE MAXPRESSURE "
        "CALIBRATION RESULTS"
    )
    print("=" * 125)


    display = valid.copy()


    display[
        "override_pct"
    ] = (
        100.0
        * display[
            "mean_coordination_override_rate"
        ]
    )


    display[
        "coord_win_pct"
    ] = (
        100.0
        * display[
            "mean_coordination_win_rate"
        ]
    )


    display[
        "pressure_win_pct"
    ] = (
        100.0
        * display[
            "mean_pressure_win_rate"
        ]
    )


    columns = [
        "rank",
        "candidate",
        "coordination_weight",
        "mean_time_loss",
        "mean_p95_time_loss",
        "mean_waiting",
        "mean_p95_waiting",
        "mean_switches",
        "override_pct",
        "mean_zero_pressure_coord_switches",
        "coord_win_pct",
        "pressure_win_pct",
        "valid_runs",
    ]


    print(
        display[
            columns
        ].to_string(
            index=False
        )
    )


    print()
    print("=" * 125)

    print(
        "SELECTED CA-MP CANDIDATE:"
    )

    print(
        winner[
            "candidate"
        ]
    )

    print(
        f"lambda = "
        f"{winner['coordination_weight']}"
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