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


CONFIG_FILE = (
    ROOT
    / "configs"
    / "experiments"
    / "phase6i_independent_validation.json"
)


RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "phase6i_independent"
)


MANIFEST_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "e2_manifest.json"
)


AUDIT_FILE = (
    ROOT
    / "results"
    / "phase6i_operational_audit.csv"
)


RUN_OUTPUT = (
    ROOT
    / "results"
    / "phase6i_runs.csv"
)


SUMMARY_OUTPUT = (
    ROOT
    / "results"
    / "phase6i_controller_summary.csv"
)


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


    depart_delay = [
        float(
            trip.attrib.get(
                "departDelay",
                0,
            )
        )
        for trip in completed
    ]


    return {
        "completed":
            len(completed),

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


# =========================================================
# E2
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


    # Aggregate lane E2s by approach and interval.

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
# MAIN
# =========================================================

def main():

    # -----------------------------------------------------
    # Load frozen protocol
    # -----------------------------------------------------

    with CONFIG_FILE.open(
        encoding="utf-8"
    ) as file:

        config = json.load(
            file
        )


    seeds = config[
        "seeds"
    ]


    controllers = [
        "C1",
        "C2",
        "C3",
    ]


    # -----------------------------------------------------
    # Load detector manifest
    # -----------------------------------------------------

    with MANIFEST_FILE.open(
        encoding="utf-8"
    ) as file:

        detector_manifest = (
            json.load(
                file
            )
        )


    # -----------------------------------------------------
    # Require operational audit to have passed
    # -----------------------------------------------------

    audit = pd.read_csv(
        AUDIT_FILE
    )


    assert len(
        audit
    ) == 60


    assert audit[
        "valid"
    ].all(), (
        "Phase 6I operational audit "
        "contains invalid runs."
    )


    # -----------------------------------------------------
    # Extract metrics
    # -----------------------------------------------------

    rows = []


    for controller in controllers:

        for seed in seeds:

            run_dir = (
                RUNS_DIR
                / controller
                / f"seed_{seed}"
            )


            trip = parse_tripinfo(
                run_dir
                / "tripinfo.xml"
            )


            queue = parse_e2(
                run_dir
                / "e2.xml",

                detector_manifest,
            )


            rows.append(
                {
                    "controller":
                        controller,

                    "seed":
                        seed,

                    **trip,
                    **queue,
                }
            )


    df = pd.DataFrame(
        rows
    )


    # -----------------------------------------------------
    # Structural checks
    # -----------------------------------------------------

    assert len(
        df
    ) == 60


    assert (
        df.groupby(
            "controller"
        ).size()
        == 20
    ).all()


    assert (
        df[
            "completed"
        ]
        == 720
    ).all()


    for controller in controllers:

        controller_seeds = set(
            df[
                df[
                    "controller"
                ]
                == controller
            ][
                "seed"
            ]
        )

        assert controller_seeds == set(
            seeds
        )


    # -----------------------------------------------------
    # Save per-run metrics
    # -----------------------------------------------------

    RUN_OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    df.to_csv(
        RUN_OUTPUT,
        index=False,
    )


    # -----------------------------------------------------
    # Aggregate descriptive statistics
    # -----------------------------------------------------

    summary = (
        df.groupby(
            "controller"
        )
        .agg(
            runs=(
                "seed",
                "count",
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

            std_p95_time_loss=(
                "p95_time_loss",
                "std",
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

            worst_max_queue=(
                "max_queue",
                "max",
            ),

            worst_jam_m=(
                "max_jam_m",
                "max",
            ),
        )
        .reset_index()
    )


    summary.to_csv(
        SUMMARY_OUTPUT,
        index=False,
    )


    # -----------------------------------------------------
    # Console
    # -----------------------------------------------------

    print()
    print("=" * 105)
    print(
        "PHASE 6I - INDEPENDENT METRICS"
    )
    print("=" * 105)


    columns = [
        "controller",
        "runs",
        "mean_time_loss",
        "mean_p95_time_loss",
        "mean_waiting",
        "mean_p95_waiting",
        "mean_queue",
        "mean_p95_queue",
        "mean_max_queue",
        "worst_max_queue",
    ]


    print(
        summary[
            columns
        ].to_string(
            index=False
        )
    )


    print()
    print(
        f"Per-run metrics : "
        f"{RUN_OUTPUT}"
    )

    print(
        f"Controller summary: "
        f"{SUMMARY_OUTPUT}"
    )


if __name__ == "__main__":
    main()