from collections import defaultdict
from pathlib import Path
import json
import statistics
import xml.etree.ElementTree as ET

import numpy as np


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "output"
)

TRIPINFO_FILE = (
    OUTPUT_DIR
    / "tripinfo_fixedtime_od0.xml"
)

SUMMARY_FILE = (
    OUTPUT_DIR
    / "summary_fixedtime_od0.xml"
)

STATISTICS_FILE = (
    OUTPUT_DIR
    / "statistics_fixedtime_od0.xml"
)

QUEUE_FILE = (
    OUTPUT_DIR
    / "queue_fixedtime_od0.xml"
)

RESULT_FILE = (
    ROOT
    / "results"
    / "n1_fixedtime_od0_metrics.json"
)


# =========================================================
# EXPERIMENT CONSTANTS
# =========================================================

EXPECTED_VEHICLES = 720

DEMAND_END = 1200.0

SIMULATION_END = 2400.0


# =========================================================
# METRIC HELPERS
# =========================================================

def summarize(values):

    values = np.asarray(
        values,
        dtype=float,
    )

    if len(values) == 0:

        return {
            "n": 0,
            "mean": None,
            "median": None,
            "p95": None,
            "max": None,
        }

    return {
        "n": int(len(values)),

        "mean": float(
            np.mean(values)
        ),

        "median": float(
            np.median(values)
        ),

        "p95": float(
            np.percentile(
                values,
                95,
            )
        ),

        "max": float(
            np.max(values)
        ),
    }


def get_origin(vehicle_id):

    origin = vehicle_id.split(
        "_"
    )[1]

    if origin == "W":
        return "WEST"

    if origin == "E":
        return "EAST"

    if origin.startswith("N"):
        return "NORTH"

    if origin.startswith("S"):
        return "SOUTH"

    return "UNKNOWN"


# =========================================================
# TRIP METRICS
# =========================================================

def analyze_tripinfo():

    root = ET.parse(
        TRIPINFO_FILE
    ).getroot()

    trips = root.findall(
        "tripinfo"
    )

    groups = defaultdict(list)

    arrivals_during_demand = 0

    for trip in trips:

        origin = get_origin(
            trip.attrib["id"]
        )

        groups[origin].append(
            trip
        )

        arrival = float(
            trip.attrib["arrival"]
        )

        if arrival <= DEMAND_END:

            arrivals_during_demand += 1


    def analyze_group(group_trips):

        return {

            "duration_s":
                summarize([
                    float(
                        trip.attrib["duration"]
                    )
                    for trip in group_trips
                ]),

            "waiting_time_s":
                summarize([
                    float(
                        trip.attrib["waitingTime"]
                    )
                    for trip in group_trips
                ]),

            "time_loss_s":
                summarize([
                    float(
                        trip.attrib["timeLoss"]
                    )
                    for trip in group_trips
                ]),

            "depart_delay_s":
                summarize([
                    float(
                        trip.attrib["departDelay"]
                    )
                    for trip in group_trips
                ]),
        }


    metrics = {
        "completed_total":
            len(trips),

        "completion_rate":
            len(trips)
            / EXPECTED_VEHICLES,

        "arrivals_by_demand_end":
            arrivals_during_demand,

        "throughput_during_demand_vph":
            arrivals_during_demand
            / DEMAND_END
            * 3600.0,

        "all_vehicles":
            analyze_group(
                trips
            ),

        "groups": {},
    }


    for group_name in [
        "WEST",
        "EAST",
        "NORTH",
        "SOUTH",
    ]:

        metrics["groups"][
            group_name
        ] = analyze_group(
            groups[group_name]
        )


    return metrics


# =========================================================
# FINAL SIMULATION STATE
# =========================================================

def analyze_summary():

    root = ET.parse(
        SUMMARY_FILE
    ).getroot()

    final_step = (
        root.findall("step")[-1]
    )

    selected = {}

    for key in [
        "time",
        "loaded",
        "inserted",
        "running",
        "waiting",
        "ended",
        "halting",
        "teleports",
    ]:

        if key in final_step.attrib:

            value = final_step.attrib[
                key
            ]

            try:
                value = float(value)
            except ValueError:
                pass

            selected[key] = value

    return selected


# =========================================================
# STATISTICS
# =========================================================

def analyze_statistics():

    root = ET.parse(
        STATISTICS_FILE
    ).getroot()

    output = {}

    for element_name in [
        "vehicles",
        "teleports",
        "safety",
        "vehicleTripStatistics",
    ]:

        element = root.find(
            element_name
        )

        if element is not None:

            output[
                element_name
            ] = dict(
                element.attrib
            )

    return output


# =========================================================
# QUEUE DIAGNOSTICS
# =========================================================

def analyze_queue():

    root = ET.parse(
        QUEUE_FILE
    ).getroot()

    max_queue_samples = []

    p95_queue_samples = []

    for interval in root.findall(
        "interval"
    ):

        for edge in interval.findall(
            "edge"
        ):

            if (
                "maxQueueLengthInVehicles"
                in edge.attrib
            ):

                max_queue_samples.append(
                    float(
                        edge.attrib[
                            "maxQueueLengthInVehicles"
                        ]
                    )
                )

            if (
                "percentileQueueLengthInVehicles"
                in edge.attrib
            ):

                p95_queue_samples.append(
                    float(
                        edge.attrib[
                            "percentileQueueLengthInVehicles"
                        ]
                    )
                )


    return {

        "edge_interval_max_queue_veh":
            summarize(
                max_queue_samples
            ),

        "edge_interval_p95_queue_veh":
            summarize(
                p95_queue_samples
            ),
    }


# =========================================================
# MAIN
# =========================================================

def main():

    metrics = {
        "experiment":
            "N1_FIXEDTIME_OD0",

        "controller":
            "Fixed-Time",

        "network":
            "N1_corridor6",

        "seed":
            17,

        "demand":
            "OD0_v1",

        "trip":
            analyze_tripinfo(),

        "final_state":
            analyze_summary(),

        "statistics":
            analyze_statistics(),

        "queue_diagnostic":
            analyze_queue(),
    }


    RESULT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    with RESULT_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            metrics,
            file,
            indent=4,
        )


    trip = metrics["trip"]

    print()
    print("=" * 70)
    print("N1 FIXED-TIME / OD0 BASELINE")
    print("=" * 70)

    print(
        f"Completed vehicles : "
        f"{trip['completed_total']}"
    )

    print(
        f"Completion rate    : "
        f"{100 * trip['completion_rate']:.1f}%"
    )

    print(
        f"Arrivals by 1200 s : "
        f"{trip['arrivals_by_demand_end']}"
    )

    print(
        f"Throughput         : "
        f"{trip['throughput_during_demand_vph']:.1f} veh/h"
    )


    all_metrics = (
        trip["all_vehicles"]
    )

    print()
    print("ALL VEHICLES")
    print("-" * 70)

    for name in [
        "duration_s",
        "waiting_time_s",
        "time_loss_s",
        "depart_delay_s",
    ]:

        values = all_metrics[name]

        print(
            f"{name:20s} "
            f"mean={values['mean']:.2f}  "
            f"median={values['median']:.2f}  "
            f"p95={values['p95']:.2f}  "
            f"max={values['max']:.2f}"
        )


    print()
    print("FINAL STATE")
    print("-" * 70)

    for key, value in (
        metrics["final_state"].items()
    ):

        print(
            f"{key:15s}: {value}"
        )


    print()
    print("QUEUE DIAGNOSTIC")
    print("-" * 70)

    queue = metrics[
        "queue_diagnostic"
    ]

    print(
        "Maximum observed "
        "edge/interval queue: "
        f"{queue['edge_interval_max_queue_veh']['max']}"
        " vehicles"
    )


    print()
    print(
        f"Saved metrics: "
        f"{RESULT_FILE}"
    )


if __name__ == "__main__":
    main()